// ClockForge dashboard card: the clock's tubes showing Home Assistant's time, its LEDs, and the
// controls (tubes, LEDs, brightness, effect) with a few readings. Loaded by the integration itself
// (frontend.add_extra_js_url), so it appears in the card picker with no separate install.
//
//   type: custom:clockforge-card
//   device_id: <a ClockForge device>
//
// The helpers are exported for the tests in tests_js/ (run with node, no browser needed).

const LED_COUNT = 6;
const VFD_MODELS = new Set(["CF3"]);

// The entity of each role on one clock, by the integration's translation keys.
const ROLES = {
  tubes: ["switch", "tubes"],
  leds: ["light", "leds"],
  effect: ["select", "led_effect"],
  tubeBrightness: ["number", "tube_brightness"],
  temperature: ["sensor", "temperature"],
  humidity: ["sensor", "humidity"],
  motion: ["binary_sensor", "motion"],
  online: ["binary_sensor", "online"],
};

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
  for (const [role, [domain, key]] of Object.entries(ROLES)) {
    const inDomain = mine.filter((e) => e.entity_id.startsWith(`${domain}.`));
    const entry =
      inDomain.find((e) => e.translation_key === key) ||
      inDomain.find((e) => !e.translation_key && e.entity_id.endsWith(`_${key}`) && !ROLE_SUFFIX_CLASHES.some((c) => e.entity_id.endsWith(c)));
    if (entry) found[role] = entry.entity_id;
  }
  return found;
}

// Longer keys that end like a role's key: never taken for that role by the entity id.
const ROLE_SUFFIX_CLASHES = ["_outdoor_temperature", "_outdoor_humidity"];

/** The first ClockForge device, for a new card. */
export function firstClockDevice(entities) {
  const entry = Object.values(entities || {}).find((e) => e.platform === "clockforge" && e.device_id);
  return entry ? entry.device_id : undefined;
}

/** The colour of the LED dots: the light's colour when on, null when off. */
export function ledColour(lightState) {
  if (!lightState || lightState.state !== "on") return null;
  const rgb = lightState.attributes.rgb_color;
  return Array.isArray(rgb) && rgb.length === 3 ? `rgb(${rgb[0]}, ${rgb[1]}, ${rgb[2]})` : "rgb(255, 160, 60)";
}

const STYLE = `
  ha-card { padding: 16px; display: flex; flex-direction: column; gap: 14px; }
  .head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .name { font-size: 18px; font-weight: 500; color: var(--primary-text-color); }
  .status { font-size: 12px; color: var(--secondary-text-color); display: flex; align-items: center; gap: 6px; }
  .dot { width: 8px; height: 8px; border-radius: 50%; background: var(--disabled-text-color, #888); }
  .dot.on { background: var(--success-color, #43a047); }
  .tubes { display: flex; justify-content: center; align-items: center; gap: 6px; padding: 14px 10px;
    border-radius: 14px; background: #120c08; cursor: pointer; }
  .tubes.vfd { background: #050b0b; }
  .tube { width: 15%; max-width: 46px; aspect-ratio: 0.62; display: flex; align-items: center; justify-content: center;
    border-radius: 12px 12px 8px 8px; border: 1px solid #3a2a1c; background: linear-gradient(#1f150d, #140d08);
    font: 600 clamp(22px, 7vw, 40px)/1 "Roboto Mono", ui-monospace, monospace; color: rgba(255, 150, 60, 0.08); }
  .vfd .tube { border-radius: 6px; border-color: #12302e; background: #081413; color: rgba(80, 255, 220, 0.06); }
  .lit .tube { color: #ff9a3c; text-shadow: 0 0 6px rgba(255, 120, 30, 0.9), 0 0 16px rgba(255, 90, 10, 0.6); }
  .lit.vfd .tube { color: #6effe0; text-shadow: 0 0 6px rgba(60, 255, 210, 0.85), 0 0 14px rgba(40, 220, 190, 0.5); }
  .sep { width: 6px; height: 6px; border-radius: 50%; background: #3a2a1c; align-self: center; }
  .lit .sep { background: #ff8a2a; box-shadow: 0 0 6px #ff7a1a; }
  .vfd .sep { background: #12302e; }
  .lit.vfd .sep { background: #6effe0; box-shadow: 0 0 6px #3cf; }
  .leds { display: flex; justify-content: center; gap: 10px; }
  .led { width: 14px; height: 14px; border-radius: 50%; background: #2a2a2a; border: 1px solid var(--divider-color, #444); }
  .row { display: flex; align-items: center; gap: 12px; }
  .row label { flex: 0 0 110px; font-size: 14px; color: var(--primary-text-color); }
  .row input[type=range] { flex: 1; accent-color: var(--primary-color); }
  .row .val { width: 42px; text-align: right; font-size: 13px; color: var(--secondary-text-color); }
  select { flex: 1; padding: 6px 8px; border-radius: 8px; border: 1px solid var(--divider-color, #555);
    background: var(--card-background-color, #222); color: var(--primary-text-color); font-size: 14px; }
  .buttons { display: flex; gap: 8px; }
  button { flex: 1; padding: 10px; border-radius: 10px; border: 1px solid var(--divider-color, #555);
    background: transparent; color: var(--primary-text-color); font-size: 14px; cursor: pointer; }
  button.on { background: var(--primary-color); border-color: var(--primary-color); color: var(--text-primary-color, #fff); }
  button:disabled, select:disabled, input:disabled { opacity: 0.45; cursor: default; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; }
  .chip { font-size: 12px; padding: 4px 10px; border-radius: 999px; background: var(--secondary-background-color, #333);
    color: var(--primary-text-color); }
`;

if (typeof HTMLElement !== "undefined" && !customElements.get("clockforge-card")) {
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
      return 6;
    }

    connectedCallback() {
      this._timer = setInterval(() => this._tick(), 1000);
    }

    disconnectedCallback() {
      clearInterval(this._timer);
    }

    _state(role) {
      const id = this._entities[role];
      return id ? this._hass.states[id] : undefined;
    }

    _call(domain, service, data) {
      if (data.entity_id) this._hass.callService(domain, service, data);
    }

    _build() {
      this.attachShadow({ mode: "open" });
      const tubes = [0, 1, 2, 3, 4, 5]
        .map((i) => `<span class="tube">0</span>${i === 1 || i === 3 ? '<span class="sep"></span>' : ""}`)
        .join("");
      const leds = Array.from({ length: LED_COUNT }, () => '<span class="led"></span>').join("");
      this.shadowRoot.innerHTML = `<style>${STYLE}</style><ha-card>
        <div class="head"><span class="name"></span><span class="status"><span class="dot"></span><span class="online"></span></span></div>
        <div class="tubes" title="Tubes on/off">${tubes}</div>
        <div class="leds" title="LEDs">${leds}</div>
        <div class="buttons"><button class="b-tubes">Tubes</button><button class="b-leds">LEDs</button></div>
        <div class="row r-effect"><label>LED effect</label><select></select></div>
        <div class="row r-lb"><label>LED brightness</label><input class="lb" type="range" min="1" max="255"><span class="val v-lb"></span></div>
        <div class="row r-tb"><label>Tube brightness</label><input class="tb" type="range"><span class="val v-tb"></span></div>
        <div class="chips"></div>
      </ha-card>`;
      const $ = (s) => this.shadowRoot.querySelector(s);
      this._el = {
        name: $(".name"), dot: $(".dot"), online: $(".online"), tubes: $(".tubes"),
        digits: [...this.shadowRoot.querySelectorAll(".tube")], leds: [...this.shadowRoot.querySelectorAll(".led")],
        bTubes: $(".b-tubes"), bLeds: $(".b-leds"), effect: $("select"), lb: $(".lb"), tb: $(".tb"),
        vLb: $(".v-lb"), vTb: $(".v-tb"), chips: $(".chips"), rEffect: $(".r-effect"), rTb: $(".r-tb"),
      };
      const e = this._el;
      const toggleTubes = () => this._call("switch", "toggle", { entity_id: this._entities.tubes });
      e.tubes.addEventListener("click", toggleTubes);
      e.bTubes.addEventListener("click", toggleTubes);
      e.bLeds.addEventListener("click", () => this._call("light", "toggle", { entity_id: this._entities.leds }));
      e.effect.addEventListener("change", () =>
        this._call("select", "select_option", { entity_id: this._entities.effect, option: e.effect.value }));
      e.lb.addEventListener("change", () =>
        this._call("light", "turn_on", { entity_id: this._entities.leds, brightness: Number(e.lb.value) }));
      e.tb.addEventListener("change", () =>
        this._call("number", "set_value", { entity_id: this._entities.tubeBrightness, value: Number(e.tb.value) }));
      e.lb.addEventListener("input", () => (e.vLb.textContent = `${Math.round((e.lb.value / 255) * 100)}%`));
      e.tb.addEventListener("input", () => (e.vTb.textContent = `${e.tb.value}%`));
    }

    _tick() {
      if (!this._el || !this._hass) return;
      const tz = this._hass.config && this._hass.config.time_zone;
      const hour12 = this._hass.locale && this._hass.locale.time_format === "12";
      const digits = timeDigits(new Date(), tz, hour12);
      this._el.digits.forEach((el, i) => (el.textContent = digits[i] === " " ? "0" : digits[i]));
    }

    _render() {
      if (!this._config || !this._hass) return;
      if (!this._el) this._build();
      const hass = this._hass;
      const e = this._el;
      const focused = this.shadowRoot.activeElement;
      this._entities = clockEntities(hass.entities, this._config.device_id);
      const device = (hass.devices || {})[this._config.device_id] || {};
      e.name.textContent = this._config.name || device.name_by_user || device.name || "ClockForge";
      e.tubes.classList.toggle("vfd", VFD_MODELS.has(String(device.model || "").toUpperCase()));

      const online = this._state("online");
      const isOnline = !online || online.state === "on";
      e.dot.classList.toggle("on", isOnline);
      e.online.textContent = isOnline ? "Online" : "Offline";

      const tubes = this._state("tubes");
      const tubesOn = Boolean(tubes && tubes.state === "on");
      e.tubes.classList.toggle("lit", tubesOn);
      e.bTubes.classList.toggle("on", tubesOn);
      e.bTubes.disabled = !tubes || tubes.state === "unavailable";

      const leds = this._state("leds");
      const colour = ledColour(leds);
      e.leds.forEach((dot) => {
        dot.style.background = colour || "";
        dot.style.boxShadow = colour ? `0 0 8px ${colour}` : "";
      });
      e.bLeds.classList.toggle("on", Boolean(colour));
      const ledsUsable = Boolean(leds && leds.state !== "unavailable");
      e.bLeds.disabled = !ledsUsable;
      e.lb.disabled = !ledsUsable;
      if (ledsUsable && leds.attributes.brightness != null && focused !== e.lb) {
        e.lb.value = leds.attributes.brightness;
        e.vLb.textContent = `${Math.round((leds.attributes.brightness / 255) * 100)}%`;
      }

      const effect = this._state("effect");
      e.rEffect.style.display = effect ? "" : "none";
      if (effect && focused !== e.effect) {
        const options = effect.attributes.options || [];
        if (e.effect.dataset.options !== options.join("|")) {
          e.effect.replaceChildren(...options.map((o) => Object.assign(document.createElement("option"), { value: o, textContent: o })));
          e.effect.dataset.options = options.join("|");
        }
        e.effect.value = effect.state;
        e.effect.disabled = effect.state === "unavailable";
      }

      const tb = this._state("tubeBrightness");
      e.rTb.style.display = tb ? "" : "none";
      if (tb && focused !== e.tb) {
        e.tb.min = tb.attributes.min ?? 10;
        e.tb.max = tb.attributes.max ?? 100;
        e.tb.step = tb.attributes.step ?? 1;
        e.tb.value = tb.state;
        e.tb.disabled = tb.state === "unavailable";
        e.vTb.textContent = tb.state === "unavailable" ? "" : `${Math.round(Number(tb.state))}%`;
      }

      const chips = [];
      for (const role of ["temperature", "humidity"]) {
        const s = this._state(role);
        if (s && s.state !== "unavailable" && s.state !== "unknown") {
          chips.push(hass.formatEntityState ? hass.formatEntityState(s) : `${s.state} ${s.attributes.unit_of_measurement || ""}`);
        }
      }
      const motion = this._state("motion");
      if (motion && motion.state !== "unavailable") chips.push(motion.state === "on" ? "Motion" : "No motion");
      e.chips.replaceChildren(...chips.map((text) => Object.assign(document.createElement("span"), { className: "chip", textContent: text })));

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
