import logging

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .biotec_l import is_biotec_l
from .pelet_set import is_pelet_set
from .const import DOMAIN
from .sensors.WebBoilerBinaryOnOffSensor import create_binary_state_entities
from .sensors.WebBoilerConfigurationSensor import WebBoilerConfigurationSensor
from .sensors.WebBoilerDeviceTypeSensor import WebBoilerDeviceTypeSensor
from .sensors.WebBoilerErrorsSensor import WebBoilerErrorsSensor
from .sensors.WebBoilerFireGridSensor import WebBoilerFireGridSensor
from .sensors.generic_sensors_all import is_editable_setting
from .sensors.WebBoilerGenericSensor import WebBoilerGenericSensor
from .sensors.WebBoilerHeatingCircuitSensor import (
    CIRCUIT_PARAMETER_NAMES,
    WebBoilerHeatingCircuitSensor,
)
from .sensors.WebBoilerOperationStateSensor import WebBoilerOperationStateSensor

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, config_entry, async_add_entities):
    all_entities = []
    web_boiler_client = config_entry.runtime_data.client
    devices = list(web_boiler_client.data.values())

    for device in devices:
        all_entities.extend(create_binary_state_entities(hass, device))
        all_entities.extend(WebBoilerGenericSensor.create_common_entities(hass, device))
        all_entities.extend(WebBoilerConfigurationSensor.create_entities(hass, device))

        # The synthetic device-type sensor is redundant for PelTec II because
        # the actual product is already exposed and is part of device metadata.
        if device.get("type") != "peltec2":
            all_entities.extend(WebBoilerDeviceTypeSensor.create_entities(hass, device))

        all_entities.extend(WebBoilerHeatingCircuitSensor.create_heating_circuits_entities(hass, device))

        # The controller manual exposes burner-grate position and movement.
        # Keep the existing entity implementation and unique ID for both
        # PelTec generations.
        if device.get("type") in {"peltec", "peltec2", "compact"}:
            all_entities.extend(WebBoilerFireGridSensor.create_entities(hass, device))

        if device.get("type") in {"peltec2", "peltec"} or is_biotec_l(device) or is_pelet_set(device):
            all_entities.extend(WebBoilerOperationStateSensor.create_entities(hass, device))

        all_entities.extend(WebBoilerGenericSensor.create_conf_entities(hass, device))
        all_entities.extend(WebBoilerGenericSensor.create_temperatures_entities(hass, device))
        all_entities.extend(WebBoilerErrorsSensor.create_entities(hass, device))

        # Unknown raw entities are intentionally not created for PelTec II.
        # Other boiler families get a disabled diagnostic sensor for each.
        all_entities.extend(WebBoilerGenericSensor.create_unknown_entities(hass, device))

    deduped_entities = []
    seen_ids = set()
    for entity in all_entities:
        uid = getattr(entity, "unique_id", None)
        if uid is None or uid not in seen_ids:
            if uid is not None:
                seen_ids.add(uid)
            deduped_entities.append(entity)
        else:
            _LOGGER.debug(
                "Skipping duplicate entity with unique_id %s (%s)",
                uid,
                getattr(entity, "name", "<no name>"),
            )

    _async_remove_obsolete_sensors(hass, config_entry, devices, deduped_entities)
    _async_show_boiler_state(hass, devices)

    async_add_entities(deduped_entities, True)


def _async_remove_obsolete_sensors(hass: HomeAssistant, config_entry, devices, entities) -> None:
    """Drop registry entries for entities this integration does not create.

    Deleting a registry entry is irreversible: it takes the entity_id, the
    user's rename, the area assignment and the continuity of its history with
    it. The decision is therefore made against a snapshot that is checked for
    completeness first — see device_snapshot_is_complete().
    """
    registry = er.async_get(hass)
    current_unique_ids = {entity.unique_id for entity in entities if getattr(entity, "unique_id", None) is not None}
    devices_by_serial = {str(device["serial"]): device for device in devices}

    for serial, device in devices_by_serial.items():
        if not device_snapshot_is_complete(device):
            _LOGGER.warning(
                "Centrometal device %s reported an incomplete parameter snapshot; skipping cleanup of "
                "obsolete entities so a temporary portal or boiler outage cannot delete working entities",
                serial,
            )

    for registry_entry in er.async_entries_for_config_entry(registry, config_entry.entry_id):
        if not registry_entry.entity_id.startswith("sensor."):
            continue
        if not registry_entry_is_obsolete(registry_entry.unique_id, current_unique_ids, devices_by_serial):
            continue
        # Removing an entity is destructive and permanent, so it is logged at
        # INFO: if this ever fires in bulk, the log should say so without the
        # user having to turn on debug first.
        _LOGGER.info(
            "Removing obsolete Centrometal sensor registry entry %s (%s)",
            registry_entry.entity_id,
            registry_entry.unique_id,
        )
        registry.async_remove(registry_entry.entity_id)


def _async_show_boiler_state(hass: HomeAssistant, devices) -> None:
    """Bring a Boiler State out of the hidden, disabled entity it was before.

    Up to 1.1.0 the stage of a BioTec-L, up to 1.2.0 that of a Pelet-set and up to 1.3.4 that of a PelTec, was an
    unclaimed parameter: a
    disabled, hidden sensor named "B_STATE", with the same unique ID the Boiler State sensor has now. Home
    Assistant keeps those flags in its registry (and restores them if the entry is deleted), so the new sensor
    would stay disabled. Flags the integration set are cleared; a flag the user set is left alone. An entry still
    disabled by the integration has never been used, so it also takes the entity ID a new install gets
    ("..._boiler_state" instead of "..._b_state"). Home Assistant reloads the integration once, about 30 seconds
    later, as it does whenever an entity is enabled.
    """
    registry = er.async_get(hass)
    for device in devices:
        if not (device.get("type") == "peltec" or is_biotec_l(device) or is_pelet_set(device)):
            continue
        entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{device['serial']}-B_STATE")
        entry = registry.async_get(entity_id) if entity_id else None
        if entry is None:
            continue
        changes: dict = {}
        if entry.hidden_by == er.RegistryEntryHider.INTEGRATION:
            changes["hidden_by"] = None
        if entry.disabled_by == er.RegistryEntryDisabler.INTEGRATION:
            changes["disabled_by"] = None
            if entity_id.endswith("_b_state"):
                renamed = f"{entity_id[: -len('_b_state')]}_boiler_state"
                if registry.async_get(renamed) is None:
                    changes["new_entity_id"] = renamed
        if changes:
            registry.async_update_entity(entity_id, **changes)


# A complete controller snapshot always carries the controller's own identity
# fields. When none of them are there, the portal returned something
# degenerate — a partial response, or a boiler that has been offline long
# enough for the cloud to drop fields — and nothing in it is solid enough to
# delete a user's entities over.
SNAPSHOT_IDENTITY_PARAMETERS = ("B_VER", "B_PRODNAME", "B_KONF", "B_sng", "B_STATE")


def device_snapshot_is_complete(device) -> bool:
    """Whether this device's parameters look like a real controller snapshot."""
    return any(device.has_parameter(name) for name in SNAPSHOT_IDENTITY_PARAMETERS)


# Editable-setting slots. Unlike everything else, these do not come from the
# status snapshot: they arrive from a separate parameter-list fetch that the
# portal answers with a varying number of groups. A response that omits a group
# is not an error, so nothing notices -- the slot simply is not there that
# time and its entity is not created. Their registry entries are therefore
# never deleted by the cleanup.
SETTINGS_SLOT_PREFIXES = ("PVAL_", "PDEF_", "PMIN_", "PMAX_")


def _slot_moved_to_the_number_platform(param_name: str, device) -> bool:
    """Whether this settings slot is now served by an editable number entity."""
    _family, _sep, rest = param_name.partition("_")
    dbindex = rest.partition("_")[0]
    for row in device.get("temperatures", {}).values():
        if str(row.get("dbindex")) == dbindex:
            return is_editable_setting(row)
    return False


def creatable_parameter_names(device) -> set[str]:
    """Parameter names this build would expose if the controller reported them.

    Anything in here is a parameter the integration still knows about, so its
    absence from one snapshot is a gap, not a removal. Observed in the field:
    a PelTec II Lambda reported PVAL_582_0 in one poll and omitted it in the
    next, with everything else unchanged.
    """
    names = set(WebBoilerGenericSensor.generic_map_for_device(device))
    names.update(CIRCUIT_PARAMETER_NAMES)
    for dbindex in device.get("temperatures", {}):
        names.add(f"PVAL_{dbindex}_0")
    for circuit in device.get("circuits", {}).values():
        names.add(f"PVAL_{circuit.get('dbindex')}_0")
    return names


def registry_entry_is_obsolete(unique_id: str, current_unique_ids: set[str], devices_by_serial: dict) -> bool:
    """Decide whether a registry entry is safe to delete.

    Kept a pure function so the rule can be tested directly — it is the part
    that decides whether a user loses an entity_id and its history.
    """
    if unique_id in current_unique_ids:
        return False
    serial, separator, param_name = unique_id.partition("-")
    if not separator:
        # Not the "<serial>-<PARAM>" shape this integration creates; something
        # else owns it, or an older scheme did. Leave it alone.
        return False
    device = devices_by_serial.get(serial)
    if device is None:
        # A device that is not in this account's data right now says nothing
        # about whether its entities are obsolete.
        return False
    if not device_snapshot_is_complete(device):
        return False
    if param_name.startswith(SETTINGS_SLOT_PREFIXES):
        # A slot the account may edit is a number entity, never a read-only
        # sensor, so a sensor entry for it is obsolete.
        return _slot_moved_to_the_number_platform(param_name, device)
    if param_name in creatable_parameter_names(device) and not device.has_parameter(param_name):
        # The build still maps this parameter; the controller just did not send
        # it in the snapshot this setup ran against. Deleting the entry here
        # would cost the entity_id, the rename, the area and the history for a
        # gap that closes itself on the next poll.
        return False
    return True
