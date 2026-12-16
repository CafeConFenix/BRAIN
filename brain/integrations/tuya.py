"""Small standard-library client for Tuya Cloud Development.

The user links their Smart Life app account to a Tuya cloud project and enters
that project's Access ID and Access Secret in BRAIN. Secrets stay in BRAIN's
data directory and are never passed to the language model.
"""

import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from urllib import error, parse, request

from brain.core.config import Config
from brain.integrations.home_assistant import HomeAssistantError


class TuyaError(HomeAssistantError):
    """Tuya connection or device error shown safely in BRAIN."""


REGIONS = {
    "eu": "https://openapi.tuyaeu.com",
    "us": "https://openapi.tuyaus.com",
    "cn": "https://openapi.tuyacn.com",
    "in": "https://openapi.tuyain.com",
}


def _file():
    return Path(Config.DATA) / "smart_home" / "tuya.json"


def read_config():
    try:
        value = json.loads(_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        value = {}
    if not isinstance(value, dict):
        value = {}
    return {
        "access_id": str(value.get("access_id", "")).strip(),
        "access_secret": str(value.get("access_secret", "")).strip(),
        "region": str(value.get("region", "eu")).strip().lower(),
    }


def save_config(access_id, access_secret, region="eu"):
    access_id, access_secret = str(access_id or "").strip(), str(access_secret or "").strip()
    region = str(region or "eu").strip().lower()
    if not access_id or not access_secret:
        raise ValueError("Enter the Tuya Access ID and Access Secret.")
    if region not in REGIONS:
        raise ValueError("Choose a supported Tuya region.")
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"access_id": access_id, "access_secret": access_secret, "region": region}, indent=2), encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class TuyaCloud:
    """Tuya Cloud API client using Tuya's HMAC-SHA256 request signing."""

    def __init__(self, config=None, timeout=12):
        self.config = config or read_config()
        self.access_id = self.config["access_id"]
        self.access_secret = self.config["access_secret"]
        self.region = self.config["region"]
        self.base_url = REGIONS.get(self.region, "")
        self.timeout = timeout
        self._opener = request.build_opener(request.ProxyHandler({}))
        self._token = ""
        self._token_expires = 0
        self._uid = ""

    @property
    def configured(self):
        return bool(self.access_id and self.access_secret and self.base_url)

    def _call(self, method, path, body=None, token=""):
        if not self.configured:
            raise TuyaError("Tuya is not configured.")
        payload = b"" if body is None else json.dumps(body, separators=(",", ":")).encode("utf-8")
        timestamp = str(int(time.time() * 1000))
        nonce = secrets.token_hex(16)
        content_hash = hashlib.sha256(payload).hexdigest()
        string_to_sign = method.upper() + "\n" + content_hash + "\n\n" + path
        sign_input = self.access_id + (token or "") + timestamp + nonce + string_to_sign
        signature = hmac.new(self.access_secret.encode(), sign_input.encode(), hashlib.sha256).hexdigest().upper()
        headers = {
            "client_id": self.access_id,
            "sign": signature,
            "sign_method": "HMAC-SHA256",
            "t": timestamp,
            "nonce": nonce,
            "Content-Type": "application/json",
        }
        if token:
            headers["access_token"] = token
        req = request.Request(self.base_url + path, data=payload if body is not None else None, headers=headers, method=method.upper())
        try:
            with self._opener.open(req, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:240]
            raise TuyaError("Tuya returned HTTP {0}: {1}".format(exc.code, detail)) from exc
        except (error.URLError, OSError, TimeoutError) as exc:
            raise TuyaError("Could not connect to Tuya Cloud: {0}".format(getattr(exc, "reason", exc))) from exc
        except (ValueError, UnicodeError) as exc:
            raise TuyaError("Tuya returned an unreadable response.") from exc
        if not result.get("success"):
            code = result.get("code", "?")
            message = result.get("msg", "request failed")
            raise TuyaError("Tuya error {0}: {1}".format(code, message))
        return result.get("result")

    def _access_token(self):
        if self._token and time.time() < self._token_expires - 60:
            return self._token
        result = self._call("GET", "/v1.0/token?grant_type=1") or {}
        self._token = str(result.get("access_token", ""))
        self._token_expires = time.time() + int(result.get("expire_time", 3600))
        self._uid = str(result.get("uid", ""))
        if not self._token:
            raise TuyaError("Tuya did not return an access token. Check the project credentials and region.")
        return self._token

    def _api(self, method, path, body=None):
        token = self._access_token()
        return self._call(method, path, body, token)

    def devices(self):
        """Return the linked Smart Life devices across all homes."""
        if not self._uid:
            self._access_token()
        homes = self._api("GET", "/v1.0/users/{0}/homes".format(parse.quote(self._uid, safe=""))) or []
        if isinstance(homes, dict):
            homes = homes.get("list", [])
        found = []
        for home in homes:
            home_id = home.get("home_id", home.get("id"))
            if home_id is None:
                continue
            data = self._api("GET", "/v1.0/homes/{0}/devices".format(parse.quote(str(home_id), safe=""))) or []
            found.extend(data.get("list", []) if isinstance(data, dict) else data)
        return found

    def check(self):
        return self.devices()

    def command(self, device_id, commands):
        path = "/v1.0/iot-03/devices/{0}/commands".format(parse.quote(str(device_id), safe=""))
        result = self._api("POST", path, {"commands": commands})
        if result is False:
            raise TuyaError("Tuya did not accept the device command.")
        return result

