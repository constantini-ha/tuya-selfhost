import { t, tn } from "./i18n.js";
import { OUTLET_CSS, deviceKind, loadOutletKinds, outletGlyph, outletNames } from "./outlets.js";
import { lightColor, lightSummary } from "./light.js";

const STYLE = `
  .pad { padding:16px }
  .tiles { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:14px; padding:4px 16px 0 }
  .tilewrap { text-align:center }
  .tile { width:100%; aspect-ratio:2/3; border-radius:18px; cursor:pointer; padding:0 0 14px;
    display:flex; align-items:flex-end; justify-content:center; transition:all .18s;
    border:1px solid var(--divider-color);
    background:linear-gradient(180deg, var(--secondary-background-color), var(--card-background-color)) }
  .tile[aria-pressed="true"] { border-color:transparent;
    background:linear-gradient(180deg, var(--primary-color), var(--primary-color));
    box-shadow:0 8px 20px color-mix(in srgb, var(--primary-color) 45%, transparent) }
  .tile:active { transform:scale(.97) }
  .tile:disabled { opacity:.4; cursor:default }
  .rocker { width:44%; height:6px; border-radius:999px; background:var(--secondary-text-color); opacity:.55 }
  .tile[aria-pressed="true"] .rocker { background:var(--text-primary-color); opacity:.9 }
  .tilename { margin-top:8px; font-size:.86em; color:var(--primary-text-color);
    overflow-wrap:anywhere }
  .actions { display:flex; justify-content:space-around; gap:8px; padding:16px 8px 10px }
  .action { display:flex; flex-direction:column; align-items:center; gap:6px; border:none;
    background:transparent; cursor:pointer; font:inherit; font-size:.78em;
    color:var(--secondary-text-color); padding:4px 10px }
  .action .circle { width:44px; height:44px; border-radius:50%; display:flex; align-items:center;
    justify-content:center; background:var(--secondary-background-color) }
  .action ha-icon { --mdc-icon-size:21px }
  .empty { padding:16px; color:var(--secondary-text-color) }
  .head { display:flex; align-items:center; gap:14px; padding:16px; cursor:pointer }
  .head .glyph { width:46px; height:46px; border-radius:12px; flex:none; display:flex;
    align-items:center; justify-content:center; background:var(--secondary-background-color) }
  .head .glyph ha-icon { --mdc-icon-size:26px; color:var(--state-icon-color, var(--primary-text-color)) }
  .head .grow { flex:1; min-width:0 }
  .head .name { font-size:1.02em; color:var(--primary-text-color) }
  .head .sub { font-size:.8em; color:var(--secondary-text-color) }
  .head .chev { color:var(--secondary-text-color); transition:transform .2s }
  .head .chev.open { transform:rotate(180deg) }
  .quick { display:flex; gap:8px; flex:none }
  .power { width:38px; height:38px; border-radius:50%; border:none; cursor:pointer; display:flex;
    align-items:center; justify-content:center; background:var(--secondary-background-color);
    color:var(--secondary-text-color) }
    .power.on { background:var(--primary-color); color:var(--text-primary-color) }
  .power.small { width:30px; height:30px }
  .power.small ha-icon { --mdc-icon-size:16px }
  .power ha-icon { --mdc-icon-size:19px }
  .body { border-top:1px solid var(--divider-color) }
  .lampbody { padding:16px }
  .gangs { display:flex; gap:2px; padding:0 10px 14px }
  .gang { flex:1; min-width:0; display:flex; flex-direction:column; align-items:center; gap:5px;
    border:none; background:transparent; cursor:pointer; font:inherit; padding:2px }
  .gang .dot { width:34px; height:34px; border-radius:50%; display:flex; align-items:center;
    justify-content:center; transition:all .18s }
  .gang .dot .face { width:19px; height:19px; --mdc-icon-size:19px }
  .gang .lbl { font-size:.7em; line-height:1.15; max-width:100%; overflow:hidden;
    text-overflow:ellipsis; white-space:nowrap; color:var(--primary-text-color) }
  .gang .st { font-size:.64em; color:var(--secondary-text-color) }
  ${OUTLET_CSS}
  .gang.off .lbl, .gang.off .st { opacity:.55 }
  .tile, .gang .dot { position:relative }
  .rise { animation:tsh-rise .36s cubic-bezier(.2,.8,.2,1) backwards;
    animation-delay:calc(var(--i, 0) * 45ms + 70ms + var(--e, 0ms)) }
  .chev.turn { animation:tsh-turn .28s cubic-bezier(.2,.8,.2,1) backwards; animation-delay:var(--e, 0ms) }
  .lit { animation:tsh-pop .42s cubic-bezier(.3,1.6,.5,1) backwards; animation-delay:var(--e, 0ms) }
  .lit::after { content:""; position:absolute; inset:0; border-radius:inherit; pointer-events:none;
    border:2px solid var(--ring, var(--primary-color)); opacity:0;
    animation:tsh-ring .6s ease-out backwards; animation-delay:var(--e, 0ms) }
  .dim { animation:tsh-dip .3s ease-out backwards; animation-delay:var(--e, 0ms) }
  @keyframes tsh-rise { from { opacity:0; transform:translateY(12px) scale(.92) } }
  @keyframes tsh-turn { from { transform:rotate(0) } }
  @keyframes tsh-pop { from { transform:scale(.9) } }
  @keyframes tsh-ring { from { opacity:.75; transform:scale(1) } to { opacity:0; transform:scale(1.24) } }
  @keyframes tsh-dip { 50% { transform:scale(.94) } }
  @media (prefers-reduced-motion: reduce) {
    .rise, .lit, .dim, .chev.turn { animation:none }
    .lit::after { display:none }
  }
`;

const OPEN_MS = 300;
const CLOSE_MS = 220;
const FLIP_MS = 600;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// One colour per key, like the vendor app, so a six gang switch is readable at a glance.
const CORES = ["#3B9EFF", "#34C759", "#FF8A3D", "#FFCC33", "#C77DFF", "#FF5D8F"];

class TuyaSelfhostDeviceCard extends HTMLElement {
  setConfig(config) {
    if (!config || (!config.entry_id && !config.entities)) {
      throw new Error("Informe 'entry_id' do aparelho ou uma lista 'entities'");
    }
    this._config = config;
    this._gangs = null;
    this._expanded = config.expanded === true;
    this._loaded = false;
    this.innerHTML = "";
  }

  set hass(hass) {
    this._hass = hass;
    if (this._lightEl) this._lightEl.hass = hass;
    if (!this._loaded) {
      this._loaded = true;
      this._load();
      return;
    }
    const signature = this._signature();
    if (signature !== this._shown) this._render();
  }

  _signature() {
    if (this._light) {
      const st = this._hass.states[this._light];
      return JSON.stringify(st ? [st.state, st.attributes] : null);
    }
    return (this._gangs || [])
      .map((id) => (this._hass.states[id] || {}).state)
      .join("|");
  }

  async _load() {
    if (this._config.entities) {
      this._gangs = this._config.entities;
    } else {
      try {
        const registry = await this._hass.callWS({ type: "config/entity_registry/list" });
        this._gangs = registry
          .filter(
            (e) =>
              e.config_entry_id === this._config.entry_id &&
              e.entity_id.startsWith("switch.") &&
              // A remote's power pair lives on its own card, not among the gangs.
              !e.entity_id.startsWith("switch.tuya_remote_") &&
              !e.disabled_by &&
              !e.hidden_by &&
              // A key on the wall has no category; a setting like overcharge does.
              !e.entity_category
          )
          .map((e) => e.entity_id);
        // A lamp has no keys: the card becomes its controls.
        const lamp = registry.find(
          (e) =>
            e.config_entry_id === this._config.entry_id &&
            e.entity_id.startsWith("light.") &&
            !e.disabled_by &&
            !e.hidden_by &&
            !e.entity_category
        );
        if (lamp && !this._gangs.length) this._light = lamp.entity_id;
        this._named = Object.fromEntries(
          registry
            .filter((e) => e.config_entry_id === this._config.entry_id)
            .map((e) => [e.entity_id, !!e.name])
        );
      } catch (err) {
        this._error = err.message || String(err);
        this._gangs = [];
      }
    }
    this._kinds = await loadOutletKinds(this._hass);
    this._render();
    this._watch();
  }

  // Set a key's kind in the panel and this card is already showing it.
  async _watch() {
    if (this._unwatch) return;
    try {
      this._unwatch = await this._hass.connection.subscribeMessage(
        async () => {
          this._kinds = await loadOutletKinds(this._hass);
          this._render();
        },
        { type: "tuya_selfhost/layout/subscribe" }
      );
    } catch (err) {
      this._unwatch = null;
    }
  }

  disconnectedCallback() {
    if (this._unwatch) {
      this._unwatch();
      this._unwatch = null;
    }
  }

  _name(entityId) {
    const state = this._hass.states[entityId];
    const full = (state && state.attributes.friendly_name) || entityId;
    const title = this._config.title;
    return (title ? full.replace(title, "").trim() : full) || full;
  }

  _names() {
    // An entity list in the card's own config was named there, so it is kept.
    return outletNames(
      (this._gangs || []).map((id) => ({
        entity_id: id,
        named: !this._named || this._named[id] !== false,
        fallback: this._name(id),
        deviceClass: (this._hass.states[id] || { attributes: {} }).attributes
          .device_class,
      })),
      this._kinds,
      (key) => t(this._hass, key)
    );
  }

  _area() {
    const first = (this._gangs || [])[0] || this._light;
    const entities = this._hass.entities || {};
    const areas = this._hass.areas || {};
    const devices = this._hass.devices || {};
    const entry = first ? entities[first] : null;
    const areaId = entry
      ? entry.area_id || (devices[entry.device_id] || {}).area_id
      : null;
    return areaId && areas[areaId] ? areas[areaId].name : null;
  }

  _summary() {
    const states = (this._gangs || []).map((id) => (this._hass.states[id] || {}).state);
    if (!states.length) return "";
    if (states.every((s) => s === "unavailable")) return t(this._hass, "offline");
    const on = states.filter((s) => s === "on").length;
    if (!on) return t(this._hass, "all_off_state");
    return on === states.length
      ? t(this._hass, "all_on_state")
      : t(this._hass, "some_on", { n: on, total: states.length });
  }

  // The card is rebuilt on every state change, so a running animation is resumed where it was.
  _flips() {
    const now = performance.now();
    const seen = {};
    this._flipped = this._flipped || {};
    for (const id of this._gangs || []) {
      const state = (this._hass.states[id] || {}).state;
      const before = this._seen && this._seen[id];
      seen[id] = state;
      if (before && before !== state && (state === "on" || state === "off") && before !== "unavailable") {
        this._flipped[id] = { on: state === "on", at: now };
      }
    }
    this._seen = seen;
    return (el, id) => {
      const flip = this._flipped[id];
      if (!flip || now - flip.at > FLIP_MS) return;
      el.classList.add(flip.on ? "lit" : "dim");
      el.style.setProperty("--e", `${Math.round(flip.at - now)}ms`);
    };
  }

  _toggle() {
    if (this._closing) return;
    if (!this._expanded) {
      this._expanded = true;
      this._opened = performance.now();
      this._render();
      const body = this.querySelector(".body");
      if (body && body.animate && !still()) {
        body.style.overflow = "hidden";
        const grow = body.animate(
          [{ height: "0px", opacity: 0 }, { height: `${body.offsetHeight}px`, opacity: 1 }],
          { duration: OPEN_MS, easing: "cubic-bezier(.2,.8,.2,1)" }
        );
        grow.onfinish = () => { body.style.overflow = ""; };
      }
      return;
    }
    const body = this.querySelector(".body");
    const close = () => {
      this._closing = false;
      this._expanded = false;
      this._render();
    };
    if (!body || !body.animate || still()) return close();
    this._closing = true;
    body.style.overflow = "hidden";
    body.animate(
      [{ height: `${body.offsetHeight}px`, opacity: 1 }, { height: "0px", opacity: 0 }],
      { duration: CLOSE_MS, easing: "cubic-bezier(.4,0,.6,1)", fill: "forwards" }
    );
    const chev = this.querySelector(".chev");
    if (chev) chev.classList.remove("open");
    setTimeout(close, CLOSE_MS);
  }

  _render() {
    this._shown = this._signature();
    const flip = this._flips();
    const sinceOpen = performance.now() - (this._opened || -1e9);
    const opening = sinceOpen < OPEN_MS + 400;
    const elapsed = `${-Math.round(sinceOpen)}ms`;
    const card = document.createElement("ha-card");

    if (this._light && !this._error) {
      this._renderLight(card, opening, elapsed);
    } else if (this._error) {
      card.innerHTML = `<div class="empty">${t(this._hass, "read_failed", { err: this._error })}</div>`;
    } else if (!this._gangs || !this._gangs.length) {
      card.innerHTML = `<div class="empty">${t(this._hass, "no_keys")}</div>`;
    } else {
      const head = document.createElement("div");
      head.className = "head";
      const area = this._area();
      head.innerHTML = `
        <span class="glyph"><ha-icon icon="${this._config.icon ||
          (deviceKind(this._hass, this._config.entry_id, (this._gangs || [])[0]) || {}).icon ||
          "mdi:light-switch"}"></ha-icon></span>
        <span class="grow">
          <div class="name">${this._config.title || t(this._hass, "col_device")}</div>
          <div class="sub">${[area, this._summary()].filter(Boolean).join(" · ")}</div>
        </span>`;
      const quick = document.createElement("div");
      quick.className = "quick";
      const anyOn = this._gangs.some((id) => (this._hass.states[id] || {}).state === "on");
      const power = (icon, on, fn, title) => {
        const b = document.createElement("button");
        b.className = on ? "power on" : "power";
        b.title = title;
        b.innerHTML = `<ha-icon icon="${icon}"></ha-icon>`;
        b.addEventListener("click", (ev) => {
          ev.stopPropagation();
          fn();
        });
        return b;
      };
      const geral = power("mdi:power", anyOn, () =>
        this._hass.callService("homeassistant", anyOn ? "turn_off" : "turn_on", {
          entity_id: this._gangs,
        }),
        anyOn ? t(this._hass, "all_off") : t(this._hass, "all_on")
      );
      // with a key of its own per gang, the all-at-once button is a secondary action
      if (this._gangs.length > 1) geral.classList.add("small");
      quick.append(geral);
      const chev = document.createElement("ha-icon");
      chev.setAttribute("icon", "mdi:chevron-down");
      chev.className = this._expanded && !this._closing ? "chev open" : "chev";
      if (this._expanded && opening) {
        chev.classList.add("turn");
        chev.style.setProperty("--e", elapsed);
      }
      head.append(quick, chev);
      head.addEventListener("click", () => this._toggle());
      card.appendChild(head);

      const names = this._names();
      if (this._gangs.length > 1) {
        const row = document.createElement("div");
        row.className = "gangs";
        this._gangs.forEach((id, index) => {
          const st = this._hass.states[id];
          const on = st && st.state === "on";
          const cor = CORES[index % CORES.length];
          const b = document.createElement("button");
          b.className = on ? "gang" : "gang off";
          b.title = names[id];
          b.innerHTML = `
            <span class="dot">${outletGlyph(
              this._hass, this._kinds, id, st && st.attributes.device_class,
              '<ha-icon class="face" icon="mdi:power"></ha-icon>'
            )}</span>
            <span class="lbl">${names[id]}</span>
            <span class="st">${on ? t(this._hass, "on") : st && st.state === "unavailable" ? "—" : t(this._hass, "off")}</span>`;
          const dot = b.querySelector(".dot");
          dot.style.color = cor;
          dot.style.setProperty("--ring", cor);
          flip(dot, id);
          dot.style.opacity = on ? "1" : "0.42";
          dot.style.background = on
            ? `color-mix(in srgb, ${cor} 24%, transparent)`
            : `color-mix(in srgb, ${cor} 10%, transparent)`;
          dot.style.boxShadow = on
            ? `0 0 0 2px color-mix(in srgb, ${cor} 55%, transparent)`
            : "none";
          b.addEventListener("click", (ev) => {
            ev.stopPropagation();
            this._hass.callService("homeassistant", "toggle", { entity_id: id });
          });
          row.appendChild(b);
        });
        card.appendChild(row);
      }

      if (!this._expanded) {
        const style = document.createElement("style");
        style.textContent = STYLE;
        this.innerHTML = "";
        this.append(style, card);
        return;
      }

      const body = document.createElement("div");
      body.className = "body";
      card.appendChild(body);

      const grid = document.createElement("div");
      grid.className = "tiles";
      for (const id of this._gangs) {
        const state = this._hass.states[id];
        const on = state && state.state === "on";
        const wrap = document.createElement("div");
        wrap.className = "tilewrap";
        const tile = document.createElement("button");
        tile.className = "tile";
        tile.setAttribute("aria-pressed", on ? "true" : "false");
        tile.disabled = !state || state.state === "unavailable";
        tile.innerHTML = outletGlyph(this._hass, this._kinds, id,
          state && state.attributes.device_class);
        tile.addEventListener("click", () =>
          this._hass.callService("homeassistant", "toggle", { entity_id: id })
        );
        flip(tile, id);
        if (opening) {
          wrap.classList.add("rise");
          wrap.style.setProperty("--i", grid.children.length);
          wrap.style.setProperty("--e", elapsed);
        }
        const name = document.createElement("div");
        name.className = "tilename";
        name.textContent = names[id];
        wrap.append(tile, name);
        grid.appendChild(wrap);
      }
      body.appendChild(grid);

      const actions = document.createElement("div");
      actions.className = "actions";
      const action = (icon, label, fn) => {
        const b = document.createElement("button");
        b.className = "action";
        b.innerHTML = `<span class="circle"><ha-icon icon="${icon}"></ha-icon></span><span>${label}</span>`;
        b.addEventListener("click", fn);
        return b;
      };
      actions.append(
        action("mdi:flash", t(this._hass, "all_on"), () =>
          this._hass.callService("homeassistant", "turn_on", { entity_id: this._gangs })
        ),
        action("mdi:flash-off", t(this._hass, "all_off"), () =>
          this._hass.callService("homeassistant", "turn_off", { entity_id: this._gangs })
        ),
        action("mdi:cog-outline", t(this._hass, "settings"), () => {
          history.pushState(null, "", "/tuya-selfhost");
          window.dispatchEvent(new CustomEvent("location-changed"));
        })
      );
      if (opening) {
        actions.classList.add("rise");
        actions.style.setProperty("--i", Math.min(grid.children.length, 6));
        actions.style.setProperty("--e", elapsed);
      }
      body.appendChild(actions);
    }

    const style = document.createElement("style");
    style.textContent = STYLE;
    this.innerHTML = "";
    this.append(style, card);
  }

  _renderLight(card, opening, elapsed) {
    const st = this._hass.states[this._light];
    const on = !!st && st.state === "on";
    const head = document.createElement("div");
    head.className = "head";
    head.innerHTML = `
      <span class="glyph"><ha-icon icon="${this._config.icon ||
        (on ? "mdi:lightbulb-on" : "mdi:lightbulb-outline")}"></ha-icon></span>
      <span class="grow"><div class="name"></div><div class="sub"></div></span>`;
    head.querySelector(".name").textContent =
      this._config.title || (st && st.attributes.friendly_name) || t(this._hass, "col_device");
    head.querySelector(".sub").textContent = [this._area(), lightSummary(this._hass, st)]
      .filter(Boolean)
      .join(" · ");
    if (on) {
      const glyph = head.querySelector(".glyph");
      glyph.querySelector("ha-icon").style.color = lightColor(st);
      glyph.style.background = `color-mix(in srgb, ${lightColor(st)} 22%, transparent)`;
    }
    const quick = document.createElement("div");
    quick.className = "quick";
    const power = document.createElement("button");
    power.className = on ? "power on" : "power";
    power.title = t(this._hass, on ? "light_turn_off" : "light_turn_on");
    power.disabled = !st || st.state === "unavailable" || st.state === "unknown";
    power.innerHTML = `<ha-icon icon="mdi:power"></ha-icon>`;
    power.addEventListener("click", (ev) => {
      ev.stopPropagation();
      this._hass.callService("light", on ? "turn_off" : "turn_on", { entity_id: this._light });
    });
    quick.append(power);
    const chev = document.createElement("ha-icon");
    chev.setAttribute("icon", "mdi:chevron-down");
    chev.className = this._expanded && !this._closing ? "chev open" : "chev";
    if (this._expanded && opening) {
      chev.classList.add("turn");
      chev.style.setProperty("--e", elapsed);
    }
    head.append(quick, chev);
    head.addEventListener("click", () => this._toggle());
    card.appendChild(head);
    if (!this._expanded) return;
    const body = document.createElement("div");
    body.className = "body lampbody";
    if (!this._lightEl) {
      this._lightEl = document.createElement("tuya-selfhost-light");
      this._lightEl.hero = false;
    }
    this._lightEl.hass = this._hass;
    this._lightEl.entity = this._light;
    body.appendChild(this._lightEl);
    card.appendChild(body);
  }

  getCardSize() {
    if (this._light) return this._expanded ? 9 : 2;
    if (!this._expanded) return 2;
    return 2 + Math.ceil(((this._gangs || []).length || 1) / 3) * 2;
  }
}

customElements.define("tuya-selfhost-device-card", TuyaSelfhostDeviceCard);

window.customCards = window.customCards || [];
window.customCards.push({
  type: "tuya-selfhost-device-card",
  name: tn("device_card_name"),
  description: tn("device_card_desc"),
});
