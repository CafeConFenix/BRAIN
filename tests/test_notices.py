import http.client
import json
import unittest
from datetime import datetime, timedelta
from unittest import mock

from brain.core.config import Config
from brain.core.scheduler import NoticeEvents, HomeAssistantPoller, check_reminders
from brain.integrations.home_assistant import save_config
from brain.web.server import create_handler
from tests.helpers import CaseBrain, FakeHomeAssistant, WebServerMixin, energy_sensors


class CaseNotices(WebServerMixin, CaseBrain):
    def setUp(self):
        super().setUp()
        self.notices = self.brain.modules.get("notices")

    def ask(self, method, path, body=None, raw=False):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Content-Type": "application/json", "Host": f"127.0.0.1:{self.port}"}
        con.request(method, path, json.dumps(body) if body is not None else None, headers)
        r = con.getresponse()
        data = r.read()
        con.close()
        return r.status, (data if raw else json.loads(data.decode("utf-8")))

    def test_list_marks_read_and_serves_the_sound(self):
        notices = self.brain.modules.get("notices")
        notices.save_sound("bell.wav", b"RIFFxxxxWAVE")
        self.notices.assign_sound("info", "bell.wav")
        self.notices.configure(dnd_from="ninguno")
        self.notices.notify("Hola", "web")

        code, r = self.ask("GET", "/api/notices")
        self.assertEqual((code, r["unread"], r["notices"][0]["sound"]), (200, 1, "bell.wav"))
        self.assertIn("play_in_web", r["notices"][0])

        self.assertEqual(self.ask("GET", "/api/sound/bell.wav", raw=True)[1][:4], b"RIFF")
        self.assertEqual(self.ask("GET", "/api/sound/..%2Fbrain.db")[0], 404)

        self.ask("POST", "/api/notices/read", {})
        self.assertEqual(self.ask("GET", "/api/notices")[1]["unread"], 0)


if __name__ == "__main__":
    unittest.main()
