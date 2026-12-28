# Gree Infrared (test build)

> [!IMPORTANT]
> This is a temporary test build of Home Assistant's built-in [Gree Infrared](https://www.home-assistant.io/integrations/gree_infrared) integration, made to find a fix for [home-assistant/core#199192](https://github.com/home-assistant/core/issues/199192): the AC loses its Wi-Fi connection after an infrared command. Once the fix is in Home Assistant, this repository will be archived.

It replaces the built-in integration while it is installed. Your existing Gree Infrared device, entities and settings keep working, and they stay when you remove it.

## Install

Needs Home Assistant 2026.12.

1. In HACS, open **⋮ > Custom repositories**, add `https://github.com/Dr-Blank/gree-infrared-ha` with type **Integration**, then download **Gree Infrared (test build)**.

   [![Open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Dr-Blank&repository=gree-infrared-ha&category=integration)

   Without HACS: copy the `custom_components/gree_infrared` folder into `custom_components` in your Home Assistant configuration folder.
2. Restart Home Assistant.
3. Open **Settings > Devices & services > Gree Infrared** and select your Gree AC. The device page now also shows **Wi-Fi fix**, **Custom recipe**, **Send test command** and **Last sent code**.

## Test

Do this on the device page, with the AC connected to Wi-Fi.

1. Leave **Wi-Fi fix** on **Fix 1**.
2. Turn the AC on with the climate control, then change the temperature.
3. Check two things: did the AC react, and is it still on Wi-Fi a minute later?
4. If both are yes, you are done. If not, reconnect the AC to Wi-Fi, select the next fix and repeat.

The selected fix is used for every command, and it is remembered after a restart.

### Trying something else

If you are given a recipe, such as `b5=e2`, paste it into **Custom recipe** and press Enter. **Wi-Fi fix** changes to **Custom recipe** by itself. Then test as above. If the recipe starts with `code=`, press **Send test command** instead of using the climate control.

If the text has a typo, Home Assistant shows an error and nothing changes.

### Reporting back

Open **Settings > Devices & services > Gree Infrared**, select **⋮ > Download diagnostics**, and attach the file. It lists the last 30 commands sent since the last restart and the fix each one used.

## Go back to the built-in integration

Remove the download in HACS (or delete the folder) and restart Home Assistant. Do not delete the Gree Infrared device. The extra test entities will show as no longer provided, and you can delete them.

## Recipe reference

A recipe is a list of steps separated by spaces. Bytes are numbered 0 to 7, byte values are hexadecimal, and everything else is decimal. The checksum is worked out for you.

| Step | What it does |
| --- | --- |
| `b5=60` | Set byte 5 to `60` |
| `b5+40` | Turn on the bits `40` in byte 5 |
| `b5-20` | Turn off the bits `20` in byte 5 |
| `nosum` | Leave the checksum as it is |
| `code=0908205000600010` | Send this code with **Send test command**; other commands ignore this step |
| `then=000000A0000000A0` | Send this code right after each command, unchanged |
| `repeat=2` | Send everything this many times, up to 5 |
| `pause=40000` | Space between codes, in microseconds |
| `lead=` `leadgap=` `mark=` `one=` `zero=` `gap=` | Pulse lengths in microseconds; the defaults are 9000, 4500, 620, 1600, 540 and 19980 |

| Fix | Same as |
| --- | --- |
| Fix 1 | `b5+40` |
| Fix 2 | `b5=40` |
| Fix 3 | `b5=c0` |
| No fix | an empty recipe: what the built-in integration sends |

### Sending any code or raw timings

The `gree_infrared.send_code` action sends exactly what it is given, without recipe or checksum changes. In **Settings > Developer tools > Actions**, switch to YAML mode and paste:

```yaml
action: gree_infrared.send_code
data:
  code: "09 08 20 50 00 60 00 10"
```

Use `raw: "9000, -4500, 620, ..."` in place of `code` for raw timings.
