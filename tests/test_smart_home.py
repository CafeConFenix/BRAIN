import sys
from unittest import mock

from brain.integrations.home_assistant import HomeAssistant, HomeAssistantError, save_config, normalize_url
from brain.integrations import tuya_local
from tests.helpers import CaseBrain, FakeHomeAssistant, call, text


class CaseSmartHome(CaseBrain):
    def setUp(self):
        super().setUp()

        self.ha = FakeHomeAssistant()
        self.ha.start()

        save_config(self.ha.url, FakeHomeAssistant.TOKEN)

        self.dom = self.brain.modules.get("smart_home")
        self.dom.forget_catalog()

    def tearDown(self):
        self.ha.stop()
        super().tearDown()

    def execute(self, tool, **arguments):
        return self.brain.tools.execute(tool, arguments)


class TestClient(CaseSmartHome):
    def test_normalizes_addresses(self):
        self.assertEqual(normalize_url("192.168.1.5"), "http://192.168.1.5:8123")
        self.assertEqual(normalize_url("homeassistant.local:8123/"), "http://homeassistant.local:8123")
        self.assertEqual(normalize_url("https://casa.example.com/lovelace"), "https://casa.example.com:8123")

    def test_wrong_token(self):
        client = HomeAssistant(self.ha.url, "otro")

        with self.assertRaises(HomeAssistantError) as c:
            client.check()

        self.assertIn("token", str(c.exception))

    def test_without_connection(self):
        client = HomeAssistant("http://127.0.0.1:1", "x", timeout=2)

        with self.assertRaises(HomeAssistantError):
            client.check()

    def test_without_configuration(self):
        result = HomeAssistant("", "")

        with self.assertRaises(HomeAssistantError) as c:
            result.states()

        self.assertIn("Wizard: Home Assistant and energy", str(c.exception))


class TestControl(CaseSmartHome):
    def test_turn_on_a_light_by_name(self):
        r = self.execute("turn_on", device="kitchen light")

        self.assertEqual(r["done_at"], ["Kitchen light"])
        self.assertEqual(self.ha.calls, [("light", "turn_on", {"entity_id": "light.kitchen"})])

    def test_turn_off_ignoring_case(self):
        self.execute("turn_off", device="THE LIVING ROOM LIGHT")

        self.assertEqual(self.ha.calls[0][:2], ("light", "turn_off"))
        self.assertEqual(self.ha.calls[0][2]["entity_id"], "light.living_room_ceiling")

    def test_ambiguous_asks_instead_of_guessing(self):
        r = self.execute("turn_on", device="light")

        self.assertTrue(r["ambiguous"])
        self.assertEqual(self.ha.calls, [])

    def test_plural_or_all_acts_on_every_match(self):
        r = self.execute("turn_off", device="living room lights")

        self.assertEqual(set(r["done_at"]), {"Living room lamp", "Living room light"})
        self.assertEqual(len(self.ha.calls), 2)

        self.ha.calls.clear()
        self.execute("turn_off", device="light", all_items=True)
        self.assertEqual(len(self.ha.calls), 4)

    def test_light_by_room(self):
        self.execute("turn_on", device="bedroom light")

        self.assertEqual(self.ha.calls[0][2]["entity_id"], "light.bedroom")

    def test_adjust_brightness_color_and_temperature(self):
        self.execute("adjust_light", device="kitchen light", brightness=30, color="azul")

        _, service, data = self.ha.calls[-1]
        self.assertEqual(service, "turn_on")
        self.assertEqual(data["brightness_pct"], 30)
        self.assertEqual(data["rgb_color"], [0, 0, 255])

        self.execute("adjust_light", device="kitchen light", temperature="calida")
        self.assertEqual(self.ha.calls[-1][2]["color_temp_kelvin"], 2700)

    def test_brightness_is_capped_at_100(self):
        self.execute("adjust_light", device="kitchen light", brightness=250)

        self.assertEqual(self.ha.calls[-1][2]["brightness_pct"], 100)

    def test_color_unknown(self):
        r = self.execute("adjust_light", device="kitchen light", color="infrared")

        self.assertIn("error", r)
        self.assertEqual(self.ha.calls, [])

    def test_blind(self):
        self.execute("turn_off", device="bedroom blind")
        self.assertEqual(self.ha.calls[-1][:2], ("cover", "close_cover"))

        self.execute("move_blind", device="bedroom blind", position=40)
        self.assertEqual(self.ha.calls[-1][1:], ("set_cover_position", {"entity_id": "cover.bedroom_blind", "position": 40}))

    def test_thermostat(self):
        self.execute("set_temperature", device="living room thermostat", degrees=22.5)
        self.assertEqual(self.ha.calls[-1][1:], ("set_temperature", {"entity_id": "climate.living_room", "temperature": 22.5}))

        r = self.execute("set_temperature", device="living room thermostat", degrees=80)
        self.assertIn("error", r)

    def test_scene(self):
        self.execute("activate_scene", scene="night")

        self.assertEqual(self.ha.calls[-1][:2], ("scene", "turn_on"))

    def test_does_not_control_garages_or_locks(self):
        for order in ("the garage door", "the hallway lock", "garage"):
            r = self.execute("turn_on", device=order)

            self.assertIn("error", r, order)

        self.assertEqual(self.ha.calls, [])

    def test_no_found(self):
        r = self.execute("turn_on", device="basement light")

        self.assertIn("error", r)
        self.assertEqual(self.ha.calls, [])


class TestQueries(CaseSmartHome):
    def test_list_lights_with_state(self):
        r = self.execute("list_devices", kind="lights")

        self.assertEqual(r["total"], 4)
        living_room = [a for a in r["devices"] if a["name"] == "Living room light"][0]
        self.assertEqual(living_room["state"], "on")
        self.assertEqual(living_room["brightness_pct"], 100)
        self.assertEqual(living_room["room"], "Living room")

    def test_list_by_room(self):
        r = self.execute("list_devices", room="bedroom")

        names = {a["name"] for a in r["devices"]}
        self.assertEqual(names, {"Bedroom light", "Bedroom blind"})

    def test_sensor_and_lock_are_read_only(self):
        r = self.execute("device_state", device="living room temperature")
        self.assertEqual(r["devices"][0]["state"], "21.3")

        r = self.execute("device_state", device="hallway lock")
        self.assertEqual(r["devices"][0]["state"], "locked")

    def test_without_configuration_returns_a_clear_error(self):
        save_config("", "")
        self.dom.forget_catalog()

        r = self.execute("turn_on", device="kitchen light")

        self.assertIn("link your Tuya/Smart Life account", r["error"])


class TestWithAI(CaseSmartHome):
    def test_the_ai_turns_on_a_light(self):
        self.ollama.responses = [
            call("turn_on", device="kitchen light"),
            text("Done, I turned on the kitchen light."),
        ]

        response = self.brain.conversation.ask("Turn on the kitchen light")

        self.assertIn("kitchen", response)
        self.assertEqual(self.ha.calls, [("light", "turn_on", {"entity_id": "light.kitchen"})])
        self.assertIn("turn_on", [h["name"] for h in self.brain.ai.tools_used])


class FakeTinyTuyaDevice:
    """Records every status()/set_multiple_values() call; no real network."""

    by_id = {}

    def __init__(self, dev_id, address, local_key, version=None, connection_timeout=None):
        self.dev_id = dev_id

    def status(self):
        return {"dps": dict(FakeTinyTuyaDevice.by_id.get(self.dev_id, {}))}

    def set_multiple_values(self, payload):
        FakeTinyTuyaDevice.by_id.setdefault(self.dev_id, {}).update(payload)

        return {"dps": payload}


def _fake_tinytuya():
    fake = mock.Mock()
    fake.find_device = mock.Mock(return_value={"ip": "192.168.1.50", "version": 3.3})
    fake.Device = FakeTinyTuyaDevice

    located = {
        "plug1": {"ip": "192.168.1.50", "version": 3.3},
        "bulb1": {"ip": "192.168.1.51", "version": 3.3},
    }
    fake.scanner.devices = mock.Mock(
        side_effect=lambda **kwargs: {
            gateway_id: located[gateway_id] for gateway_id in kwargs.get("wantids", ()) if gateway_id in located
        }
    )

    return fake


class CaseTuyaLocal(CaseBrain):
    """A linked Tuya/Smart Life account with one plug and one bulb, fully
    local (no Home Assistant configured at all)."""

    def setUp(self):
        super().setUp()

        FakeTinyTuyaDevice.by_id = {
            "plug1": {"1": False},
            "bulb1": {"20": True, "22": 500},
        }
        tuya_local.save_account({"access_token": "tok", "username": "luis"})
        tuya_local.save_devices(
            [
                {
                    "id": "plug1", "name": "Salon plug", "local_key": "key1", "category": "cz",
                    "ip": "192.168.1.50", "dp_codes": {"1": "switch_1"},
                },
                {
                    "id": "bulb1", "name": "Kitchen bulb", "local_key": "key2", "category": "dj",
                    "ip": "192.168.1.51", "dp_codes": {"20": "switch_led", "22": "bright_value_v2"},
                },
            ]
        )

        self._tinytuya_patch = mock.patch.dict(sys.modules, {"tinytuya": _fake_tinytuya()})
        self._tinytuya_patch.start()
        self.addCleanup(self._tinytuya_patch.stop)

        self.dom = self.brain.modules.get("smart_home")
        self.dom.forget_catalog()

    def execute(self, tool, **arguments):
        return self.brain.tools.execute(tool, arguments)


class TestTuyaCatalog(CaseTuyaLocal):
    def test_connected_without_home_assistant(self):
        self.assertTrue(self.dom.connected())

    def test_device_selector_does_not_scan_or_poll_tuya_devices(self):
        fake = sys.modules["tinytuya"]
        fake.scanner.devices.side_effect = AssertionError("picker must not scan the LAN")
        result = self.dom.configurable_devices()
        entities = {d["entity"] for group in result["groups"] for d in group["devices"]}
        self.assertEqual(entities, {"tuya.plug1", "tuya.bulb1"})
        fake.scanner.devices.assert_not_called()
    def test_tuya_panel_uses_metadata_without_scanning_or_polling_devices(self):
        fake = sys.modules["tinytuya"]
        fake.scanner.devices.side_effect = AssertionError("dashboard must not scan the LAN")
        panel = self.dom.panel()
        devices = {d["entity"]: d for group in panel["groups"] for d in group["devices"]}

        self.assertEqual(set(devices), {"tuya.plug1", "tuya.bulb1"})
        self.assertIsNone(devices["tuya.plug1"]["on"])
        self.assertTrue(devices["tuya.plug1"]["control_available"])
        self.assertEqual(devices["tuya.plug1"]["state"], "unknown")
        fake.scanner.devices.assert_not_called()
        fake.find_device.assert_not_called()

    def test_first_dashboard_command_turns_on_tuya_device_with_unknown_state(self):
        panel = self.dom.panel()
        device = next(d for group in panel["groups"] for d in group["devices"] if d["entity"] == "tuya.plug1")
        self.assertIsNone(device["on"])

        result = self.dom.toggle("tuya.plug1", True)

        self.assertEqual(result, {"entity": "tuya.plug1", "on": True})
        self.assertEqual(FakeTinyTuyaDevice.by_id["plug1"], {"1": True})
        refreshed = self.dom.panel()
        device = next(d for group in refreshed["groups"] for d in group["devices"] if d["entity"] == "tuya.plug1")
        self.assertTrue(device["on"])

    def test_device_selector_lists_tuya_devices_without_home_assistant(self):
        # Same data contract consumed by /api/config/devices and the picker dialog.
        result = self.dom.configurable_devices()
        devices = {d["entity"]: d for group in result["groups"] for d in group["devices"]}

        self.assertEqual(result["total"], 2)
        self.assertTrue(devices["tuya.plug1"]["visible"])
        self.assertTrue(devices["tuya.bulb1"]["visible"])

        self.dom.save_hidden(["tuya.plug1"])
        result = self.dom.configurable_devices()
        devices = {d["entity"]: d for group in result["groups"] for d in group["devices"]}
        self.assertFalse(devices["tuya.plug1"]["visible"])
        self.assertTrue(devices["tuya.bulb1"]["visible"])

    def test_power_strip_category_pc_is_available_in_device_selector(self):
        FakeTinyTuyaDevice.by_id["strip1"] = {"1": False}
        tuya_local.save_devices(tuya_local.read_devices() + [{
            "id": "strip1", "name": "Power strip", "local_key": "key3", "category": "pc",
            "ip": "192.168.1.52", "dp_codes": {"1": "switch_1"},
        }])
        self.dom.forget_catalog()

        result = self.dom.configurable_devices()
        devices = {d["entity"]: d for group in result["groups"] for d in group["devices"]}
        self.assertIn("tuya.strip1", devices)
        self.assertEqual(devices["tuya.strip1"]["kind"], "switch")

    def test_tuya_devices_appear_in_the_panel(self):
        panel = self.dom.panel()
        names = {d["name"]: d for group in panel["groups"] for d in group["devices"]}

        self.assertIn("Salon plug", names)
        self.assertIn("Kitchen bulb", names)
        self.assertEqual(names["Salon plug"]["kind"], "switch")
        self.assertIsNone(names["Salon plug"]["on"])
        self.assertTrue(names["Salon plug"]["control_available"])
        self.assertEqual(names["Salon plug"]["state"], "unknown")
        self.assertEqual(names["Kitchen bulb"]["kind"], "light")
        self.assertIsNone(names["Kitchen bulb"]["on"])
        self.assertTrue(names["Kitchen bulb"]["control_available"])

    def test_background_tuya_refresh_populates_shared_panel_cache(self):
        result = self.dom.refresh_tuya_status()
        self.assertEqual(result["checked"], 2)
        self.assertEqual(result["updated"], 2)
        panel = self.dom.panel()
        devices = {d["entity"]: d for group in panel["groups"] for d in group["devices"]}
        self.assertIsNotNone(devices["tuya.plug1"]["on"])

    def test_panel_does_not_depend_on_udp_broadcast_for_visibility(self):
        fake = sys.modules["tinytuya"]
        fake.scanner.devices.side_effect = AssertionError("dashboard visibility must not depend on UDP")
        self.dom.forget_catalog()

        panel = self.dom.panel()
        names = {d["name"] for group in panel["groups"] for d in group["devices"]}

        self.assertIn("Salon plug", names)
        self.assertIn("Kitchen bulb", names)
        fake.scanner.devices.assert_not_called()
        fake.find_device.assert_not_called()

    def test_tuya_and_home_assistant_devices_coexist(self):
        self.ha = FakeHomeAssistant()
        self.ha.start()
        self.addCleanup(self.ha.stop)
        save_config(self.ha.url, FakeHomeAssistant.TOKEN)
        self.dom.forget_catalog()

        names = {d["name"] for group in self.dom.panel()["groups"] for d in group["devices"]}

        self.assertIn("Salon plug", names)
        self.assertIn("Kitchen light", names)  # from the fake Home Assistant

    def test_turn_on_a_tuya_plug_by_name(self):
        r = self.execute("turn_on", device="salon plug")

        self.assertEqual(r["done_at"], ["Salon plug"])
        self.assertEqual(FakeTinyTuyaDevice.by_id["plug1"], {"1": True})

    def test_turn_off_a_tuya_bulb(self):
        self.execute("turn_off", device="kitchen bulb")

        self.assertEqual(FakeTinyTuyaDevice.by_id["bulb1"]["20"], False)

    def test_adjust_tuya_bulb_brightness(self):
        self.execute("adjust_light", device="kitchen bulb", brightness=50)

        self.assertEqual(FakeTinyTuyaDevice.by_id["bulb1"]["22"], 500)
        self.assertEqual(FakeTinyTuyaDevice.by_id["bulb1"]["20"], True)

    def test_tuya_bulb_rejects_color(self):
        r = self.execute("adjust_light", device="kitchen bulb", color="red")

        self.assertIn("error", r) if "error" in r else self.assertIn("failures", r)

    def test_panel_toggle_controls_a_tuya_plug(self):
        entity = "tuya.plug1"
        result = self.dom.toggle(entity, True)

        self.assertEqual(result, {"entity": entity, "on": True})
        self.assertEqual(FakeTinyTuyaDevice.by_id["plug1"], {"1": True})

    def test_unlinking_removes_tuya_devices_from_the_catalog(self):
        tuya_local.unlink()
        self.dom.forget_catalog()

        names = {d["name"] for group in self.dom.panel()["groups"] for d in group["devices"]}

        self.assertNotIn("Salon plug", names)
        self.assertFalse(self.dom.connected())
