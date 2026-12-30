import json
import os
import tempfile
import threading
import time
from pathlib import Path

from brain.core import migrate
from brain.core.config import Config
from brain.i18n import t


_SHARED_STATE_GUARD = threading.Lock()
_SHARED_STATES = {}


def _shared_state(base):
    """Return one lock and one cache shared by every DataManager for this data root."""
    key = os.path.normcase(str(Path(base).expanduser().resolve()))
    with _SHARED_STATE_GUARD:
        state = _SHARED_STATES.get(key)
        if state is None:
            state = {"lock": threading.RLock(), "cache": {}}
            _SHARED_STATES[key] = state
        return state["lock"], state["cache"]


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
        self._lock, self._cache = _shared_state(self.base)
        # Migration and later reads/writes share this lock across module/tool instances.
        with self._lock:
            migrate.run(self.base)

    @property
    def base(self):
        return Path(Config.DATA)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _write(self, path: Path, data):
        path.parent.mkdir(parents=True, exist_ok=True)

        descriptor, tmp_dir = tempfile.mkstemp(
            dir=path.parent,
            prefix=f"{path.stem}_",
            suffix=".tmp",
        )

        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())

            _retry(lambda: os.replace(tmp_dir, path))

            # The write changed the file's mtime, so the next _read() must
            # not reuse whatever was cached under the old one.
            self._cache.pop(path, None)

        except BaseException:
            try:
                os.unlink(tmp_dir)
            except OSError:
                pass

            raise

    def _read(self, path: Path, default):
        try:
            stamp = path.stat().st_mtime_ns
        except OSError:
            self._cache.pop(path, None)
            return default

        cached = self._cache.get(path)

        if cached is not None and cached[0] == stamp:
            return json.loads(cached[1]) if cached[1] is not None else default

        try:
            def read_file():
                with open(path, "r", encoding="utf-8-sig") as f:
                    return f.read()

            content = _retry(read_file)

            if not content.strip():
                self._cache[path] = (stamp, None)
                return default

            data = json.loads(content)
            # Cache the raw JSON text, not the parsed object: callers are
            # free to mutate what we return without corrupting the cache.
            self._cache[path] = (stamp, content)

            return data

        except json.JSONDecodeError:
            backup = path.with_name(path.name + ".corrupt")

            try:
                os.replace(path, backup)
            except OSError:
                pass

            print(t("[BRAIN] The file {0} was damaged. A copy was saved as {1}.", path.name, backup.name))

            self._cache.pop(path, None)

            return default

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def _safe_path(self, relative_path):
        path = (self.base / Path(relative_path)).resolve()
        root = self.base.resolve()
        if path == root or root not in path.parents:
            raise ValueError("Data files must stay inside BRAIN_DATA.")
        return path

    def read_path(self, relative_path, default=None):
        """Read a JSON file below BRAIN_DATA using the shared cache and lock."""
        with self._lock:
            return self._read(self._safe_path(relative_path), default)

    def save_path(self, relative_path, data):
        """Atomically save a JSON file below BRAIN_DATA using the shared lock."""
        with self._lock:
            self._write(self._safe_path(relative_path), data)

    def save(self, category: str, file: str, data: dict):
        with self._lock:
            self._write(self.base / category / f"{file}.json", data)

    def read(self, category: str, file: str):
        with self._lock:
            return self._read(self.base / category / f"{file}.json", None)

    def exists(self, category: str, file: str):
        with self._lock:
            return (self.base / category / f"{file}.json").exists()

    def remove(self, category: str, file: str):
        path = self.base / category / f"{file}.json"
        with self._lock:
            if path.exists():
                path.unlink()
            self._cache.pop(path, None)

    def read_module(self, module: str):
        with self._lock:
            data = self._read(self.base / module / f"{module}.json", {})
            return data if isinstance(data, dict) else {}

    def save_module(self, module: str, data: dict):
        with self._lock:
            self._write(self.base / module / f"{module}.json", data)

    def lock(self):
        """
        Guards a read-modify-write cycle on this module's file.

        Use it around any get_section(...)/save_section(...) pair that
        edits existing records (mark done, delete, change quantity...), so
        two requests arriving together can't both read the same old list
        and each save over the other's change:

            with module.data.lock():
                items = module.get_section("shopping")
                ...
                module.save_section("shopping", items)
        """

        return self._lock

    def add_record(
        self,
        module: str,
        section: str,
        record: dict,
    ):
        with self._lock:
            data = self.read_module(module)

            data.setdefault(section, [])
            data[section].append(record)

            self.save_module(module, data)
