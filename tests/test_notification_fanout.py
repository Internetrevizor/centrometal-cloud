"""How many state writes one event causes, and a network error on a settings write.

notify_all_updated runs on every websocket connect and disconnect and on recovery from a stale period. It notified
each parameter once per listener on the collection, so with the calendar and seven settings listening a PelTec II
had every entity write its state nine times; and with no listener at all it notified nothing.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.centrometal_cloud.calendar import WebBoilerScheduleCalendar  # noqa: E402
from custom_components.centrometal_cloud.centrometal_web_boiler.HttpClient import (  # noqa: E402
    HttpClientAuthError,
    HttpClientConnectionError,
)
from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerClient import WebBoilerClient  # noqa: E402
from custom_components.centrometal_cloud.centrometal_web_boiler.WebBoilerDeviceCollection import (  # noqa: E402
    WebBoilerDevice,
    WebBoilerDeviceCollection,
)


def _collection() -> tuple[WebBoilerDeviceCollection, WebBoilerDevice]:
    collection = WebBoilerDeviceCollection("user@example.com")
    device = WebBoilerDevice("user@example.com")
    device["id"] = 1001
    device["serial"] = "SN000001"
    device["type"] = "peltec2"
    device["product"] = "PelTec II Lambda"
    collection["SN000001"] = device
    return collection, device


def _listen(parameter) -> list:
    seen: list = []

    async def on_update(param):
        seen.append(param["name"])

    parameter.set_update_callback(on_update, "entity")
    return seen


def test_each_entity_is_written_once_whatever_listens_on_the_collection() -> None:
    async def runner() -> None:
        collection, device = _collection()
        temperature = _listen(device.create_parameter("B_Tk1", "45.1"))
        state = _listen(device.create_parameter("B_STATE", "1"))
        heard: list = []
        for key in ("default", "calendar", "setting_67"):

            async def on_update(_device, parameter, _create=False, key=key):
                heard.append((key, parameter["name"]))

            collection.set_on_update_callback(on_update, key)
        await collection.notify_all_updated()
        assert temperature == ["B_Tk1"]
        assert state == ["B_STATE"]
        assert len(heard) == 6  # every collection listener still hears every parameter

    asyncio.run(runner())


def test_entities_are_written_with_nothing_listening_on_the_collection() -> None:
    """Before the websocket has ever connected, nothing listens on the collection."""

    async def runner() -> None:
        collection, device = _collection()
        temperature = _listen(device.create_parameter("B_Tk1", "45.1"))
        await collection.notify_all_updated()
        assert temperature == ["B_Tk1"]

    asyncio.run(runner())


class _HttpClient:
    def __init__(self, error: Exception) -> None:
        self.error = error

    async def set_parameter_value(self, _id, _dbindex, _value):
        raise self.error


def _client(error: Exception) -> WebBoilerClient:
    client = WebBoilerClient(hass=None)
    client.data, _device = _collection()
    client.http_client = _HttpClient(error)
    return client


def test_a_network_error_on_a_settings_write_is_a_refused_write() -> None:
    """Like the boiler and circuit commands, instead of an unhandled exception in Home Assistant."""
    client = _client(HttpClientConnectionError("timeout"))
    assert asyncio.run(client.set_parameter_value("SN000001", 67, 66)) is False


def test_an_expired_session_on_a_settings_write_still_reaches_the_entity() -> None:
    """The entity rebuilds the session and says so."""
    client = _client(HttpClientAuthError("login page"))
    try:
        asyncio.run(client.set_parameter_value("SN000001", 67, 66))
    except HttpClientAuthError:
        return
    raise AssertionError("HttpClientAuthError was swallowed")


def test_the_calendar_writes_its_state_once_for_a_whole_table() -> None:
    """A table is 70 values, and a message or a refresh brings many of them at once."""

    async def runner() -> None:
        collection, device = _collection()
        device["__client"] = SimpleNamespace(data=collection)
        calendar = WebBoilerScheduleCalendar(SimpleNamespace(loop=asyncio.get_running_loop()), device)
        writes: list = []
        calendar.async_write_ha_state = lambda: writes.append(1)
        await calendar.async_added_to_hass()
        for index in range(70):
            await device.update_parameter(f"PVAL_224_{index}", 1440)
            await collection._update_device_with_real_time_data(device, f'{{"PVAL_225_{index}": 1440}}')
        await device.update_parameter("B_Tk1", "45.1")
        await collection.notify_all_updated()
        assert writes == []
        await asyncio.sleep(0)
        assert writes == [1]
        await collection._update_device_with_real_time_data(device, '{"PVAL_223_0": 1}')
        await asyncio.sleep(0)
        assert writes == [1, 1]
        # A write still pending when the entity goes away is dropped.
        await collection._update_device_with_real_time_data(device, '{"PVAL_223_0": 2}')
        await calendar.async_will_remove_from_hass()
        await asyncio.sleep(0)
        assert writes == [1, 1]

    asyncio.run(runner())
