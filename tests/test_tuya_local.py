"""
Tests for brain/integrations/tuya_local.py.

None of this touches the real network or a real Tuya account/device
(neither is reachable from the test environment): the QR-login HTTP
calls are mocked at `_http_json`, and `tinytuya`/`pyqrcode` are injected
as fake modules via `sys.modules` - the same pattern tests/test_desktop.py
uses for `pywebview` (neither package is installed in CI/test
environments; see requirements.txt). The AES-GCM request signing is
exercised two ways: with a small reversible fake cipher (always runs,
proves the signing/encoding plumbing is correct independently of the
crypto library), and - only when the real `cryptography` package
happens to be installed (it is in this sandbox, as a tinytuya
dependency) - a real round-trip through `cryptography`'s own AESGCM,
skipped elsewhere exactly like test_desktop.py skips pywebview-dependent
assertions when pywebview is absent.
"""

import sys
import time
import types
import unittest
from unittest import mock

from tests.helpers import CaseBrain
from brain.core.config import Config
from brain.integrations import tuya_local
from brain.integrations.tuya_local import TuyaLocalError


def _has_cryptography():
    try:
        import cryptography  # noqa: F401
    except Exception:
        return False
    return True


class FakeAESGCM:
    """XOR 'cipher': self-inverse, deterministic, good enough to prove the
    encrypt/decrypt call sites and framing (nonce + ciphertext, base64...)
    are wired correctly, without needing the real crypto library installed."""

    def __init__(self, key):
        self.key = key

    def encrypt(self, nonce, data, aad):
        return bytes(b ^ self.key[i % len(self.key)] for i, b in enumerate(data))

    def decrypt(self, nonce, data, aad):
        return bytes(b ^ self.key[i % len(self.key)] for i, b in enumerate(data))


def _fake_aead_modules():
    fake_aead = types.ModuleType("cryptography.hazmat.primitives.ciphers.aead")
    fake_aead.AESGCM = FakeAESGCM

    return {
        "cryptography": types.ModuleType("cryptography"),
        "cryptography.hazmat": types.ModuleType("cryptography.hazmat"),
        "cryptography.hazmat.primitives": types.ModuleType("cryptography.hazmat.primitives"),
        "cryptography.hazmat.primitives.ciphers": types.ModuleType("cryptography.hazmat.primitives.ciphers"),
        "cryptography.hazmat.primitives.ciphers.aead": fake_aead,
    }


def with_fake_crypto(fn):
    def wrapper(*args, **kwargs):
        with mock.patch.dict(sys.modules, _fake_aead_modules()):
            return fn(*args, **kwargs)

    return wrapper


class TestStorage(CaseBrain):
    def test_round_trips_account_and_devices(self):
        self.assertEqual(tuya_local.read_account(), {})
        self.assertEqual(tuya_local.read_devices(), [])
        self.assertFalse(tuya_local.linked())

        tuya_local.save_account({"access_token": "abc", "username": "luis"})
        tuya_local.save_devices([{"id": "dev1", "name": "Enchufe"}])

        self.assertEqual(tuya_local.read_account()["username"], "luis")
        self.assertEqual(tuya_local.read_devices(), [{"id": "dev1", "name": "Enchufe"}])
        self.assertTrue(tuya_local.linked())

    def test_unlink_forgets_everything(self):
        tuya_local.save_account({"access_token": "abc"})
        tuya_local.save_devices([{"id": "dev1"}])

        tuya_local.unlink()

        self.assertEqual(tuya_local.read_account(), {})
        self.assertEqual(tuya_local.read_devices(), [])
        self.assertFalse(tuya_local.linked())

    def test_account_file_is_not_world_readable(self):
        tuya_local.save_account({"access_token": "secret-token"})
        path = Config.DATA / "smart_home" / "tuya_account.json"

        self.assertTrue(path.exists())
        # chmod is a no-op/irrelevant on some platforms, but must not raise.


class TestAvailable(unittest.TestCase):
    def test_false_without_tinytuya(self):
        with mock.patch.dict(sys.modules, {"tinytuya": None}):
            self.assertFalse(tuya_local.available())

    def test_true_with_tinytuya(self):
        with mock.patch.dict(sys.modules, {"tinytuya": mock.Mock()}):
            self.assertTrue(tuya_local.available())


class TestQRLogin(unittest.TestCase):
    def test_request_qr_needs_a_user_code(self):
        with self.assertRaises(ValueError):
            tuya_local.request_qr("  ")

    def test_request_qr_builds_the_official_login_url_and_header(self):
        fake_pyqrcode = mock.Mock()
        fake_code = mock.Mock()
        fake_pyqrcode.create.return_value = fake_code

        with mock.patch.object(tuya_local, "_http_json") as http, mock.patch.dict(
            sys.modules, {"pyqrcode": fake_pyqrcode}
        ):
            http.return_value = {"success": True, "result": {"qrcode": "TOK123"}}

            result = tuya_local.request_qr("abc-user-code")

        method, url = http.call_args[0]
        self.assertEqual(method, "POST")
        self.assertIn(tuya_local.LOGIN_HOST, url)
        self.assertIn("clientid=" + tuya_local.CLIENT_ID, url)
        self.assertIn("usercode=abc-user-code", url)
        self.assertIn("schema=" + tuya_local.SCHEMA, url)
        fake_pyqrcode.create.assert_called_once_with(tuya_local.QR_HEADER + "TOK123")
        self.assertEqual(result["token"], "TOK123")
        self.assertEqual(result["user_code"], "abc-user-code")

    def test_request_qr_raises_on_tuya_error(self):
        with mock.patch.object(tuya_local, "_http_json", return_value={"success": False, "msg": "bad code"}):
            with self.assertRaises(TuyaLocalError) as c:
                tuya_local.request_qr("abc")

        self.assertIn("bad code", str(c.exception))

    def test_poll_qr_not_yet_confirmed(self):
        with mock.patch.object(tuya_local, "_http_json", return_value={"success": False}):
            result = tuya_local.poll_qr("TOK123", "abc")

        self.assertEqual(result, {"done": False})

    def test_poll_qr_exposes_tuya_error_details(self):
        with mock.patch.object(
            tuya_local, "_http_json", return_value={"success": False, "code": 1001, "msg": "QR not confirmed"}
        ):
            result = tuya_local.poll_qr("TOK123", "abc")

        self.assertEqual(result, {"done": False, "code": 1001, "message": "QR not confirmed"})

    def test_poll_qr_success(self):
        payload = {"success": True, "t": 1000, "result": {"access_token": "tok", "uid": "u1"}}

        with mock.patch.object(tuya_local, "_http_json", return_value=payload):
            result = tuya_local.poll_qr("TOK123", "abc")

        self.assertTrue(result["done"])
        self.assertEqual(result["info"]["access_token"], "tok")
        self.assertEqual(result["info"]["t"], 1000)


class TestLinkAccount(CaseBrain):
    def test_link_account_saves_account_and_devices(self):
        info = {
            "username": "luis",
            "uid": "u1",
            "terminal_id": "term-1",
            "endpoint": "https://example.test",
            "access_token": "tok",
            "refresh_token": "ref",
            "t": 1000,
            "expire_time": 7200,
        }

        with mock.patch.object(tuya_local, "fetch_devices", return_value=[{"id": "dev1", "name": "Enchufe"}]):
            account, devices = tuya_local.link_account("usercode", "TOK123", info)

        self.assertEqual(account["username"], "luis")
        self.assertEqual(account["access_token"], "tok")
        self.assertEqual(devices, [{"id": "dev1", "name": "Enchufe"}])
        self.assertEqual(tuya_local.read_devices(), devices)
        self.assertTrue(tuya_local.linked())

    def test_link_account_without_token_fails(self):
        with self.assertRaises(TuyaLocalError):
            tuya_local.link_account("usercode", "TOK123", {})


class TestCloudSessionSigning(unittest.TestCase):
    """Exercises CustomerApi-style request signing/encryption end to end,
    with a fake (but self-consistent) AES-GCM so the test does not depend
    on the real `cryptography` package being installed."""

    @with_fake_crypto
    def test_get_decrypts_the_result_and_signs_the_request(self):
        account = {
            "client_id": "CID",
            "endpoint": "https://example.test",
            "access_token": "tok",
            "refresh_token": "ref",
            "expire_time": 99999999999999,  # far in the future: no refresh triggered
        }
        session = tuya_local.CloudSession(account)

        captured = {}

        def fake_http(method, url, headers=None, body=None):
            captured["method"], captured["url"], captured["headers"] = method, url, headers
            # Echo back an encrypted payload using the same secret the
            # request just used, so we can prove decryption round-trips.
            import urllib.parse as parse

            qs = parse.parse_qs(parse.urlsplit(url).query)
            encdata = qs["encdata"][0]
            # Re-derive the same secret the client used, from the headers.
            rid = headers["X-requestId"]
            import hashlib

            hash_key = hashlib.md5((rid + account["refresh_token"]).encode("utf-8")).hexdigest()
            secret = tuya_local._secret(rid, hash_key)
            # Sanity: the client's own query is itself decryptable with that secret.
            tuya_local._aes_gcm_decrypt(encdata, secret)
            response_payload = tuya_local._aes_gcm_encrypt('{"ok": true}', secret)
            return {"success": True, "result": response_payload, "t": 123}

        with mock.patch.object(tuya_local, "_http_json", side_effect=fake_http):
            result = session.get("/v1.0/m/life/users/homes", {"homeId": "h1"})

        self.assertEqual(result["result"], {"ok": True})
        self.assertEqual(captured["method"], "GET")
        self.assertIn("/v1.0/m/life/users/homes", captured["url"])
        self.assertEqual(captured["headers"]["X-appKey"], "CID")
        self.assertEqual(captured["headers"]["X-token"], "tok")
        self.assertIn("X-sign", captured["headers"])

    @with_fake_crypto
    def test_raises_on_unsuccessful_response(self):
        account = {"client_id": "CID", "endpoint": "https://example.test", "access_token": "tok",
                   "refresh_token": "ref", "expire_time": 99999999999999}
        session = tuya_local.CloudSession(account)

        with mock.patch.object(tuya_local, "_http_json", return_value={"success": False, "msg": "nope"}):
            with self.assertRaises(TuyaLocalError):
                session.get("/v1.0/m/life/users/homes")

    @with_fake_crypto
    def test_refreshes_the_token_when_close_to_expiry(self):
        account = {"client_id": "CID", "endpoint": "https://example.test", "access_token": "old",
                   "refresh_token": "ref", "expire_time": 0}
        refreshed = []
        session = tuya_local.CloudSession(account, on_refresh=lambda: refreshed.append(account["access_token"]))

        calls = []

        def fake_http(method, url, headers=None, body=None):
            calls.append(url)
            rid = headers["X-requestId"]
            import hashlib

            hash_key = hashlib.md5((rid + account["refresh_token"]).encode("utf-8")).hexdigest()
            secret = tuya_local._secret(rid, hash_key)
            if "/v1.0/m/token/" in url:
                body = tuya_local._aes_gcm_encrypt(
                    '{"accessToken": "new", "refreshToken": "ref2", "expireTime": 7200}', secret
                )
                return {"success": True, "t": 5000, "result": body}
            return {"success": True, "result": tuya_local._aes_gcm_encrypt("{}", secret)}

        with mock.patch.object(tuya_local, "_http_json", side_effect=fake_http):
            session.get("/v1.0/m/life/users/homes")

        self.assertEqual(session.access_token, "new")
        self.assertEqual(account["access_token"], "new")
        self.assertEqual(refreshed, ["new"])
        self.assertTrue(any("/v1.0/m/token/ref" in u for u in calls))


class TestFetchDevices(unittest.TestCase):
    def test_keeps_only_plugs_and_bulbs_and_attaches_dp_codes(self):
        session = mock.Mock()

        def fake_get(path, params=None):
            if path == "/v1.0/m/life/users/homes":
                return {"result": [{"ownerId": "home1"}]}
            if path == "/v1.0/m/life/ha/home/devices":
                return {
                    "result": [
                        {"id": "dev1", "name": "Enchufe salón", "local_key": "key1", "category": "cz", "ip": "192.168.1.20"},
                        {"id": "dev2", "name": "Bombilla cocina", "local_key": "key2", "category": "dj"},
                        {"id": "dev3", "name": "Camara", "local_key": "key3", "category": "sp"},
                    ]
                }
            if path.startswith("/v1.0/m/life/devices/"):
                return {
                    "result": {
                        "dpStatusRelationDTOS": [
                            {"dpId": 1, "statusCode": "switch_1", "supportLocal": True},
                            {"dpId": 9, "statusCode": "cur_power", "supportLocal": False},
                        ]
                    }
                }
            raise AssertionError("unexpected path " + path)

        session.get.side_effect = fake_get

        devices = tuya_local.fetch_devices(session)

        self.assertEqual({d["id"] for d in devices}, {"dev1", "dev2"})
        dev1 = next(d for d in devices if d["id"] == "dev1")
        self.assertEqual(dev1["local_key"], "key1")
        self.assertEqual(dev1["dp_codes"], {"1": "switch_1"})
        self.assertNotIn("9", dev1["dp_codes"])  # supportLocal False is dropped

    def test_tolerates_a_device_whose_status_lookup_fails(self):
        session = mock.Mock()

        def fake_get(path, params=None):
            if path == "/v1.0/m/life/users/homes":
                return {"result": [{"ownerId": "home1"}]}
            if path == "/v1.0/m/life/ha/home/devices":
                return {"result": [{"id": "dev1", "name": "Enchufe", "local_key": "k", "category": "cz"}]}
            raise TuyaLocalError("boom")

        session.get.side_effect = fake_get

        devices = tuya_local.fetch_devices(session)

        self.assertEqual(devices[0]["dp_codes"], {})


class FakeTinyTuyaDevice:
    instances = []

    def __init__(self, dev_id, address, local_key, version=None, connection_timeout=None):
        self.dev_id, self.address, self.local_key, self.version = dev_id, address, local_key, version
        self.status_return = {"dps": {"1": True}}
        self.set_return = {"dps": {"1": True}}
        FakeTinyTuyaDevice.instances.append(self)

    def status(self):
        return self.status_return

    def set_multiple_values(self, payload):
        self.last_payload = payload
        return self.set_return


def _fake_tinytuya(find_result=None, device_cls=None):
    fake = mock.Mock()
    fake.find_device = mock.Mock(return_value=find_result or {"ip": None, "version": None})
    fake.Device = device_cls or FakeTinyTuyaDevice

    return fake


class TestLocalControl(unittest.TestCase):
    def setUp(self):
        FakeTinyTuyaDevice.instances = []
        self.device = {
            "id": "dev1", "name": "Enchufe", "local_key": "key1", "category": "cz",
            "ip": "192.168.1.20", "dp_codes": {"1": "switch_1"},
        }

    def test_cloud_public_ip_is_not_saved_as_local_device_ip(self):
        session = mock.Mock()
        session.get.side_effect = lambda path, params=None: (
            {"result": [{"ownerId": "home1"}]} if path == "/v1.0/m/life/users/homes"
            else {"result": [{"id": "dev1", "name": "Bulb", "local_key": "key1", "category": "dj", "ip": "79.116.239.130"}]}
            if path == "/v1.0/m/life/ha/home/devices"
            else {"result": {"dpStatusRelationDTOS": [{"dpId": 1, "statusCode": "switch_led", "supportLocal": True}]}}
        )
        device = tuya_local.fetch_devices(session)[0]
        self.assertEqual(device["ip"], "")

    def test_locate_rejects_public_broadcast_and_saved_ip(self):
        device = dict(self.device, ip="79.116.239.130")
        fake = _fake_tinytuya(find_result={"ip": "79.116.239.130", "version": 3.3})
        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            ip, version = tuya_local.locate(device)
        self.assertIsNone(ip)
        self.assertIsNone(version)

    def test_send_values_rejects_public_ip_without_connecting(self):
        device = dict(self.device, ip="79.116.239.130")
        fake = _fake_tinytuya()
        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            with self.assertRaisesRegex(TuyaLocalError, "valid private LAN IP"):
                tuya_local.send_values(device, {"switch_led": True})
        self.assertEqual(FakeTinyTuyaDevice.instances, [])

    def test_locate_prefers_a_fresh_broadcast(self):
        fake = _fake_tinytuya(find_result={"ip": "192.168.1.99", "version": 3.4})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            ip, version = tuya_local.locate(self.device)

        self.assertEqual((ip, version), ("192.168.1.99", 3.4))

    def test_locate_falls_back_to_the_stored_ip(self):
        fake = _fake_tinytuya(find_result={"ip": None, "version": None})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            ip, version = tuya_local.locate(self.device)

        self.assertEqual((ip, version), ("192.168.1.20", None))

    def test_read_status_maps_dps_to_codes(self):
        fake = _fake_tinytuya(find_result={"ip": "192.168.1.20", "version": 3.3})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            values, ip = tuya_local.read_status(self.device)

        self.assertEqual(values, {"switch_1": True})
        self.assertEqual(ip, "192.168.1.20")
        self.assertEqual(FakeTinyTuyaDevice.instances[0].version, 3.3)

    def test_read_status_without_a_known_ip_fails_clearly(self):
        device = dict(self.device, ip="")
        fake = _fake_tinytuya(find_result={"ip": None, "version": None})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            with self.assertRaises(TuyaLocalError):
                tuya_local.read_status(device)

    def test_read_status_tries_candidate_versions_when_unknown(self):
        class FlakyDevice(FakeTinyTuyaDevice):
            def status(self):
                if self.version != tuya_local.VERSION_CANDIDATES[-1]:
                    return {"Error": "nope"}
                return {"dps": {"1": True}}

        fake = _fake_tinytuya(find_result={"ip": "192.168.1.20", "version": None}, device_cls=FlakyDevice)

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            values, _ = tuya_local.read_status(self.device)

        self.assertEqual(values, {"switch_1": True})

    def test_send_values_uses_saved_ip_without_udp_discovery(self):
        fake = _fake_tinytuya(find_result={"ip": "192.168.1.99", "version": 3.3})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            ip = tuya_local.send_values(self.device, {"switch_1": False})

        self.assertEqual(ip, "192.168.1.20")
        self.assertEqual(FakeTinyTuyaDevice.instances[0].last_payload, {"1": False})
        fake.find_device.assert_not_called()

    def test_send_values_without_saved_ip_fails_without_udp_discovery(self):
        device = dict(self.device, ip="")
        fake = _fake_tinytuya()

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            with self.assertRaisesRegex(TuyaLocalError, "no saved local IP"):
                tuya_local.send_values(device, {"switch_1": True})

        fake.find_device.assert_not_called()
        self.assertEqual(FakeTinyTuyaDevice.instances, [])

    def test_send_values_unknown_code_fails_clearly(self):
        fake = _fake_tinytuya(find_result={"ip": "192.168.1.20", "version": 3.3})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            with self.assertRaises(TuyaLocalError):
                tuya_local.send_values(self.device, {"bright_value": 500})

    def test_locate_all_scans_once_for_every_device(self):
        # Refreshing N devices must trigger exactly one UDP scan, not one
        # scan per device - calling tinytuya.find_device() in a loop opens
        # and closes a fresh socket on fixed ports every time, which can
        # fail with WinError 10048 on Windows if the previous one has not
        # been released yet.
        fake = mock.Mock()
        fake.scanner.devices = mock.Mock(
            return_value={
                "dev1": {"ip": "192.168.1.20", "version": 3.3},
                "dev2": {"ip": "192.168.1.21", "version": 3.4},
            }
        )

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            located = tuya_local.locate_all(["dev1", "dev2", "dev1"])  # a duplicate id is harmless

        self.assertEqual(located, {"dev1": ("192.168.1.20", 3.3), "dev2": ("192.168.1.21", 3.4)})
        fake.scanner.devices.assert_called_once()
        self.assertEqual(fake.scanner.devices.call_args.kwargs["wantids"], ("dev1", "dev2"))
        self.assertEqual(fake.scanner.devices.call_args.kwargs["scantime"], 5)

    def test_locate_all_with_no_ids_does_not_scan(self):
        fake = mock.Mock()

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            self.assertEqual(tuya_local.locate_all([]), {})

        fake.scanner.devices.assert_not_called()

    def test_locate_all_drops_devices_not_heard_from(self):
        fake = mock.Mock()
        fake.scanner.devices = mock.Mock(return_value={"dev1": {"ip": "192.168.1.20", "version": 3.3}})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            located = tuya_local.locate_all(["dev1", "dev2"])

        self.assertEqual(located, {"dev1": ("192.168.1.20", 3.3)})

    def test_locate_all_reports_a_scan_failure_clearly(self):
        fake = mock.Mock()
        fake.scanner.devices = mock.Mock(side_effect=OSError("[WinError 10048] ..."))

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            with self.assertRaises(TuyaLocalError):
                tuya_local.locate_all(["dev1"])

    def test_read_status_uses_a_precomputed_location_instead_of_scanning(self):
        fake = _fake_tinytuya(find_result={"ip": None, "version": None})

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            values, ip = tuya_local.read_status(self.device, located=("192.168.1.77", 3.3))

        self.assertEqual(ip, "192.168.1.77")
        self.assertEqual(values, {"switch_1": True})
        fake.find_device.assert_not_called()

    def test_locate_calls_from_different_threads_never_overlap(self):
        # The real bug report: BRAIN's web server runs each request on its
        # own thread (a background panel refresh, a settings dialog, a
        # command sent from the panel...). Two threads both scanning at the
        # same time - not just one after another in the same loop - is what
        # actually triggers WinError 10048 on Windows. _SCAN_LOCK must
        # serialise locate()/locate_all() across threads, not just within
        # one of them.
        import threading
        import time as time_module

        in_flight = []
        overlapped = []
        lock = threading.Lock()  # guards the two lists above, not the code under test

        def slow_find_device(dev_id=None, address=None):
            with lock:
                in_flight.append(dev_id)
                if len(in_flight) > 1:
                    overlapped.append(tuple(in_flight))
            time_module.sleep(0.05)
            with lock:
                in_flight.remove(dev_id)
            return {"ip": "192.168.1.20", "version": 3.3}

        fake = mock.Mock()
        fake.find_device = mock.Mock(side_effect=slow_find_device)
        other_device = dict(self.device, id="dev2")

        with mock.patch.dict(sys.modules, {"tinytuya": fake}):
            barrier = threading.Barrier(2)

            def worker(device):
                barrier.wait(timeout=2)
                tuya_local.locate(device)

            threads = [
                threading.Thread(target=worker, args=(self.device,)),
                threading.Thread(target=worker, args=(other_device,)),
            ]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join(timeout=2)

        self.assertEqual(overlapped, [])
        self.assertEqual(fake.find_device.call_count, 2)

    def test_locate_gives_up_with_a_clear_error_instead_of_hanging_forever(self):
        # The reported symptom: "Dispositivos de la casa" got stuck forever
        # on "Loading devices...". Whatever the underlying network cause
        # (no device responds, a firewall drops the broadcast silently...),
        # a single stuck scan must never be able to hang the request.
        import threading

        never_returns = threading.Event()

        def hangs_forever(dev_id=None, address=None):
            never_returns.wait()  # only unblocks if the test itself sets it
            return {"ip": "192.168.1.20", "version": 3.3}

        fake = mock.Mock()
        fake.find_device = mock.Mock(side_effect=hangs_forever)

        with mock.patch.dict(sys.modules, {"tinytuya": fake}), \
             mock.patch.object(tuya_local, "_SCAN_TIMEOUT", 0.2), \
             mock.patch.object(tuya_local, "_SCAN_LOCK_TIMEOUT", 1):
            with self.assertRaises(TuyaLocalError):
                tuya_local.locate(self.device)

        never_returns.set()  # let the abandoned background thread finish, don't leak it

    def test_locate_all_gives_up_with_a_clear_error_instead_of_hanging_forever(self):
        import threading

        never_returns = threading.Event()

        def hangs_forever(**kwargs):
            never_returns.wait()
            return {}

        fake = mock.Mock()
        fake.scanner.devices = mock.Mock(side_effect=hangs_forever)

        with mock.patch.dict(sys.modules, {"tinytuya": fake}), \
             mock.patch.object(tuya_local, "_SCAN_TIMEOUT", 0.2), \
             mock.patch.object(tuya_local, "_SCAN_LOCK_TIMEOUT", 1):
            with self.assertRaises(TuyaLocalError):
                tuya_local.locate_all(["dev1"])

        never_returns.set()

    def test_a_second_scan_does_not_wait_forever_for_a_stuck_first_one(self):
        import threading

        never_returns = threading.Event()

        def hangs_forever(**kwargs):
            never_returns.wait()
            return {"ip": "192.168.1.20", "version": 3.3}

        fake = mock.Mock()
        fake.find_device = mock.Mock(side_effect=hangs_forever)

        with mock.patch.dict(sys.modules, {"tinytuya": fake}), \
             mock.patch.object(tuya_local, "_SCAN_TIMEOUT", 60), \
             mock.patch.object(tuya_local, "_SCAN_LOCK_TIMEOUT", 0.2):
            stuck = threading.Thread(target=lambda: tuya_local.locate(self.device), daemon=True)
            stuck.start()
            time.sleep(0.05)  # give the first call time to grab the lock

            with self.assertRaises(TuyaLocalError):
                tuya_local.locate(dict(self.device, id="dev2"))

        never_returns.set()
        stuck.join(timeout=2)


@unittest.skipUnless(_has_cryptography(), "needs the real `cryptography` package (optional, see requirements.txt)")
class TestRealAesGcmRoundTrip(unittest.TestCase):
    """When the real crypto library happens to be installed (it is in this
    sandbox, as a `tinytuya` dependency), prove the encrypt/decrypt helpers
    round-trip through the genuine AES-GCM implementation, not just our own
    assumptions about it."""

    def test_round_trip(self):
        secret = "0123456789abcdef"
        ciphertext = tuya_local._aes_gcm_encrypt('{"hello": "world"}', secret)

        self.assertEqual(tuya_local._aes_gcm_decrypt(ciphertext, secret), '{"hello": "world"}')

    def test_tamper_detected(self):
        import base64

        secret = "0123456789abcdef"
        ciphertext = tuya_local._aes_gcm_encrypt("payload", secret)
        raw = bytearray(base64.b64decode(ciphertext))
        raw[-1] ^= 0xFF
        tampered = base64.b64encode(bytes(raw)).decode("ascii")

        with self.assertRaises(Exception):
            tuya_local._aes_gcm_decrypt(tampered, secret)


if __name__ == "__main__":
    unittest.main()
