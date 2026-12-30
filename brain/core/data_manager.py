import json
import os
import tempfile
import threading
import time
from pathlib import Path

from brain.core import migrate
from brain.core.config import Config
from brain.i18n import t


# One lock per canonical data file, shared by every DataManager instance.
_PATH_LOCKS = {}
_PATH_VERSIONS = {}
_PATH_LOCKS_GUARD = threading.Lock()
_MIGRATION_LOCK = threading.RLock()


def _retry(action, attempts=8, pause=0.05):
    """
    Retries a file operation if Windows locks it for a moment.

    On Windows, an antivirus, OneDrive or a simultaneous read can
    lock a file for a few milliseconds and raise a PermissionError
    that goes away on retry.
    """

    for attempt in range(attempts):
        try:
            return action()

        except PermissionError:
            if attempt == attempts - 1:
                raise

            time.sleep(pause * (attempt + 1))


class DataManager:
    """
    BRAIN's central persistence manager.

    No module should read or write files directly.

    - Writes are atomic: if the program closes mid-save, the previous
      file is not corrupted.
    - A damaged JSON file is set aside as ".corrupt" instead of
      crashing BRAIN.
    - Files with a BOM are accepted (Windows Notepad adds one).
    """

    def __init__(self):
        # Migration and data locks must be shared: modules instantiate their
        # own DataManager objects, often against the same physical JSON file.
        with _MIGRATION_LOCK:
            migrate.run(self.base)

        # Tiny read cache keyed by the file's own mtime: build_summary()/
        # build_state() re-read several modules' files on every poll (every
        # 1.5-15s), and most of the time nothing changed between polls.
        self._cache = {}

    @property
    def base(self):
        return Path(Config.DATA)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _path_key(self, path: Path) -> str:
        # Do not resolve symlinks/short names here: on Windows resolve() can
        # produce a different canonical spelling before and after the parent
        # directory is created, splitting one file across two lock objects.
        absolute = os.path.abspath(os.path.normpath(os.fspath(path)))
        return os.path.normcase(absolute)

    def _path_lock(self, path: Path):
        key = self._path_key(path)
        with _PATH_LOCKS_GUARD:
            return _PATH_LOCKS.setdefault(key, threading.RLock())

    def _path_version(self, path: Path) -> int:
        with _PATH_LOCKS_GUARD:
            return _PATH_VERSIONS.get(self._path_key(path), 0)

    def _bump_path_version(self, path: Path) -> None:
        with _PATH_LOCKS_GUARD:
            key = self._path_key(path)
            _PATH_VERSIONS[key] = _PATH_VERSIONS.get(key, 0) + 1

    def _write(self, path: Path, data):
        with self._path_lock(path):
            self._write_unlocked(path, data)

    def _write_unlocked(self, path: Path, data):
        path.parent.mkdir(parents=True, exist_ok=True)

        descriptor, tmp_dir = tempfile.mkstemp(
            dir=path.parent,
            prefix=f"{path.stem}_",
            suffix=".tmp",
        )

        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as f:
                json.dump(
                    data,
                    f,
                    indent=4,
                    ensure_ascii=False,
                )

            _retry(lambda: os.replace(tmp_dir, path))
            # NTFS and other filesystems may report the same mtime for rapid
            # consecutive replacements. This shared generation invalidates
            # every DataManager cache even when the timestamp does not change.
            self._bump_path_version(path)
            self._cache.pop(path, None)

        except BaseException:
            try:
                os.unlink(tmp_dir)
            except OSError:
                pass

            raise

    def _read(self, path: Path, default):
        with self._path_lock(path):
            return self._read_unlocked(path, default)

    def _read_unlocked(self, path: Path, default):
        try:
            stamp = _retry(lambda: path.stat().st_mtime_ns)
        except FileNotFoundError:
            self._cache.pop(path, None)
            return default

        version = self._path_version(path)
        cached = self._cache.get(path)

        if cached is not None and cached[0] == stamp and cached[1] == version:
            return json.loads(cached[2]) if cached[2] is not None else default

        try:
            def read_file():
                with open(path, "r", encoding="utf-8-sig") as f:
                    return f.read()

            content = _retry(read_file)

            if not content.strip():
                self._cache[path] = (stamp, version, None)
                return default

            data = json.loads(content)
            # Cache the raw JSON text, not the parsed object: callers are
            # free to mutate what we return without corrupting the cache.
            self._cache[path] = (stamp, version, content)

            return data

        except json.JSONDecodeError:
            backup = path.with_name(path.name + ".corrupt")

            try:
                os.replace(path, backup)
            except OSError as error:
                raise OSError(f"Could not preserve corrupt data file {path}") from error

            print(t("[BRAIN] The file {0} was damaged. A copy was saved as {1}.", path.name, backup.name))

            self._bump_path_version(path)
            self._cache.pop(path, None)

            return default

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def read_path(self, path, default=None):
        """Read JSON at an explicit internal data path using the shared lock/cache."""
        return self._read(Path(path), default)

    def save_path(self, path, data):
        """Atomically write JSON at an explicit internal data path."""
        self._write(Path(path), data)

    def save(self, category: str, file: str, data: dict):
        path = self.base / category / f"{file}.json"
        self._write(path, data)

    def read(self, category: str, file: str):
        path = self.base / category / f"{file}.json"
        return self._read(path, None)

    def exists(self, category: str, file: str):
        path = self.base / category / f"{file}.json"
        return path.exists()

    def remove(self, category: str, file: str):
        path = self.base / category / f"{file}.json"
        with self._path_lock(path):
            try:
                path.unlink()
            except FileNotFoundError:
                return
            self._bump_path_version(path)
            self._cache.pop(path, None)

    def read_module(self, module: str):
        path = self.base / module / f"{module}.json"

        data = self._read(path, {})

        if not isinstance(data, dict):
            return {}

        return data

    def save_module(self, module: str, data: dict):
        path = self.base / module / f"{module}.json"
        self._write(path, data)

    def lock(self, module=None):
        """
        Guards a read-modify-write cycle on a module's file across all managers.

        Use it around any get_section(...)/save_section(...) pair that
        edits existing records (mark done, delete, change quantity...), so
        two requests arriving together can't both read the same old list
        and each save over the other's change:

            with module.data.lock():
                items = module.get_section("shopping")
                ...
                module.save_section("shopping", items)
        """

        path = self.base / module / f"{module}.json" if module else self.base / ".brain-global-lock"
        return self._path_lock(path)

    def add_record(
        self,
        module: str,
        section: str,
        record: dict,
    ):
        with self.lock(module):
            data = self.read_module(module)

            data.setdefault(section, [])
            data[section].append(record)

            self.save_module(module, data)
