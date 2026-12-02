# ClockForge for Home Assistant

ClockForge nixie and VFD clocks in Home Assistant, through the ClockForge relay. It works wherever the
clocks and Home Assistant are (another house, another network): both only talk to the relay. Nothing
is installed on the clocks and no port is opened.

## What you get, per clock

- **LEDs**: a light with on/off, colour, brightness and the clock's effects (NeoPixel clocks get all
  of them, PWM clocks such as cf4 the ones their LEDs can show).
- **LED effect**: the same effects as a list of its own, for the device page and dashboards; picking
  one turns the LEDs on with it.
- **Tubes** on/off and **tube brightness**.
- **Wake on motion** and **sleep after no motion** (clocks with a radar), **motion** and
  **occupancy**.
- Room **temperature / humidity / pressure / illuminance** (the sensors the clock has) and the
  **outdoor** readings from its weather.
- Buttons: **cathode protection**, **sync time**, **stop alarm**.
- Diagnostics: online, firmware, last report, Wi-Fi signal, uptime.
- Service **`clockforge.show_message`**: a short text on clocks that can show letters (VFD).
- A **dashboard card** (see below).

## Dashboard card

The integration brings its own card, no separate install: edit a dashboard → *Add card* → **ClockForge**,
pick the clock. It shows the clock's six tubes with Home Assistant's time (nixie amber, or VFD
blue-green on cf3), lit when the tubes are on; the LEDs in their colour; buttons for tubes and LEDs;
the LED effect, LED and tube brightness; temperature, humidity and motion when the clock has them.
Tapping the tubes turns them on or off. In YAML:

```yaml
type: custom:clockforge-card
device_id: <the clock's device id>
```

The clocks report to the relay every minute, and a few seconds after a command on recent firmware;
Home Assistant reads the relay every 30 seconds. What you change from Home Assistant shows at once.

The ClockForge logo shows in Home Assistant 2026.3 and later (the integration ships it in `brand/`).

## Set up

1. Relay console → **Integrations** → *Create token*, copy it (it is shown only once).
2. HACS → ⋮ → *Custom repositories* → this repository, type *Integration* → install
   **ClockForge**, restart Home Assistant. (Or copy `custom_components/clockforge` to
   `/config/custom_components/`.)
3. Settings → Devices & services → *Add integration* → **ClockForge**: relay address
   `https://relay.clockforge.app` and the token.

A token sees only the clocks of the account that made it, and can only do the everyday things
above: it cannot change Wi-Fi or passwords, restart, reset or update a clock. Revoke it in the
console at any time; Home Assistant then asks for a new one.

New clocks added to the account appear after reloading the integration.

## Development

The logic that does not need Home Assistant (`model.py`, `api.py`) has tests:

```
python -m pytest tests
```
