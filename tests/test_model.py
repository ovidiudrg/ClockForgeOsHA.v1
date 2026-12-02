import pytest

from conftest import model


def test_neopixel_clocks_get_every_effect_pwm_clocks_only_theirs():
    full = model.effect_list("cf6")
    pwm = model.effect_list("cf4")
    assert "Aurora" in full and "KITT" in full
    assert "Aurora" not in pwm and "KITT" not in pwm
    assert {"Static", "Rainbow", "Breath", "Candle"} <= set(pwm)
    assert len(full) == len(model.EFFECTS)


def test_effects_map_both_ways_and_refuse_what_the_clock_cannot_show():
    assert model.effect_label(15) == "Aurora"
    assert model.effect_label(99) is None
    assert model.effect_id("Aurora", "cf6") == 15
    assert model.effect_id("Aurora", "cf4") is None
    assert model.effect_id("No such", "cf6") is None


def test_light_settings_send_only_what_changes_and_clamp():
    assert model.light_settings(on=False) == {"lighting_enabled": False}
    payload = model.light_settings(on=True, brightness=300, rgb=(255, -4, 12.6), mode=2)
    assert payload == {
        "lighting_enabled": True,
        "lighting_brightness": 255,
        "lighting_red": 255,
        "lighting_green": 0,
        "lighting_blue": 13,
        "lighting_mode": 2,
    }


def test_messages_keep_plain_characters_and_limits():
    assert model.message_payload("  Sună la ușă!  ", 5) == {"text": "Sun la u!", "seconds": 5}
    assert model.message_payload("x" * 100, 9999) == {"text": "x" * 64, "seconds": 600}
    with pytest.raises(ValueError):
        model.message_payload("ăîș", 5)


def test_notify_payload_defaults_and_limits():
    assert model.notify_payload() == {"red": 255, "green": 255, "blue": 255, "pulses": 3, "tubes": True, "beeps": 0}
    payload = model.notify_payload(rgb=(0, 300, -5), pulses=99, tubes=False, beeps=9, text="  Ușa  deschisă ", seconds=0)
    assert payload == {
        "red": 0, "green": 255, "blue": 0, "pulses": 10, "tubes": False, "beeps": 5,
        "text": "Ua  deschis", "seconds": 1,
    }
    assert "text" not in model.notify_payload(text="ăîș"), "nothing printable: no text sent"


def test_overrides_show_the_new_value_until_the_clock_reports():
    devices = {"cf6": {"uid": "cf6", "display": {"on": True, "brightness": 80}}}
    overrides = model.Overrides()
    overrides.set("cf6", "display", "on", False, now=100.0, report="11:59:10")

    shown = overrides.apply(devices, now=101.0, reports={"cf6": "11:59:10"})
    assert shown["cf6"]["display"] == {"on": False, "brightness": 80}
    assert devices["cf6"]["display"]["on"] is True, "the reported data is not changed"

    # A new report came after the command: the clock's own value counts again.
    devices["cf6"]["display"]["on"] = False
    shown = overrides.apply(devices, now=110.0, reports={"cf6": "12:00:05"})
    assert shown["cf6"]["display"]["on"] is False
    devices["cf6"]["display"]["on"] = True  # a later real change shows
    shown = overrides.apply(devices, now=120.0, reports={"cf6": "12:01:05"})
    assert shown["cf6"]["display"]["on"] is True


def test_overrides_ignore_this_computers_clock():
    # The relay's clock is hours ahead of Home Assistant's: the override must still show.
    devices = {"cf6": {"uid": "cf6", "lighting": {"mode": 15}}}
    overrides = model.Overrides()
    overrides.set("cf6", "lighting", "mode", 2, now=1_000.0, report="2099-01-01T00:00:00Z")
    assert overrides.apply(devices, now=1_001.0, reports={"cf6": "2099-01-01T00:00:00Z"})["cf6"]["lighting"]["mode"] == 2


def test_overrides_expire_when_the_clock_never_reports():
    devices = {"cf4": {"uid": "cf4", "lighting": {"enabled": True}}}
    overrides = model.Overrides()
    overrides.set("cf4", "lighting", "enabled", False, now=0.0)
    assert overrides.apply(devices, now=30.0, reports={})["cf4"]["lighting"]["enabled"] is False
    assert overrides.apply(devices, now=91.0, reports={})["cf4"]["lighting"]["enabled"] is True


def test_a_newer_override_replaces_the_older_one_for_the_same_value():
    devices = {"cf6": {"uid": "cf6", "lighting": {"mode": 1}}}
    overrides = model.Overrides()
    overrides.set("cf6", "lighting", "mode", 2, now=10.0)
    overrides.set("cf6", "lighting", "mode", 15, now=11.0)
    assert overrides.apply(devices, now=12.0, reports={})["cf6"]["lighting"]["mode"] == 15


def test_show_payload_lights_and_celebration():
    assert model.show_payload(show="lights", at_epoch_ms=1764590003000, effect=15) == {
        "show": "lights",
        "at": 1764590003000,
        "seconds": 30,
        "tubes": True,
        "effect": 15,
    }
    celebration = model.show_payload(show="celebration", at_epoch_ms=5, seconds=999, tubes=False)
    assert celebration == {"show": "celebration", "at": 5, "seconds": 300, "tubes": False}, "seconds clamped, no effect"
    assert model.show_payload(show="celebration", at_epoch_ms=5, seconds=1)["seconds"] == 5


def test_show_payload_refuses_unknown_show_and_a_light_show_without_effect():
    with pytest.raises(ValueError, match="unknown_show"):
        model.show_payload(show="party", at_epoch_ms=0)
    with pytest.raises(ValueError, match="effect_required"):
        model.show_payload(show="lights", at_epoch_ms=0)


# ---- Alarm ----------------------------------------------------------------------------------------

WEEKLY = {
    "enabled": True, "hour": 6, "minute": 0, "weekly": True, "daysMask": 62,  # Mon-Fri
    "weeklyHours": [9, 7, 7, 7, 7, 7, 9], "weeklyMinutes": [0, 30, 30, 30, 30, 15, 0], "snooze": True,
}
DAILY = {"enabled": True, "hour": 6, "minute": 45, "weekly": False, "daysMask": 0}


def test_alarm_days_and_times_monday_first():
    assert model.alarm_days(WEEKLY) == ["mon", "tue", "wed", "thu", "fri"]
    assert model.alarm_day_times(WEEKLY)["fri"] == "07:15"
    assert model.alarm_time(WEEKLY) == (7, 30)
    assert model.alarm_days(DAILY) == list(model.WEEKDAYS)
    assert model.alarm_time(DAILY) == (6, 45)


def test_next_alarm_skips_days_off_and_times_past():
    from datetime import datetime, timezone

    friday_8am = datetime(2026, 12, 4, 8, 0, tzinfo=timezone.utc)  # a Friday, after 07:15
    assert model.next_alarm(WEEKLY, friday_8am) == datetime(2026, 12, 7, 7, 30, tzinfo=timezone.utc)
    friday_7am = datetime(2026, 12, 4, 7, 0, tzinfo=timezone.utc)
    assert model.next_alarm(WEEKLY, friday_7am) == datetime(2026, 12, 4, 7, 15, tzinfo=timezone.utc)
    assert model.next_alarm({**WEEKLY, "enabled": False}, friday_7am) is None
    assert model.next_alarm(DAILY, friday_8am) == datetime(2026, 12, 5, 6, 45, tzinfo=timezone.utc)


def test_alarm_payload_days_and_time():
    weekdays = model.alarm_payload(DAILY, days=["mon", "tue", "wed", "thu", "fri"], time=(7, 0))
    assert weekdays["alarm_weekly_enabled"] is True and weekdays["alarm_weekly_enabled_mask"] == 62
    assert weekdays["alarm_weekly_day1_hour"] == 7 and "alarm_weekly_day0_hour" not in weekdays
    every_day = model.alarm_payload(WEEKLY, days=list(model.WEEKDAYS))
    assert every_day == {"alarm_weekly_enabled": False, "alarm_hour": 7, "alarm_minute": 30}
    assert model.alarm_payload(DAILY, time=(5, 50)) == {"alarm_hour": 5, "alarm_minute": 50}
    weekly_time = model.alarm_payload(WEEKLY, time=(8, 0))
    assert weekly_time["alarm_weekly_day5_hour"] == 8 and "alarm_weekly_day6_hour" not in weekly_time
    assert model.alarm_payload(DAILY, enabled=False) == {"alarm_enabled": False}


def test_alarm_needs_a_day():
    import pytest

    with pytest.raises(ValueError):
        model.alarm_payload(DAILY, days=[])


def test_leds_mode():
    assert model.led_mode({"enabled": True, "nightOff": True}) == "auto"
    assert model.led_mode({"enabled": True, "nightOff": False}) == "on"
    assert model.led_mode({"enabled": False, "nightOff": True}) == "off"
    assert model.led_mode({}) is None
    assert model.led_mode_payload("auto") == {"lighting_enabled": True, "lighting_night_off": True}
    assert model.led_mode_payload("off") == {"lighting_enabled": False}

