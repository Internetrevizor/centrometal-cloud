"""PelTec and PelTec-lambda of the first generation, as three days of a PelTec-lambda 36 (v2.87_30L) showed it."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerDeviceCollection import (  # noqa: E402
    WebBoilerDevice,
)
from custom_components.centrometal_cloud.sensors.WebBoilerGenericSensor import WebBoilerGenericSensor  # noqa: E402


def _entities(device_type: str = "peltec", **parameters) -> dict:
    device = WebBoilerDevice("user@example.com")
    device.update({"id": 1001, "serial": "SN000001", "type": device_type, "product": "PelTec-lambda"})
    device["__client"] = SimpleNamespace(has_fresh_data=lambda: True)
    device["__system"] = SimpleNamespace()
    for name, value in parameters.items():
        device.create_parameter(name, value)
    return {e._param_name: e for e in WebBoilerGenericSensor.create_conf_entities(SimpleNamespace(), device)}


def test_the_grate_and_the_valve_are_named_after_what_they_do() -> None:
    created = _entities(B_REO="0", B_REC="0", B_bup="1", B_MPO=1, B_MPC=0, B_Out1="a2")
    assert created["B_REO"].name == "Burner Grate Opening"
    assert created["B_REC"].name == "Burner Grate Closing"
    assert created["B_bup"].name == "Burner Grate At Rest"
    assert created["B_MPO"].name == "Mixing Valve Opening"
    assert created["B_MPC"].name == "Mixing Valve Closing"
    assert created["B_Out1"].name == "Output Bitmask"
    # The states are the ones these entities had.
    assert (created["B_REO"].native_value, created["B_REC"].native_value) == ("Off", "No")
    assert created["B_bup"].native_value == "Yes"
    assert created["B_MPO"].native_value == 1


def test_the_names_are_the_first_peltecs_only() -> None:
    compact = _entities("compact", B_REO="0", B_bup="1", B_MPO="0")
    assert compact["B_REO"].name == "DHW Recirculation Pump"
    assert compact["B_bup"].name == "Buffer Tank Heat Request"
    assert compact["B_MPO"].name == "Output Maximum Power"


def test_the_output_mask_is_shown_as_it_is_sent() -> None:
    for sent in ("a2", "100a", "22", "0"):
        assert _entities(B_Out1=sent)["B_Out1"].native_value == sent


def test_the_mixing_valve_position_is_a_percentage() -> None:
    valve = _entities(B_misP=47.9)["B_misP"]
    assert valve.native_value == 47.9
    assert valve.native_unit_of_measurement == "%"
    assert valve.suggested_display_precision == 1
    # 200.1 for forty seconds at each start from OFF.
    assert _entities(B_misP=200.1)["B_misP"].native_value is None
    assert _entities(B_misP="0")["B_misP"].native_value == 0.0


def test_a_fuel_level_of_zero_without_the_option_is_not_an_empty_tank() -> None:
    assert _entities(B_razP="0", B_addConf="0")["B_razP"].available is False
    assert _entities(B_razP="0")["B_razP"].available is False
    # With the option, or with any reading, the value is shown.
    assert _entities(B_razP="0", B_addConf="8")["B_razP"].available is True
    assert _entities(B_razP="35", B_addConf="0")["B_razP"].available is True
