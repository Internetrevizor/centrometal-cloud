"""The boiler switch waits for the boiler to report that it took the command.

The portal accepts a command for a boiler it cannot reach. On a PelTec-lambda with a weak WiFi signal the switch was
pressed seven times in an hour: each press was accepted, nothing happened, and no error was shown.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from homeassistant.exceptions import HomeAssistantError  # noqa: E402

from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerDeviceCollection import (  # noqa: E402
    WebBoilerDevice,
)
from custom_components.centrometal_cloud.switches import WebBoilerPowerSwitch as switch_module  # noqa: E402
from custom_components.centrometal_cloud.switches.WebBoilerPowerSwitch import WebBoilerPowerSwitch  # noqa: E402


class _Client:
    """Accepts every command; `reports` is what the boiler says afterwards, and how long it takes."""

    def __init__(self, device: WebBoilerDevice, reports: str | None, after: float = 0.0) -> None:
        self.device, self.reports, self.after = device, reports, after
        self.sent: list[bool] = []

    async def turn(self, _serial, on):
        self.sent.append(on)
        if self.reports is not None:
            asyncio.get_running_loop().call_later(self.after, lambda: asyncio.ensure_future(self._report()))
        return True

    async def _report(self):
        await self.device.update_parameter("B_CMD", self.reports)

    async def refresh(self):
        await asyncio.sleep(0)
        return True

    def has_fresh_data(self):
        return True


def _switch(reports: str | None, after: float = 0.0, **parameters) -> tuple[WebBoilerPowerSwitch, _Client]:
    device = WebBoilerDevice("user@example.com")
    device.update({"id": 1001, "serial": "SN000001", "type": "peltec", "product": "PelTec-lambda"})
    for name, value in {"B_CMD": "0", "B_STATE": "OFF", **parameters}.items():
        device.create_parameter(name, value)
    client = _Client(device, reports, after)
    device["__client"], device["__system"] = client, SimpleNamespace()
    switch = WebBoilerPowerSwitch(None, device)
    switch.async_write_ha_state = lambda: None
    for name in ("B_CMD", "B_STATE"):
        device.get_parameter(name).set_update_callback(switch.update_callback, "switch")
    return switch, client


@pytest.fixture(autouse=True)
def _short_wait(monkeypatch):
    monkeypatch.setattr(switch_module, "CONFIRM_SECONDS", 0.2)


def test_a_command_the_boiler_confirms_at_once() -> None:
    switch, client = _switch(reports="1")
    asyncio.run(switch.async_turn_on())
    assert client.sent == [True]
    assert switch.is_on is True


def test_a_command_the_boiler_confirms_a_moment_later() -> None:
    switch, _client = _switch(reports="1", after=0.05)
    asyncio.run(switch.async_turn_on())
    assert switch.is_on is True


def test_a_command_the_boiler_never_confirms_is_reported() -> None:
    switch, client = _switch(reports=None)

    async def runner() -> None:
        with pytest.raises(HomeAssistantError, match="has not confirmed"):
            await switch.async_turn_on()
        assert client.sent == [True]
        assert switch.is_on is False
        # The next command starts its own wait.
        client.reports = "1"
        await switch.async_turn_on()
        assert switch.is_on is True

    asyncio.run(runner())


def test_a_boiler_whose_state_cannot_be_read_is_not_waited_for() -> None:
    switch, client = _switch(reports=None, B_CMD="?", B_STATE="S7-3")
    assert switch.is_on is None
    asyncio.run(switch.async_turn_on())
    assert client.sent == [True]
