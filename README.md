# ClockForge for Home Assistant

ClockForge nixie and VFD clocks in Home Assistant, through the ClockForge relay. It works wherever the
clocks and Home Assistant are (another house, another network): both only talk to the relay. Nothing
is installed on the clocks and no port is opened.

It brings, for every clock on your account: entities for the tubes, LEDs, sensors and party mode,
services for notifications, messages and synchronised light shows, and its own dashboard card.

## Requirements

- Home Assistant 2024.11 or later; the ClockForge logo shows from 2026.3 (it ships in `brand/`).
- A ClockForge relay account and an integration token (see *Set up*).
- Party on music needs a clock with a microphone (cf6) and firmware released after 2 December 2026.
- New entities (party, alarm) appear after reloading the integration once the clock reports them.

## Entities, per clock

| Entity | What it does |
|---|---|
| **LEDs** (light) | On/off, colour, brightness and the clock's effects. NeoPixel clocks get all of them, PWM clocks such as cf4 the ones their LEDs can show. |
| **LEDs mode** (select) | On, Off, or Auto: on by day, off at night by the clock's day/night schedule (needs the clock's auto night mode). |
| **LED effect** (select) | The same effects as a list of their own, for the device page and dashboards; picking one turns the LEDs on with it. |
| **Tubes** (switch) and **Tube brightness** (number) | The tubes on/off and the brightness in use: with the clock's auto night mode the night or the day level, whichever is on now (attribute `setting`), else the manual one. Day and night never exceed the manual brightness set on the clock. |
| **Party on music** (switch) | Clocks with a microphone: the LEDs follow music with a steady beat. Attributes `playing` and `bpm` say when a party is on now. |
| **Wake on motion** (switch), **Sleep after no motion** (number), **Motion**, **Occupancy** | Clocks with a radar. |
| **Temperature / Humidity / Pressure / Illuminance** | The room sensors the clock has. |
| **Outdoor temperature / humidity** | From the clock's weather. |
| **Alarm** (switch), **Alarm time** (time), **Next alarm** (timestamp), **Alarm snooze** (switch) | The clock's alarm: on/off, its time, when it rings next, snooze. The Alarm switch's attributes carry the schedule (`days`, `times`, `weekly`). On a weekly schedule, setting the time sets it on every chosen day. |
| **Alarm tune** (select) | Clocks that play melodies (cf4). |
| **Cathode protection**, **Sync time**, **Stop alarm** (buttons) | Run once. |
| **Firmware** (update) | The installed and the latest firmware, its release notes, and **Install**: only the latest stable release the relay offers this clock (compatible, and allowed by its rollout). The clock downloads and checks the signed image itself, then restarts. Also listed under Settings → Updates. |
| **Online**, firmware, last report, Wi-Fi signal, uptime | Diagnostics. |

The clocks report to the relay every minute, and a few seconds after a command on recent firmware;
Home Assistant reads the relay every 30 seconds. What you change from Home Assistant shows at once.

## Services

**`clockforge.notify`**: catch the eye: the LEDs pulse in a colour (even when they are off), the tubes
roll, a few beeps, and a VFD clock can show a short text.

```yaml
action: clockforge.notify
data:
  device_id: <one or more clocks>
  color: [255, 80, 0]
  pulses: 3        # 1-10
  tubes: true
  beeps: 1         # 0-5
  text: DOOR       # VFD clocks
  seconds: 8
```

**`clockforge.set_alarm`**: the alarm on or off, its time and the weekdays it rings on (all seven is
every day; fewer, a weekly schedule with that time on each of them), snooze.

```yaml
action: clockforge.set_alarm
data:
  device_id: <one or more clocks>
  enabled: true
  time: "07:30"
  days: [mon, tue, wed, thu, fri]
```

**`clockforge.show_message`**: a short text on clocks that can show letters (VFD), for 1-600 s.

**`clockforge.play_show`**: the same show on several clocks, starting at the same moment on each
(they keep NTP time): `show: lights` plays an LED `effect`, `show: celebration` a celebration;
`seconds` 5-300, `tubes` roll too, `start_in` seconds from now or `start_at` a time.

## Dashboard card

The integration brings its own card; nothing to install or add under *Resources*. Edit a dashboard
→ *Add card* → **ClockForge** and pick the clock in the editor. The card shows:

- **The tubes** with Home Assistant's time (its time zone, 24- or 12-hour as your profile says):
  amber nixie tubes, or blue-green VFD digits on cf3. Lit when the tubes are on; tap them to switch.
- **The LEDs** as a glow under the tubes, in their colour.
- **Round buttons** beside the name: tubes, LEDs (tap: On → Auto → Off) and, on clocks with a microphone,
  party on music.
  The party button pulses while a party is on, and the subtitle reads *Party · 124 BPM*.
- **Effect**: a menu of the clock's effects, the current one ticked.
- **Brightness**: LEDs and tubes, side by side; drag, click, or use the arrow keys. The tubes slider
  says which level it sets (*Tubes · night* / *Tubes · day*) when the clock uses auto night mode.
- **Alarm** (the alarm button beside the others opens and closes it; the card remembers it per clock):
  the alarm time in large digits (tap it to change it), when it rings next
  (*Next · Tomorrow 07:30*), an on/off switch, the seven weekdays to tap on or off (each day's time
  under it when they differ), *Every day* / *Weekdays* / *Weekends*, and snooze.
- **Readings**: temperature, humidity and motion, when the clock has them.

In YAML:

```yaml
type: custom:clockforge-card
device_id: <the clock's device id>
name: Living room   # optional, the device name otherwise
```

If the card does not appear after an update, reload the page with Ctrl+F5 (in the app: Settings →
Companion app → Debugging → Reset frontend cache). If you once added `/clockforge/clockforge-card.js`
under *Resources* by hand, remove it: the integration loads the card itself.

## Set up

1. Relay console → **Integrations** → *Create token*, copy it (it is shown only once).
2. HACS → ⋮ → *Custom repositories* → this repository, type *Integration* → install
   **ClockForge**, restart Home Assistant. (Or copy `custom_components/clockforge` to
   `/config/custom_components/`.)
3. Settings → Devices & services → *Add integration* → **ClockForge**: relay address
   `https://relay.clockforge.app` and the token.

A token sees only the clocks of the account that made it, and can only do the everyday things
above: it cannot change Wi-Fi or passwords, restart or reset a clock, and it can update a clock only to
the release the relay itself offers it. Revoke it in the
console at any time; Home Assistant then asks for a new one.

New clocks added to the account appear after reloading the integration.

## Development

```
python -m pytest tests          # model.py and api.py, no Home Assistant needed
python -m pytest tests_ha       # the integration in a real Home Assistant (pytest-homeassistant-custom-component)
node --test tests_js/card.test.mjs   # the dashboard card's helpers
```
