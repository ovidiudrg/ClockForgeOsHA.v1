// ClockForge dashboard card: the clock's tubes showing Home Assistant's time, the glow of its LEDs,
// and Tile-style controls (tubes, LEDs, effect, brightness) with the room readings. Loaded by the
// integration itself (frontend.add_extra_js_url), so it appears in the card picker with no install.
//
//   type: custom:clockforge-card
//   device_id: <a ClockForge device>
//
// The helpers are exported for the tests in tests_js/ (run with node, no browser needed).

const VFD_MODELS = new Set(["CF3"]);
const TUBE_AMBER = [255, 138, 42];
const LED_FALLBACK = [255, 160, 60];

// The entity of each role on one clock: the integration's translation key, then the endings its
// entity ids get from the English names (Home Assistant may not pass the key to the frontend).
const ROLES = {
  tubes: ["switch", "tubes"],
  leds: ["light", "leds"],
  effect: ["select", "led_effect"],
  tubeBrightness: ["number", "tube_brightness"],
  temperature: ["sensor", "temperature"],
  humidity: ["sensor", "humidity"],
  motion: ["binary_sensor", "motion"],
  online: ["binary_sensor", "online"],
  party: ["switch", "party", "party_on_music"],
  ledsMode: ["select", "leds_mode"],
  alarm: ["switch", "alarm"],
  alarmSnooze: ["switch", "alarm_snooze"],
  alarmTime: ["time", "alarm_time"],
  nextAlarm: ["sensor", "next_alarm"],
};

// Longer keys that end like a role's key: never taken for that role by the entity id.
const ROLE_SUFFIX_CLASHES = ["_outdoor_temperature", "_outdoor_humidity"];

/** HH MM SS in `timeZone` as six characters; 12-hour when asked (leading blank, as the clocks do). */
export function timeDigits(date, timeZone, hour12 = false) {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone,
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: hour12 ? "h12" : "h23",
  }).formatToParts(date);
  const get = (type) => (parts.find((p) => p.type === type) || { value: "00" }).value.padStart(2, "0");
  let hour = get("hour");
  if (hour12 && hour.startsWith("0")) hour = ` ${hour[1]}`;
  return `${hour}${get("minute")}${get("second")}`;
}

/**
 * {role: entity_id} for one device, from hass.entities (the entity registry the frontend has). The
 * integration's translation key decides; the entity id's ending only for an entry without one
 * (so "_temperature" never picks the outdoor temperature).
 */
export function clockEntities(entities, deviceId) {
  const mine = Object.values(entities || {}).filter((e) => e.device_id === deviceId && e.platform === "clockforge");
  const found = {};
  for (const [role, [domain, key, ...endings]] of Object.entries(ROLES)) {
    const inDomain = mine.filter((e) => e.entity_id.startsWith(`${domain}.`));
    const entry =
      inDomain.find((e) => e.translation_key === key) ||
      inDomain.find(
        (e) =>
          !e.translation_key &&
          [key, ...endings].some((k) => e.entity_id.endsWith(`_${k}`)) &&
          !ROLE_SUFFIX_CLASHES.some((c) => e.entity_id.endsWith(c))
      );
    if (entry) found[role] = entry.entity_id;
  }
  return found;
}

/** The first ClockForge device, for a new card. */
export function firstClockDevice(entities) {
  const entry = Object.values(entities || {}).find((e) => e.platform === "clockforge" && e.device_id);
  return entry ? entry.device_id : undefined;
}

/** The colour of the LED glow: the light's colour when on, null when off. */
export function ledColour(lightState) {
  const rgb = ledRgb(lightState);
  return rgb ? `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})` : null;
}

function ledRgb(lightState) {
  if (!lightState || lightState.state !== "on") return null;
  const rgb = lightState.attributes.rgb_color;
  return Array.isArray(rgb) && rgb.length === 3 ? rgb : LED_FALLBACK;
}

/** 0-100 for a value between min and max. */
export function percentOf(value, min, max) {
  const v = Number(value);
  if (!Number.isFinite(v) || max <= min) return 0;
  return Math.round(Math.min(100, Math.max(0, ((v - min) / (max - min)) * 100)));
}

/** The LEDs mode after a tap on the LEDs button: on -> auto -> off -> on. */
export function nextLedMode(mode) {
  return mode === "on" ? "auto" : mode === "auto" ? "off" : "on";
}

const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

/** The days list after tapping `day`; never empty (the last day stays). */
export function toggleDay(days, day) {
  const set = new Set(days || []);
  if (set.has(day)) {
    if (set.size === 1) return [...set];
    set.delete(day);
  } else {
    set.add(day);
  }
  return WEEKDAYS.filter((d) => set.has(d));
}

/** "Today 07:30", "Tomorrow 07:30" or "Mon 07:30" for the next alarm, in `timeZone`. */
export function nextAlarmText(iso, now, timeZone, language = "en", hour12 = false) {
  const when = new Date(iso);
  if (!iso || Number.isNaN(when.getTime())) return "";
  const dayKey = (d) => new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(d);
  const time = new Intl.DateTimeFormat(language, { timeZone, hour: "2-digit", minute: "2-digit", hour12 }).format(when);
  const days = Math.round((Date.parse(dayKey(when)) - Date.parse(dayKey(now))) / 86400000);
  if (days === 0) return `Today ${time}`;
  if (days === 1) return `Tomorrow ${time}`;
  const weekday = new Intl.DateTimeFormat(language, { timeZone, weekday: "short" }).format(when);
  return `${weekday} ${time}`;
}

/** One-letter weekday names, Monday first, in `language`. */
export function weekdayLetters(language = "en") {
  const monday = Date.UTC(2026, 0, 5);
  return WEEKDAYS.map((_, i) =>
    new Intl.DateTimeFormat(language, { weekday: "narrow", timeZone: "UTC" }).format(new Date(monday + i * 86400000))
  );
}

const STYLE = `
  :host { --cf-radius: 12px; --cf-tint: rgba(var(--rgb-primary-text-color, 225, 225, 225), 0.06); }
  ha-card { overflow: visible; }
  .wrap { padding: 14px; display: flex; flex-direction: column; gap: 8px; }

  .head { display: flex; align-items: center; gap: 12px; }
  .badge { width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center; flex: none;
    background: rgba(var(--cf-rgb), 0.18); color: rgb(var(--cf-rgb)); transition: background .3s, color .3s; }
  .badge ha-icon { --mdc-icon-size: 22px; }
  .titles { flex: 1; min-width: 0; }
  .name { font-size: 16px; font-weight: 500; line-height: 20px; color: var(--primary-text-color);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .sub { font-size: 12px; line-height: 16px; color: var(--secondary-text-color); display: flex; align-items: center; gap: 6px; }
  .subtext { min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .head .hbtn { width: 36px; height: 36px; }
  .head { gap: 8px; }
  .head .titles { margin-right: 4px; }
  .live { width: 7px; height: 7px; border-radius: 50%; background: var(--disabled-color, #777); flex: none; }
  .live.on { background: var(--success-color, #43a047); box-shadow: 0 0 6px var(--success-color, #43a047); }

  .display { position: relative; border-radius: 14px; padding: 14px 10px 18px; cursor: pointer; outline: none;
    background: radial-gradient(120% 140% at 50% 0%, #1d140d 0%, #0b0806 70%); box-shadow: inset 0 1px 0 rgba(255,255,255,.04), inset 0 -20px 40px rgba(0,0,0,.5); }
  .display:focus-visible { box-shadow: 0 0 0 2px var(--primary-color); }
  .vfd.display { background: radial-gradient(120% 140% at 50% 0%, #0c1716 0%, #040807 70%); }
  .tubes { position: relative; z-index: 1; display: flex; justify-content: center; align-items: stretch; gap: 2.2%; }
  .tube { position: relative; flex: 0 1 40px; aspect-ratio: 0.58; border-radius: 40% 40% 14% 14% / 22% 22% 7% 7%;
    background:
      linear-gradient(90deg, rgba(255,255,255,.07) 0%, rgba(255,255,255,0) 22%, rgba(255,255,255,0) 78%, rgba(255,255,255,.05) 100%),
      repeating-linear-gradient(0deg, rgba(255,220,180,.035) 0 1px, transparent 1px 4px),
      repeating-linear-gradient(90deg, rgba(255,220,180,.035) 0 1px, transparent 1px 4px),
      linear-gradient(#1a120b, #0e0906);
    border: 1px solid rgba(255,190,130,.12); box-shadow: inset 0 0 12px rgba(0,0,0,.6); }
  .tube span { position: absolute; inset: 0; display: grid; place-items: center;
    font: 300 clamp(24px, 7.5vw, 40px)/1 "Roboto", "Segoe UI", sans-serif; }
  .ghost { color: rgba(255, 150, 70, 0.07); }
  .digit { color: transparent; transition: color .25s, text-shadow .25s; }
  .lit .digit { color: #ffd2a0;
    text-shadow: 0 0 2px #ffb15c, 0 0 6px #ff8a2a, 0 0 14px rgba(255, 110, 20, .85), 0 0 28px rgba(255, 80, 0, .45); }
  .vfd .tube { border-radius: 8px; border-color: rgba(120,255,230,.10);
    background: repeating-linear-gradient(90deg, rgba(120,255,230,.03) 0 1px, transparent 1px 3px), linear-gradient(#0a1514, #050b0a); }
  .vfd .ghost { color: rgba(80, 255, 220, 0.06); }
  .lit.vfd .digit { color: #c8fff3; text-shadow: 0 0 2px #7dffe6, 0 0 7px #3df0d0, 0 0 16px rgba(40, 220, 190, .6); }
  .sep { display: flex; flex-direction: column; justify-content: center; gap: 14%; flex: 0 0 8px; }
  .sep i { display: block; width: 6px; height: 6px; margin: 0 auto; border-radius: 50%; background: #2a1d13; }
  .lit .sep i { background: #ffb15c; box-shadow: 0 0 4px #ff8a2a, 0 0 10px rgba(255, 110, 20, .7); }
  .vfd .sep i { background: #0f2422; }
  .lit.vfd .sep i { background: #9ffff0; box-shadow: 0 0 4px #3df0d0, 0 0 10px rgba(40, 220, 190, .6); }
  .underglow { position: absolute; left: 10%; right: 10%; bottom: 6px; height: 14px; border-radius: 50%;
    background: rgb(var(--cf-led)); filter: blur(10px); opacity: 0; transition: opacity .4s, background .4s; }
  .underglow.on { opacity: .75; }
  .ledline { position: absolute; left: 18%; right: 18%; bottom: 9px; height: 2px; border-radius: 2px;
    background: rgb(var(--cf-led)); opacity: 0; transition: opacity .4s; }
  .ledline.on { opacity: .9; }

  .hbtn { width: 38px; height: 38px; flex: none; display: grid; place-items: center; border: none; border-radius: 50%;
    background: var(--cf-tint); color: var(--secondary-text-color); cursor: pointer; transition: background .2s, color .2s; }
  .hbtn ha-icon { --mdc-icon-size: 20px; }
  .hbtn.on { background: rgba(var(--cf-c), .2); color: rgb(var(--cf-c)); }
  .hbtn:disabled { opacity: .45; cursor: default; }
  .hbtn.playing { animation: cf-beat .5s ease-in-out infinite alternate; }
  @keyframes cf-beat { from { box-shadow: 0 0 0 0 rgba(var(--cf-c), .0); } to { box-shadow: 0 0 0 4px rgba(var(--cf-c), .35); } }
  @media (prefers-reduced-motion: reduce) { .hbtn.playing { animation: none; box-shadow: 0 0 0 3px rgba(var(--cf-c), .35); } }
  .hbtn:focus-visible { outline: none; box-shadow: 0 0 0 2px var(--primary-color); }
  .hbtn.open { box-shadow: inset 0 0 0 2px rgba(var(--cf-c), .7); }
  .hbtn.c-alarm:not(.on).open { box-shadow: inset 0 0 0 2px rgba(var(--rgb-primary-text-color, 225, 225, 225), .35); }
  .sliders { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }

  .slider { position: relative; height: 40px; border-radius: var(--cf-radius); background: var(--cf-tint); overflow: hidden;
    cursor: pointer; touch-action: none; outline: none; user-select: none; }
  .slider:focus-visible { box-shadow: 0 0 0 2px var(--primary-color); }
  .slider .fill { position: absolute; inset: 0 auto 0 0; width: 0; background: rgba(var(--cf-c), .32);
    box-shadow: inset -2px 0 0 rgba(var(--cf-c), .9); transition: width .15s; }
  .slider .row { position: relative; display: flex; align-items: center; gap: 10px; height: 100%; padding: 0 12px; font-size: 14px; }
  .slider ha-icon { --mdc-icon-size: 20px; color: rgb(var(--cf-c)); }
  .slider .label { flex: 1; color: var(--primary-text-color); }
  .slider .value { color: var(--secondary-text-color); font-variant-numeric: tabular-nums; }
  .slider.off { opacity: .45; cursor: default; }
  .slider.dim .fill { background: rgba(var(--rgb-primary-text-color, 225, 225, 225), .10); }
  .slider.dim ha-icon { color: var(--secondary-text-color); }

  .effect { position: relative; }
  .select { display: flex; align-items: center; gap: 10px; width: 100%; height: 40px; padding: 0 12px; border: none;
    border-radius: var(--cf-radius); background: var(--cf-tint); color: var(--primary-text-color); font: inherit; cursor: pointer; }
  .select:disabled { opacity: .45; cursor: default; }
  .select:focus-visible { outline: none; box-shadow: 0 0 0 2px var(--primary-color); }
  .select ha-icon { --mdc-icon-size: 20px; color: var(--secondary-text-color); transition: transform .2s; }
  .select .label { flex: 1; text-align: left; font-size: 14px; }
  .select .current { font-size: 14px; color: var(--secondary-text-color); }
  .effect.open .chev { transform: rotate(180deg); }
  .menu { position: absolute; z-index: 5; left: 0; right: 0; top: calc(100% + 6px); max-height: 264px; overflow-y: auto;
    padding: 6px; border-radius: var(--cf-radius); background: var(--card-background-color, #1c1c1c);
    border: 1px solid var(--divider-color, #3a3a3a); box-shadow: 0 8px 24px rgba(0,0,0,.45); display: none; }
  .effect.open .menu { display: grid; grid-template-columns: 1fr 1fr; gap: 2px; }
  .menu button { display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 10px; border: none; border-radius: 8px;
    background: transparent; color: var(--primary-text-color); font: inherit; font-size: 14px; text-align: left; cursor: pointer; }
  .menu button:hover, .menu button:focus-visible { outline: none; background: var(--cf-tint); }
  .menu button.current { background: rgba(var(--cf-c, 255, 138, 42), .18); }
  .menu button ha-icon { --mdc-icon-size: 18px; color: rgb(var(--cf-c, 255, 138, 42)); visibility: hidden; }
  .menu button.current ha-icon { visibility: visible; }

  .alarm { display: grid; gap: 10px; padding: 12px; border-radius: var(--cf-radius); background: var(--cf-tint); }
  .al-top { display: flex; align-items: center; gap: 12px; }
  .al-icon { width: 36px; height: 36px; flex: none; display: grid; place-items: center; border-radius: 50%;
    background: rgba(var(--cf-a), .16); color: rgb(var(--cf-a)); transition: background .2s, color .2s; }
  .al-icon ha-icon { --mdc-icon-size: 20px; }
  .alarm.off .al-icon { background: var(--cf-tint); color: var(--secondary-text-color); }
  .al-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
  .al-time { position: relative; align-self: flex-start; font: 300 32px/1.05 "Roboto", "Segoe UI", sans-serif;
    letter-spacing: .5px; color: var(--primary-text-color); cursor: pointer; font-variant-numeric: tabular-nums; }
  .alarm.off .al-time { color: var(--secondary-text-color); }
  .al-time input { position: absolute; inset: 0; opacity: 0; cursor: pointer; width: 100%; }
  .al-next { font-size: 12px; color: var(--secondary-text-color); }
  .toggle { position: relative; width: 44px; height: 24px; flex: none; border: none; border-radius: 12px; padding: 0;
    background: rgba(var(--rgb-primary-text-color, 225, 225, 225), .18); cursor: pointer; transition: background .2s; }
  .toggle::after { content: ""; position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%;
    background: #fff; box-shadow: 0 1px 3px rgba(0,0,0,.4); transition: transform .2s; }
  .toggle.on { background: rgb(var(--cf-a)); }
  .toggle.on::after { transform: translateX(20px); }
  .toggle:focus-visible { outline: none; box-shadow: 0 0 0 2px var(--primary-color); }
  .days { display: grid; grid-template-columns: repeat(7, 1fr); gap: 6px; }
  .day { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px; height: 38px;
    border: none; border-radius: 10px; background: rgba(var(--rgb-primary-text-color, 225, 225, 225), .05);
    color: var(--secondary-text-color); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; transition: background .2s, color .2s; }
  .day small { font-size: 9px; font-weight: 400; opacity: .85; }
  .day.on { background: rgba(var(--cf-a), .2); color: rgb(var(--cf-a)); box-shadow: inset 0 0 0 1px rgba(var(--cf-a), .45); }
  .alarm.off .day.on { background: rgba(var(--rgb-primary-text-color, 225, 225, 225), .10); color: var(--primary-text-color); box-shadow: none; }
  .day:focus-visible { outline: none; box-shadow: 0 0 0 2px var(--primary-color); }
  .al-foot { display: flex; align-items: center; gap: 8px; }
  .al-mode { flex: 1; font-size: 12px; color: var(--secondary-text-color); }
  .pill { display: inline-flex; align-items: center; gap: 5px; height: 28px; padding: 0 10px; border: none; border-radius: 14px;
    background: rgba(var(--rgb-primary-text-color, 225, 225, 225), .06); color: var(--secondary-text-color); font: inherit; font-size: 12px; cursor: pointer; }
  .pill ha-icon { --mdc-icon-size: 16px; }
  .pill.on { background: rgba(var(--cf-a), .18); color: rgb(var(--cf-a)); }

  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 5px; height: 28px; padding: 0 10px; border-radius: 14px;
    background: var(--cf-tint); font-size: 12px; color: var(--primary-text-color); }
  .chip ha-icon { --mdc-icon-size: 16px; color: var(--secondary-text-color); }
  .chip.active ha-icon { color: var(--state-active-color, #fdd835); }
  .hidden { display: none !important; }
`;

const HTML = `
  <ha-card><div class="wrap">
    <div class="head">
      <div class="badge"><ha-icon icon="mdi:clock-digital"></ha-icon></div>
      <div class="titles"><div class="name"></div><div class="sub"><span class="live"></span><span class="subtext"></span></div></div>
      <button class="hbtn c-tubes" aria-label="Tubes"><ha-icon icon="mdi:numeric"></ha-icon></button>
      <button class="hbtn c-leds" aria-label="LEDs"><ha-icon icon="mdi:led-strip-variant"></ha-icon></button>
      <button class="hbtn c-party hidden" aria-label="Party on music"><ha-icon icon="mdi:party-popper"></ha-icon></button>
      <button class="hbtn c-alarm hidden" aria-label="Alarm settings" aria-expanded="false"><ha-icon icon="mdi:alarm"></ha-icon></button>
    </div>
    <div class="display" tabindex="0" role="button" aria-label="Tubes on or off">
      <div class="tubes">
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
        <div class="sep"><i></i><i></i></div>
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
        <div class="sep"><i></i><i></i></div>
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
        <div class="tube"><span class="ghost">8</span><span class="digit"></span></div>
      </div>
      <div class="underglow"></div><div class="ledline"></div>
    </div>
    <div class="effect s-effect">
      <button class="select" aria-haspopup="listbox" aria-expanded="false"><ha-icon icon="mdi:palette-outline"></ha-icon>
        <span class="label">Effect</span><span class="current"></span><ha-icon class="chev" icon="mdi:chevron-down"></ha-icon></button>
      <div class="menu" role="listbox" aria-label="LED effect"></div>
    </div>
    <div class="sliders">
    <div class="slider sl-leds" tabindex="0" role="slider" aria-label="LED brightness" aria-valuemin="0" aria-valuemax="100">
      <div class="fill"></div><div class="row"><ha-icon icon="mdi:brightness-6"></ha-icon><span class="label">LEDs</span><span class="value"></span></div>
    </div>
    <div class="slider sl-tubes" tabindex="0" role="slider" aria-label="Tube brightness" aria-valuemin="0" aria-valuemax="100">
      <div class="fill"></div><div class="row"><ha-icon icon="mdi:lightbulb-on-outline"></ha-icon><span class="label">Tubes</span><span class="value"></span></div>
    </div>
    </div>
    <div class="alarm hidden">
      <div class="al-top">
        <div class="al-icon"><ha-icon icon="mdi:alarm"></ha-icon></div>
        <div class="al-main">
          <label class="al-time"><span class="al-time-text">--:--</span><input type="time" aria-label="Alarm time"></label>
          <span class="al-next"></span>
        </div>
        <button class="toggle al-toggle" role="switch" aria-label="Alarm"></button>
      </div>
      <div class="days"></div>
      <div class="al-foot">
        <span class="al-mode"></span>
        <button class="pill al-snooze"><ha-icon icon="mdi:alarm-snooze"></ha-icon><span>Snooze</span></button>
      </div>
    </div>
    <div class="chips"></div>
  </div></ha-card>`;

if (typeof HTMLElement !== "undefined" && !customElements.get("clockforge-card")) {
  const rgbVar = (rgb) => rgb.join(", ");

  class ClockForgeCard extends HTMLElement {
    static getStubConfig(hass) {
      return { device_id: firstClockDevice(hass && hass.entities) };
    }

    static getConfigElement() {
      return document.createElement("clockforge-card-editor");
    }

    setConfig(config) {
      if (!config || !config.device_id) throw new Error("Choose a ClockForge clock (device_id)");
      this._config = config;
      if (this._hass) this._render();
    }

    set hass(hass) {
      this._hass = hass;
      this._render();
    }

    getCardSize() {
      return 7;
    }

    getGridOptions() {
      return { columns: 12, min_columns: 6, rows: "auto" };
    }

    connectedCallback() {
      this._timer = setInterval(() => this._tick(), 1000);
      if (this._closeMenu) document.addEventListener("click", this._closeMenu);
    }

    disconnectedCallback() {
      clearInterval(this._timer);
      if (this._closeMenu) document.removeEventListener("click", this._closeMenu);
    }

    _state(role) {
      const id = this._entities && this._entities[role];
      return id ? this._hass.states[id] : undefined;
    }

    _call(domain, service, data) {
      if (data.entity_id) this._hass.callService(domain, service, data);
    }

    _build() {
      this.attachShadow({ mode: "open" });
      this.shadowRoot.innerHTML = `<style>${STYLE}</style>${HTML}`;
      const $ = (s) => this.shadowRoot.querySelector(s);
      this._el = {
        card: $("ha-card"), name: $(".name"), live: $(".live"), subtext: $(".subtext"), display: $(".display"),
        digits: [...this.shadowRoot.querySelectorAll(".digit")], underglow: $(".underglow"), ledline: $(".ledline"),
        cTubes: $(".c-tubes"), cLeds: $(".c-leds"), cParty: $(".c-party"), cAlarm: $(".c-alarm"), sEffect: $(".s-effect"), effectBtn: $(".select"), effectNow: $(".current"), menu: $(".menu"),
        slLeds: $(".sl-leds"), slTubes: $(".sl-tubes"), chips: $(".chips"),
        alarm: $(".alarm"), alTimeText: $(".al-time-text"), alTimeInput: $(".al-time input"), alNext: $(".al-next"),
        alToggle: $(".al-toggle"), days: $(".days"), alMode: $(".al-mode"), alSnooze: $(".al-snooze"),
      };
      const e = this._el;
      const toggleTubes = () => this._call("switch", "toggle", { entity_id: this._entities.tubes });
      e.display.addEventListener("click", toggleTubes);
      e.display.addEventListener("keydown", (ev) => (ev.key === "Enter" || ev.key === " ") && (ev.preventDefault(), toggleTubes()));
      e.cTubes.addEventListener("click", toggleTubes);
      e.cLeds.addEventListener("click", () => {
        // With the LEDs mode: On -> Auto -> Off -> On. Without it (older relay): on/off.
        const mode = this._state("ledsMode");
        if (mode && mode.state !== "unavailable") {
          this._call("select", "select_option", { entity_id: this._entities.ledsMode, option: nextLedMode(mode.state) });
        } else {
          this._call("light", "toggle", { entity_id: this._entities.leds });
        }
      });
      e.cParty.addEventListener("click", () => this._call("switch", "toggle", { entity_id: this._entities.party }));
      e.alToggle.addEventListener("click", () => this._call("switch", "toggle", { entity_id: this._entities.alarm }));
      // The alarm settings open under the clock from the header button and close again from it;
      // the card remembers it per clock in this browser.
      e.cAlarm.addEventListener("click", () => {
        this._alarmOpen = !this._alarmOpen;
        try {
          localStorage.setItem(`clockforge-card-alarm-${this._config.device_id}`, this._alarmOpen ? "1" : "0");
        } catch (_err) {
          /* private window: it just is not remembered */
        }
        this._renderAlarm(e.display.classList.contains("vfd"));
      });
      e.alSnooze.addEventListener("click", () => this._call("switch", "toggle", { entity_id: this._entities.alarmSnooze }));
      e.alTimeInput.addEventListener("change", () => {
        if (!e.alTimeInput.value) return;
        this._call("time", "set_value", { entity_id: this._entities.alarmTime, time: `${e.alTimeInput.value}:00` });
      });
      e.alTimeInput.addEventListener("click", () => {
        try {
          e.alTimeInput.showPicker();
        } catch (_err) {
          /* the browser opens its own picker */
        }
      });
      const letters = weekdayLetters((this._hass && this._hass.locale && this._hass.locale.language) || "en");
      e.days.replaceChildren(
        ...WEEKDAYS.map((day, i) => {
          const b = document.createElement("button");
          b.className = "day";
          b.dataset.day = day;
          b.setAttribute("aria-label", day);
          b.append(Object.assign(document.createElement("span"), { textContent: letters[i] }), document.createElement("small"));
          b.addEventListener("click", () => {
            const alarm = this._state("alarm");
            if (!alarm) return;
            const days = toggleDay(alarm.attributes.days, day);
            this._hass.callService("clockforge", "set_alarm", { device_id: this._config.device_id, days });
          });
          return b;
        })
      );
      const setOpen = (open) => {
        e.sEffect.classList.toggle("open", open);
        e.effectBtn.setAttribute("aria-expanded", String(open));
        if (open) (e.menu.querySelector("button.current") || e.menu.querySelector("button"))?.focus();
      };
      e.effectBtn.addEventListener("click", () => setOpen(!e.sEffect.classList.contains("open")));
      e.menu.addEventListener("click", (ev) => {
        const item = ev.target.closest("button");
        if (!item) return;
        setOpen(false);
        e.effectNow.textContent = item.dataset.option;
        this._call("select", "select_option", { entity_id: this._entities.effect, option: item.dataset.option });
      });
      e.sEffect.addEventListener("keydown", (ev) => {
        if (ev.key === "Escape") {
          setOpen(false);
          e.effectBtn.focus();
        }
      });
      this._closeMenu = (ev) => {
        if (!ev.composedPath().includes(e.sEffect)) setOpen(false);
      };
      document.addEventListener("click", this._closeMenu);
      this._wireSlider(e.slLeds, (pct) => this._call("light", "turn_on", { entity_id: this._entities.leds, brightness_pct: Math.max(1, pct) }));
      this._wireSlider(e.slTubes, (pct) => {
        const tb = this._state("tubeBrightness");
        if (!tb) return;
        const min = Number(tb.attributes.min ?? 10);
        const max = Number(tb.attributes.max ?? 100);
        const step = Number(tb.attributes.step ?? 1);
        const value = Math.round((min + ((max - min) * pct) / 100) / step) * step;
        this._call("number", "set_value", { entity_id: this._entities.tubeBrightness, value });
      });
    }

    // A Tile-style slider: drag or click to set, arrows step by 5; the value goes out on release.
    _wireSlider(el, send) {
      const show = (pct) => {
        el.querySelector(".fill").style.width = `${pct}%`;
        el.querySelector(".value").textContent = `${pct}%`;
        el.setAttribute("aria-valuenow", String(pct));
      };
      const fromEvent = (ev) => {
        const r = el.getBoundingClientRect();
        return Math.round(Math.min(100, Math.max(0, ((ev.clientX - r.left) / r.width) * 100)));
      };
      el.addEventListener("pointerdown", (ev) => {
        if (el.classList.contains("off")) return;
        el.setPointerCapture(ev.pointerId);
        el._dragging = true;
        show(fromEvent(ev));
      });
      el.addEventListener("pointermove", (ev) => el._dragging && show(fromEvent(ev)));
      const release = (ev) => {
        if (!el._dragging) return;
        el._dragging = false;
        const pct = fromEvent(ev);
        show(pct);
        send(pct);
      };
      el.addEventListener("pointerup", release);
      el.addEventListener("pointercancel", () => (el._dragging = false));
      el.addEventListener("keydown", (ev) => {
        if (el.classList.contains("off") || (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight")) return;
        ev.preventDefault();
        const now = Number(el.getAttribute("aria-valuenow") || 0);
        const pct = Math.min(100, Math.max(0, now + (ev.key === "ArrowRight" ? 5 : -5)));
        show(pct);
        send(pct);
      });
      el._show = show;
    }

    _tick() {
      if (!this._el || !this._hass) return;
      const tz = this._hass.config && this._hass.config.time_zone;
      const hour12 = this._hass.locale && this._hass.locale.time_format === "12";
      const digits = timeDigits(new Date(), tz, hour12);
      this._el.digits.forEach((el, i) => (el.textContent = digits[i] === " " ? "" : digits[i]));
    }

    _renderAlarm(vfd) {
      const e = this._el;
      const alarm = this._state("alarm");
      if (this._alarmOpen === undefined) {
        try {
          this._alarmOpen = localStorage.getItem(`clockforge-card-alarm-${this._config.device_id}`) === "1";
        } catch (_err) {
          this._alarmOpen = false;
        }
      }
      e.cAlarm.classList.toggle("hidden", !alarm);
      e.alarm.classList.toggle("hidden", !alarm || !this._alarmOpen);
      if (!alarm) return;
      const alarmOn = alarm.state === "on";
      e.cAlarm.classList.toggle("on", alarmOn);
      e.cAlarm.classList.toggle("open", this._alarmOpen);
      e.cAlarm.setAttribute("aria-expanded", String(this._alarmOpen));
      e.cAlarm.querySelector("ha-icon").setAttribute("icon", alarmOn ? "mdi:alarm" : "mdi:alarm-off");
      e.cAlarm.style.setProperty("--cf-c", rgbVar(vfd ? [61, 240, 208] : TUBE_AMBER));
      const usable = alarm.state !== "unavailable";
      const on = alarm.state === "on";
      const a = alarm.attributes;
      e.alarm.style.setProperty("--cf-a", rgbVar(vfd ? [61, 240, 208] : TUBE_AMBER));
      e.alarm.classList.toggle("off", !on);
      e.alToggle.classList.toggle("on", on);
      e.alToggle.setAttribute("aria-checked", String(on));
      e.alToggle.disabled = !usable;
      e.alTimeText.textContent = a.time || "--:--";
      if (this.shadowRoot.activeElement !== e.alTimeInput) e.alTimeInput.value = a.time || "";
      e.alTimeInput.disabled = !usable || !this._entities.alarmTime;
      const next = this._state("nextAlarm");
      const hass = this._hass;
      const tz = hass.config && hass.config.time_zone;
      const lang = (hass.locale && hass.locale.language) || "en";
      const hour12 = hass.locale && hass.locale.time_format === "12";
      const nextText = on && next && next.state && next.state !== "unknown" ? nextAlarmText(next.state, new Date(), tz, lang, hour12) : "";
      e.alNext.textContent = on ? (nextText ? `Next · ${nextText}` : "On") : "Off";
      e.cAlarm.title = on ? `Alarm ${a.time || ""}${nextText ? ` · Next ${nextText}` : ""}` : "Alarm off";
      const days = new Set(a.days || []);
      const times = a.times || {};
      const distinct = new Set(Object.values(times)).size > 1;
      e.days.querySelectorAll(".day").forEach((b) => {
        const day = b.dataset.day;
        b.classList.toggle("on", days.has(day));
        b.setAttribute("aria-pressed", String(days.has(day)));
        b.disabled = !usable;
        b.querySelector("small").textContent = distinct && days.has(day) ? times[day] || "" : "";
      });
      e.alMode.textContent = days.size === 7 ? "Every day" : days.size === 5 && !days.has("sat") && !days.has("sun") ? "Weekdays" : days.size === 2 && days.has("sat") && days.has("sun") ? "Weekends" : `${days.size} days a week`;
      const snooze = this._state("alarmSnooze");
      e.alSnooze.classList.toggle("hidden", !snooze);
      e.alSnooze.classList.toggle("on", Boolean(snooze && snooze.state === "on"));
      e.alSnooze.disabled = !usable;
    }

    _render() {
      if (!this._config || !this._hass) return;
      if (!this._el) this._build();
      const hass = this._hass;
      const e = this._el;
      this._entities = clockEntities(hass.entities, this._config.device_id);
      const device = (hass.devices || {})[this._config.device_id] || {};
      const vfd = VFD_MODELS.has(String(device.model || "").toUpperCase());
      e.name.textContent = this._config.name || device.name_by_user || device.name || "ClockForge";
      e.display.classList.toggle("vfd", vfd);

      const leds = this._state("leds");
      const ledsRgb = ledRgb(leds);
      const accent = ledsRgb || (vfd ? [61, 240, 208] : TUBE_AMBER);
      this.style.setProperty("--cf-rgb", rgbVar(accent));
      this.style.setProperty("--cf-led", rgbVar(ledsRgb || LED_FALLBACK));

      const online = this._state("online");
      const isOnline = !online || online.state === "on";
      const effect = this._state("effect");
      const effectName = effect && effect.state !== "unavailable" && effect.state !== "unknown" ? effect.state : "";
      e.live.classList.toggle("on", isOnline);
      const party = this._state("party");
      const partyUsable = Boolean(party && party.state !== "unavailable");
      const partyOn = partyUsable && party.state === "on";
      const playing = partyOn && party.attributes.playing === true;
      const bpm = playing && party.attributes.bpm ? `Party · ${party.attributes.bpm} BPM` : playing ? "Party" : "";
      e.subtext.textContent = [isOnline ? "Online" : "Offline", bpm || (ledsRgb && effectName ? effectName : "")].filter(Boolean).join(" · ");
      e.cParty.classList.toggle("hidden", !party);
      e.cParty.classList.toggle("on", partyOn);
      e.cParty.classList.toggle("playing", playing);
      e.cParty.disabled = !partyUsable;
      e.cParty.style.setProperty("--cf-c", rgbVar([171, 71, 188]));
      e.cParty.title = `Party on music: ${!party ? "—" : !partyUsable ? "unavailable" : partyOn ? (playing ? "playing now" : "on") : "off"}`;
      e.cParty.setAttribute("aria-pressed", String(partyOn));

      const tubes = this._state("tubes");
      const tubesOn = Boolean(tubes && tubes.state === "on");
      e.display.classList.toggle("lit", tubesOn);
      e.cTubes.classList.toggle("on", tubesOn);
      e.cTubes.style.setProperty("--cf-c", rgbVar(vfd ? [61, 240, 208] : TUBE_AMBER));
      e.cTubes.title = `Tubes: ${tubes ? (tubes.state === "unavailable" ? "unavailable" : tubesOn ? "on" : "off") : "—"}`;
      e.cTubes.setAttribute("aria-pressed", String(tubesOn));
      e.cTubes.disabled = !tubes || tubes.state === "unavailable";

      e.underglow.classList.toggle("on", Boolean(ledsRgb));
      e.ledline.classList.toggle("on", Boolean(ledsRgb));
      e.cLeds.classList.toggle("on", Boolean(ledsRgb));
      e.cLeds.style.setProperty("--cf-c", rgbVar(ledsRgb || LED_FALLBACK));
      const ledsUsable = Boolean(leds && leds.state !== "unavailable");
      const mode = this._state("ledsMode");
      const modeName = mode && mode.state !== "unavailable" ? mode.state : null;
      e.cLeds.querySelector("ha-icon").setAttribute(
        "icon",
        modeName === "auto" ? "mdi:theme-light-dark" : modeName === "off" || (!modeName && !ledsRgb) ? "mdi:led-strip-variant-off" : "mdi:led-strip-variant"
      );
      if (modeName) e.cLeds.classList.toggle("on", modeName !== "off");
      e.cLeds.title = modeName
        ? `LEDs: ${modeName === "auto" ? "auto (off at night)" : modeName} — tap for ${nextLedMode(modeName)}`
        : `LEDs: ${!leds ? "—" : !ledsUsable ? "unavailable" : ledsRgb ? "on" : "off"}`;
      e.cLeds.setAttribute("aria-pressed", String(Boolean(ledsRgb)));
      e.cLeds.disabled = !ledsUsable;

      e.slLeds.style.setProperty("--cf-c", rgbVar(ledsRgb || LED_FALLBACK));
      e.slLeds.classList.toggle("off", !ledsUsable);
      e.slLeds.classList.toggle("dim", ledsUsable && !ledsRgb);
      if (ledsUsable && !e.slLeds._dragging) {
        e.slLeds._show(percentOf(leds.attributes.brightness ?? 0, 0, 255));
      }

      e.sEffect.classList.toggle("hidden", !effect);
      if (effect) {
        const options = effect.attributes.options || [];
        if (e.menu.dataset.options !== options.join("|")) {
          e.menu.replaceChildren(
            ...options.map((o) => {
              const item = document.createElement("button");
              item.setAttribute("role", "option");
              item.dataset.option = o;
              const check = document.createElement("ha-icon");
              check.setAttribute("icon", "mdi:check");
              item.append(check, document.createTextNode(o));
              return item;
            })
          );
          e.menu.dataset.options = options.join("|");
        }
        e.menu.querySelectorAll("button").forEach((b) => {
          const isCurrent = b.dataset.option === effect.state;
          b.classList.toggle("current", isCurrent);
          b.setAttribute("aria-selected", String(isCurrent));
        });
        e.sEffect.style.setProperty("--cf-c", rgbVar(ledsRgb || (vfd ? [61, 240, 208] : TUBE_AMBER)));
        e.effectNow.textContent = effectName;
        e.effectBtn.disabled = effect.state === "unavailable";
      }

      const tb = this._state("tubeBrightness");
      e.slTubes.classList.toggle("hidden", !tb);
      e.slTubes.style.setProperty("--cf-c", rgbVar(vfd ? [61, 240, 208] : TUBE_AMBER));
      const tbUsable = Boolean(tb && tb.state !== "unavailable");
      // With auto night mode the slider sets the night or the day level, whichever is in use now.
      const setting = tb && tb.attributes.setting;
      e.slTubes.querySelector(".label").textContent = setting === "night" || setting === "day" ? `Tubes · ${setting}` : "Tubes";
      e.slTubes.classList.toggle("off", !tbUsable);
      if (tbUsable && !e.slTubes._dragging) {
        e.slTubes._show(percentOf(tb.state, Number(tb.attributes.min ?? 10), Number(tb.attributes.max ?? 100)));
      }

      this._renderAlarm(vfd);

      const chips = [];
      const reading = (role, icon) => {
        const s = this._state(role);
        if (!s || s.state === "unavailable" || s.state === "unknown") return;
        const text = hass.formatEntityState ? hass.formatEntityState(s) : `${s.state} ${s.attributes.unit_of_measurement || ""}`.trim();
        chips.push({ icon, text });
      };
      reading("temperature", "mdi:thermometer");
      reading("humidity", "mdi:water-percent");
      const motion = this._state("motion");
      if (motion && motion.state !== "unavailable") {
        chips.push({ icon: motion.state === "on" ? "mdi:motion-sensor" : "mdi:motion-sensor-off", text: motion.state === "on" ? "Motion" : "No motion", active: motion.state === "on" });
      }
      e.chips.replaceChildren(
        ...chips.map(({ icon, text, active }) => {
          const chip = document.createElement("span");
          chip.className = active ? "chip active" : "chip";
          const ic = document.createElement("ha-icon");
          ic.setAttribute("icon", icon);
          chip.append(ic, document.createTextNode(text));
          return chip;
        })
      );
      e.chips.classList.toggle("hidden", chips.length === 0);

      this._tick();
    }
  }

  class ClockForgeCardEditor extends HTMLElement {
    setConfig(config) {
      this._config = config;
      this._render();
    }

    set hass(hass) {
      this._hass = hass;
      this._render();
    }

    _render() {
      if (!this._hass || !this._config) return;
      if (!this._selector) {
        this._selector = document.createElement("ha-selector");
        this._selector.selector = { device: { integration: "clockforge" } };
        this._selector.label = "Clock";
        this._selector.addEventListener("value-changed", (ev) => {
          const config = { ...this._config, device_id: ev.detail.value };
          this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
        });
        this.appendChild(this._selector);
      }
      this._selector.hass = this._hass;
      this._selector.value = this._config.device_id;
    }
  }

  customElements.define("clockforge-card", ClockForgeCard);
  customElements.define("clockforge-card-editor", ClockForgeCardEditor);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "clockforge-card",
    name: "ClockForge",
    description: "The clock's tubes with Home Assistant's time, its LEDs and controls.",
    preview: true,
  });
}
