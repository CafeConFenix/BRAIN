import os
import unittest
from unittest import mock

from brain.core import hardware
from brain.core.config import _url_ollama
from brain.core.hardware import Hardware, alternatives, recommend_model
from tests.helpers import CaseBrain


def machine(ram=16, vram=0, disk=200):
    return Hardware(ram_gb=ram, gpu_name="GPU" if vram else "", vram_gb=vram, free_disk_gb=disk)


class TestRecommendation(unittest.TestCase):
    def label(self, **kw):
        return recommend_model(machine(**kw))["label"]

    def test_gpu_potente_elige_the_large(self):
        self.assertEqual(self.label(ram=64, vram=24), "qwen3.8:27b")

    def test_gpu_media(self):
        self.assertEqual(self.label(ram=32, vram=12), "gemma4:12b")
        self.assertEqual(self.label(ram=16, vram=8), "gemma4:e4b")

    def test_without_gpu_depende_of_the_ram(self):
        self.assertEqual(self.label(ram=64), "gemma4:26b")
        self.assertEqual(self.label(ram=16), "gemma4:e4b")
        self.assertEqual(self.label(ram=8), "gemma4:e2b")
        self.assertEqual(self.label(ram=4), "qwen3:4b")

    def test_gpu_small_uses_the_ram(self):
        self.assertEqual(self.label(ram=16, vram=4), "gemma4:e4b")

    def test_no_elige_lo_that_no_cabe_in_disco(self):
        r = recommend_model(machine(ram=64, vram=24, disk=15))

        self.assertNotEqual(r["label"], "qwen3.8:27b")
        self.assertIn("disk", r["explanation"])

    def test_alternatives_son_more_pequenas(self):
        self.assertEqual(alternatives("qwen3:4b"), [])
        self.assertIn("qwen3:4b", alternatives("gemma4:e4b"))
        self.assertEqual(alternatives("no-existe"), [])

    def test_the_detection_real_no_falla(self):
        hw = hardware.detect_hardware()

        self.assertGreaterEqual(hw.ram_gb, 0)
        self.assertTrue(recommend_model(hw)["label"])

    def test_gpu_present_but_catalog_cpu_only_uses_ram_reasoning(self):
        # A CPU-only catalog (no entry has a gpu_memory) must not pretend
        # the pick was based on the graphics card: with every entry's
        # "gpu_memory" None, the GPU branch could never match anything
        # and used to silently fall back to the worst tier while still
        # claiming "chosen based on your graphics card".
        cpu_only_levels = (
            {"label": "grande", "download_state": 4.7, "gpu_memory": None, "cpu_memory": 16},
            {"label": "mediano", "download_state": 2.0, "gpu_memory": None, "cpu_memory": 8},
            {"label": "pequeno", "download_state": 1.0, "gpu_memory": None, "cpu_memory": 4},
        )

        r = recommend_model(machine(ram=8, vram=8), levels=cpu_only_levels)

        self.assertEqual(r["label"], "mediano")
        self.assertIn("RAM", r["explanation"])
        self.assertNotIn("graphics card", r["explanation"])


class TestAddressOllama(unittest.TestCase):
    def url(self, **env):
        with mock.patch.dict(os.environ, env, clear=False):
            for key in ("BRAIN_OLLAMA_URL", "OLLAMA_HOST"):
                if key not in env:
                    os.environ.pop(key, None)

            return _url_ollama()

    def test_by_default(self):
        self.assertEqual(self.url(), "http://127.0.0.1:11434")

    def test_respects_ollama_host(self):
        self.assertEqual(self.url(OLLAMA_HOST="127.0.0.1:11500"), "http://127.0.0.1:11500")
        self.assertEqual(self.url(OLLAMA_HOST="0.0.0.0"), "http://127.0.0.1:11434")
        self.assertEqual(self.url(OLLAMA_HOST="https://otro:9999"), "https://otro:9999")

    def test_brain_ollama_url_send(self):
        self.assertEqual(self.url(BRAIN_OLLAMA_URL="http://x:1", OLLAMA_HOST="y"), "http://x:1")


class TestModelSavedYdescarga(CaseBrain):
    models = ("qwen3:4b", "gemma4:e4b")

    def test_uses_the_model_saved(self):
        hardware.save_model("gemma4:e4b")

        self.assertEqual(self.brain.ai.ollama.resolve_model(), "gemma4:e4b")

    def test_ignora_the_saved_si_already_no_esta_installed(self):
        hardware.save_model("qwen3.8:27b")

        self.assertEqual(self.brain.ai.ollama.resolve_model(), "gemma4:e4b")

    def test_download_by_the_api_of_same_server(self):
        ollama = self.brain.ai.ollama
        progress = []

        self.assertTrue(ollama.download_model("gemma4:12b", progress=lambda *a: progress.append(a)))
        self.assertIn("gemma4:12b", ollama.models())
        self.assertEqual(progress[0], ("pulling", 50, 100))

    def test_download_failed_lanza_error(self):
        from brain.ai.ollama import OllamaError

        self.ollama.pull_ok = False

        with self.assertRaises(OllamaError):
            self.brain.ai.ollama.download_model("no-existe:1b", progress=lambda *a: None)

    def test_upgrade_ia_download_y_guarda(self):
        from brain.cli import upgrade_model

        with mock.patch("brain.cli.detect_hardware", return_value=machine(ram=64, vram=12)):
            self.assertEqual(upgrade_model(self.brain, auto=True), 0)

        self.assertEqual(hardware.read_saved_model(), "gemma4:12b")
        self.assertIn("gemma4:12b", self.ollama.downloaded)

    def test_upgrade_ia_test_uno_more_small_si_falla(self):
        from brain.cli import upgrade_model

        original = self.brain.ai.ollama.download_model
        attempts = []

        def download(name, progress=None):
            attempts.append(name)
            return False if name == "gemma4:12b" else original(name, progress=lambda *a: None)

        self.brain.ai.ollama.download_model = download

        with mock.patch("brain.cli.detect_hardware", return_value=machine(ram=64, vram=12)):
            self.assertEqual(upgrade_model(self.brain, auto=True), 0)

        self.assertEqual(attempts[:2], ["gemma4:12b", "gemma4:e4b"])


class FakeLocalEngine:
    """
    Same shape as brain.ai.local_engine.LocalEngine, just in-memory: used to
    check that brain.cli works correctly when the active engine is BRAIN's
    own bundled one (no Ollama at all), not only when it is Ollama.
    """

    url = "http://127.0.0.1:8734"

    def __init__(self, ready=True, catalog=()):
        self.ready = ready
        self.catalog = list(catalog)
        self.downloaded = []
        self.pull_ok = True

    def active_server(self):
        return self.ready

    def start_server(self, wait=25):
        return self.ready

    def models(self):
        return list(self.catalog)

    def resolve_model(self, model=None):
        return model or (self.catalog[0] if self.catalog else None)

    def download_model(self, name, progress=None):
        if not self.pull_ok:
            return False

        self.downloaded.append(name)
        self.catalog.append(name)
        return True

    def list_by_command(self):
        return ""


class TestCliWithTheBundledEngine(CaseBrain):
    def setUp(self):
        super().setUp()
        self.brain.ai.ollama = FakeLocalEngine()

    def test_prepare_ai_downloads_the_recommended_model_when_there_is_none(self):
        from brain.cli import prepare_ai

        with mock.patch("brain.cli.recommend_model", return_value={"label": "phi-4-mini", "download_gb": 2.5, "explanation": "", "hardware": None}), \
             mock.patch("builtins.input", return_value="y"):
            ready, message = prepare_ai(self.brain, interactive=True)

        self.assertTrue(ready)
        self.assertEqual(message, "")
        self.assertIn("phi-4-mini", self.brain.ai.ollama.downloaded)

    def test_prepare_ai_is_ready_without_touching_ollama_when_a_model_is_installed(self):
        from brain.cli import prepare_ai

        self.brain.ai.ollama.catalog = ["phi-4-mini"]

        self.assertEqual(prepare_ai(self.brain, interactive=False), (True, ""))

    def test_prepare_ai_reports_the_engine_cannot_be_prepared(self):
        from brain.cli import prepare_ai

        self.brain.ai.ollama.ready = False

        ready, message = prepare_ai(self.brain, interactive=False)

        self.assertFalse(ready)
        self.assertNotIn("Ollama", message)

    def test_upgrade_ia_uses_the_bundled_catalog_not_ollamas(self):
        from brain.ai.local_engine import LOCAL_LEVELS
        from brain.cli import upgrade_model

        with mock.patch("brain.cli.detect_hardware", return_value=machine(ram=4)):
            self.assertEqual(upgrade_model(self.brain, auto=True), 0)

        self.assertIn(self.brain.ai.ollama.downloaded[0], {level["label"] for level in LOCAL_LEVELS})

    def test_diagnose_does_not_crash_with_the_bundled_engine(self):
        from brain.cli import diagnose

        diagnose(self.brain)  # just must not raise
