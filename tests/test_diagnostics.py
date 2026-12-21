"""The diagnostics download: what a user attaches to an issue."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerClient import WebBoilerClient  # noqa: E402
from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerDeviceCollection import (  # noqa: E402
    WebBoilerDevice,
    WebBoilerDeviceCollection,
)
from custom_components.centrometal_cloud.diagnostics import async_get_config_entry_diagnostics  # noqa: E402


def _entry() -> SimpleNamespace:
    client = WebBoilerClient(hass=None)
    client.data = WebBoilerDeviceCollection("user@example.com")
    device = WebBoilerDevice("user@example.com")
    device.update({"id": 1001, "serial": "SN000001", "type": "peltec2", "product": "PelTec II Lambda"})
    device["city"] = "Example City"
    device.create_parameter("B_Tk1", "65.3")
    device.create_parameter("_token", "secret")
    client.data["SN000001"] = device
    return SimpleNamespace(
        data={"email": "user@example.com", "password": "secret", "prefix": ""},
        options={"refresh_interval": 120},
        runtime_data=SimpleNamespace(client=client),
    )


def test_diagnostics_carry_the_options_and_no_personal_data() -> None:
    result = asyncio.run(async_get_config_entry_diagnostics(None, _entry()))
    assert result["options"] == {"refresh_interval": 120}
    text = repr(result)
    for private in ("user@example.com", "secret", "SN000001", "Example City", "_token"):
        assert private not in text
    [device] = result["devices"].values()
    assert device["parameters"]["B_Tk1"]["value"] == "65.3"
