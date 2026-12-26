import json
import shutil
import tempfile
import unittest
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from brain.ai import local_engine
from brain.ai.local_engine import LocalEngine, MODEL_CATALOG
from brain.ai.ollama import NoToolsError, OllamaError
from brain.core import hardware
from brain.core.config import Config


class FakeDownloads:
    """
    A tiny local HTTP server that serves a GitHub-shaped "latest release"
    JSON, its binary asset (a small zip with a fake llama-server inside),
    and a fake GGUF file for a model, so none of this talks to the real
    internet.
    """

    def __init__(self, asset_name, zip_bytes, gguf_bytes=b"fake-gguf-weights"):
        self.asset_name = asset_name
        self.zip_bytes = zip_bytes
        self.gguf_bytes = gguf_bytes

        server_self = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path == "/release":
                    body = json.dumps(
                        {
                            "tag_name": "b9999",
                            "assets": [
                                {
                                    "name": server_self.asset_name,
                                    "browser_download_url": f"{server_self.url}/asset.zip",
                                }
                            ],
                        }
                    ).encode("utf-8")
                elif self.path == "/asset.zip":
                    body = server_self.zip_bytes
                elif self.path == "/model.gguf":
                    body = server_self.gguf_bytes
                elif self.path == "/release-pointer":
                    # Since llama.cpp v1.0.0, the "latest" release is a stable
                    # semver tag with no binaries of its own - just a pointer
                    # to the real numbered build.
                    body = json.dumps(
                        {
                            "tag_name": "v1.2.0",
                            "assets": [
                                {
                                    "name": "nightly-tag.txt",
                                    "browser_download_url": f"{server_self.url}/nightly-tag.txt",
                                }
                            ],
                        }
                    ).encode("utf-8")
                elif self.path == "/nightly-tag.txt":
                    body = b"b9999\n"
                elif self.path.startswith("/release-tag/"):
                    build_tag = self.path.rsplit("/", 1)[-1]
                    body = json.dumps(
                        {
                            "tag_name": build_tag,
                            "assets": [
                                {
                                    "name": server_self.asset_name,
                                    "browser_download_url": f"{server_self.url}/asset.zip",
                                }
                            ],
                        }
                    ).encode("utf-8")
                else:
                    self.send_response(404)
                    self.end_headers()
                    return

                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self._server.server_port}"

    def start(self):
        threading = __import__("threading")
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        self._server.shutdown()
        self._server.server_close()


def _binary_name():
    return "llama-server.exe" if local_engine.os.name == "nt" else "llama-server"


def _fake_zip_bytes():
    import io

    buffer = io.BytesIO()

    with zipfile.ZipFile(buffer, "w") as bundle:
        bundle.writestr(_binary_name(), "not a real binary, just for the test")

    return buffer.getvalue()


class TestLocalEngine(unittest.TestCase):
    def setUp(self):
        self._before = Config.DATA
        self.folder = Path(tempfile.mkdtemp())
        Config.DATA = self.folder

    def tearDown(self):
        Config.DATA = self._before
        shutil.rmtree(self.folder, ignore_errors=True)

    # ------------------------------------------------------------------
    # Platform -> release asset name
    # ------------------------------------------------------------------

    def test_asset_name_windows(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"):
            self.assertEqual(local_engine._asset_name("b1"), "llama-b1-bin-win-cpu-x64.zip")

    def test_asset_name_linux(self):
        with mock.patch("platform.system", return_value="Linux"), mock.patch("platform.machine", return_value="x86_64"):
            self.assertEqual(local_engine._asset_name("b1"), "llama-b1-bin-ubuntu-x64.zip")

    def test_asset_name_mac_arm(self):
        with mock.patch("platform.system", return_value="Darwin"), mock.patch("platform.machine", return_value="arm64"):
            self.assertEqual(local_engine._asset_name("b1"), "llama-b1-bin-macos-arm64.zip")

    def test_asset_name_unsupported(self):
        with mock.patch("platform.system", return_value="Plan9"), mock.patch("platform.machine", return_value="x86_64"):
            self.assertIsNone(local_engine._asset_name("b1"))

    # ------------------------------------------------------------------
    # Binary download + extraction
    # ------------------------------------------------------------------

    def test_ensure_binary_downloads_and_extracts(self):
        server = FakeDownloads(local_engine._asset_name("b9999"), _fake_zip_bytes())
        server.start()

        try:
            with mock.patch.object(local_engine, "GITHUB_RELEASE_API", f"{server.url}/release"):
                path = local_engine.ensure_binary()

            self.assertTrue(path.exists())
            self.assertEqual(path.name, _binary_name())

            # Calling it again should find the one already there, with no new download.
            with mock.patch.object(local_engine, "_latest_release", side_effect=AssertionError("should not re-download")):
                same_path = local_engine.ensure_binary()

            self.assertEqual(path, same_path)
        finally:
            server.stop()

    def test_ensure_binary_no_prebuilt_for_this_system(self):
        with mock.patch("platform.system", return_value="Plan9"):
            with self.assertRaises(OllamaError):
                local_engine.ensure_binary()

    def test_ensure_binary_follows_the_nightly_tag_pointer(self):
        # Since llama.cpp v1.0.0, GitHub's "latest release" (a stable
        # semver tag) carries no binaries - just a nightly-tag.txt file
        # pointing at the actual numbered build that has them.
        server = FakeDownloads(local_engine._asset_name("b9999"), _fake_zip_bytes())
        server.start()

        try:
            with mock.patch.object(local_engine, "GITHUB_RELEASE_API", f"{server.url}/release-pointer"), mock.patch.object(
                local_engine, "GITHUB_RELEASE_TAG_API", f"{server.url}/release-tag/{{tag}}"
            ):
                path = local_engine.ensure_binary()

            self.assertTrue(path.exists())
            self.assertEqual(path.name, _binary_name())
        finally:
            server.stop()

    def test_resolve_build_release_returns_unchanged_without_a_pointer(self):
        release = {"tag_name": "b9999", "assets": [{"name": "llama-b9999-bin-win-cpu-x64.zip"}]}

        self.assertIs(local_engine._resolve_build_release(release), release)

    # ------------------------------------------------------------------
    # Model download
    # ------------------------------------------------------------------

    def test_download_model_unknown_key(self):
        with self.assertRaises(OllamaError):
            local_engine.download_model("not-a-real-model")

    def test_download_and_install_a_model(self):
        fake_catalog = {"test-model": {"repo": "whoever", "file": "model.gguf", "download_gb": 0.0}}

        def fake_download_file(url, dest, progress=None):
            self.assertEqual(url, "https://huggingface.co/whoever/resolve/main/model.gguf?download=true")
            dest.write_bytes(b"0123456789")
            progress("success", 10, 10)

        with mock.patch.dict(MODEL_CATALOG, fake_catalog, clear=True), mock.patch.object(
            local_engine, "_download_file", side_effect=fake_download_file
        ):
            self.assertEqual(local_engine.installed_models(), [])

            progress_calls = []
            local_engine.download_model("test-model", progress=lambda *a: progress_calls.append(a))

            self.assertEqual(local_engine.model_path("test-model").read_bytes(), b"0123456789")
            self.assertEqual(local_engine.installed_models(), ["test-model"])
            self.assertTrue(any(call[0] == "success" for call in progress_calls))

    # ------------------------------------------------------------------
    # resolve_model()
    # ------------------------------------------------------------------

    def test_resolve_model_with_nothing_installed(self):
        engine = LocalEngine()

        with self.assertRaises(OllamaError):
            engine.resolve_model()

    def test_resolve_model_picks_the_default_if_installed(self):
        local_engine._models_dir().mkdir(parents=True)
        local_engine.model_path("phi-4-mini").write_bytes(b"x")
        local_engine.model_path("qwen2.5-1.5b").write_bytes(b"x")

        engine = LocalEngine()

        self.assertEqual(engine.resolve_model(), "phi-4-mini")

    def test_resolve_model_picks_whatever_is_installed_if_no_default(self):
        local_engine._models_dir().mkdir(parents=True)
        local_engine.model_path("qwen2.5-1.5b").write_bytes(b"x")

        engine = LocalEngine()

        self.assertEqual(engine.resolve_model(), "qwen2.5-1.5b")

    def test_resolve_model_rejects_unknown_model(self):
        engine = LocalEngine()

        with self.assertRaises(OllamaError):
            engine.resolve_model("not-a-real-model")

    def test_resolve_model_rejects_model_not_downloaded(self):
        engine = LocalEngine()

        with self.assertRaises(OllamaError):
            engine.resolve_model("qwen2.5-1.5b")

    # ------------------------------------------------------------------
    # Chat: always text mode, response shape, thinking stripped
    # ------------------------------------------------------------------

    def test_send_with_tools_raises_no_tools_error(self):
        engine = LocalEngine()

        with self.assertRaises(NoToolsError):
            engine._send([{"role": "user", "content": "hi"}], tools=[{"type": "function"}])

    def test_send_parses_the_openai_shaped_response(self):
        local_engine._models_dir().mkdir(parents=True)
        local_engine.model_path("phi-4-mini").write_bytes(b"x")

        engine = LocalEngine()

        with mock.patch.object(engine, "_ensure_process"), mock.patch.object(
            engine,
            "_post",
            return_value={"choices": [{"message": {"role": "assistant", "content": "<think>hmm</think>Hello there."}}]},
        ):
            message = engine._send([{"role": "user", "content": "hi"}])

        self.assertEqual(message["content"], "Hello there.")
        self.assertNotIn("tool_calls", message)

    def test_ask_uses_chat_and_returns_content(self):
        engine = LocalEngine()

        with mock.patch.object(engine, "_send", return_value={"content": "Hi!"}) as send:
            self.assertEqual(engine.ask("hello"), "Hi!")

        send.assert_called_once()

    # ------------------------------------------------------------------
    # Stopping the child process
    # ------------------------------------------------------------------

    def test_stop_is_safe_with_nothing_running(self):
        engine = LocalEngine()

        engine.stop()  # must not raise

        self.assertIsNone(engine._process)

    def test_stop_terminates_a_running_process(self):
        engine = LocalEngine()
        process = mock.Mock()
        process.poll.return_value = None
        engine._process = process
        engine._loaded_model = "phi-4-mini"

        engine.stop()

        process.terminate.assert_called_once()
        self.assertIsNone(engine._process)
        self.assertIsNone(engine._loaded_model)

    # ------------------------------------------------------------------
    # GPU (CUDA) acceleration: only on Windows, only with enough VRAM,
    # always with a safe fallback to the CPU build.
    # ------------------------------------------------------------------

    def test_can_use_gpu_build_only_on_windows_x64(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"):
            self.assertTrue(local_engine._can_use_gpu_build())

        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="ARM64"):
            self.assertFalse(local_engine._can_use_gpu_build())

        with mock.patch("platform.system", return_value="Linux"), mock.patch("platform.machine", return_value="x86_64"):
            self.assertFalse(local_engine._can_use_gpu_build())

        with mock.patch("platform.system", return_value="Darwin"), mock.patch("platform.machine", return_value="arm64"):
            self.assertFalse(local_engine._can_use_gpu_build())

    def test_asset_name_windows_cuda_build(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"):
            self.assertEqual(
                local_engine._asset_name("b1", want_gpu=True),
                f"llama-b1-bin-win-cuda-{local_engine.CUDA_VERSION}-x64.zip",
            )

        # ARM64 Windows has no CUDA build; falls back to the CPU asset name.
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="ARM64"):
            self.assertEqual(local_engine._asset_name("b1", want_gpu=True), "llama-b1-bin-win-cpu-arm64.zip")

    def test_cudart_asset_name(self):
        self.assertEqual(local_engine._cudart_asset_name(), f"cudart-llama-bin-win-cuda-{local_engine.CUDA_VERSION}-x64.zip")

    def test_want_gpu_false_off_windows(self):
        with mock.patch("platform.system", return_value="Linux"), mock.patch("platform.machine", return_value="x86_64"), mock.patch.object(
            hardware, "detect_gpu_nvidia", return_value=("RTX 4090", 24.0)
        ):
            self.assertFalse(local_engine._want_gpu("qwen2.5-7b"))

    def test_want_gpu_false_without_enough_vram(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"), mock.patch.object(
            hardware, "detect_gpu_nvidia", return_value=("GTX 1050", 2.0)
        ):
            self.assertFalse(local_engine._want_gpu("qwen2.5-7b"))  # needs 8 GB

    def test_want_gpu_true_with_enough_vram_on_windows(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"), mock.patch.object(
            hardware, "detect_gpu_nvidia", return_value=("RTX 4090", 24.0)
        ):
            self.assertTrue(local_engine._want_gpu("qwen2.5-7b"))

    def test_want_gpu_false_without_a_gpu(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"), mock.patch.object(
            hardware, "detect_gpu_nvidia", return_value=("", 0.0)
        ):
            self.assertFalse(local_engine._want_gpu("qwen2.5-7b"))

    def test_ensure_binary_gpu_also_downloads_cudart(self):
        with mock.patch("platform.system", return_value="Windows"), mock.patch("platform.machine", return_value="AMD64"):
            asset_name = local_engine._asset_name("b9999", want_gpu=True)

        cudart_name = local_engine._cudart_asset_name()

        class FakeGpuDownloads(FakeDownloads):
            def __init__(self):
                super().__init__(asset_name, _fake_zip_bytes())

        server = FakeGpuDownloads()
        # Serve both assets, and a release listing both of them.
        import json as _json

        def do_GET(self_handler):
            if self_handler.path == "/release":
                body = _json.dumps(
                    {
                        "tag_name": "b9999",
                        "assets": [
                            {"name": asset_name, "browser_download_url": f"{server.url}/asset.zip"},
                            {"name": cudart_name, "browser_download_url": f"{server.url}/cudart.zip"},
                        ],
                    }
                ).encode("utf-8")
            elif self_handler.path == "/asset.zip":
                body = server.zip_bytes
            elif self_handler.path == "/cudart.zip":
                import io as _io
                import zipfile as _zipfile

                buffer = _io.BytesIO()
                with _zipfile.ZipFile(buffer, "w") as bundle:
                    bundle.writestr("cudart64_12.dll", "fake dll")
                body = buffer.getvalue()
            else:
                self_handler.send_response(404)
                self_handler.end_headers()
                return

            self_handler.send_response(200)
            self_handler.send_header("Content-Length", str(len(body)))
            self_handler.end_headers()
            self_handler.wfile.write(body)

        server._server.RequestHandlerClass.do_GET = do_GET
        server.start()

        try:
            with mock.patch.object(local_engine, "GITHUB_RELEASE_API", f"{server.url}/release"), mock.patch(
                "platform.system", return_value="Windows"
            ), mock.patch("platform.machine", return_value="AMD64"):
                path = local_engine.ensure_binary(want_gpu=True)

            self.assertTrue(path.exists())
            self.assertTrue((path.parent / "cudart64_12.dll").exists())
        finally:
            server.stop()

    def test_ensure_process_falls_back_to_cpu_when_gpu_fails(self):
        local_engine._models_dir().mkdir(parents=True)
        local_engine.model_path("qwen2.5-7b").write_bytes(b"x")

        engine = LocalEngine()
        calls = []

        def fake_start(path, model_key, want_gpu):
            calls.append(want_gpu)

            if want_gpu:
                raise OllamaError("GPU build unavailable")

        with mock.patch.object(local_engine, "_want_gpu", return_value=True), mock.patch.object(
            engine, "_start_process", side_effect=fake_start
        ):
            engine._ensure_process("qwen2.5-7b")

        self.assertEqual(calls, [True, False])

    def test_start_process_passes_n_gpu_layers_when_using_gpu(self):
        engine = LocalEngine()

        fake_process = mock.Mock()
        fake_process.poll.return_value = None

        with mock.patch.object(local_engine, "ensure_binary", return_value=Path("/fake/llama-server")), mock.patch.object(
            local_engine.subprocess, "Popen", return_value=fake_process
        ) as popen, mock.patch.object(engine, "_healthy", return_value=True):
            engine._start_process(Path("/fake/model.gguf"), "qwen2.5-7b", want_gpu=True)

        args = popen.call_args[0][0]
        self.assertIn("--n-gpu-layers", args)
        self.assertTrue(engine.using_gpu)

    def test_start_process_without_gpu_layers_on_cpu(self):
        engine = LocalEngine()

        fake_process = mock.Mock()
        fake_process.poll.return_value = None

        with mock.patch.object(local_engine, "ensure_binary", return_value=Path("/fake/llama-server")), mock.patch.object(
            local_engine.subprocess, "Popen", return_value=fake_process
        ) as popen, mock.patch.object(engine, "_healthy", return_value=True):
            engine._start_process(Path("/fake/model.gguf"), "qwen2.5-7b", want_gpu=False)

        args = popen.call_args[0][0]
        self.assertNotIn("--n-gpu-layers", args)
        self.assertFalse(engine.using_gpu)


if __name__ == "__main__":
    unittest.main()
