"""Registry compatibility for native Home Assistant tests."""


def find_devices(registry, identifiers):
    """The devices with these identifiers, on every Home Assistant the suite may run on.

    ``async_get_device`` is deprecated (and raises under the test plugin) from Home Assistant 2026.10, where
    ``async_get_devices`` replaces it. Also from 2026.10 a device belongs to ONE config entry, so two entries
    of the same line get two devices with the same identifiers; the older releases share one device.
    """
    lookup = getattr(registry, "async_get_devices", None)
    if lookup is not None:
        return list(lookup(identifiers=identifiers))
    device = registry.async_get_device(identifiers=identifiers)
    return [device] if device is not None else []


def subentry_of(device, entry_id: str) -> str:
    """The subentry a device belongs to (Home Assistant 2026.10 has ``config_subentry_id``; the older ones a mapping)."""
    if hasattr(device, "config_subentry_id"):
        return device.config_subentry_id
    (subentry_id,) = device.config_entries_subentries[entry_id]
    return subentry_id
