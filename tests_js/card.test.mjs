// Tests for the dashboard card's helpers. Run: node --test tests_js/
import assert from "node:assert/strict";
import { test } from "node:test";

import { clockEntities, firstClockDevice, ledColour, percentOf, timeDigits } from "../custom_components/clockforge/frontend/clockforge-card.js";

const at = new Date("2026-12-02T21:05:09Z");

test("the tubes show Home Assistant's time zone, not the browser's", () => {
  assert.equal(timeDigits(at, "Europe/Bucharest"), "230509");
  assert.equal(timeDigits(at, "UTC"), "210509");
});

test("12-hour time blanks the leading zero, as the clocks do", () => {
  assert.equal(timeDigits(at, "America/New_York", true), " 40509");
  assert.equal(timeDigits(new Date("2026-12-02T00:30:00Z"), "UTC", true), "123000");
});

const entities = {
  "light.cf6_leds": { entity_id: "light.cf6_leds", device_id: "d6", platform: "clockforge", translation_key: "leds" },
  "switch.cf6_tubes": { entity_id: "switch.cf6_tubes", device_id: "d6", platform: "clockforge", translation_key: "tubes" },
  "switch.cf6_wake_on_motion": { entity_id: "switch.cf6_wake_on_motion", device_id: "d6", platform: "clockforge", translation_key: "wake_on_motion" },
  "select.cf6_led_effect": { entity_id: "select.cf6_led_effect", device_id: "d6", platform: "clockforge" },
  "sensor.cf6_outdoor_temperature": { entity_id: "sensor.cf6_outdoor_temperature", device_id: "d6", platform: "clockforge", translation_key: "outdoor_temperature" },
  "sensor.cf6_temperature": { entity_id: "sensor.cf6_temperature", device_id: "d6", platform: "clockforge", translation_key: "temperature" },
  "switch.cf6_party_on_music": { entity_id: "switch.cf6_party_on_music", device_id: "d6", platform: "clockforge", translation_key: "party" },
  "light.cf3_leds": { entity_id: "light.cf3_leds", device_id: "d3", platform: "clockforge", translation_key: "leds" },
  "light.kitchen": { entity_id: "light.kitchen", device_id: "d6", platform: "hue", translation_key: "leds" },
};

test("each control finds its own clock's entity", () => {
  assert.deepEqual(clockEntities(entities, "d6"), {
    leds: "light.cf6_leds",
    tubes: "switch.cf6_tubes",
    effect: "select.cf6_led_effect",
    temperature: "sensor.cf6_temperature",
    party: "switch.cf6_party_on_music",
  });
  assert.deepEqual(clockEntities(entities, "d3"), { leds: "light.cf3_leds" });
});

test("a new card starts on a ClockForge clock", () => {
  assert.equal(firstClockDevice(entities), "d6");
  assert.equal(firstClockDevice({ "light.kitchen": entities["light.kitchen"] }), undefined);
});

test("the LED dots take the light's colour, dark when off", () => {
  assert.equal(ledColour({ state: "on", attributes: { rgb_color: [255, 255, 255] } }), "rgb(255, 255, 255)");
  assert.equal(ledColour({ state: "off", attributes: { rgb_color: [255, 0, 0] } }), null);
  assert.equal(ledColour(undefined), null);
});

test("sliders show the share of the entity's own range", () => {
  assert.equal(percentOf(128, 0, 255), 50);
  assert.equal(percentOf(55, 10, 100), 50);
  assert.equal(percentOf(300, 0, 255), 100);
  assert.equal(percentOf("unavailable", 0, 255), 0);
});

test("the party switch is found by its entity id when the frontend has no translation key", () => {
  const entries = {
    "switch.clockforge_cf6_party_on_music": { entity_id: "switch.clockforge_cf6_party_on_music", device_id: "d6", platform: "clockforge" },
    "switch.clockforge_cf6_tubes": { entity_id: "switch.clockforge_cf6_tubes", device_id: "d6", platform: "clockforge" },
  };
  assert.deepEqual(clockEntities(entries, "d6"), {
    tubes: "switch.clockforge_cf6_tubes",
    party: "switch.clockforge_cf6_party_on_music",
  });
});

import { nextAlarmText, toggleDay, weekdayLetters } from "../custom_components/clockforge/frontend/clockforge-card.js";

test("tapping a day adds or removes it, Monday first, never leaving none", () => {
  assert.deepEqual(toggleDay(["fri", "mon"], "wed"), ["mon", "wed", "fri"]);
  assert.deepEqual(toggleDay(["mon", "wed"], "mon"), ["wed"]);
  assert.deepEqual(toggleDay(["sun"], "sun"), ["sun"]);
});

test("the next alarm reads today, tomorrow or the weekday, in Home Assistant's zone", () => {
  const now = new Date("2026-12-04T20:00:00Z"); // Friday 22:00 in Bucharest
  assert.equal(nextAlarmText("2026-12-05T05:30:00Z", now, "Europe/Bucharest"), "Tomorrow 07:30");
  assert.equal(nextAlarmText("2026-12-04T21:30:00Z", now, "Europe/Bucharest"), "Today 23:30");
  assert.equal(nextAlarmText("2026-12-07T05:30:00Z", now, "Europe/Bucharest"), "Mon 07:30");
  assert.equal(nextAlarmText("unknown", now, "UTC"), "");
});

test("weekday letters start on Monday", () => {
  assert.deepEqual(weekdayLetters("en"), ["M", "T", "W", "T", "F", "S", "S"]);
});

import { nextLedMode } from "../custom_components/clockforge/frontend/clockforge-card.js";

test("the LEDs button goes on, auto, off, on", () => {
  assert.equal(nextLedMode("on"), "auto");
  assert.equal(nextLedMode("auto"), "off");
  assert.equal(nextLedMode("off"), "on");
});

