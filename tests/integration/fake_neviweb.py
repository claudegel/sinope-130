"""Fake Neviweb server."""

from __future__ import annotations

from http.cookies import SimpleCookie
from typing import Any, Self
from urllib.parse import parse_qs, urlparse

LIGHT_ATTRIBUTES: dict[str, Any] = {
    "onOff": "on",
    "lockKeypad": "unlocked",
    "powerTimer": 0,
    "statusLedOnIntensity": 50,
    "statusLedOffIntensity": 20,
    "statusLedOnColor": {"red": 0, "green": 255, "blue": 0},
    "statusLedOffColor": {"red": 255, "green": 0, "blue": 0},
    "rssi": -60,
    "loadWattOutput1": {"status": "off", "value": 100},
    "errorCodeSet1": {"raw": 0},
}


def light(device_id: int, name: str) -> dict[str, Any]:
    """Return a SW2500ZB light switch."""
    return {
        "id": device_id,
        "name": name,
        "identifier": f"identifier-{device_id}",
        "family": "2121",
        "sku": "SW2500ZB",
        "signature": {
            "model": 2121,
            "modelCfg": 0,
            "hardRev": 1,
            "softVersion": {"major": 1, "middle": 2, "minor": 3},
            "protocol": "zigbee",
        },
    }


class FakeResponse:
    """Response usable with `async with`."""

    def __init__(self, data: Any, status: int = 200) -> None:
        self._data = data
        self.status = status
        self.cookies: SimpleCookie = SimpleCookie()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def json(self) -> Any:
        return self._data


class FakeNeviweb:
    """Neviweb accounts, and the answers to the requests made for them."""

    def __init__(self) -> None:
        self.accounts: dict[str, dict[str, Any]] = {}
        self.login_status = 200
        self.login_error: str | None = None

    def add_account(self, username: str, account_id: int, devices: list[dict[str, Any]]) -> None:
        """Add an account with one location."""
        self.accounts[username] = {"id": account_id, "devices": devices}

    def post(self, url: str, *, json: dict[str, Any], **kwargs: Any) -> FakeResponse:
        """Answer a login request."""
        assert urlparse(url).path == "/api/login"
        if self.login_status != 200:
            return FakeResponse({}, self.login_status)
        if self.login_error:
            return FakeResponse({"error": {"code": self.login_error, "data": {}}})
        account_id = self.accounts[json["username"]]["id"]
        return FakeResponse({"user": {}, "session": "session", "account": {"id": account_id}})

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        """Answer a data request."""
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        if parsed.path == "/api/locations":
            account_id = int(query["account$id"][0])
            return FakeResponse([{"id": account_id * 10, "name": "Home", "mode": "home", "postalCode": "H0H 0H0"}])

        if parsed.path == "/api/devices":
            location_id = int(query["location$id"][0])
            account = next(a for a in self.accounts.values() if a["id"] * 10 == location_id)
            return FakeResponse([{k: v for k, v in d.items() if k != "signature"} for d in account["devices"]])

        device_id = int(parsed.path.split("/")[3])
        device = next(d for a in self.accounts.values() for d in a["devices"] if d["id"] == device_id)

        if parsed.path.endswith("/attribute"):
            values = {**LIGHT_ATTRIBUTES, "signature": device["signature"]}
            return FakeResponse({name: values[name] for name in query["attributes"][0].split(",")})

        return FakeResponse({"history": []})


class FakeSession:
    """Replace aiohttp.ClientSession."""

    def __init__(self, neviweb: FakeNeviweb) -> None:
        self.post = neviweb.post
        self.get = neviweb.get
        self.closed = False

    async def close(self) -> None:
        """Close the session."""
        self.closed = True
