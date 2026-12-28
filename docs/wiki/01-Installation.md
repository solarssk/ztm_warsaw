# Install and update

**Home Assistant 2026.1 or later**, [Releases](https://github.com/solarssk/ztm_warsaw/releases), [What changed](https://github.com/solarssk/ztm_warsaw/blob/main/CHANGELOG.md)

## First installation

Check the version offered before installing. This guide describes **2.x**. If your store still offers 1.x, follow the [1.2 instructions](https://github.com/solarssk/ztm_warsaw/blob/v1.2.1/README.md).

| Home Assistant | Where to start |
| --- | --- |
| 2026.11 and later | Open **Settings → Marketplace** and install **Warsaw Public Transport**. |
| 2026.1 to 2026.10 | Open **HACS**, search for **Warsaw Public Transport** and choose **Download**. |

Restart Home Assistant, then open **Settings → Devices & services → Add integration**, search for **Warsaw Public Transport** and [add your first line](02-Configuration.md). The dashboard card comes with the integration. You can finish setup without an API key, YAML or a separate card download.

## Upgrading from 1.2

1. **Create and save a Home Assistant backup** before upgrading from 1.x. Read the [upgrade instructions](https://github.com/solarssk/ztm_warsaw/blob/main/docs/releases/upgrade-2.0.md#english) first.
2. Update through Marketplace or HACS and restart Home Assistant. Reloading a single entry leaves the old integration code in memory.
3. Check one familiar departure. Your lines, stops, walking times and entity IDs carry over. If a stop needs attention, open its settings and match the original boarding place again.
4. Remove any older standalone `ztm-warsaw-card` resource from dashboard resources. Reload your dashboard and check the card editor.

The upgrade clears the city API key from converted line entries. Older backups and skipped legacy entries may still contain it. For example, an old single-stop entry is skipped if it is disabled or cannot be grouped by line. The upgrade does not revoke the key at the provider. To return to 1.x, restore the pre-upgrade backup. Earlier preview builds without WKD support cannot refresh WKD stops.

## Manual installation

Download **ztm_warsaw.zip** from the [release assets](https://github.com/solarssk/ztm_warsaw/releases). Extract its contents into `/config/custom_components/ztm_warsaw/`. Check that `manifest.json` sits directly inside that folder, then restart Home Assistant.

## Uninstall

1. [Remove the configured lines](02-Configuration.md#removal) while the integration is still installed. Make a backup first if you may want to restore the configuration.
2. **HACS installation.** Open the integration in HACS and select **Remove** from its menu. **Manual installation.** Delete only `/config/custom_components/ztm_warsaw/`.
3. Restart Home Assistant and refresh any open dashboards. The bundled card loads automatically with the integration. If you manually added an older standalone card resource, remove that resource from the dashboard settings too.

Uninstalling does not erase older backups. Backups from 1.x may contain a city API key. Keep them private and revoke any exposed key with the provider.

[Choose your stop and line →](02-Configuration.md)
