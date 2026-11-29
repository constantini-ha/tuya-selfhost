// A Tuya light's own controls, laid out like the Tuya app: power, colour, white, scenes and settings.
import { t } from "./i18n.js";

const SEND_EVERY = 300;
const HOLD_MS = 4000;
const COLORS = [[0, 100], [28, 100], [52, 100], [120, 85], [180, 85], [220, 95], [270, 80], [320, 80]];
const WHITES = [["light_warm", 2700], ["light_neutral", 4000], ["light_cool", 6500]];
const TIMERS = [0, 15, 30, 60, 120];
const orb = (...stops) => `radial-gradient(circle at 34% 28%, #fff 0, ${stops.join(", ")})`;
const SCENES = {
  night: orb("#ffe2bd 22%", "#f0a868 62%", "#b86a34"),
  reading: orb("#fdf6f7 30%", "#efdadf 70%", "#cdb5bc"),
  working: orb("#eef3ff 30%", "#c9d6ff 70%", "#8fa3e8"),
  leisure: orb("#fff3ea 30%", "#f3d3be 70%", "#d1a487"),
  Soft: orb("#e3ffd2 18%", "#8fdc6c 58%", "#2f8f3a"),
  Colorful: "radial-gradient(circle at 34% 28%, rgba(255,255,255,.9) 0, transparent 38%), conic-gradient(#ff3b30, #ffcc00, #34c759, #32ade6, #5856d6, #ff2d92, #ff3b30)",
  Dazzling: "radial-gradient(circle at 34% 28%, rgba(255,255,255,.9) 0, transparent 38%), conic-gradient(#ff3b30, #34c759, #2f6bff, #ff3b30)",
  Gorgeous: orb("#ffd6f4 16%", "#c86bfa 55%", "#5b2bb5"),
};
const SCENE_NAMES = {
  night: "light_scene_night",
  reading: "light_scene_reading",
  working: "light_scene_working",
  leisure: "light_scene_leisure",
  Soft: "light_scene_soft",
  Colorful: "light_scene_colorful",
  Dazzling: "light_scene_dazzling",
  Gorgeous: "light_scene_gorgeous",
};

const CSS = `
  :host { display:block }
  * { box-sizing:border-box }
  button { font:inherit; color:inherit; -webkit-tap-highlight-color:transparent }
  button:focus-visible { outline:2px solid var(--primary-color); outline-offset:2px }
  .lamp { display:flex; flex-direction:column; gap:16px }
  .hero { display:flex; align-items:center; gap:14px }
  .bulb { width:56px; height:56px; flex:none; border-radius:50%; display:grid; place-items:center;
    background:var(--secondary-background-color); color:var(--secondary-text-color);
    transition:background .3s, box-shadow .3s, color .3s }
  .bulb.lit { background:color-mix(in srgb, var(--c) 24%, var(--card-background-color)); color:var(--c);
    box-shadow:0 0 0 2px color-mix(in srgb, var(--c) 45%, transparent), 0 10px 28px -8px var(--c) }
  .bulb ha-icon { --mdc-icon-size:30px }
  .grow { flex:1; min-width:0 }
  .big { font-size:17px; font-weight:500 }
  .sub { color:var(--secondary-text-color); font-size:13px; margin-top:2px }
  .switch { all:unset; cursor:pointer; flex:none; position:relative; width:52px; height:32px;
    border-radius:16px; background:color-mix(in srgb, var(--primary-text-color) 18%, transparent);
    transition:background .2s }
  .switch .k { position:absolute; top:3px; left:3px; width:26px; height:26px; border-radius:50%;
    background:#fff; box-shadow:0 1px 3px rgba(0,0,0,.3); transition:transform .2s }
  .switch[aria-checked="true"] { background:var(--primary-color) }
  .switch[aria-checked="true"] .k { transform:translateX(20px) }
  .tabs { display:flex; gap:4px; padding:4px; border-radius:14px; background:var(--secondary-background-color) }
  .tabs button { all:unset; flex:1; text-align:center; padding:9px 4px; border-radius:10px; font-size:14px;
    color:var(--secondary-text-color); cursor:pointer }
  .tabs button[aria-selected="true"] { background:var(--card-background-color); color:var(--primary-text-color);
    font-weight:500; box-shadow:0 1px 3px rgba(0,0,0,.12) }
  .pane { display:flex; flex-direction:column; gap:14px }
  .swatches { display:grid; grid-template-columns:repeat(8, minmax(0, 1fr)); gap:8px }
  .sw { all:unset; cursor:pointer; width:100%; max-width:40px; aspect-ratio:1; justify-self:center;
    border-radius:50%; box-shadow:inset 0 0 0 1px rgba(0,0,0,.1) }
  .sw.on { box-shadow:0 0 0 2px var(--card-background-color), 0 0 0 4px var(--primary-color) }
  .pad { position:relative; height:180px; border-radius:18px; touch-action:none; cursor:crosshair;
    box-shadow:inset 0 0 0 1px rgba(0,0,0,.06) }
  .pad.hue { background:linear-gradient(to bottom, transparent, #fff),
    linear-gradient(to right, #f00, #ff0 17%, #0f0 33%, #0ff 50%, #00f 67%, #f0f 83%, #f00) }
  .pad.white { height:150px;
    background:linear-gradient(to right, #f6c25f, #fbe3ae 30%, #fff 55%, #e5f0ff 80%, #c6ddff) }
  .knob[hidden] { display:none }
  .knob { position:absolute; width:34px; height:34px; margin:-17px 0 0 -17px; border-radius:50%;
    border:3px solid #fff; box-shadow:0 2px 8px rgba(0,0,0,.35); background:var(--k); pointer-events:none }
  .label { font-size:13px; color:var(--secondary-text-color) }
  .bright { display:flex; align-items:center; gap:12px }
  .bright ha-icon { color:var(--secondary-text-color); --mdc-icon-size:22px }
  .bright input { -webkit-appearance:none; appearance:none; flex:1; height:36px; margin:0; border-radius:12px;
    outline:none; cursor:pointer; touch-action:none;
    background:linear-gradient(to right, var(--primary-color) var(--p), var(--secondary-background-color) var(--p)) }
  .bright input::-webkit-slider-thumb { -webkit-appearance:none; width:14px; height:36px; border-radius:7px;
    background:#fff; box-shadow:0 1px 4px rgba(0,0,0,.35) }
  .bright input::-moz-range-thumb { width:14px; height:36px; border:0; border-radius:7px; background:#fff;
    box-shadow:0 1px 4px rgba(0,0,0,.35) }
  .bright .v { min-width:44px; text-align:right; font-variant-numeric:tabular-nums; color:var(--secondary-text-color) }
  .scenes { display:grid; grid-template-columns:repeat(2, minmax(0, 1fr)); gap:12px }
  .scene { all:unset; cursor:pointer; display:flex; flex-direction:column; align-items:flex-start; gap:12px;
    padding:14px; min-width:0; border-radius:16px; background:var(--secondary-background-color);
    border:2px solid transparent }
  .scene.on { border-color:var(--primary-color);
    background:color-mix(in srgb, var(--primary-color) 10%, var(--card-background-color)) }
  .orb { width:48px; height:48px; flex:none; border-radius:50%;
    box-shadow:inset -4px -6px 10px rgba(0,0,0,.14), 0 2px 6px rgba(0,0,0,.14) }
  .nm { align-self:stretch; font-size:15px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap }
  .row { display:flex; align-items:center; gap:12px; padding:12px 0 }
  .row + .row { border-top:1px solid var(--divider-color) }
  .row .hint { color:var(--secondary-text-color); font-size:13px; margin-top:2px }
  .chips { display:flex; gap:8px; flex-wrap:wrap; margin-top:10px }
  .chip { all:unset; cursor:pointer; padding:7px 12px; border-radius:16px; border:1px solid var(--divider-color);
    font-size:13px }
  .chip.on { background:var(--primary-color); color:var(--text-primary-color); border-color:transparent }
  .dead { opacity:.5; pointer-events:none }
  @media (prefers-reduced-motion: reduce) { .bulb, .switch, .switch .k { transition:none } }
`;

const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
const two = (n) => String(n).padStart(2, "0");

export function lightColor(state) {
  const a = (state && state.attributes) || {};
  return a.rgb_color ? `rgb(${a.rgb_color.join(",")})` : "#ffd27a";
}

const silent = (state) => !state || state.state === "unavailable" || state.state === "unknown";

export function lightSummary(hass, state) {
  if (silent(state)) return t(hass, "offline");
  if (state.state !== "on") return t(hass, "light_off");
  const a = state.attributes;
  const pct = a.brightness ? `${Math.round((a.brightness / 255) * 100)}%` : "";
  return [t(hass, "light_on"), pct].filter(Boolean).join(" · ");
}

class TuyaSelfhostLight extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hero = true;
    this._tab = null;
    this._drag = false;
    this._held = null;
    this._next = null;
    this._timer = null;
  }

  set entity(id) {
    if (id === this._entity) return;
    this._entity = id;
    this._tab = null;
    this._paint();
  }

  set hero(value) {
    this._hero = value !== false;
  }

  set hass(hass) {
    this._hass = hass;
    if (this._drag || !this._entity) return;
    if (this._sig() !== this._shown) this._paint();
  }

  _state() {
    return this._hass && this._hass.states[this._entity];
  }

  _parts() {
    const entities = this._hass.entities || {};
    const own = entities[this._entity];
    const parts = { scene: null, dnd: null, timer: null };
    if (!own || !own.device_id) return parts;
    for (const e of Object.values(entities)) {
      if (e.device_id !== own.device_id || e.hidden || !this._hass.states[e.entity_id]) continue;
      const domain = e.entity_id.split(".")[0];
      if (domain === "select" && e.translation_key === "scene") parts.scene = e.entity_id;
      if (domain === "switch" && e.translation_key === "do_not_disturb") parts.dnd = e.entity_id;
      if (domain === "time" && e.translation_key === "timer") parts.timer = e.entity_id;
    }
    return parts;
  }

  _sig() {
    const st = this._state();
    if (!this._parts_) this._parts_ = this._parts();
    const extra = Object.values(this._parts_).map((id) => id && (this._hass.states[id] || {}).state);
    return JSON.stringify([st && st.state, st && st.attributes, extra, this._tab, this._hass.language]);
  }

  _t(key, vars) {
    return t(this._hass, key, vars);
  }

  _send(data) {
    return this._hass.callService("light", "turn_on", { entity_id: this._entity, ...data });
  }

  // While a finger drags, the light gets a value every SEND_EVERY ms, and the last one when it lets go.
  _throttle(data) {
    this._next = data;
    if (this._timer) return;
    this._send(data);
    this._next = null;
    this._timer = setTimeout(() => {
      this._timer = null;
      if (this._next) this._throttle(this._next);
    }, SEND_EVERY);
  }

  _flush(data) {
    clearTimeout(this._timer);
    this._timer = null;
    this._next = null;
    this._held = { ...data, until: Date.now() + HOLD_MS };
    this._send(data);
  }

  _defaultTab(st, parts) {
    const a = st.attributes;
    if (parts.scene && a.effect === "Scene") return "scenes";
    if (a.color_mode === "color_temp") return "white";
    return "color";
  }

  _paint() {
    if (!this._hass || !this._entity) return;
    this._parts_ = this._parts();
    const st = this._state();
    const parts = this._parts_;
    if (st && !this._tab) this._tab = this._defaultTab(st, parts);
    this._shown = this._sig();
    const root = this.shadowRoot;
    root.innerHTML = `<style>${CSS}</style>`;
    const box = document.createElement("div");
    box.className = "lamp";
    root.appendChild(box);
    if (!st) {
      box.textContent = "—";
      return;
    }
    if (this._held && Date.now() > this._held.until) this._held = null;
    const gone = silent(st);
    if (this._hero) box.appendChild(this._heroRow(st, gone));

    const tabs = [["color", "light_tab_color"], ["white", "light_tab_white"]];
    if (parts.scene) tabs.push(["scenes", "light_tab_scenes"]);
    if (parts.dnd || parts.timer) tabs.push(["settings", "light_tab_settings"]);
    if (!tabs.some(([id]) => id === this._tab)) this._tab = "color";
    const bar = document.createElement("div");
    bar.className = "tabs";
    bar.setAttribute("role", "tablist");
    for (const [id, key] of tabs) {
      const b = document.createElement("button");
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", String(id === this._tab));
      b.textContent = this._t(key);
      b.addEventListener("click", () => {
        this._tab = id;
        this._paint();
      });
      bar.appendChild(b);
    }
    box.appendChild(bar);

    const pane = document.createElement("div");
    pane.className = gone ? "pane dead" : "pane";
    if (this._tab === "color") this._colorPane(pane, st);
    else if (this._tab === "white") this._whitePane(pane, st);
    else if (this._tab === "scenes") this._scenesPane(pane, st, parts.scene);
    else this._settingsPane(pane, parts);
    box.appendChild(pane);
  }

  _heroRow(st, gone) {
    const on = st.state === "on";
    const a = st.attributes;
    const row = document.createElement("div");
    row.className = "hero";
    const bulb = document.createElement("div");
    bulb.className = on ? "bulb lit" : "bulb";
    bulb.style.setProperty("--c", lightColor(st));
    bulb.innerHTML = `<ha-icon icon="${on ? "mdi:lightbulb-on" : "mdi:lightbulb-outline"}"></ha-icon>`;
    const text = document.createElement("div");
    text.className = "grow";
    text.innerHTML = `<div class="big"></div><div class="sub"></div>`;
    text.querySelector(".big").textContent = lightSummary(this._hass, st);
    text.querySelector(".sub").textContent = on ? this._modeText(a) : "";
    const sw = document.createElement("button");
    sw.className = "switch";
    sw.setAttribute("role", "switch");
    sw.setAttribute("aria-checked", String(on));
    sw.setAttribute("aria-label", this._t(on ? "light_turn_off" : "light_turn_on"));
    sw.disabled = gone;
    sw.innerHTML = `<span class="k"></span>`;
    sw.addEventListener("click", () =>
      this._hass.callService("light", on ? "turn_off" : "turn_on", { entity_id: this._entity })
    );
    row.append(bulb, text, sw);
    return row;
  }

  _modeText(a) {
    if (a.effect === "Scene") {
      const scene = this._parts_.scene && this._hass.states[this._parts_.scene];
      const name = scene ? this._sceneName(scene.state) : "";
      return [this._t("light_tab_scenes"), name].filter(Boolean).join(" · ");
    }
    if (a.effect === "Music") return this._t("light_music");
    if (a.color_mode === "color_temp" && a.color_temp_kelvin)
      return `${this._t("light_tab_white")} · ${Math.round(a.color_temp_kelvin / 100) * 100} K`;
    return this._t("light_tab_color");
  }

  _sceneName(option) {
    return SCENE_NAMES[option] ? this._t(SCENE_NAMES[option]) : option;
  }

  _brightness(pane, st) {
    const a = st.attributes;
    const on = st.state === "on";
    const held = this._held && this._held.brightness_pct;
    const pct = held || (on && a.brightness ? Math.round((a.brightness / 255) * 100) : 0);
    const label = document.createElement("div");
    label.className = "label";
    label.textContent = this._t("light_brightness");
    const row = document.createElement("div");
    row.className = "bright";
    row.innerHTML = `<ha-icon icon="mdi:brightness-6"></ha-icon><input type="range" min="1" max="100" step="1"><span class="v"></span>`;
    const input = row.querySelector("input");
    const value = row.querySelector(".v");
    input.setAttribute("aria-label", this._t("light_brightness"));
    const show = (v) => {
      input.value = String(v);
      input.style.setProperty("--p", `${v}%`);
      value.textContent = on || held ? `${v}%` : "—";
    };
    show(Math.max(pct, 1));
    input.addEventListener("pointerdown", () => {
      this._drag = true;
    });
    input.addEventListener("input", () => {
      show(Number(input.value));
      value.textContent = `${input.value}%`;
      this._throttle({ brightness_pct: Number(input.value) });
    });
    input.addEventListener("change", () => {
      this._drag = false;
      this._flush({ brightness_pct: Number(input.value) });
    });
    pane.append(label, row);
  }

  _swatch(color, active, title, fn) {
    const b = document.createElement("button");
    b.className = active ? "sw on" : "sw";
    b.style.background = color;
    b.title = title;
    b.setAttribute("aria-label", title);
    b.addEventListener("click", fn);
    return b;
  }

  _colorPane(pane, st) {
    const a = st.attributes;
    const live = st.state === "on" && a.color_mode === "hs" && !a.effect?.match(/Scene|Music/);
    const [h, s] = (this._held && this._held.hs_color) || a.hs_color || [0, 0];
    const swatches = document.createElement("div");
    swatches.className = "swatches";
    for (const [hue, sat] of COLORS) {
      const near = live && Math.abs(hue - h) < 6 && Math.abs(sat - s) < 8;
      swatches.appendChild(
        this._swatch(`hsl(${hue} ${sat}% 52%)`, near, `${hue}°`, () => this._flush({ hs_color: [hue, sat] }))
      );
    }
    const pad = document.createElement("div");
    pad.className = "pad hue";
    pad.setAttribute("aria-label", this._t("light_tab_color"));
    const knob = document.createElement("span");
    knob.className = "knob";
    const place = (hue, sat) => {
      knob.hidden = false;
      knob.style.left = `${(hue / 360) * 100}%`;
      knob.style.top = `${100 - sat}%`;
      knob.style.setProperty("--k", `hsl(${hue} ${sat}% ${100 - sat / 2}%)`);
    };
    place(h, s);
    knob.hidden = !(this._held && this._held.hs_color) && !a.hs_color;
    pad.appendChild(knob);
    this._wirePad(pad, (x, y) => {
      const value = [Math.round(x * 360) % 360, Math.round((1 - y) * 100)];
      place(value[0], value[1]);
      return { hs_color: value };
    });
    pane.append(swatches, pad);
    this._brightness(pane, st);
  }

  _whitePane(pane, st) {
    const a = st.attributes;
    const lo = a.min_color_temp_kelvin || 2700;
    const hi = a.max_color_temp_kelvin || 6500;
    const live = st.state === "on" && a.color_mode === "color_temp";
    const k = (this._held && this._held.color_temp_kelvin) || a.color_temp_kelvin || 4000;
    const swatches = document.createElement("div");
    swatches.className = "swatches";
    const tones = { 2700: "#f6c25f", 4000: "#fff4dd", 6500: "#dbe9ff" };
    for (const [key, kelvin] of WHITES) {
      const target = clamp(kelvin, lo, hi);
      swatches.appendChild(
        this._swatch(tones[kelvin], live && Math.abs(k - target) < 150, this._t(key), () =>
          this._flush({ color_temp_kelvin: target })
        )
      );
    }
    const pad = document.createElement("div");
    pad.className = "pad white";
    pad.setAttribute("aria-label", this._t("light_tab_white"));
    const knob = document.createElement("span");
    knob.className = "knob";
    const place = (kelvin) => {
      knob.style.left = `${((clamp(kelvin, lo, hi) - lo) / (hi - lo)) * 100}%`;
      knob.style.top = "50%";
      knob.style.setProperty("--k", "transparent");
    };
    place(k);
    pad.appendChild(knob);
    this._wirePad(pad, (x) => {
      const kelvin = Math.round((lo + x * (hi - lo)) / 50) * 50;
      place(kelvin);
      return { color_temp_kelvin: kelvin };
    });
    pane.append(swatches, pad);
    this._brightness(pane, st);
  }

  _wirePad(pad, valueAt) {
    const at = (ev) => {
      const r = pad.getBoundingClientRect();
      return [clamp((ev.clientX - r.left) / r.width, 0, 1), clamp((ev.clientY - r.top) / r.height, 0, 1)];
    };
    pad.addEventListener("pointerdown", (ev) => {
      ev.preventDefault();
      pad.setPointerCapture(ev.pointerId);
      this._drag = true;
      const move = (e) => this._throttle(valueAt(...at(e)));
      const up = (e) => {
        pad.removeEventListener("pointermove", move);
        pad.removeEventListener("pointerup", up);
        pad.removeEventListener("pointercancel", up);
        this._drag = false;
        this._flush(valueAt(...at(e)));
      };
      pad.addEventListener("pointermove", move);
      pad.addEventListener("pointerup", up);
      pad.addEventListener("pointercancel", up);
      move(ev);
    });
  }

  _scenesPane(pane, st, sceneId) {
    const scene = this._hass.states[sceneId];
    const grid = document.createElement("div");
    grid.className = "scenes";
    const active = st.state === "on" && st.attributes.effect === "Scene";
    for (const option of scene.attributes.options || []) {
      const b = document.createElement("button");
      b.className = active && scene.state === option ? "scene on" : "scene";
      b.innerHTML = `<span class="orb"></span><span class="nm"></span>`;
      b.querySelector(".orb").style.background = SCENES[option] || orb("#eee 30%", "#bbb");
      b.querySelector(".nm").textContent = this._sceneName(option);
      b.addEventListener("click", async () => {
        await this._hass.callService("select", "select_option", { entity_id: sceneId, option });
        await this._send({ effect: "Scene" });
      });
      grid.appendChild(b);
    }
    pane.appendChild(grid);
  }

  _settingsPane(pane, parts) {
    if (parts.dnd) {
      const st = this._hass.states[parts.dnd];
      const on = st.state === "on";
      const row = document.createElement("div");
      row.className = "row";
      row.innerHTML = `<div class="grow"><div></div><div class="hint"></div></div>`;
      row.querySelector(".grow > div").textContent = this._t("light_dnd");
      row.querySelector(".hint").textContent = this._t("light_dnd_hint");
      const sw = document.createElement("button");
      sw.className = "switch";
      sw.setAttribute("role", "switch");
      sw.setAttribute("aria-checked", String(on));
      sw.setAttribute("aria-label", this._t("light_dnd"));
      sw.innerHTML = `<span class="k"></span>`;
      sw.addEventListener("click", () =>
        this._hass.callService("switch", on ? "turn_off" : "turn_on", { entity_id: parts.dnd })
      );
      row.appendChild(sw);
      pane.appendChild(row);
    }
    if (parts.timer) {
      const st = this._hass.states[parts.timer];
      const [hh, mm, ss] = String(st.state).split(":").map(Number);
      const left = (hh || 0) * 3600 + (mm || 0) * 60 + (ss || 0);
      const row = document.createElement("div");
      row.className = "row";
      row.innerHTML = `<div class="grow"><div></div><div class="hint"></div><div class="chips"></div></div>`;
      row.querySelector(".grow > div").textContent = this._t("light_timer");
      row.querySelector(".hint").textContent = left
        ? this._t("light_timer_left", { time: `${hh}:${two(mm)}` })
        : this._t("light_timer_hint");
      const chips = row.querySelector(".chips");
      for (const minutes of TIMERS) {
        const b = document.createElement("button");
        const exact = minutes * 60 === left;
        b.className = exact || (!minutes && !left) ? "chip on" : "chip";
        b.textContent = minutes
          ? minutes < 60
            ? this._t("light_minutes", { n: minutes })
            : this._t("light_hours", { n: minutes / 60 })
          : this._t("light_timer_none");
        b.addEventListener("click", () =>
          this._hass.callService("time", "set_value", {
            entity_id: parts.timer,
            time: `${two(Math.floor(minutes / 60))}:${two(minutes % 60)}:00`,
          })
        );
        chips.appendChild(b);
      }
      pane.appendChild(row);
    }
  }
}

if (!customElements.get("tuya-selfhost-light")) customElements.define("tuya-selfhost-light", TuyaSelfhostLight);
