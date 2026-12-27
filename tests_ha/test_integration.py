"""The integration running in a real Home Assistant against the fake cloud."""

from __future__ import annotations

import copy

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry, mock_restore_cache_with_extra_data

from .conftest import DOMAIN
from .fake_centrometal import BIOTEC_L, BIOTEC_PLUS, EMAIL, PELET_SET, PASSWORD, PELTEC, PELTEC2, wait_until


async def _setup(hass, entry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED


def _entity_id(hass, platform: str, unique_id: str) -> str | None:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, unique_id)


def _state(hass, platform: str, unique_id: str):
    entity_id = _entity_id(hass, platform, unique_id)
    assert entity_id is not None, unique_id
    return hass.states.get(entity_id)


# PelTec II, scheme 43


async def test_peltec2_scheme_43_entities(hass, entry):
    await _setup(hass, entry)

    configuration = _state(hass, "sensor", "PT2SERIAL-B_KONF")
    assert configuration.state == "43. BUF + K1 DHW"
    assert configuration.attributes["P1"] == "DHW Pump (K1)"
    assert configuration.attributes["P2"] == "DHW Recirculation Pump (K1)"

    assert _state(hass, "sensor", "PT2SERIAL-B_STATE").state == "OFF: Switched off"
    assert _state(hass, "sensor", "PT2SERIAL-B_P2").name == "PelTec II Lambda P2 DHW Recirculation Pump (K1)"
    assert _state(hass, "sensor", "PT2SERIAL-K1B_P").name == "PelTec II Lambda DHW Pump (K1)"
    # P1 is the DHW pump K1B_P already reports: no second entity for it.
    assert _entity_id(hass, "sensor", "PT2SERIAL-B_P1") is None
    # The pellet mode button is BioTec-Plus only.
    assert _entity_id(hass, "button", "PT2SERIAL_button_pellet_mode") is None
    # Scheme 43 has a buffer and a DHW tank with its own pump.
    assert _entity_id(hass, "sensor", "PT2SERIAL-B_bup") is not None
    assert _entity_id(hass, "sensor", "PT2SERIAL-B_PTV_PRI") is not None

    assert float(_state(hass, "number", "PT2SERIAL_setting_67").state) == 66
    assert _state(hass, "binary_sensor", "PT2SERIAL_websocket_status").state == "on"


async def test_settings_the_portal_reports_are_not_read_again(hass, entry, website):
    await _setup(hass, entry)
    assert website.settings_reads_from(1001) == []


async def test_realtime_update_reaches_the_boiler_state(hass, entry, broker):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "PT2SERIAL-B_STATE")

    await broker.publish("peltec2", "PT2SERIAL", {"B_STATE": "S4"})
    await wait_until(lambda: hass.states.get(entity_id).state == "S4: Electric heater working after flame appears")


async def test_setting_a_number_sends_the_portal_command(hass, entry, website):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "number", "PT2SERIAL_setting_67")

    await hass.services.async_call("number", "set_value", {"entity_id": entity_id, "value": 70}, blocking=True)
    assert {"cmd-name": "PWR 67", "cmd-value": 70} in website.commands_to(1001)


async def test_expired_session_is_recovered_after_a_failed_command(hass, entry, website):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "number", "PT2SERIAL_setting_67")

    website.session_expired = True
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("number", "set_value", {"entity_id": entity_id, "value": 70}, blocking=True)
    # The failed command logged in again; the next one goes through.
    assert website.session_expired is False
    await hass.services.async_call("number", "set_value", {"entity_id": entity_id, "value": 71}, blocking=True)
    assert {"cmd-name": "PWR 67", "cmd-value": 71} in website.commands_to(1001)


# Slot 71 listed by parameter-list but missing from the status snapshot, as on
# the maintainer's boiler after a Home Assistant restart.
PELTEC2_LATE_SLOT = copy.deepcopy(PELTEC2)
PELTEC2_LATE_SLOT["parameter_list"]["parameters"][0]["list"].append(
    {
        "dbindex": 71,
        "naslov": "Stop buffer tank temperature",
        "tip": "temperatura",
        "user": "rw",
        "showButton": True,
        "sufix": "°C",
    }
)


@pytest.mark.parametrize("boilers", [[PELTEC2_LATE_SLOT]])
async def test_a_setting_missing_from_the_snapshot_is_read_from_the_controller(hass, entry, website):
    await _setup(hass, entry)
    assert website.settings_reads_from(1001) == [{"parameters": {"PRD 71 0": "ALL"}}]


@pytest.mark.parametrize("boilers", [[PELTEC2_LATE_SLOT]])
async def test_a_setting_reported_after_setup_fills_in(hass, entry, broker):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "number", "PT2SERIAL_setting_71")
    assert hass.states.get(entity_id).state == "unavailable"

    await broker.publish("peltec2", "PT2SERIAL", {"PVAL_71_0": "8", "PMIN_71_0": "5", "PMAX_71_0": "20"})
    await wait_until(lambda: hass.states.get(entity_id).state != "unavailable")
    state = hass.states.get(entity_id)
    assert float(state.state) == 8
    assert (state.attributes["min"], state.attributes["max"]) == (5, 20)


@pytest.mark.parametrize("boilers", [[PELTEC2_LATE_SLOT]])
async def test_a_setting_keeps_its_last_value_across_a_restart(hass, entry, broker):
    entity_id = "number.peltec_ii_lambda_stop_buffer_tank_temperature"
    saved = {"value": 8.0, "minimum": 5.0, "maximum": 20.0, "default": 10.0, "timestamp": None}
    mock_restore_cache_with_extra_data(hass, [(State(entity_id, "8.0"), saved)])
    await _setup(hass, entry)
    assert _entity_id(hass, "number", "PT2SERIAL_setting_71") == entity_id

    # The portal has not reported slot 71 in this run: the last known value.
    state = hass.states.get(entity_id)
    assert float(state.state) == 8
    assert state.attributes["Restored"] is True
    assert (state.attributes["min"], state.attributes["max"]) == (5, 20)

    # Reported by the portal: the live value takes over.
    await broker.publish("peltec2", "PT2SERIAL", {"PVAL_71_0": "9", "PMIN_71_0": "5", "PMAX_71_0": "20"})
    await wait_until(lambda: hass.states.get(entity_id).state == "9.0")
    assert "Restored" not in hass.states.get(entity_id).attributes


# Boiler schedule: what a PelTec II Lambda sent when the portal read it.
TABLE_DAYS = {
    224: [33818] + [1440] * 9,
    225: [33008, 480, 1440, 1440, 33818, 1380, 1440, 1440, 1440, 1440],
    226: [32828, 180, 33128, 480, 33488, 840, 33788, 1140, 34028, 1380],
}


def _schedule(selector: int) -> dict[str, str]:
    values = {"PVAL_223_0": str(selector)}
    for slot, day in TABLE_DAYS.items():
        values.update({f"PVAL_{slot}_{index}": str(value) for index, value in enumerate(day * 7)})
    return values


async def test_the_boiler_schedule_is_read_like_the_portal_reads_it(hass, entry, website):
    await _setup(hass, entry)
    assert website.schedule_reads_from(1001) == [
        {"parameters": {"PRD 223": "VAL", "PRD 224": "ALV"}},
        {"parameters": {"PRD 223": "VAL", "PRD 225": "ALV"}},
        {"parameters": {"PRD 223": "VAL", "PRD 226": "ALV"}},
    ]


async def test_the_boiler_schedule_calendar_follows_the_controller(hass, entry, broker):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "calendar", "PT2SERIAL_calendar_boiler_schedule")
    # Nothing reported yet.
    assert hass.states.get(entity_id).state == "unavailable"

    await broker.publish("peltec2", "PT2SERIAL", _schedule(selector=2))
    await wait_until(lambda: hass.states.get(entity_id).state != "unavailable")
    state = hass.states.get(entity_id)
    assert state.attributes["Active table"] == "Table 2"
    assert state.attributes["Table 3"]["Sun"] == "01:00-03:00, 06:00-08:00, 12:00-14:00, 17:00-19:00, 21:00-23:00"

    events = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": entity_id, "start_date_time": "2026-11-23 00:00:00", "end_date_time": "2026-11-24 00:00:00"},
        blocking=True,
        return_response=True,
    )
    found = [(event["start"][11:16], event["end"][11:16]) for event in events[entity_id]["events"]]
    assert found == [("04:00", "08:00"), ("17:30", "23:00")]

    # Off: the tables stay in the attributes, the calendar has no events.
    await broker.publish("peltec2", "PT2SERIAL", {"PVAL_223_0": "0"})
    await wait_until(lambda: hass.states.get(entity_id).attributes["Active table"] == "Off")
    assert hass.states.get(entity_id).state == "off"


async def test_broker_restart_marks_the_connection_lost(hass, entry, broker):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "binary_sensor", "PT2SERIAL_websocket_status")

    await broker.drop_connections()
    await wait_until(lambda: hass.states.get(entity_id).state == "off")


# BioTec-Plus


@pytest.mark.parametrize("boilers", [[BIOTEC_PLUS]])
async def test_biotec_plus_tank_values_fill_in_when_reported(hass, entry, broker):
    await _setup(hass, entry)
    tank = _entity_id(hass, "sensor", "BIOSERIAL-B_razina")
    fuel = _entity_id(hass, "sensor", "BIOSERIAL-B_razP")
    # Not reported yet: present, but unavailable.
    assert hass.states.get(tank).state == "unavailable"
    assert hass.states.get(fuel).state == "unavailable"

    await broker.publish("biopl", "BIOSERIAL", {"B_razina": "2", "B_razP": "45"})
    await wait_until(lambda: hass.states.get(tank).state == "Full")
    await wait_until(lambda: hass.states.get(fuel).state not in ("unavailable", "unknown"))
    assert float(hass.states.get(fuel).state) == 45


@pytest.mark.parametrize("boilers", [[BIOTEC_PLUS]])
async def test_pellet_mode_button_sends_the_command(hass, entry, website):
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "button", "BIOSERIAL_button_pellet_mode")
    assert hass.states.get(entity_id).name == "BioTec-Plus Pellet Mode"

    await hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=True)
    assert {"cmd-name": "SCCMD", "cmd-value": 1} in website.commands_to(4242)


# BioTec-L


@pytest.mark.parametrize("boilers", [[BIOTEC_L]])
async def test_biotec_l_boiler_state_and_missing_sensors(hass, entry, broker):
    await _setup(hass, entry)
    state_id = _entity_id(hass, "sensor", "BTLSERIAL-B_STATE")
    assert state_id == "sensor.biotec_l_boiler_state"
    assert hass.states.get(state_id).state == "OFF: Switched off"
    assert hass.states.get(_entity_id(hass, "sensor", "BTLSERIAL-B_Tptv1")).state == "unknown"
    assert float(hass.states.get(_entity_id(hass, "sensor", "BTLSERIAL-B_Tk1")).state) == 13.7
    warning = er.async_get(hass).async_get(_entity_id(hass, "sensor", "BTLSERIAL-W11"))
    assert warning.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    assert warning.original_name == "W11 Out of fuel"

    await broker.publish("biotec", "BTLSERIAL", {"B_STATE": "GLW2"})
    await wait_until(lambda: hass.states.get(state_id).state == "GLW2: Keeping the glow")


@pytest.mark.parametrize("boilers", [[BIOTEC_L]])
async def test_biotec_l_boiler_state_comes_out_of_the_old_hidden_entity(hass, entry):
    """Up to 1.1.0 the stage was a disabled, hidden "B_STATE" sensor with the same unique ID."""
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "BTLSERIAL-B_STATE",
        config_entry=entry,
        suggested_object_id="biotec_l_b_state",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
        hidden_by=er.RegistryEntryHider.INTEGRATION,
    )
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "BTLSERIAL-B_STATE")
    assert entity_id == "sensor.biotec_l_boiler_state"
    assert registry.async_get(entity_id).disabled_by is None
    assert registry.async_get(entity_id).hidden_by is None
    assert hass.states.get(entity_id).state == "OFF: Switched off"


@pytest.mark.parametrize("boilers", [[BIOTEC_L]])
async def test_biotec_l_boiler_state_the_user_enabled_keeps_its_entity_id(hass, entry):
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "BTLSERIAL-B_STATE",
        config_entry=entry,
        suggested_object_id="biotec_l_b_state",
        hidden_by=er.RegistryEntryHider.INTEGRATION,
    )
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "BTLSERIAL-B_STATE")
    assert entity_id == "sensor.biotec_l_b_state"
    assert registry.async_get(entity_id).hidden_by is None
    assert hass.states.get(entity_id).state == "OFF: Switched off"


@pytest.mark.parametrize("boilers", [[BIOTEC_L]])
async def test_biotec_l_return_temperature_keeps_its_entity_id(hass, entry):
    """Named "Mixer Temperature" up to 1.2.0: the name changes, the entity ID does not."""
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor", DOMAIN, "BTLSERIAL-B_Tpov1", config_entry=entry, suggested_object_id="biotec_l_mixer_temperature"
    )
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "BTLSERIAL-B_Tpov1")
    assert entity_id == "sensor.biotec_l_mixer_temperature"
    assert hass.states.get(entity_id).name == "BioTec-L Return Temperature"
    assert hass.states.get(entity_id).state == "unknown"


# Cm Pelet-set


@pytest.mark.parametrize("boilers", [[PELET_SET]])
async def test_pelet_set_boiler_state_setup_and_missing_sensors(hass, entry, broker):
    await _setup(hass, entry)
    state_id = _entity_id(hass, "sensor", "PSSERIAL-B_STATE")
    assert state_id == "sensor.cm_pelet_set_boiler_state"
    assert hass.states.get(state_id).state == "S7-3: Standby, waiting for start conditions"
    setup = hass.states.get(_entity_id(hass, "sensor", "PSSERIAL-B_KONF_STR"))
    assert setup.state == "A.7.2"
    assert setup.attributes["Boiler connection"] == "Accumulation tank via 3-way thermostatic valve"
    assert hass.states.get(_entity_id(hass, "sensor", "PSSERIAL-B_Tak2")).state == "unknown"

    await broker.publish("cmpelet", "PSSERIAL", {"B_STATE": "M-1"})
    await wait_until(lambda: hass.states.get(state_id).state == "Unknown (M-1)")


# Names


async def test_the_device_carries_the_product_and_the_entities_their_own_part(hass, entry):
    """Home Assistant 2026.10+ puts the device name in front of every entity name: the product is in the device name
    only, and a new install gets the entity_ids it got before 2026.10."""
    from homeassistant.helpers import device_registry as dr

    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "PT2SERIAL-B_P2")
    assert entity_id == "sensor.peltec_ii_lambda_p2_dhw_recirculation_pump_k1"
    assert hass.states.get(entity_id).name == "PelTec II Lambda P2 DHW Recirculation Pump (K1)"
    device_id = er.async_get(hass).async_get(entity_id).device_id
    assert dr.async_get(hass).async_get(device_id).name == "PelTec II Lambda"


async def test_options_flow_saves_the_timing(hass, entry):
    await _setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"refresh_interval": 300, "retry_base_interval": 60, "retry_max_interval": 1800}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["refresh_interval"] == 300
    assert entry.state is ConfigEntryState.LOADED


# Setup paths


async def test_wrong_password_asks_for_reauthentication(hass, cloud):
    entry = MockConfigEntry(domain=DOMAIN, unique_id=EMAIL, data={"email": EMAIL, "password": "wrong", "prefix": ""})
    entry.add_to_hass(hass)

    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    flows = hass.config_entries.flow.async_progress()
    assert any(flow["context"]["source"] == "reauth" for flow in flows)


async def test_portal_outage_retries_later(hass, entry, website):
    website.down = True
    assert not await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_config_flow_creates_the_entry(hass, cloud):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"email": EMAIL, "password": PASSWORD, "prefix": ""}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"].startswith("PelTec II Lambda")
    await hass.async_block_till_done()

    entry = hass.config_entries.async_entries(DOMAIN)[0]
    assert entry.state is ConfigEntryState.LOADED
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


# PelTec (first generation)


@pytest.mark.parametrize("boilers", [[PELTEC]])
async def test_peltec_boiler_state_and_missing_sensors(hass, entry, broker):
    await _setup(hass, entry)
    state_id = _entity_id(hass, "sensor", "PTSERIAL-B_STATE")
    assert state_id == "sensor.peltec_lambda_boiler_state"
    assert hass.states.get(state_id).state == "OFF: Switched off"
    assert hass.states.get(_entity_id(hass, "sensor", "PTSERIAL-B_Tva1")).state == "unknown"
    assert float(hass.states.get(_entity_id(hass, "sensor", "PTSERIAL-B_Tk1")).state) == 16.3

    await broker.publish("peltec", "PTSERIAL", {"B_STATE": "D6"})
    await wait_until(lambda: hass.states.get(state_id).state == "D6: Power D6 (max)")
    assert hass.states.get(state_id).attributes["Power level"] == 6


@pytest.mark.parametrize("boilers", [[PELTEC]])
async def test_peltec_boiler_state_comes_out_of_the_old_hidden_entity(hass, entry):
    """Up to 1.3.4 the stage was a disabled, hidden "B_STATE" sensor with the same unique ID."""
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "PTSERIAL-B_STATE",
        config_entry=entry,
        suggested_object_id="peltec_lambda_b_state",
        disabled_by=er.RegistryEntryDisabler.INTEGRATION,
        hidden_by=er.RegistryEntryHider.INTEGRATION,
    )
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "PTSERIAL-B_STATE")
    assert entity_id == "sensor.peltec_lambda_boiler_state"
    assert registry.async_get(entity_id).disabled_by is None
    assert registry.async_get(entity_id).hidden_by is None
    assert hass.states.get(entity_id).state == "OFF: Switched off"


@pytest.mark.parametrize("boilers", [[PELTEC]])
async def test_peltec_boiler_state_the_user_enabled_keeps_its_entity_id(hass, entry):
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "sensor",
        DOMAIN,
        "PTSERIAL-B_STATE",
        config_entry=entry,
        suggested_object_id="peltec_lambda_b_state",
        hidden_by=er.RegistryEntryHider.INTEGRATION,
    )
    await _setup(hass, entry)
    entity_id = _entity_id(hass, "sensor", "PTSERIAL-B_STATE")
    assert entity_id == "sensor.peltec_lambda_b_state"
    assert registry.async_get(entity_id).hidden_by is None
    assert hass.states.get(entity_id).state == "OFF: Switched off"
