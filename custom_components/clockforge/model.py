"""Plain logic for the ClockForge integration, kept free of Home Assistant imports so it can be
tested on its own: the LED effects, building commands, and the optimistic state shown between a
command and the clock's next report."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

# The clock's LED effects (LightingController.cpp): id, label, works on PWM (single RGB) LEDs.
EFFECTS: tuple[tuple[int, str, bool], ...] = (
    (1, "Static", True),
    (2, "Rainbow", True),
    (3, "Heartbeat", True),
    (4, "KITT", False),
    (5, "Sparkle", False),
    (6, "Flow", True),
    (7, "Random", False),
    (8, "Fireworks", True),
    (9, "Breath", True),
    (10, "Candle", True),
    (11, "Twinkle Warm", False),
    (12, "Sunrise", False),
    (13, "Comet", False),
    (14, "Prism Chase", False),
    (15, "Aurora", False),
    (16, "Velvet Glow", False),
    (19, "Weather mood", True),
)

# Clocks whose LEDs are one PWM RGB channel set rather than a NeoPixel strip.
PWM_PROFILES = frozenset({"cf2", "cf4", "cf5", "cf7"})

MIN_TUBE_BRIGHTNESS = 10
MAX_TUBE_BRIGHTNESS = 100
MAX_SLEEP_AFTER_SECONDS = 3600
MAX_MESSAGE_LENGTH = 64
MAX_MESSAGE_SECONDS = 600

# An optimistic value is dropped after this long even if no newer report came.
OVERRIDE_TTL_SECONDS = 90.0


def uses_pwm_leds(profile: str | None) -> bool:
    return (profile or "").lower() in PWM_PROFILES


def effect_list(profile: str | None) -> list[str]:
    pwm = uses_pwm_leds(profile)
    return [label for _, label, pwm_ok in EFFECTS if pwm_ok or not pwm]


def effect_label(mode: int | None) -> str | None:
    for effect_id_, label, _ in EFFECTS:
        if effect_id_ == mode:
            return label
    return None


def effect_id(label: str, profile: str | None) -> int | None:
    allowed = set(effect_list(profile))
    for effect_id_, name, _ in EFFECTS:
        if name == label and name in allowed:
            return effect_id_
    return None


def clamp(value: float, low: int, high: int) -> int:
    return int(max(low, min(high, round(value))))


def light_settings(
    *,
    on: bool,
    brightness: int | None = None,
    rgb: tuple[int, int, int] | None = None,
    mode: int | None = None,
) -> dict[str, Any]:
    """The applySettings payload for the LEDs (only the keys that change)."""
    payload: dict[str, Any] = {"lighting_enabled": on}
    if brightness is not None:
        payload["lighting_brightness"] = clamp(brightness, 0, 255)
    if rgb is not None:
        red, green, blue = (clamp(c, 0, 255) for c in rgb)
        payload["lighting_red"] = red
        payload["lighting_green"] = green
        payload["lighting_blue"] = blue
    if mode is not None:
        payload["lighting_mode"] = mode
    return payload


def message_payload(text: str, seconds: int) -> dict[str, Any]:
    """showMessage: printable ASCII only (the VFD has no other glyphs)."""
    clean = "".join(ch for ch in text if 32 <= ord(ch) < 127).strip()[:MAX_MESSAGE_LENGTH]
    if not clean:
        raise ValueError("message_empty")
    return {"text": clean, "seconds": clamp(seconds, 1, MAX_MESSAGE_SECONDS)}


MAX_NOTIFY_PULSES = 10
MAX_NOTIFY_BEEPS = 5


def notify_payload(
    *,
    rgb: tuple[int, int, int] = (255, 255, 255),
    pulses: int = 3,
    tubes: bool = True,
    beeps: int = 0,
    text: str | None = None,
    seconds: int = 8,
) -> dict[str, Any]:
    """The relay's "notify" command: LEDs pulse in `rgb`, tubes roll, a few beeps, VFD text."""
    red, green, blue = (clamp(c, 0, 255) for c in rgb)
    payload: dict[str, Any] = {
        "red": red,
        "green": green,
        "blue": blue,
        "pulses": clamp(pulses, 1, MAX_NOTIFY_PULSES),
        "tubes": bool(tubes),
        "beeps": clamp(beeps, 0, MAX_NOTIFY_BEEPS),
    }
    if text:
        clean = "".join(ch for ch in text if 32 <= ord(ch) < 127).strip()[:MAX_MESSAGE_LENGTH]
        if clean:
            payload["text"] = clean
            payload["seconds"] = clamp(seconds, 1, MAX_MESSAGE_SECONDS)
    return payload


SHOWS = ("celebration", "lights")
MIN_SHOW_SECONDS = 5
MAX_SHOW_SECONDS = 300


def show_payload(
    *, show: str, at_epoch_ms: int, effect: int | None = None, seconds: int = 30, tubes: bool = True
) -> dict[str, Any]:
    """The relay's "playShow" command: every clock starts it at `at_epoch_ms` on its own NTP clock."""
    if show not in SHOWS:
        raise ValueError("unknown_show")
    payload: dict[str, Any] = {
        "show": show,
        "at": int(at_epoch_ms),
        "seconds": clamp(seconds, MIN_SHOW_SECONDS, MAX_SHOW_SECONDS),
        "tubes": bool(tubes),
    }
    if show == "lights":
        if effect is None:
            raise ValueError("effect_required")
        payload["effect"] = effect
    return payload


@dataclass(frozen=True)
class _Override:
    section: str
    key: str
    value: Any
    set_at: float
    # The clock's report the override was made on top of; a different (newer) report replaces it.
    report: Any


class Overrides:
    """Values set from Home Assistant, shown until the clock reports after the change.

    A clock reports every minute (a few seconds after a command on recent firmware); without this
    a switch would jump back to the old state until then. Reports are compared by identity
    (the relay's lastSeenAt), never against this computer's clock, which may differ from the relay's.
    """

    def __init__(self) -> None:
        self._items: dict[str, list[_Override]] = {}

    def set(self, uid: str, section: str, key: str, value: Any, now: float, report: Any = None) -> None:
        kept = [o for o in self._items.get(uid, []) if not (o.section == section and o.key == key)]
        self._items[uid] = [*kept, _Override(section, key, value, now, report)]

    def apply(
        self, devices: dict[str, dict[str, Any]], now: float, reports: dict[str, Any]
    ) -> dict[str, dict[str, Any]]:
        """Copies of `devices` with live overrides on top; drops those a newer report replaced."""
        result: dict[str, dict[str, Any]] = {}
        for uid, device in devices.items():
            report = reports.get(uid)
            live = [o for o in self._items.get(uid, []) if now - o.set_at < OVERRIDE_TTL_SECONDS and o.report == report]
            if live:
                self._items[uid] = live
            else:
                self._items.pop(uid, None)
            copy = {key: (dict(value) if isinstance(value, dict) else value) for key, value in device.items()}
            for item in live:
                section = copy.setdefault(item.section, {})
                if isinstance(section, dict):
                    section[item.key] = item.value
            result[uid] = copy
        return result


# ---- Alarm ---------------------------------------------------------------------------------------
# The clock has one alarm: an everyday time, or (weekly) its own time on each chosen weekday. The
# clock counts weekdays from Sunday (0); Home Assistant and the card from Monday.

WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
_CLOCK_DAY = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}

# Alarm tunes of the clocks that play melodies (AlarmController_tuneName); the others only beep.
ALARM_TUNES: dict[str, tuple[tuple[int, str], ...]] = {
    "cf4": (
        (3, "Pink Panther"),
        (4, "Mission Impossible"),
        (5, "Vanessa Mae"),
        (6, "Das Boot"),
        (7, "Scatman"),
        (8, "Popcorn"),
        (9, "We Wish You"),
    ),
}


def _valid_time(hour: Any, minute: Any) -> tuple[int, int] | None:
    if isinstance(hour, int) and isinstance(minute, int) and 0 <= hour < 24 and 0 <= minute < 60:
        return hour, minute
    return None


def alarm_days(alarm: dict[str, Any]) -> list[str]:
    """The weekdays the alarm rings on (Monday first); every day without a weekly schedule."""
    if not alarm.get("weekly"):
        return list(WEEKDAYS)
    mask = alarm.get("daysMask") or 0
    return [day for day in WEEKDAYS if mask & (1 << _CLOCK_DAY[day])]


def alarm_day_time(alarm: dict[str, Any], day: str) -> tuple[int, int] | None:
    """The time it rings on `day` (or the everyday time)."""
    if not alarm.get("weekly"):
        return _valid_time(alarm.get("hour"), alarm.get("minute"))
    hours, minutes = alarm.get("weeklyHours") or [], alarm.get("weeklyMinutes") or []
    index = _CLOCK_DAY[day]
    if index >= len(hours) or index >= len(minutes):
        return None
    return _valid_time(hours[index], minutes[index])


def alarm_day_times(alarm: dict[str, Any]) -> dict[str, str]:
    """{weekday: "HH:MM"} for every day it rings on."""
    times: dict[str, str] = {}
    for day in alarm_days(alarm):
        time = alarm_day_time(alarm, day)
        if time:
            times[day] = f"{time[0]:02d}:{time[1]:02d}"
    return times


def alarm_time(alarm: dict[str, Any]) -> tuple[int, int] | None:
    """The alarm's time: the everyday one, or the first chosen weekday's (Monday first)."""
    if not alarm.get("weekly"):
        return _valid_time(alarm.get("hour"), alarm.get("minute"))
    for day in alarm_days(alarm):
        time = alarm_day_time(alarm, day)
        if time:
            return time
    return None


def next_alarm(alarm: dict[str, Any], now: datetime) -> datetime | None:
    """The next time it rings after `now` (an aware datetime in the clock's zone), or None."""
    if not alarm.get("enabled"):
        return None
    for ahead in range(8):
        date = now + timedelta(days=ahead)
        day = WEEKDAYS[date.weekday()]
        if day not in alarm_days(alarm):
            continue
        time = alarm_day_time(alarm, day)
        if not time:
            continue
        when = date.replace(hour=time[0], minute=time[1], second=0, microsecond=0)
        if when > now:
            return when
    return None


def alarm_payload(
    alarm: dict[str, Any],
    *,
    enabled: bool | None = None,
    time: tuple[int, int] | None = None,
    days: list[str] | None = None,
    snooze: bool | None = None,
) -> dict[str, Any]:
    """applySettings for the alarm. Every day at one time is the everyday alarm; fewer days, the
    weekly schedule with that time on each of them. A time without days keeps the days (and, on a
    weekly schedule, sets it on each of them)."""
    payload: dict[str, Any] = {}
    if enabled is not None:
        payload["alarm_enabled"] = enabled
    if snooze is not None:
        payload["alarm_snooze_enabled"] = snooze
    if days is not None:
        chosen = [d for d in WEEKDAYS if d in set(days)]
        if not chosen:
            raise ValueError("alarm_needs_a_day")
        at = time or alarm_time(alarm) or (7, 0)
        if len(chosen) == len(WEEKDAYS):
            payload.update({"alarm_weekly_enabled": False, "alarm_hour": at[0], "alarm_minute": at[1]})
        else:
            mask = 0
            for day in chosen:
                index = _CLOCK_DAY[day]
                mask |= 1 << index
                payload[f"alarm_weekly_day{index}_hour"] = at[0]
                payload[f"alarm_weekly_day{index}_minute"] = at[1]
            payload.update({"alarm_weekly_enabled": True, "alarm_weekly_enabled_mask": mask})
    elif time is not None:
        if alarm.get("weekly"):
            for day in alarm_days(alarm):
                index = _CLOCK_DAY[day]
                payload[f"alarm_weekly_day{index}_hour"] = time[0]
                payload[f"alarm_weekly_day{index}_minute"] = time[1]
        else:
            payload.update({"alarm_hour": time[0], "alarm_minute": time[1]})
    return payload


def alarm_tunes(profile: str | None) -> tuple[tuple[int, str], ...]:
    """The melodies a clock can play for its alarm; empty when it only beeps."""
    return ALARM_TUNES.get((profile or "").lower(), ())


def alarm_after(alarm: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """The alarm section as it will read once the clock applied `payload` (alarm_payload)."""
    new = dict(alarm)
    hours = list(alarm.get("weeklyHours") or [0] * 7)
    minutes = list(alarm.get("weeklyMinutes") or [0] * 7)
    simple = {
        "alarm_enabled": "enabled",
        "alarm_snooze_enabled": "snooze",
        "alarm_weekly_enabled": "weekly",
        "alarm_weekly_enabled_mask": "daysMask",
        "alarm_hour": "hour",
        "alarm_minute": "minute",
    }
    for key, value in payload.items():
        if key in simple:
            new[simple[key]] = value
        elif key.startswith("alarm_weekly_day") and key.endswith("_hour"):
            hours[int(key[len("alarm_weekly_day")])] = value
        elif key.startswith("alarm_weekly_day") and key.endswith("_minute"):
            minutes[int(key[len("alarm_weekly_day")])] = value
    new["weeklyHours"], new["weeklyMinutes"] = hours, minutes
    return new


def alarm_overrides(alarm: dict[str, Any], payload: dict[str, Any]) -> dict[tuple[str, str], Any]:
    """{("alarm", key): value} for what `payload` changes, to show at once."""
    new = alarm_after(alarm, payload)
    return {("alarm", key): value for key, value in new.items() if alarm.get(key) != value}


# ---- LEDs mode ------------------------------------------------------------------------------------
# On, off, or Auto: on by day and off at night, by the clock's day/night schedule (lighting nightOff;
# it needs the clock's auto night mode, as the tubes' night brightness does).
LED_MODES = ("on", "auto", "off")


def led_mode(lighting: dict[str, Any]) -> str | None:
    if lighting.get("enabled") is None:
        return None
    if not lighting.get("enabled"):
        return "off"
    return "auto" if lighting.get("nightOff") else "on"


def led_mode_payload(mode: str) -> dict[str, Any]:
    if mode == "off":
        return {"lighting_enabled": False}
    if mode == "on":
        return {"lighting_enabled": True, "lighting_night_off": False}
    if mode == "auto":
        return {"lighting_enabled": True, "lighting_night_off": True}
    raise ValueError("unknown_led_mode")

