"""Plain logic for the ClockForge integration, kept free of Home Assistant imports so it can be
tested on its own: the LED effects, building commands, and the optimistic state shown between a
command and the clock's next report."""

from __future__ import annotations

from dataclasses import dataclass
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
