"""
BRAIN's own, bundled AI engine: no separate install, no separate service.

Ollama (brain/ai/ollama.py) is a great option for people who already have
it, but it is a program the user has to install and keep running on their
own. This module lets BRAIN be useful out of the box instead: the first
time it needs the AI and no Ollama is configured, it downloads a small,
prebuilt copy of llama.cpp (the same engine Ollama itself runs on under
the hood) plus one local model file, starts it as a child process, and
talks to it exactly the way it talks to Ollama.

Design choices worth knowing about:

- GPU acceleration (CUDA) is used automatically when it helps: on Windows,
  with an NVIDIA card that has enough VRAM for the model in question,
  llama.cpp's prebuilt CUDA binary is downloaded and every layer is
  offloaded to the card. llama.cpp does not publish an official prebuilt
  CUDA binary for Linux, and macOS's regular build already includes Metal
  (Apple's own GPU API) for Apple Silicon, so neither needs a separate
  download. Everywhere else - no NVIDIA card, not enough VRAM, or the GPU
  binary failing for any reason - BRAIN automatically falls back to the
  plain CPU build, which works on any machine with no extra drivers.
- The bundled models are asked for answers in BRAIN's own text format for
  tool calls (see brain/ai/brain_ai.py's "text mode"), not the engine's
  native "tool calling". That format works with any chat model and has
  been BRAIN's reliable fallback for a long time; native tool calling with
  an arbitrary bundled GGUF file's chat template is a less predictable bet,
  so `_send` always raises `NoToolsError`, which makes `BrainAI.ask`
  switch to text mode immediately and stay there.
- llama.cpp loads one model file per process, unlike Ollama, which can
  serve several without restarting. Switching models here means stopping
  the current process and starting a new one; `_ensure_process` does
  that transparently.
"""

import atexit
import json
import os
import platform
import socket
import subprocess
import time
import zipfile
from urllib import error, request

from brain.ai.ollama import NoToolsError, OllamaError, _show_progress, strip_thinking
from brain.core import hardware
from brain.core.config import Config
from brain.i18n import t

GITHUB_RELEASE_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
GITHUB_RELEASE_TAG_API = "https://api.github.com/repos/ggml-org/llama.cpp/releases/tags/{tag}"

# CUDA toolkit version used for the Windows GPU build: the one with the
# widest compatibility across NVIDIA cards (GTX 10-series and newer).
# llama.cpp's Windows CUDA zip does not bundle the CUDA runtime DLLs; a
# second, separate "cudart" package has to be downloaded alongside it.
CUDA_VERSION = "12.4"

# Well-known instruct models with a direct, stable download link, all
# quantized Q4_K_M (a balanced quantization). Three tiers, from the one
# that needs the most RAM and answers best to the one that needs the
# least and answers fastest, in that order (recommend_model() in
# brain/core/hardware.py picks the first one that fits, so order matters).
#
# Picked after comparing current free/open-weight families (Qwen, Llama,
# Phi, Gemma, Mistral) for this exact job: small enough for a normal CPU,
# a genuinely permissive license, and strong instruction-following/
# tool-use, since that's what BRAIN's JSON-in-text tool protocol leans on
# regardless of whether the model has "native" tool calling.
#   - Qwen2.5 (Apache 2.0): one of the strongest open-weight families for
#     following structured/tool-call instructions at small sizes.
#   - Phi-4-mini (MIT, the most permissive license here): tuned by
#     Microsoft specifically for reasoning and function-calling, at a
#     similar footprint to the 3B tier it replaces.
# Left out for now: newer 2026-era releases (Gemma 4, Qwen3.5, Mistral
# Small 3.2) couldn't be verified here with a stable, exact GGUF file to
# download — worth revisiting once that's checkable with confidence.
MODEL_CATALOG = {
    "qwen2.5-7b": {
        "repo": "bartowski/Qwen2.5-7B-Instruct-GGUF",
        "file": "Qwen2.5-7B-Instruct-Q4_K_M.gguf",
        "download_gb": 4.7,
        "cpu_memory": 16,
        "gpu_memory": 8,
        "tier": "completa",
    },
    "phi-4-mini": {
        "repo": "bartowski/microsoft_Phi-4-mini-instruct-GGUF",
        "file": "microsoft_Phi-4-mini-instruct-Q4_K_M.gguf",
        "download_gb": 2.5,
        "cpu_memory": 8,
        "gpu_memory": 4,
        "tier": "intermedia",
    },
    "qwen2.5-1.5b": {
        "repo": "bartowski/Qwen2.5-1.5B-Instruct-GGUF",
        "file": "Qwen2.5-1.5B-Instruct-Q4_K_M.gguf",
        "download_gb": 1.0,
        "cpu_memory": 4,
        "gpu_memory": 2,
        "tier": "rapida",
    },
}

DEFAULT_LOCAL_MODEL = "phi-4-mini"

# Same shape as brain.core.hardware.LEVELS, so the web interface's
# model-switcher (recommend_model/alternatives) can work with either
# catalog without caring which AI is active. "gpu_memory" is how much
# VRAM is needed to run that model fully offloaded to an NVIDIA card
# (see _want_gpu); "tier" is extra (not read by recommend_model/
# alternatives) and lets the web interface label each option
# (slow-but-complete, in-between, fast-but-worse) instead of just
# listing bare model names.
LOCAL_LEVELS = tuple(
    {
        "label": key,
        "download_state": entry["download_gb"],
        "gpu_memory": entry["gpu_memory"],
        "cpu_memory": entry["cpu_memory"],
        "tier": entry["tier"],
    }
    for key, entry in MODEL_CATALOG.items()
)

# Fixed port for BRAIN's own engine (different from Ollama's 11434 and
# from BRAIN's own web interface).
ENGINE_PORT = 8734


def _binary_dir(want_gpu=False):
    # CPU and GPU builds are kept in separate subfolders so switching
    # between them (a GPU gets plugged in, or a download needs a CPU
    # fallback) never fights over the same files.
    return Config.DATA / "ai" / "engine" / ("gpu" if want_gpu else "cpu")


def _models_dir():
    return Config.DATA / "ai" / "models"


def model_path(key):
    return _models_dir() / f"{key}.gguf"


def installed_models():
    """Catalog keys whose model file has already been downloaded."""

    return sorted(key for key in MODEL_CATALOG if model_path(key).exists())


def _asset_name(tag, want_gpu=False):
    """
    The name of the llama.cpp release asset for this computer, or None if
    there is no prebuilt binary for it.

    ``want_gpu`` asks for the CUDA build, which only exists for Windows
    x64 - llama.cpp does not publish an official prebuilt CUDA binary for
    Linux, and macOS's regular build already includes Metal, so neither
    needs (or has) a separate GPU asset.
    """

    system = platform.system()
    machine = platform.machine().lower()
    arch = "arm64" if machine in ("arm64", "aarch64") else "x64"

    if system == "Windows":
        if want_gpu and arch == "x64":
            return f"llama-{tag}-bin-win-cuda-{CUDA_VERSION}-x64.zip"

        return f"llama-{tag}-bin-win-cpu-{arch}.zip"

    if system == "Darwin":
        return f"llama-{tag}-bin-macos-{arch}.zip"

    if system == "Linux" and arch == "x64":
        return f"llama-{tag}-bin-ubuntu-x64.zip"

    return None


def _cudart_asset_name():
    """
    The CUDA runtime package needed alongside the Windows CUDA build -
    llama.cpp's CUDA zip does not bundle these DLLs itself. Unlike the
    main binary, this package's name does not include the build tag.
    """

    return f"cudart-llama-bin-win-cuda-{CUDA_VERSION}-x64.zip"


def _can_use_gpu_build():
    """Whether this computer could even run llama.cpp's Windows CUDA build."""

    return platform.system() == "Windows" and platform.machine().lower() not in ("arm64", "aarch64")


def _want_gpu(model_key):
    """
    Whether to use the CUDA build for this model: only where llama.cpp
    ships one (see _can_use_gpu_build), and only when an NVIDIA card with
    enough VRAM for this model is actually plugged in right now (checked
    fresh every time, since BRAIN's data folder can move between machines
    or a card can be added later).
    """

    if not _can_use_gpu_build():
        return False

    needed = MODEL_CATALOG.get(model_key, {}).get("gpu_memory")

    if not needed:
        return False

    _, vram = hardware.detect_gpu_nvidia()

    return vram >= needed


def _latest_release():
    req = request.Request(
        GITHUB_RELEASE_API,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "BRAIN"},
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (error.URLError, TimeoutError, socket.timeout, ValueError) as e:
        raise OllamaError(t("Could not check the latest llama.cpp version: {0}", e)) from e


def _release_by_tag(tag):
    req = request.Request(
        GITHUB_RELEASE_TAG_API.format(tag=tag),
        headers={"Accept": "application/vnd.github+json", "User-Agent": "BRAIN"},
    )

    try:
        with request.urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except (error.URLError, TimeoutError, socket.timeout, ValueError) as e:
        raise OllamaError(t("Could not check llama.cpp build '{0}': {1}", tag, e)) from e


def _resolve_build_release(release):
    """
    Since llama.cpp v1.0.0 (November 2026), the GitHub "latest release" is
    a stable version tag (v1.x.y) that carries no binaries of its own -
    just a "nightly-tag.txt" asset pointing at the numbered build (e.g.
    "b12421") that actually has the downloadable zips. This follows that
    pointer when it's there. A release that already ships its own binary
    assets - the style used before v1.0.0, and what would happen again if
    upstream changes its mind - is returned unchanged.
    """

    pointer = next(
        (a for a in release.get("assets", []) if a.get("name") == "nightly-tag.txt"),
        None,
    )

    if pointer is None:
        return release

    req = request.Request(pointer["browser_download_url"], headers={"User-Agent": "BRAIN"})

    try:
        with request.urlopen(req, timeout=20) as response:
            build_tag = response.read().decode("utf-8").strip()
    except (error.URLError, TimeoutError, socket.timeout) as e:
        raise OllamaError(t("Could not read llama.cpp's nightly-tag.txt: {0}", e)) from e

    if not build_tag:
        return release

    return _release_by_tag(build_tag)


def _download_file(url, dest, progress=None):
    """Streams `url` into `dest`, reporting progress the same way Ollama's downloader does."""

    progress = progress or _show_progress
    tmp = dest.with_suffix(dest.suffix + ".part")

    req = request.Request(url, headers={"User-Agent": "BRAIN"})

    try:
        with request.urlopen(req, timeout=600) as response:
            total = int(response.headers.get("Content-Length") or 0)
            completed = 0

            with open(tmp, "wb") as file:
                while True:
                    chunk = response.read(1024 * 256)

                    if not chunk:
                        break

                    file.write(chunk)
                    completed += len(chunk)
                    progress("downloading", completed, total)

        tmp.replace(dest)
        progress("success", total, total)

    except (error.HTTPError, error.URLError, TimeoutError, socket.timeout, ConnectionError) as e:
        tmp.unlink(missing_ok=True)

        raise OllamaError(t("Could not download {0}: {1}", url, e)) from e


def _find_server_binary(want_gpu=False):
    name = "llama-server.exe" if os.name == "nt" else "llama-server"
    folder = _binary_dir(want_gpu)

    if not folder.exists():
        return None

    matches = list(folder.rglob(name))

    return matches[0] if matches else None


def ensure_binary(progress=None, want_gpu=False):
    """Makes sure the llama.cpp server program is present, downloading it if needed. Returns its path."""

    existing = _find_server_binary(want_gpu)

    if existing:
        return existing

    release = _resolve_build_release(_latest_release())
    tag = release.get("tag_name", "")
    asset_name = _asset_name(tag, want_gpu=want_gpu)

    if not asset_name:
        raise OllamaError(t("There is no ready-made llama.cpp program for this computer's system."))

    assets = release.get("assets", [])
    asset = next((a for a in assets if a.get("name") == asset_name), None)

    if not asset:
        raise OllamaError(t("Could not find '{0}' in the latest llama.cpp release.", asset_name))

    folder = _binary_dir(want_gpu)
    folder.mkdir(parents=True, exist_ok=True)
    zip_path = folder / asset_name

    _download_file(asset["browser_download_url"], zip_path, progress)

    with zipfile.ZipFile(zip_path) as bundle:
        bundle.extractall(folder)

    zip_path.unlink(missing_ok=True)

    if want_gpu:
        # The CUDA build needs its runtime DLLs alongside it; not a hard
        # failure if this particular release doesn't have the package -
        # the process just won't start, and the caller falls back to CPU.
        cudart_name = _cudart_asset_name()
        cudart_asset = next((a for a in assets if a.get("name") == cudart_name), None)

        if cudart_asset:
            cudart_zip = folder / cudart_name
            _download_file(cudart_asset["browser_download_url"], cudart_zip, progress)

            with zipfile.ZipFile(cudart_zip) as bundle:
                bundle.extractall(folder)

            cudart_zip.unlink(missing_ok=True)

    found = _find_server_binary(want_gpu)

    if not found:
        raise OllamaError(t("The llama.cpp program was downloaded but llama-server was not found inside it."))

    if os.name != "nt":
        found.chmod(found.stat().st_mode | 0o111)

    return found


def ensure_model(key, progress=None):
    """Makes sure the model is downloaded. Returns its path."""

    if key not in MODEL_CATALOG:
        raise OllamaError(t("Unknown model '{0}'.", key))

    dest = model_path(key)

    if not dest.exists():
        download_model(key, progress)

    return dest


def download_model(key, progress=None):
    """Downloads a model from the catalog. Returns True if it finishes correctly."""

    if key not in MODEL_CATALOG:
        raise OllamaError(t("Unknown model '{0}'.", key))

    _models_dir().mkdir(parents=True, exist_ok=True)

    entry = MODEL_CATALOG[key]
    url = f"https://huggingface.co/{entry['repo']}/resolve/main/{entry['file']}?download=true"

    _download_file(url, model_path(key), progress)

    return True


class LocalEngine:
    """
    Client for BRAIN's own bundled engine.

    Has the same public methods as brain.ai.ollama.Ollama, so BrainAI
    does not need to know, or care, which one it is talking to.
    """

    def __init__(self, url=None, model=None, think=None):
        self.url = f"http://127.0.0.1:{ENGINE_PORT}"
        self.model = model if model is not None else (Config.MODEL or None)

        self._opener = request.build_opener(request.ProxyHandler({}))
        self._process = None
        self._loaded_model = None
        self._models_cache = {}
        self.using_gpu = False

        atexit.register(self._stop_process)

    # ------------------------------------------------------------------
    # Server and model status
    # ------------------------------------------------------------------

    def active_server(self):
        """Whether the engine is ready to be used (the binary is present)."""

        try:
            ensure_binary()
            return True
        except OllamaError:
            return False

    def start_server(self, wait=25):
        """Makes sure the engine binary is ready. True if it is (even with no model installed yet)."""

        return self.active_server()

    def download_model(self, name, progress=None):
        """Downloads a model by its catalog key. True if it finishes correctly."""

        self._models_cache.clear()

        return download_model(name, progress=progress)

    def list_by_command(self):
        """No external command to list models with; always ''."""

        return ""

    def models(self):
        """Catalog keys already downloaded."""

        return installed_models()

    def resolve_model(self, model=None):
        """Which model to use: the one requested, or the default, if it is installed."""

        requested = model or self.model

        if requested in self._models_cache:
            return self._models_cache[requested]

        installed = self.models()

        if requested:
            if requested not in MODEL_CATALOG:
                raise OllamaError(t("Unknown model '{0}'.", requested))

            if requested not in installed:
                raise OllamaError(t("Model '{0}' is not downloaded yet.", requested))

            chosen = requested
        else:
            chosen = DEFAULT_LOCAL_MODEL if DEFAULT_LOCAL_MODEL in installed else next(iter(installed), None)

            if chosen is None:
                raise OllamaError(t("No AI model is downloaded yet. Download one from BRAIN's settings."))

        self._models_cache[requested] = chosen

        return chosen

    def capabilities(self, model):
        return ["tools"]

    def vision_model(self, model=None):
        """The bundled engine cannot read images yet."""

        return None

    def chat_with_image(self, question, image_base64, model=None):
        raise OllamaError(t("The bundled AI cannot look at images yet."))

    # ------------------------------------------------------------------
    # Process management
    # ------------------------------------------------------------------

    def _healthy(self):
        try:
            with self._opener.open(request.Request(f"{self.url}/health"), timeout=3) as response:
                return response.status == 200
        except Exception:
            return False

    def stop(self):
        """Stops the local engine's child process, if one is running.

        Safe to call even when nothing is running, and even more than
        once. Used by the desktop app so the process doesn't outlive
        BRAIN itself; the atexit hook registered in __init__ is the
        fallback for exits that skip that cleanup path.
        """

        self._stop_process()

    def _stop_process(self):
        process, self._process = self._process, None
        self._loaded_model = None
        self.using_gpu = False

        if process is None or process.poll() is not None:
            return

        try:
            process.terminate()
            process.wait(timeout=10)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass

    def _ensure_process(self, model_key):
        if self._process is not None and self._process.poll() is None and self._loaded_model == model_key and self._healthy():
            return

        self._stop_process()

        path = ensure_model(model_key)
        want_gpu = _want_gpu(model_key)

        try:
            self._start_process(path, model_key, want_gpu)
            return
        except OllamaError:
            if not want_gpu:
                raise

        # The GPU path didn't work out (binary missing from this release,
        # driver/CUDA mismatch, the process didn't come up in time...);
        # fall back to the plain CPU build so the AI still answers, just
        # slower, instead of failing outright.
        self._start_process(path, model_key, want_gpu=False)

    def _start_process(self, path, model_key, want_gpu):
        binary = ensure_binary(want_gpu=want_gpu)

        args = [
            str(binary),
            "-m", str(path),
            "--port", str(ENGINE_PORT),
            "--host", "127.0.0.1",
            "--ctx-size", str(Config.CONTEXT or 8192),
        ]

        if want_gpu:
            # Offload every layer; llama.cpp clamps this to the model's
            # real layer count, so an oversized number is harmless.
            args += ["--n-gpu-layers", "999"]

        options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}

        if os.name == "nt":
            options["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            options["start_new_session"] = False

        try:
            process = subprocess.Popen(args, **options)
        except OSError as e:
            raise OllamaError(t("Could not start the local AI engine: {0}", e)) from e

        self._process = process
        self._loaded_model = model_key
        self.using_gpu = want_gpu

        limit = time.time() + 60  # loading a model file can take a while

        while time.time() < limit:
            if self._healthy():
                return

            if process.poll() is not None:
                self._stop_process()
                raise OllamaError(t("The local AI engine closed unexpectedly while loading the model."))

            time.sleep(0.5)

        self._stop_process()
        raise OllamaError(t("The local AI engine took too long to load the model."))

    # ------------------------------------------------------------------
    # Conversation
    # ------------------------------------------------------------------

    def _send(self, messages, model=None, tools=None):
        if tools:
            # See the module docstring: the bundled engine always answers
            # using BRAIN's own text format for tool calls instead.
            raise NoToolsError(t("This model answers using BRAIN's text format for tools."))

        model_name = self.resolve_model(model)
        self._ensure_process(model_name)

        result = self._post("/v1/chat/completions", {"messages": messages, "stream": False})

        choices = result.get("choices") or [{}]
        message = dict(choices[0].get("message") or {})
        message["content"] = strip_thinking(message.get("content", ""))
        message.pop("tool_calls", None)

        return message

    def chat(self, messages, model=None):
        return self._send(messages, model=model)["content"]

    def full_chat(self, messages, model=None, tools=None):
        return self._send(messages, model=model, tools=tools)

    def ask(self, message, system=None, model=None, history=None):
        messages = []

        if system:
            messages.append({"role": "system", "content": system})

        if history:
            messages.extend(history)

        messages.append({"role": "user", "content": message})

        return self.chat(messages, model=model)

    # ------------------------------------------------------------------
    # HTTP
    # ------------------------------------------------------------------

    def _post(self, endpoint, data):
        req = request.Request(
            f"{self.url}{endpoint}",
            data=json.dumps(data).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with self._opener.open(req, timeout=300) as response:
                return json.loads(response.read().decode("utf-8"))

        except error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")

            raise OllamaError(t("Local AI engine error ({0}): {1}", e.code, detail)) from e

        except error.URLError as e:
            raise OllamaError(t("Cannot connect to the local AI engine: {0}", e.reason)) from e

        except (TimeoutError, socket.timeout) as e:
            raise OllamaError(t("The local AI engine took too long to respond.")) from e

        except ConnectionError as e:
            raise OllamaError(t("Lost connection to the local AI engine: {0}", e)) from e
