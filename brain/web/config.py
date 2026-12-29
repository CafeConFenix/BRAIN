"""
Configuration from the web itself: first-run wizard (Home Assistant and
energy) and choosing which smart-home devices to show.

It does the same thing CONFIGURE_SMART_HOME.bat and CONFIGURE_ENERGY.bat did,
but with screens instead of questions in a console. The Home Assistant key
is never sent back to the web page.
"""

import json
import threading
import time
from pathlib import Path

from brain.core.config import Config
from brain.i18n import t
from brain.integrations.home_assistant import (
    HomeAssistant,
    HomeAssistantError,
    find_home_assistant,
    save_config,
    read_config,
    normalize_url,
)
from brain.integrations import tuya_local
from brain.integrations.tuya_local import TuyaLocalError
from brain.modules.energy import (
    ROLE_NAMES,
    ROLES,
    RealtimeEnergy,
    _to_watts,
    _is_power,
    describe,
    detect_sensors,
    save_energy_sensors,
    read_energy_sensors,
)

# Routes only served from the computer itself (they touch the Home Assistant key).
LOCAL_ONLY = (
    "/api/config/state",
    "/api/config/ha/search",
    "/api/config/ha/save",
    "/api/config/energy",
    "/api/config/energy/save",
    "/api/config/skip",
    "/api/config/tuya/qr",
    "/api/config/tuya/poll",
    "/api/config/tuya/unlink",
)

GET_ROUTES = ("/api/config/state", "/api/config/energy", "/api/config/devices")
POST_ROUTES = (
    "/api/config/ha/search",
    "/api/config/ha/save",
    "/api/config/energy/save",
    "/api/config/skip",
    "/api/config/devices/save",
    "/api/config/tuya/qr",
    "/api/config/tuya/poll",
    "/api/config/tuya/unlink",
)

DOMAIN_NAMES = (
    ("light", "lights"),
    ("switch", "plugs and switches"),
    ("cover", "blinds and curtains"),
    ("climate", "thermostats"),
    ("scene", "scenes"),
    ("media_player", "players"),
)

_tuya_sync_lock = threading.Lock()
_tuya_sync_generation = 0
_tuya_device_sync = {"running": False, "error": "", "devices": 0}


def _file() -> Path:
    return Path(Config.DATA) / "assistant.json"


def assistant_seen() -> bool:
    try:
        return bool(json.loads(_file().read_text(encoding="utf-8")).get("seen"))
    except (OSError, ValueError, AttributeError):
        return False


def mark_assistant_seen(seen=True) -> None:
    _file().parent.mkdir(parents=True, exist_ok=True)
    _file().write_text(json.dumps({"seen": bool(seen)}), encoding="utf-8")


def saved_sensors() -> dict:
    return {role: read_energy_sensors().get(role, "") for role in ROLES}


def config_state() -> dict:
    url, token = read_config()
    connected = bool(url and token)
    energy = read_energy_sensors()
    tuya_connected = tuya_local.linked()
    with _tuya_sync_lock:
        tuya_sync = dict(_tuya_device_sync)

    return {
        "ha": {"configured": connected, "url": url, "token_saved": bool(token)},
        "tuya": {
            "available": tuya_local.available(),
            "configured": tuya_connected,
            "username": tuya_local.read_account().get("username", "") if tuya_connected else "",
            "devices": len(tuya_local.read_devices()) if tuya_connected else 0,
            "syncing": bool(tuya_sync["running"]),
            "sync_error": tuya_sync["error"],
        },
        "energy": {"configured": any(energy.get(role) for role in ROLES), "sensors": saved_sensors()},
        "assistant_seen": assistant_seen(),
        # The wizard only appears the first time, while nothing is configured yet.
        "first_time": not connected and not tuya_connected and not assistant_seen(),
    }


def find_ha() -> dict:
    return {"found": find_home_assistant()}


# In-memory only: the pending QR token is not worth persisting across a
# restart (the user would have to restart the link anyway), and it is
# only ever needed between "generate QR" and "poll" on the same machine.
_pending_qr = {}
_tuya_poll_lock = threading.Lock()


def tuya_qr(data) -> dict:
    """Ask Tuya for a QR login token for the given account User Code."""

    if not tuya_local.available():
        raise ValueError(t("This BRAIN installation does not have the Tuya/Smart Life feature installed."))

    if not _tuya_poll_lock.acquire(blocking=False):
        raise ValueError(t("Tuya is finishing the previous login attempt. Wait a moment and try again."))

    try:
        result = tuya_local.request_qr(data.get("user_code"))
        _pending_qr["token"] = result["token"]
        _pending_qr["user_code"] = result["user_code"]
        _pending_qr["started"] = time.time()
        return {"qr_svg": result["qr_svg"]}
    finally:
        _tuya_poll_lock.release()


def _fetch_tuya_devices(account, generation):
    """Fetch Tuya devices off the QR HTTP request, then publish the result."""

    try:
        devices = tuya_local.fetch_linked_devices(account)
        with _tuya_sync_lock:
            if generation != _tuya_sync_generation or not tuya_local.linked():
                return
            tuya_local.save_devices(devices)
            _tuya_device_sync.update(running=False, error="", devices=len(devices))
    except Exception as error:
        with _tuya_sync_lock:
            if generation != _tuya_sync_generation:
                return
            _tuya_device_sync.update(running=False, error=str(error), devices=len(tuya_local.read_devices()))


def _start_tuya_device_sync(account):
    global _tuya_sync_generation

    with _tuya_sync_lock:
        _tuya_sync_generation += 1
        generation = _tuya_sync_generation
        _tuya_device_sync.update(running=True, error="", devices=len(tuya_local.read_devices()))

    threading.Thread(
        target=_fetch_tuya_devices,
        args=(account, generation),
        name="brain-tuya-device-sync",
        daemon=True,
    ).start()


def tuya_poll() -> dict:
    """Check QR login without overlapping polls or blocking on device retrieval."""

    # The browser polls every few seconds and each HTTP request has its own
    # server thread. A slow Tuya response must never let a second request
    # consume the same QR token concurrently.
    if not _tuya_poll_lock.acquire(blocking=False):
        return {"done": False, "busy": True}

    try:
        if not _pending_qr:
            raise ValueError(t("Generate a QR code first."))

        if time.time() - _pending_qr.get("started", 0) > tuya_local.QR_TIMEOUT_SECONDS:
            _pending_qr.clear()
            return {"expired": True}

        result = tuya_local.poll_qr(_pending_qr["token"], _pending_qr["user_code"])

        if not result["done"]:
            return {
                "done": False,
                "code": result.get("code"),
                "message": result.get("message", ""),
            }

        user_code = _pending_qr["user_code"]
        account = tuya_local.save_linked_account(user_code, result["info"])
        _pending_qr.clear()

        # QR confirmation is complete as soon as the account credentials are
        # safely saved. Fetching homes and per-device metadata can take much
        # longer, so do it in a worker and let the browser show progress.
        _start_tuya_device_sync(account)
        return {
            "done": True,
            "username": account.get("username", ""),
            "devices": len(tuya_local.read_devices()),
            "discovering": True,
        }
    finally:
        _tuya_poll_lock.release()


def tuya_unlink() -> dict:
    global _tuya_sync_generation

    with _tuya_poll_lock:
        with _tuya_sync_lock:
            _tuya_sync_generation += 1
            _tuya_device_sync.update(running=False, error="", devices=0)
        tuya_local.unlink()
        _pending_qr.clear()

    return {"ok": True}


def save_ha(url, token) -> dict:
    """Tests the connection and, if it works, saves the address and the key."""

    url = normalize_url(url)

    if not url:
        raise ValueError(t("Type the Home Assistant address (for example 192.168.1.50:8123)."))

    token = (token or "").strip() or read_config()[1]

    if not token:
        raise ValueError(t("Paste the Home Assistant access key (token)."))

    client = HomeAssistant(url, token, timeout=10)
    client.check()
    states = client.states()
    save_config(url, token)

    accounts = {}

    for state in states:
        domain = state.get("entity_id", "").split(".", 1)[0]
        accounts[domain] = accounts.get(domain, 0) + 1

    return {
        "ok": True,
        "url": url,
        "summary": [{"kind": t(name), "total": accounts[domain]} for domain, name in DOMAIN_NAMES if accounts.get(domain)],
        "energy_detected": bool(detect_sensors(states)["production"]),
    }


def _powers(states) -> list:
    items = [
        {
            "entity": e["entity_id"],
            "name": (e.get("attributes") or {}).get("friendly_name", e["entity_id"]),
            "value_w": round(_to_watts(e)),
        }
        for e in states
        if _is_power(e) and _to_watts(e) is not None
    ]

    return sorted(items, key=lambda p: p["name"].lower())


def energy_candidates() -> dict:
    ha = HomeAssistant()

    if not ha.configured:
        raise HomeAssistantError(t("First connect Home Assistant."))

    states = ha.states()
    candidates = detect_sensors(states)
    chosen = saved_sensors()

    return {
        "roles": [
            {"role": role, "name": ROLE_NAMES[role], "candidates": candidates[role], "chosen": chosen.get(role, "")}
            for role in ROLES
        ],
        "powers": _powers(states),
        "grid_inverted": bool(read_energy_sensors().get("grid_inverted")),
    }


def save_energy(data) -> dict:
    ha = HomeAssistant()

    if not ha.configured:
        raise HomeAssistantError(t("First connect Home Assistant."))

    states = {e.get("entity_id"): e for e in ha.states()}
    chosen = {}

    for role in ROLES:
        entity = str(data.get(role) or "").strip()

        if not entity:
            continue

        state = states.get(entity)

        if state is None:
            raise ValueError(t("Home Assistant does not have the sensor {0}.", entity))

        if role != "battery_pct" and (not _is_power(state) or _to_watts(state) is None):
            raise ValueError(t("{0} is not a power sensor (W or kW).", entity))

        chosen[role] = entity

    if not chosen:
        raise ValueError(t("Choose at least one sensor."))

    # The sign of the grid sensor depends on the device: it is worked out from what the user sees now.
    now = str(data.get("grid_now") or "").strip().lower()

    if chosen.get("grid") and now in ("buying", "selling"):
        current = _to_watts(states[chosen["grid"]])

        if current is not None and abs(current) > 50:
            if (now == "buying" and current < 0) or (now == "selling" and current > 0):
                chosen["grid_inverted"] = True
    elif data.get("grid_inverted") and chosen.get("grid"):
        chosen["grid_inverted"] = True

    save_energy_sensors(chosen)

    return {"ok": True, "reading": describe(RealtimeEnergy().read())}


def devices(brain) -> dict:
    smart_home = brain.modules.get("smart_home")

    if smart_home is None or not smart_home.connected():
        return {"connected": False, "groups": [], "total": 0, "hidden": 0}

    return {"connected": True, **smart_home.configurable_devices()}


def save_devices(brain, data) -> dict:
    smart_home = brain.modules.get("smart_home")

    if smart_home is None:
        raise ValueError(t("Smart home is not available."))

    hidden = data.get("hidden")

    if not isinstance(hidden, list):
        raise ValueError(t("The list of hidden devices is missing."))

    saved = smart_home.save_hidden(hidden)

    return {"ok": True, "hidden": len(saved)}


def handle(brain, method, path, data, local):
    """
    Serves a configuration route. Returns (code, response), or None if
    the route does not belong to this module.
    """

    if path not in (GET_ROUTES if method == "GET" else POST_ROUTES):
        return None

    if path in LOCAL_ONLY and not local:
        return 403, {"error": t("This can only be configured from the home computer.")}

    try:
        if path == "/api/config/state":
            return 200, config_state()

        if path == "/api/config/ha/search":
            return 200, find_ha()

        if path == "/api/config/ha/save":
            return 200, save_ha(data.get("url"), data.get("token"))

        if path == "/api/config/energy" and method == "GET":
            return 200, energy_candidates()

        if path == "/api/config/energy/save":
            return 200, save_energy(data)

        if path == "/api/config/skip":
            mark_assistant_seen(True)

            return 200, {"ok": True}

        if path == "/api/config/devices":
            return 200, devices(brain)

        if path == "/api/config/devices/save":
            return 200, save_devices(brain, data)

        if path == "/api/config/tuya/qr":
            return 200, tuya_qr(data)

        if path == "/api/config/tuya/poll":
            return 200, tuya_poll()

        if path == "/api/config/tuya/unlink":
            return 200, tuya_unlink()

    except (HomeAssistantError, TuyaLocalError) as error:
        return 502, {"error": str(error)}

    except ValueError as error:
        return 400, {"error": str(error)}

    return None
