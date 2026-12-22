import unittest
from unittest import mock

from brain.ai.brain_ai import _pick_engine
from brain.ai.local_engine import LocalEngine
from brain.ai.ollama import Ollama
from brain.core.config import Config


class TestEngineChoice(unittest.TestCase):
    def setUp(self):
        self._before = Config.AI_ENGINE

    def tearDown(self):
        Config.AI_ENGINE = self._before

    def test_forced_ollama(self):
        Config.AI_ENGINE = "ollama"

        self.assertIsInstance(_pick_engine(), Ollama)

    def test_forced_local(self):
        Config.AI_ENGINE = "local"

        self.assertIsInstance(_pick_engine(), LocalEngine)

    def test_auto_prefers_ollama_when_it_is_running(self):
        Config.AI_ENGINE = "auto"

        with mock.patch.object(Ollama, "active_server", return_value=True):
            self.assertIsInstance(_pick_engine(), Ollama)

    def test_auto_falls_back_to_local_when_ollama_is_not_running(self):
        Config.AI_ENGINE = "auto"

        with mock.patch.object(Ollama, "active_server", return_value=False):
            self.assertIsInstance(_pick_engine(), LocalEngine)


if __name__ == "__main__":
    unittest.main()
