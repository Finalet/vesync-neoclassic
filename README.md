# VeSync (NeoClassic 650S)

Home Assistant's own VeSync integration, with support for the **Levoit NeoClassic 650S** humidifier (`LUH-N651S`) and the NeoClassic Max (`LUH-N611S-WUSR`).

No released version of `pyvesync`, the library behind the VeSync integration, knows these humidifiers yet, so the built-in integration skips them. Support is in progress upstream in [webdjoe/pyvesync#538](https://github.com/webdjoe/pyvesync/pull/538). This package bundles that work so you can use the humidifier now.

It contains:

- The VeSync integration from Home Assistant's development branch (December 2026). It works with every device the built-in integration supports, not only the 650S.
- A private copy of `pyvesync` 3.6.0 with the NeoClassic support from PR #538. It also includes the follow-up fixes a tester verified on a real unit (night light on/off, color temperature, auto preference) and the extra 650S changes listed below.

It replaces the built-in VeSync integration while it is installed. Remove it once official 650S support ships in Home Assistant.

## What you get for the 650S

| Entity | What it does |
| --- | --- |
| `humidifier.<name>` | On/off, mode (Auto, Normal = manual, Sleep), target humidity 20–90 %, current humidity. Its action shows Humidifying, Idle (tank empty or lifted, or auto stop reached the target) or Off. |
| `number.<name>_mist_level` | Mist level 1–5 (manual mode) |
| `light.<name>_night_light` | Night light on/off, brightness, and warm-to-cool white from 1700 K to 5500 K |
| `select.<name>_auto_mode_preference` | Smart, Turbo, Moderate or Gentle. Choosing one also switches the humidifier to Auto, as the app does. |
| `switch.<name>_display` | Front panel display. The unit only accepts this while it is on. |
| `switch.<name>_auto_off` | Auto stop when the target humidity is reached |
| `sensor.<name>_humidity` / `sensor.<name>_temperature` | Room humidity and temperature |
| `sensor.<name>_current_mist_level` | The mist level the unit is running at. Auto and Sleep choose it themselves. Diagnostic. |
| `sensor.<name>_timer_end` | When a timer set in the VeSync app ends. Unknown when no timer is set. |
| `binary_sensor.<name>_low_water` / `_water_tank_lifted` | Water empty and tank removed |

### Changes on top of PR #538

- **Status lag fix.** VeSync's cloud keeps reporting the old values for 2–5 minutes after a change, which made controls jump back on the next poll. The integration now keeps a value you set until the device reports it, for up to 5 minutes.
- **UK and EU models.** `LUH-N651S-WUK` and `LUH-N651S-WEU` are mapped too, from the retail model numbers. Only `-WUS` has been confirmed on a real unit.
- Turning the display on or off while the humidifier is off gives a clear error. Before, it showed a misleading "mist level" error.

### Not supported (yet)

- **The second night light preset.** The app can flip between two saved brightness levels; the command for that hasn't been captured yet. Brightness and color temperature themselves work.
- **Setting timers and schedules.** A timer set in the VeSync app shows in the timer end sensor, but Home Assistant can't set one. Use automations instead.
- **Auto stop** hasn't been confirmed on a real 650S. If the switch gives an error, the device doesn't accept it.

## Install

The integration uses the `vesync` domain, so it takes over from Home Assistant's built-in VeSync integration and from any other custom VeSync integration.

### 1. Remove the old integration

1. **Settings → Devices & services → VeSync → ⋮ → Delete.**
2. If you installed `micahqcade/custom_vesync` (or any other VeSync repository) through HACS, open **HACS**, find it, and choose **⋮ → Remove**.
3. Restart Home Assistant.

### 2a. Install with HACS

HACS installs from a GitHub repository, so push this folder to a repository of your own first.

1. **HACS → ⋮ → Custom repositories.** Add your repository's URL with the type **Integration**.
2. Search for **VeSync (NeoClassic 650S)**, open it and choose **Download**.
3. Restart Home Assistant.

### 2b. Install manually

1. Install the **Samba share** or **Studio Code Server** add-on.
2. Copy the `custom_components/vesync` folder into `/config/custom_components/`. The result should be `/config/custom_components/vesync/manifest.json`.
3. Restart Home Assistant.

### 3. Set it up

1. **Settings → Devices & services → Add integration → VeSync.**
2. Sign in with your VeSync account. All devices on the account appear, including the 650S.

Under **Settings → System → Logs** you will see a warning that a custom integration overrides `vesync`. That is expected.

## Debug logging

```yaml
logger:
  logs:
    custom_components.vesync: debug
```

## Development

- `scripts/vendor_pyvesync.py <pyvesync checkout>` copies pyvesync into `custom_components/vesync/pyvesync` and rewrites its imports.
- `scripts/build_translations.py <homeassistant package dir>` builds `translations/en.json` from `strings.json`.
- Tests use `pytest-homeassistant` 2026.12.1 and need Linux: `python -m pytest`.

## Licenses

The integration code comes from Home Assistant (Apache 2.0, `LICENSE`). The bundled `pyvesync` is MIT licensed (`custom_components/vesync/pyvesync/LICENSE`).
