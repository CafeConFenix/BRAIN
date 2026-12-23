"""
The web interface's model-switcher talks to ``brain.ai.ollama`` whatever
that object actually is (an Ollama client or the bundled LocalEngine).

These tests exercise brain/web/server.py's catalog/state helpers directly,
with a tiny fake AI object, so a bug like recommending or reporting an
Ollama-only model tag while the bundled engine is active is caught without
spinning up the full web/test harness.
"""

import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from brain.ai.local_engine import LOCAL_LEVELS, LocalEngine
from brain.core.config import Config
from brain.core.hardware import LEVELS
from brain.web import server


class FakeModules:
    def get(self, name):
        return None


class FakeBrainAI:
    def __init__(self, ollama):
        self.ollama = ollama


class FakeBrain:
    def __init__(self, ollama):
        self.ai = FakeBrainAI(ollama)
        self.modules = FakeModules()


class TestWebEngineAware(unittest.TestCase):
    def setUp(self):
        self._before = Config.DATA
        self.folder = Path(tempfile.mkdtemp())
        Config.DATA = self.folder
        server._recommended_cache.clear()

    def tearDown(self):
        Config.DATA = self._before
        shutil.rmtree(self.folder, ignore_errors=True)
        server._recommended_cache.clear()

    def test_is_local_engine_detects_each_kind(self):
        self.assertTrue(server._is_local_engine(FakeBrain(LocalEngine())))
        self.assertFalse(server._is_local_engine(FakeBrain(object())))

    def test_levels_for_picks_the_right_catalog(self):
        self.assertIs(server._levels_for(FakeBrain(LocalEngine())), LOCAL_LEVELS)
        self.assertIs(server._levels_for(FakeBrain(mock.Mock(spec=[]))), LEVELS)

    def test_model_catalog_lists_local_models_when_local_engine_is_active(self):
        brain = FakeBrain(LocalEngine())

        catalog = server.model_catalog(brain)

        labels = {entry["label"] for entry in catalog["catalog"]}
        self.assertEqual(labels, {level["label"] for level in LOCAL_LEVELS})
        # None of these are Ollama tags such as "qwen3:4b".
        self.assertFalse(any(":" in label for label in labels))

    def test_build_state_without_models_mentions_brain_not_ollama(self):
        brain = FakeBrain(LocalEngine())

        state = server.build_state(brain)

        self.assertTrue(state["without_models"])
        self.assertIn(state["recommended"]["label"], {level["label"] for level in LOCAL_LEVELS})
        self.assertNotIn("Ollama", state["message"])

    def test_model_catalog_offers_exactly_three_tiers_with_labels(self):
        brain = FakeBrain(LocalEngine())

        catalog = server.model_catalog(brain)

        self.assertEqual(len(catalog["catalog"]), 3)
        tiers = {entry["tier"] for entry in catalog["catalog"]}
        self.assertEqual(tiers, {"completa", "intermedia", "rapida"})
        # Every entry gets a human, non-empty tier label (translated).
        for entry in catalog["catalog"]:
            self.assertTrue(entry["tier_label"])

    def test_model_catalog_marks_exactly_one_model_as_recommended(self):
        brain = FakeBrain(LocalEngine())

        catalog = server.model_catalog(brain)

        recommended = [entry for entry in catalog["catalog"] if entry["recommended"]]
        self.assertEqual(len(recommended), 1)
        self.assertEqual(recommended[0]["label"], catalog["recommended"])

    def test_model_catalog_includes_hardware_summary_and_explanation(self):
        brain = FakeBrain(LocalEngine())

        catalog = server.model_catalog(brain)

        self.assertTrue(catalog["hardware_summary"])
        self.assertTrue(catalog["hardware_explanation"])


if __name__ == "__main__":
    unittest.main()
