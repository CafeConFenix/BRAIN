"""
Direct, local control of Tuya / Smart Life plugs and bulbs.

No Home Assistant, no Tuya IoT Platform "Cloud Development" project
(the Access ID / Access Secret flow BRAIN removed - see the v2.7.1
changelog entry). This talks to the user's own Tuya / Smart Life *app*
account instead, the same consumer account used by the phone app, and
then talks to the devices directly on the home network - the way a
voice assistant like Alexa does.

Two unrelated systems are involved:

1. Account linking (this module's `request_qr` / `poll_qr` /
   `link_account`): a one-time QR-code login. The user enters their
   account's "User Code", BRAIN asks Tuya for a QR login token and
   shows it as a QR code, the user scans it with the Tuya Smart or
   Smart Life app and confirms, and BRAIN then fetches the account's
   device list (id, local_key, category, name...).

   This is Tuya's unofficial, undocumented "device sharing" API - the
   same one the official Home Assistant "Smart Life" integration
   (https://github.com/tuya/tuya-smart-life) uses for its own QR
   config flow. CLIENT_ID and SCHEMA below are copied verbatim from
   that project's custom_components/smartlife/const.py (its public,
   already-shipped client id for exactly this login flow - not a
   developer project credential, and not a secret). The request shape,
   polling behaviour and AES-GCM request signing are ported from the
   `tuya-device-sharing-sdk` PyPI package (version 0.2.15, the exact
   version that integration depends on) - see
   tuya_sharing/user.py (QR login calls) and
   tuya_sharing/customerapi.py (request signing/encryption) in that
   package's source, read directly from the installed wheel while
   building this module. The per-device numeric-DP-to-named-DP-code
   mapping (needed for local control - the sharing API does not return
   a protocol version, and local control uses numeric data points, not
   the named codes that the cloud API deals in) comes from the same
   SDK's device.py:update_device_strategy_info, which calls
   /v1.0/m/life/devices/{id}/status and reads its dpStatusRelationDTOS.

   Being an unofficial app-facing API rather than Tuya's documented
   developer API, it is not guaranteed stable: Tuya could change it at
   any time and break this. The exact JSON field names of some
   responses (snake_case vs camelCase) and the precise way the QR
   endpoint reports "not confirmed yet" versus a real failure could not
   be observed against a live account from this sandbox (no network
   path to Tuya's real servers, no physical device); both are handled
   defensively (checking both field spellings; treating any
   unsuccessful poll as "not yet" until the token's own time limit
   passes) and flagged as a known limitation that genuinely needs
   verification against a real account.

2. Local control (`read_status` / `send_values` / `locate`): once a
   device's id/local_key are known, BRAIN finds it on the LAN (Tuya
   devices periodically broadcast UDP announcements on ports 6666,
   6667 and 7000 - see tinytuya's scanner.py) and talks to it directly
   over TCP, using the `tinytuya` package
   (https://github.com/jasonacox/tinytuya, installed and its source
   read directly from the wheel for this work) - the de-facto reference
   implementation of Tuya's local protocol (versions 3.1 through 3.5).
   Reimplementing that protocol's encryption/framing by hand here would
   risk exactly the kind of subtle, silent bug this project is most
   worried about, so BRAIN depends on tinytuya directly instead, the
   same way it already depends on pywebview for its desktop window
   (see brain/desktop/window.py) - its first and, until now, only
   non-stdlib dependency. Local control never talks to Tuya's servers;
   only the one-time account link above does.

Both pieces are optional: if `tinytuya` is not installed, Tuya-local
features report themselves unavailable instead of crashing the rest of
BRAIN (`available()`, mirroring brain/desktop/window.py's `available()`
for pywebview).
"""

import base64
import hashlib
import hmac
import json
import os
import random
import threading
import time
import uuid
from pathlib import Path
from urllib import error, parse, request as urlrequest

from brain.core import logger
from brain.core.config import Config

# Both locate() and locate_all() listen for UDP broadcasts on fixed ports
# (6666, 6667, 7000). BRAIN's web server handles requests on several
# threads at once (the panel polling in the background, a settings dialog
# fetching the device list, a command sent from the panel...), and two of
# those binding the same port at the same time fails on Windows with
# WinError 10048 ("only one usage of each socket address is normally
# permitted"). This lock makes sure only one such scan runs at a time;
# everyone else just waits their turn instead of colliding.
_SCAN_LOCK = threading.Lock()

# How long one scan is allowed to run, and how long a second request is
# willing to wait for a scan already in progress, before giving up and
# reporting a clear error instead of leaving the page stuck on "Loading
# devices...". tinytuya normally finishes well within this (its own
# default listening window is 18 seconds), but a network with no
# responding devices, a firewall silently dropping the broadcast, or some
# other OS-level quirk should never be able to hang the whole page forever.
# TinyTuya's normal UDP listening window is about 18 seconds.
_SCAN_TIMEOUT = 8
_SCAN_LOCK_TIMEOUT = 12


def _scan_with_timeout(call):
    """
    Runs `call` (a zero-argument function doing the actual tinytuya network
    scan) with two safety nets, on top of _SCAN_LOCK's serialising:
    - waiting for another scan already in progress gives up after
      _SCAN_LOCK_TIMEOUT seconds instead of potentially forever;
    - the scan itself runs on its own thread with a _SCAN_TIMEOUT-second
      deadline, so if tinytuya's own network code hangs (no device
      responds, a firewall drops the packets silently, ...) the caller
      still gets a clear error instead of waiting indefinitely.

    A scan that is abandoned this way keeps running in the background
    (it cannot be killed from here) and its socket may still be bound for
    a little longer - a retry shortly after a timeout can therefore still
    fail with WinError 10048 on Windows. This is a deliberate trade-off:
    a rare leftover error beats the page hanging forever every time.
    """

    if not _SCAN_LOCK.acquire(timeout=_SCAN_LOCK_TIMEOUT):
        raise TuyaLocalError("Another Tuya/Smart Life scan is already running; try again in a moment.")

    outcome = {}

    def runner():
        try:
            outcome["value"] = call()
        except Exception as error:  # surfaced to the caller below, not swallowed
            outcome["error"] = error
        finally:
            outcome["done"] = True

    thread = threading.Thread(target=runner, daemon=True)

    try:
        thread.start()
        thread.join(_SCAN_TIMEOUT)

        if not outcome.get("done"):
            logger.error(f"Tuya/Smart Life scan did not finish within {_SCAN_TIMEOUT}s; giving up for now.")
            raise TuyaLocalError(
                "The Tuya/Smart Life scan is taking too long. Check that the plugs/bulbs are on and on the "
                "same Wi-Fi as this computer, and try again."
            )
    finally:
        _SCAN_LOCK.release()

    if "error" in outcome:
        error = outcome["error"]
        raise error if isinstance(error, TuyaLocalError) else TuyaLocalError(str(error))

    return outcome["value"]

TIMEOUT = 12

# Public QR-login client id and schema used by the official Home
# Assistant "Smart Life" integration (tuya/tuya-smart-life,
# custom_components/smartlife/const.py). Not a secret: every install of
# that integration uses the same two values.
CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
SCHEMA = "haauthorize"

# Host used for the QR login calls themselves (tuya_sharing/user.py).
# Afterwards, every other call goes to the regional endpoint Tuya
# returns with the login result.
LOGIN_HOST = "apigw.iotbing.com"

# What the Tuya Smart / Smart Life app's camera expects a login QR code
# to say (custom_components/smartlife/config_flow.py: APP_QR_CODE_HEADER).
QR_HEADER = "tuyaSmart--qrLogin?token="

# Protocol versions to try, in order, against a device whose version
# the sharing API did not report. Order and set match the versions the
# community "tuya-local-key" tool (vineetchoudhary/tuya-local-key) is
# documented to try in the same situation.
VERSION_CANDIDATES = (3.3, 3.1, 3.4, 3.5)

# How long a single QR login token stays worth polling before BRAIN
# tells the user to generate a new one (Tuya does not document an exact
# lifetime; this is a conservative guess, generous enough for someone
# to pick up their phone and scan).
QR_TIMEOUT_SECONDS = 180


class TuyaLocalError(RuntimeError):
    """Error linking or controlling Tuya/Smart Life devices (message is user-safe)."""


def available():
    """Whether the `tinytuya` package (local protocol) is installed."""

    try:
        import tinytuya  # noqa: F401
    except Exception:
        return False

    return True


# ----------------------------------------------------------------------
# Storage (account + linked device list)
# ----------------------------------------------------------------------


def _dir():
    path = Path(Config.DATA) / "smart_home"
    path.mkdir(parents=True, exist_ok=True)

    return path


def _account_file():
    return _dir() / "tuya_account.json"


def _devices_file():
    return _dir() / "tuya_devices.json"


def _write_json(path, value):
    from brain.core.data_manager import DataManager

    relative = path.resolve().relative_to(Path(Config.DATA).resolve())
    DataManager().save_path(relative, value)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def read_account():
    """The linked account's login/session info, or {} if not linked."""

    from brain.core.data_manager import DataManager

    value = DataManager().read_path("smart_home/tuya_account.json", {})

    return value if isinstance(value, dict) else {}


def save_account(account):
    _write_json(_account_file(), account)


def read_devices():
    """The linked account's devices (plugs/bulbs), as last fetched."""

    from brain.core.data_manager import DataManager

    value = DataManager().read_path("smart_home/tuya_devices.json", [])

    return value if isinstance(value, list) else []


def save_devices(devices):
    _write_json(_devices_file(), devices)


def linked():
    return bool(read_account().get("access_token"))


def unlink():
    """Forget the linked account and every device it gave us."""

    for file in (_account_file(), _devices_file()):
        try:
            file.unlink()
        except OSError:
            pass


# ----------------------------------------------------------------------
# HTTP helpers (stdlib only; Tuya's servers are reached over the real
# internet, unlike Home Assistant/local devices, so the system proxy is
# left in place here)
# ----------------------------------------------------------------------


def _http_json(method, url, headers=None, body=None):
    req = urlrequest.Request(url, method=method, headers=headers or {}, data=body)

    try:
        with urlrequest.urlopen(req, timeout=TIMEOUT) as response:
            raw = response.read().decode("utf-8")
    except error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
    except (error.URLError, OSError, TimeoutError) as exc:
        raise TuyaLocalError("Could not connect to Tuya: {0}".format(getattr(exc, "reason", exc))) from exc

    try:
        return json.loads(raw)
    except ValueError as exc:
        raise TuyaLocalError("Tuya returned an unreadable response.") from exc


# ----------------------------------------------------------------------
# Step 1: QR login (tuya_sharing.user.LoginControl, ported)
# ----------------------------------------------------------------------


def _qr_svg(data):
    """A base64-free inline SVG QR code of `data` (what the Tuya/Smart Life
    app's scanner expects to see), using the same pure-Python library
    (`pyqrcode`, zero dependencies of its own) and the same SVG approach
    the official Home Assistant "Smart Life" integration's config flow uses."""

    import pyqrcode

    code = pyqrcode.create(data)
    from io import BytesIO

    with BytesIO() as buffer:
        code.svg(buffer, scale=4)
        return buffer.getvalue().decode("ascii")


def request_qr(user_code):
    """Ask Tuya for a QR login token for this account. Returns {token, qr_svg}."""

    user_code = (user_code or "").strip()

    if not user_code:
        raise ValueError("Enter your Tuya / Smart Life account's User Code.")

    url = "https://{0}/v1.0/m/life/home-assistant/qrcode/tokens?clientid={1}&usercode={2}&schema={3}".format(
        LOGIN_HOST, CLIENT_ID, parse.quote(user_code, safe=""), SCHEMA
    )
    result = _http_json("POST", url)

    if not result.get("success"):
        raise TuyaLocalError(result.get("msg") or "Tuya rejected the User Code.")

    token = (result.get("result") or {}).get("qrcode", "")

    if not token:
        raise TuyaLocalError("Tuya did not return a QR login token.")

    return {"token": token, "qr_svg": _qr_svg(QR_HEADER + token), "user_code": user_code}


def poll_qr(token, user_code):
    """
    Check whether the user has scanned and confirmed the QR code yet.

    Returns {"done": False} while waiting, or {"done": True, "info": {...}}
    once Tuya reports success (access_token, refresh_token, terminal_id,
    endpoint, username...). Tuya does not document a distinct "not
    confirmed yet" error code for this undocumented endpoint, so every
    unsuccessful poll is treated as "still waiting" - callers are
    expected to give up and ask for a new QR code after QR_TIMEOUT_SECONDS.
    """

    url = "https://{0}/v1.0/m/life/home-assistant/qrcode/tokens/{1}?clientid={2}&usercode={3}".format(
        LOGIN_HOST, parse.quote(token, safe=""), CLIENT_ID, parse.quote(user_code, safe="")
    )
    result = _http_json("GET", url)

    if not result.get("success"):
        # Keep the original response details. Some Tuya errors are reported
        # through this same response shape as a QR that is simply not
        # confirmed yet; showing the code/message makes that distinction
        # diagnosable without silently swallowing Tuya's answer.
        pending = {"done": False}
        if result.get("code") is not None:
            pending["code"] = result["code"]
        if result.get("msg"):
            pending["message"] = result["msg"]
        return pending

    info = dict(result.get("result") or {})
    info["t"] = result.get("t")

    return {"done": True, "info": info}


def save_linked_account(user_code, info):
    """Persist credentials as soon as Tuya confirms the QR login."""

    account = {
        "user_code": user_code,
        "client_id": CLIENT_ID,
        "username": info.get("username", ""),
        "uid": info.get("uid", ""),
        "terminal_id": info.get("terminal_id", ""),
        "endpoint": info.get("endpoint") or "https://{0}".format(LOGIN_HOST),
        "access_token": info.get("access_token", ""),
        "refresh_token": info.get("refresh_token", ""),
        "expire_time": int(info.get("t", 0)) + int(info.get("expire_time", 0)) * 1000,
    }

    if not account["access_token"]:
        raise TuyaLocalError("Tuya did not return an access token.")

    save_account(account)
    return account


def fetch_linked_devices(account=None):
    """Fetch device metadata after login; callers may run this in a worker."""

    account = account or read_account()

    if not account:
        raise TuyaLocalError("The Tuya account is not linked.")

    return fetch_devices(CloudSession(account, on_refresh=lambda a=account: save_account(a)))


def link_account(user_code, token, info):
    """
    Save the linked account and fetch its device list for the first time.

    Kept as a synchronous convenience for callers and tests. The web
    configuration flow uses save_linked_account() first and fetches devices
    in the background so a slow device list cannot hold the QR confirmation
    request open.
    """

    account = save_linked_account(user_code, info)
    devices = fetch_linked_devices(account)
    save_devices(devices)
    return account, devices

# ----------------------------------------------------------------------
# Step 1b: signed calls to the device-sharing API, to list devices
# (tuya_sharing.customerapi.CustomerApi, ported from `requests` to
# stdlib `urllib`; only the GET calls BRAIN needs - no MQTT push, no
# scenes, no camera streaming).
# ----------------------------------------------------------------------

_NONCE_ALPHABET = "ABCDEFGHJKMNPQRSTWXYZabcdefhijkmnprstwxyz2345678"


def _nonce(length):
    return "".join(random.choice(_NONCE_ALPHABET) for _ in range(length))


def _secret(rid, hash_key):
    checksum = hmac.new(rid.encode("utf-8"), hash_key.encode("utf-8"), hashlib.sha256)

    return checksum.digest().hex()[:16]


def _aes_gcm_encrypt(raw_text, secret):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = _nonce(12).encode("utf-8")
    ciphertext = AESGCM(secret.encode("utf-8")).encrypt(nonce, raw_text.encode("utf-8"), None)

    return (base64.b64encode(nonce) + base64.b64encode(ciphertext)).decode("ascii")


def _aes_gcm_decrypt(cipher_data, secret):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    raw = base64.b64decode(cipher_data)
    nonce, ciphertext = raw[:12], raw[12:]

    return AESGCM(secret.encode("utf-8")).decrypt(nonce, ciphertext, None).decode("utf-8")


def _sign(hash_key, query_enc, body_enc, headers):
    parts = []

    for key in ("X-appKey", "X-requestId", "X-sid", "X-time", "X-token"):
        value = headers.get(key, "")

        if value:
            parts.append("{0}={1}||".format(key, value))

    sign_str = "".join(parts)[:-2] + (query_enc or "") + (body_enc or "")

    return hmac.new(hash_key.encode("utf-8"), sign_str.encode("utf-8"), hashlib.sha256).hexdigest()


class CloudSession:
    """One linked account's signed connection to Tuya's device-sharing API."""

    def __init__(self, account, on_refresh=None):
        self.client_id = account.get("client_id", CLIENT_ID)
        self.endpoint = (account.get("endpoint") or "https://{0}".format(LOGIN_HOST)).rstrip("/")
        self.access_token = account.get("access_token", "")
        self.refresh_token = account.get("refresh_token", "")
        self.expire_time = account.get("expire_time", 0)
        self._account = account
        self._on_refresh = on_refresh

    def _refresh_if_needed(self):
        if self.expire_time - 60_000 > int(time.time() * 1000):
            return

        result = self._call("GET", "/v1.0/m/token/" + self.refresh_token, skip_refresh=True)
        body = result.get("result") or {}

        if result.get("success") and body.get("accessToken"):
            self.access_token = body["accessToken"]
            self.refresh_token = body.get("refreshToken", self.refresh_token)
            self.expire_time = int(result.get("t", 0)) + int(body.get("expireTime", 0)) * 1000
            self._account.update(
                access_token=self.access_token, refresh_token=self.refresh_token, expire_time=self.expire_time
            )

            if self._on_refresh:
                self._on_refresh()

    def _call(self, method, path, params=None, body=None, skip_refresh=False):
        if not skip_refresh:
            self._refresh_if_needed()

        rid = str(uuid.uuid4())
        hash_key = hashlib.md5((rid + self.refresh_token).encode("utf-8")).hexdigest()
        secret = _secret(rid, hash_key)

        query_enc = ""
        if params:
            query_enc = _aes_gcm_encrypt(json.dumps(params, separators=(",", ":")), secret)
            params = {"encdata": query_enc}

        body_enc = ""
        if body:
            body_enc = _aes_gcm_encrypt(json.dumps(body, separators=(",", ":")), secret)
            body = {"encdata": body_enc}

        headers = {"X-appKey": self.client_id, "X-requestId": rid, "X-sid": "", "X-time": str(int(time.time() * 1000))}

        if self.access_token:
            headers["X-token"] = self.access_token

        headers["X-sign"] = _sign(hash_key, query_enc, body_enc, headers)
        headers["Content-Type"] = "application/json"

        url = self.endpoint + path

        if params:
            url += "?" + parse.urlencode(params)

        data = json.dumps(body).encode("utf-8") if body is not None else None
        result = _http_json(method, url, headers=headers, body=data)

        if not result.get("success"):
            raise TuyaLocalError(result.get("msg") or "Tuya rejected the request.")

        if result.get("result"):
            decrypted = _aes_gcm_decrypt(result["result"], secret)
            try:
                result["result"] = json.loads(decrypted)
            except ValueError:
                result["result"] = decrypted

        return result

    def get(self, path, params=None):
        return self._call("GET", path, params=params)

    def post(self, path, body=None):
        return self._call("POST", path, body=body)


def fetch_devices(session):
    """
    The linked account's plugs and bulbs, with local_key and (where Tuya
    can work it out) the numeric-dp-to-named-code mapping local control
    needs.
    """

    homes = (session.get("/v1.0/m/life/users/homes").get("result")) or []
    devices = []

    for home in homes:
        home_id = home.get("ownerId") or home.get("home_id") or home.get("id")

        if not home_id:
            continue

        found = session.get("/v1.0/m/life/ha/home/devices", {"homeId": home_id}).get("result") or []

        for item in found:
            category = str(item.get("category", "")).lower()

            if category not in ("cz", "pc", "dj"):  # plugs/power strips, bulbs only - see module docstring scope
                continue

            devices.append(_describe_device(session, item))

    return devices


def _describe_device(session, item):
    device_id = str(item.get("id") or item.get("device_id") or "").strip()
    dp_codes = {}

    try:
        detail = session.get("/v1.0/m/life/devices/{0}/status".format(parse.quote(device_id, safe="")))
        for relation in (detail.get("result") or {}).get("dpStatusRelationDTOS") or []:
            if relation.get("supportLocal", True):
                dp_codes[str(relation["dpId"])] = relation["statusCode"]
    except TuyaLocalError:
        dp_codes = {}

    return {
        "id": device_id,
        "name": str(item.get("name") or item.get("custom_name") or device_id),
        "local_key": str(item.get("local_key") or item.get("localKey") or ""),
        "category": str(item.get("category", "")).lower(),
        "product_id": str(item.get("product_id") or item.get("productId") or ""),
        "ip": str(item.get("ip") or ""),
        "online": bool(item.get("online", item.get("isOnline", True))),
        "dp_codes": dp_codes,
    }


# ----------------------------------------------------------------------
# Step 2: local discovery and control (tinytuya)
# ----------------------------------------------------------------------


def locate(device):
    """
    Current (ip, version) of a linked device, from its last-seen UDP
    broadcast if tinytuya can hear one right now, otherwise the last
    known IP (version unknown).

    For a single, one-off device (for example, sending a command from the
    panel). Refreshing several devices at once (the catalog) must use
    locate_all() instead - calling this once per device in a loop opens and
    closes a fresh UDP listening socket on fixed ports every time, and on
    Windows that can fail with WinError 10048 ("only one usage of each
    socket address is normally permitted") if the previous socket has not
    been fully released yet. See _scan_with_timeout()'s docstring for why
    this also needs to be serialised (and bounded) against locate_all()
    and against itself, not just avoided within a single loop.
    """

    import tinytuya

    try:
        found = _scan_with_timeout(lambda: tinytuya.find_device(dev_id=device["id"]))
    except TuyaLocalError:
        if device.get("ip"):
            return device["ip"], device.get("version")
        raise

    if found.get("ip"):
        return found["ip"], found.get("version")

    return device.get("ip") or None, device.get("version")


def locate_all(devices):
    """
    Locate several linked devices in one TinyTuya UDP scan.

    devices may contain saved Tuya device records or bare IDs. The saved
    records are used by the caller as a direct-IP fallback when a device
    does not broadcast; that fallback tries BRAIN's supported protocol
    versions without starting another network-wide scan.

    Returns {device_id: (ip, version)}. Missing devices are deliberately
    omitted so callers can use their saved IP or fail quickly.
    """
    records = list(devices)
    ids = tuple(dict.fromkeys(
        str(item.get("id", "")).strip() if isinstance(item, dict) else str(item).strip()
        for item in records
    ))
    ids = tuple(device_id for device_id in ids if device_id)

    if not ids:
        return {}

    from tinytuya import scanner

    try:
        found = _scan_with_timeout(
            lambda: scanner.devices(verbose=False, scantime=5, poll=False, forcescan=False, byID=True, wantids=ids)
        )
    except TuyaLocalError:
        raise
    except Exception as error:
        raise TuyaLocalError(str(error))

    return {
        gateway_id: (result.get("ip"), result.get("version"))
        for gateway_id, result in found.items()
        if gateway_id in ids and result.get("ip")
    }


def _device_client(device, ip, version):
    import tinytuya

    return tinytuya.Device(device["id"], ip, device["local_key"], version=version, connection_timeout=4)


def _named_values(device, dps):
    """Raw numeric {dp_id: value} -> {dp_code: value}, using the device's
    cached dp_codes map (unmapped dps are dropped: BRAIN only acts on
    data points it recognises)."""

    dp_codes = device.get("dp_codes") or {}

    return {dp_codes[str(dp_id)]: value for dp_id, value in dps.items() if str(dp_id) in dp_codes}


def _read_status_at(device, ip, version=None):
    if not ip:
        raise TuyaLocalError("{0} has no local IP address.".format(device["name"]))

    last_error = None
    for candidate in ([version] if version else list(VERSION_CANDIDATES)):
        try:
            result = _device_client(device, ip, candidate).status()
        except Exception as error:
            last_error = error
            continue
        if isinstance(result, dict) and "dps" in result:
            return _named_values(device, result["dps"]), ip
        last_error = result

    raise TuyaLocalError("{0} at {1} did not answer ({2}).".format(device["name"], ip, last_error))


def read_status(device, located=None):
    """Prefer the saved LAN IP; use UDP discovery only if that address fails."""

    if located is not None:
        return _read_status_at(device, located[0], located[1])

    saved_ip = str(device.get("ip") or "").strip()
    if not saved_ip:
        ip, version = locate(device)
        return _read_status_at(device, ip, version)

    try:
        return _read_status_at(device, saved_ip, device.get("version"))
    except TuyaLocalError as direct_error:
        try:
            discovered_ip, discovered_version = locate(device)
        except TuyaLocalError as discovery_error:
            raise TuyaLocalError(
                "{0} did not answer at saved IP {1} ({2}); local discovery also failed ({3}).".format(
                    device["name"], saved_ip, direct_error, discovery_error
                )
            ) from direct_error

        if not discovered_ip or discovered_ip == saved_ip:
            raise direct_error
        return _read_status_at(device, discovered_ip, discovered_version)


def send_values(device, named_values):
    """Send {dp_code: value} to one linked device over the local network."""

    dp_codes = device.get("dp_codes") or {}
    by_code = {code: dp_id for dp_id, code in dp_codes.items()}
    payload = {}

    for code, value in named_values.items():
        dp_id = by_code.get(code)

        if dp_id is None:
            raise TuyaLocalError("{0} has no local control for '{1}'.".format(device["name"], code))

        payload[dp_id] = value

    # A panel toggle must never start a UDP discovery scan. The device
    # list already stores the last known LAN address (populated during
    # an explicit status/discovery read); use it directly for TCP control.
    # UDP broadcasts are often filtered between Ethernet and mesh Wi-Fi,
    # even when both clients can reach each other by IP.
    ip = str(device.get("ip") or "").strip()
    version = device.get("version")

    if not ip:
        raise TuyaLocalError(
            "{0} has no saved local IP address. Refresh device discovery/status before trying again.".format(
                device["name"]
            )
        )

    last_error = None

    for candidate in ([version] if version else list(VERSION_CANDIDATES)):
        result = _device_client(device, ip, candidate).set_multiple_values(payload)

        if isinstance(result, dict) and not result.get("Error"):
            return ip

        last_error = result

    raise TuyaLocalError("{0} at {1} refused the command ({2}).".format(device["name"], ip, last_error))
