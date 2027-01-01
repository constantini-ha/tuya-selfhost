# Instructions for autonomous agents

## Development environment

- This project is a Home Assistant integration.
- The source languages are Python, YAML and JSON
- package management is using `uv`
  If it is not already installed, it can be installed using:
```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"
```
- Use `uv run ...` to run commands on the project

## Coding standards

- Python files should be checked with `uv run ruff check`, `uv run ruff check --select -I`
- Python files should be formatted consistently with `uv run ruff format`
- YAML files for device configuration should be checked with `uv run yamllint`
- YAML files for device configuration must be located in the custom_components/tuya_selfhost/devices folder
- Python files implementing the HA integration must be located in custom_components/tuya_selfhost and its subfolders, with unit tests in tests and its subfolders.
- JSON files for translations are located in the custom_components/tuya_selfhost/translations folder.
- Icons for translation keys are defined in custom_components/tuya_selfhost/icons.json, and use icons from the material design icons at https://pictogrammers.com/library/mdi/
- Where possible, new devices should use existing translation_keys which are present in custom_components/tuya_selfhost/translations/*.json and custom_components/tuya_selfhost/icons.json
- if new translation_keys are added, they should be generic, not device specific, and translations in the appropriate language should be added to all files in custom_components/tuya_selfhost/translations and relevant icons to custom_components/tuya_selfhost/icons.json. It is best to submit additional translations as a separate PR request from new device submissions, as they can involve a lot of rework to existing configs.
- Device and entity names should follow the Home Assistant naming guidelines. Only the first word should be capitalised.
- Try to keep device and entity names concise.
- Top level names should be unbranded and without redundant words like "Smart" or "WiFi".

## Information gathering for new device configs

- When an unsupported device is attempted to be added to this integration, a WARNING level log message containing "LOCAL DPS" is output. This is essential information to determine which dps are present when the device is discovered by this integration. Any dps that are not present in this log message must be marked with `optional: true` in the config so that they are not required for matching.
- The Tuya developer platform is accessible at https://platform.tuya.com. The user should sign up for an account to get access to detailed information about their device.
- The DEVICE_ID for the user's device is required. They can get this from their list of devices in the Tuya developer portal, or from `tinytuya scan`.
- Product id for inclusion in the products section is available from the "Query Device Details" API call in the Cloud API Explorer on https://platform.tuya.com. This is also available as an api call at https://openapi.tuyaus.com/v2.0/cloud/thing/${DEVICE_ID} with some complex authentication. tuyaus may be tuyaeu or another string depending on region. If the region is wrong, a "space permission" error will result.
- Full dps information is available from the "Query Things Data Model" API call in the Cloud API Explorer on https://platform.tuya.com. This is also available as an api call at https://openapi.tuyaus.com/v2.0/cloud/thing/${DEVICE_ID}/model with some complex authentication. tuyaus may be tuyaeu or another string depending on region. The result field contains a model field, which is a json string containing the detailed information about the dps under the properties field. abilityId maps to the id, code and name tell the function of the dp, sometimes they do not match, so the user may be need to be prompted for which is correct after translating the name. typeSpec contains information about the type, range and enum values. type raw means base64, value means integer, bitmap means bitfield.

## Rules for making config files

- The configuration file format is defined in `custom_components/tuya_selfhost/devices/device_config_schema.json` and documented in `custom_components/tuya_selfhost/devices/README.md`.
- Likely a device with the same functionality already exists. Search the `custom_components/tuya_selfhost/devices` folder for a device with the same set of functions. `uv run best_match '${LOCAL_LOG}'` can be helpful for finding the closest match.
- If a device config matches perfectly except for the product details, then an entry can be made under the products section of that config for the user's device instead of creating a new config file.
- If a device config is found that is close, but not perfectly matching, it can be used as a template for a new config. If multiple files are close matches, the most recently added one is likely to be the best quality template to follow.
- To create a unique but concise filename, the format `${BRAND}_${MODEL}_${TYPE}.yaml` is used, where ${BRAND} is the brand as ASCII lower case letters and numbers with spaces and punctuation removed, ${MODEL} is the model name or number as ASCII lower case letters and numbers with spaces and punctuation removed, and ${TYPE} is the type of device as lower case ASCII letters with spaces and punctuation removed. If model is unknown, then `${BRAND}_${TYPE}` can be used.
- If the name chosen by this formula already exists, first check if the dps details are a close match, if there are no conflicts then it may be better to modify the exisiting config to add missing details. If this is done, any added dps must be larked as `optional: true` in case the older variant is missing these.
- If the name chosen already exists and is not a match, append v2 to the ${MODEL} portion of the name. If this also exists, try v3, etc.
- The top level `name` inside the config should be generic, without branding, as other brands of device can often match the same config. Branding should go under `products` only.
- The `products` entry for the device must have an `id`, as determined in the information gathering above. If known, the `manufacturer` and `model` should be filled in. Rarely, model is split into a descriptive `model` and a code `model_id`.
- Higher level entities are preferred when they fit a device's functionality. If the device is a heater, airconditioner or heatpump that both heats and cools, there should be a climate entity, and as much functionality as can be supported by the climate entity should go in there. Water heaters with only heat function should be water_heater entities. Humidifiers and dehumidifiers should be humidifier entities. Air purifiers should generally be fan entities.
- Make use of translation keys where possible instead of explicit names and icons
- Primary functions of a device and most sensors should not have a category. Config entities that are not frequently used should have `category: config`. Sensors and binary_sensors that are not generally useful in dashboards should have `category: diagnostic`.
- Certain patterns are used for commonly encountered functions:
    - child lock functions are implemented as `lock` entities with `translation_key: child_lock`.
    - fault sensors are implemented as `binary_sensor` entities with `class: problem`. When they are bitfields (bitmap in Tuya API), 0 should map to false, and the default mapping is to true. The raw value is available as a `fault_code` attribute on the entity, and if sufficient information is available for human readable descriptions of each fault, then a `description` attribute may be added with mapping of `0` to `ok` and other values to the appropriate human readable description.
- where a suitable class is available for a sensor, and it is the only sensor of that class, no name is necessary. Some classes of sensor have translation keys defined for ${CLASS}_x, these can be used when there are multiple sensors of the same class as:
```yaml
   - entity: sensor
     class: ${CLASS}
     translation_key: ${CLASS}_x
     translation_placeholders:
       x: "${N}"
```
     where ${N} is a number, letter or word uniquely identifying that sensor among the class.
     Where no such `translation_key` exists, a unique `name` is required instead.
     Where one sensor stands out as the main sensor for that class, it can be unnamed and without translation_key, and all the others named or translated as above.

- after creating the new device config, run `uv run duplicates ${CONFIG_FILENAME}`. If any 100% matches are listed, then explain the differences between the configs for the PR message.

## Testing instructions

- Find the CI plan in the .github/workflows folder
- Ignore the .github/workflows/hacs-validate.yml workflow if not running from the main repository at https://github.com/constantini-ha/tuya-selfhost
- run `uv run pytest` to run every test defined for the project
- run `uv run pytest tests/test_device_config.py` to test only yaml file changes or additions
- run `uv run pytest tests/test_translations.py` to test only json file changes or additions
- do not add new tests if only making a yaml or json file change
- add new tests if making a python file change that introduces new functionality
- fix any test or lint failures until the whole test suite passes

## PR instructions

- Please separate 
- Always run `uv run ruff check .`, `uv run ruff check --select -I .`, `uv run ruff format --check .` and `uv run yamllint custom_components/tuya_selfhost/devices` before committing

## What this fork adds, and the traps in it

Everything below is specific to tuya-selfhost. None of it exists upstream, and
all of it was learned by running against real hardware — if something here
contradicts your instinct, trust the note.

### The panel and the cards

- `custom_components/tuya_selfhost/frontend/` is served at `/tuya_selfhost/frontend`
  by `remote_card.py`, which also registers the sidebar panel and pushes both
  dashboard cards through `add_extra_js_url`.
- The files are loaded as ES modules, so `import` between files in that folder
  works. `i18n.js` holds every string, in English, Portuguese and Spanish.
- **No user-visible string is ever written inline.** Add the key to all three
  tables in `i18n.js` and call `this._t(key, vars)` in the panel or
  `t(this.hass, key, vars)` in a card. `tn(key)` reads `navigator.language` and
  exists only for the card-picker labels, which run before `hass` is available.
- A custom panel replaces Home Assistant's own header, so it has to provide the
  sidebar button itself by firing `hass-toggle-menu`.
- Style against theme variables (`--primary-color`, `--divider-color`,
  `--secondary-text-color`, …). The panel must look right under any theme.
  The learned remote and the air conditioner card were once drawn as a fixed
  dark remote and the owner complained it ignored his light theme (29/11/2026):
  `REMOTE_CSS` now derives every surface from the theme with `color-mix`, and
  the card sits on the theme's own `ha-card` surface.
- Icon buttons in the top bar are styled by `.bar button.menu`; that selector is
  scoped to the bar, so an icon button anywhere else needs `.icon` or it renders
  with the browser's default border.
- **The frontend is served under the version**, `/tuya_selfhost/frontend/<version>/`.
  A `?v=` query only versions the file that carries it: `i18n.js`, reached by a
  relative import, kept being served from cache with strings the rest of the
  build no longer matched. A versioned directory busts everything at once and
  lets the files cache properly.
- **A screen that reads once writes stale data back.** The layouts are shared
  between the panel, the cards and every phone, so each subscribes to
  `tuya_selfhost/layout/subscribe` and re-reads when it fires. The panel skips
  the reload while its own save is in flight.
- A card must not guess an entity id from a name — a rename or a clash breaks it
  silently. `tuya_selfhost/layout/entities` reads the registry and answers which
  entity each control and key became.
- **"Add to dashboard" adds a card once.** Both buttons go through `_cardToDashboard(card, same)`, which
  walks every view of the default dashboard (`cardsIn`) and adds nothing when a card of the same type
  already shows the same thing (`entry_id`, the same ZHA entities, or `entity` + `control`). The owner
  pressed it twice and got two cards (23/11/2026). An automatic dashboard has no views to write to and
  gets the `dashboard_auto` message.
- Destructive actions confirm in place: the row or a banner swaps to
  "yes / cancel" rather than opening a dialog. See `_confirmControl` and
  `_confirmButton`.
- **A disabled entity has no state at all**, so `hass.states[id]` is undefined
  and `_friendly()` falls back to the raw entity id. Both lists in the panel
  were showing `switch.interruptor_bomba_overcharge_protection` as a device's
  name. Registry entries with `disabled_by` or `hidden_by` are dropped in
  `_boot`; the dashboard card had always filtered them.
- **A `1fr` column cannot shrink below its content.** One unbreakable 46
  character entity id took 262px of a 3-column grid, and `aspect-ratio:2/3`
  turned that into a 393px tall tile — a huge empty box next to a normal one.
  Grids that hold names use `minmax(0, 1fr)`, and `.tilename` wraps with
  `overflow-wrap:anywhere`.
- **Not every `switch.` is a key on the wall.** A relay has no
  `entity_category`; overcharge protection, child lock and the like are
  `config`, and they belong in the settings list, never in the tile grid.
- The settings list shows one device at a time, so each row strips the device
  title from the entity name (`_shortName`) instead of repeating it eleven
  times. `_value()` adds the unit and says "Unavailable" in the user's own
  language rather than printing Home Assistant's raw state.
- **A button is an input, so its page has nothing to press.** The device page
  shows what a device sets off: `_loadAutomations()` reads every automation's
  config once through the `automation/config` websocket command, and
  `_automationsFor()` keeps the ones whose **triggers** mention this device's
  ieee, its registry id or one of its entities. Searching the whole config
  would also catch automations that merely act on the device, which is the
  opposite question. A device with keys only gets the block when something
  matches; one without keys always gets it, or the page is blank.
- `search/related` does not find those automations. A ZHA button is wired with
  an `event` trigger on `zha_event` carrying `device_ieee`, which is not a
  device reference Home Assistant indexes.
- `last_triggered` carries a timezone and is safe to hand to
  `Intl.RelativeTimeFormat`. ZHA's `last_seen` does not: it is naive local time
  from the container, so a browser in another zone reads it hours off. That is
  why the facts line shows model, signal and battery and not when it last
  spoke.
- A battery device usually reports `lqi: null` — ZHA only knows the signal of a
  packet it has received since it started, and a sleeping button has not sent
  one. Showing nothing is right; do not read it as zero.
- **A shortcut is learnt, not chosen from a list.** The gesture names differ by
  quirk and by manufacturer id — a TS0041 answers `remote_button_short_press`
  while a SNZB-01P answers `toggle` — so the panel subscribes to `zha_event`,
  asks for the press, and keeps what the device actually said. A hard-coded
  dropdown of single/double/hold would be wrong on half the buttons.
- One press can raise **two** events: the quirk's own (`press_type` with
  `params: {press_type: 0}`) and the friendly `remote_button_*`. `_pickPress()`
  waits 700ms and prefers the friendly one, because matching on `press_type`
  alone would fire for every gesture. When only the quirk speaks, the params go
  into the trigger too.
- A SNZB-01P press also reports its `on_off` attribute (`attribute_updated`) in the
  same instant, sometimes first. `_pickPress()` takes any real command over
  `attribute_updated`, which is only a last resort: matched without its args it
  answers any report from that cluster, and it once drove the garage that way.
- A target with one key is picked by itself; two or more show as checkboxes (`_check`),
  not chips: a chip read as a link, and the owner did not see it was a choice.
- **Buttons always edit in the simple form** (owner's call, 22/11: "mais simples e fácil de
  entender"). **Editar** reopens the create form filled from the saved automation; only a
  shape the form cannot hold opens Home Assistant's editor. `shortcuts.js` reads and writes
  the action as `{act, keys, retry}`: a plain toggle/turn_on/turn_off, the suite master's
  "any on → all off, else all on" (`choose` + `or` of states, or `match: any`), and the
  old garage's retry (`repeat` count + `wait_template` + template check). Saved untouched
  (same act and keys), the original steps go back verbatim; changed, `writeActions` writes
  them, keeping the retry. Toggle on 2+ keys is written as the together form, never a
  plain `homeassistant.toggle` (keys that were mixed would stay mixed).
- Presses are named from ZHA's own table, `tuya_selfhost/presses` (`presses.py`, the
  device's `device_automation_triggers`, as ZHA's logbook does), so any model works: a
  learnt press saves the exact fields ZHA matches (endpoint and cluster included, so one
  button of a multi-button remote does not answer for the others), and a SNZB-01P
  `toggle` reads "toque simples". Words come from our i18n, then ZHA's own
  device_automation translations, then the raw type. The trigger changes only after
  **Ouvir de novo**; then a name ending in the old press gets the new one.
- A shortcut's name is saved once, in its maker's language ("Botão garagem · toque simples").
  `_aliasText` shows the press part in the viewer's language (any of `LANGUAGES`), and
  `_pressTail` finds that part in any language when a re-learnt press renames it.
- Confirmed on the hardware (`_TZ3000_yj6k7vfo` TS0041, quirk
  `TuyaSmartRemote0041TOPlusA`): a tap is `press_type: 0`, a double tap is `1`
  and a hold is `2`, each paired with its `remote_button_*` twin. A hold under
  about three seconds comes through as a plain tap, so a button that seems to
  have no hold was probably released too early — the quirk maps all three.
- Automations are written with `hass.callApi("POST", "config/automation/config/"
  + id, config)` and removed with `DELETE` on the same path, in the current
  schema (`triggers`, `conditions`, `actions`, with `action:` inside an action).
  An automation without an `id` came from YAML by hand and cannot be deleted
  that way, so the panel hides its delete button.
- Saving does not make the entity exist at once. `_refreshAutomations()` re-reads
  at 200ms, 1.5s and 4s rather than assuming one reload is enough.

- **A socket says it is a socket.** A power strip gives four plain booleans and
  nothing about USB, but the device config marks each outlet `class: outlet`, so
  the switch carries `device_class: outlet` while a key on the wall carries
  none. `outletKind()` in `outlets.js` reads that as the default, and only the
  USB ports need saying by hand.
- The kinds live in the layout store under the key `outlets` as
  `{kinds: {entity_id: kind}}`. It is the same store and the same
  `layout/get` · `layout/set` · `layout/subscribe` the remotes use, so the panel
  and the dashboard card follow each other with no new backend.
- Only the cloud knows a USB port is type C: locally the strip never says. That
  is why the panel asks the house once instead of asking Tuya for an account.
- The USB drawings are ours, in `outlets.js`, because the icon set draws USB as
  a plug with a tail rather than the port you look at. They are inline SVG, so
  `kindGlyph()` returns markup and not an icon name, and the dashboard card
  sizes the same `.face` down to 19px.
- The socket is whichever one is on the wall of that house. `hass.config.country`
  decides, because a language does not: `en` is a British socket in one house
  and an American one in the next. The language is only the fallback when the
  country is empty. Every socket but the Brazilian one comes from the icon set.
- A key can be a bank of ports rather than one: `usbmix` draws two USB-A slots
  and a USB-C, as these strips carry them. Three ports need more height than
  one, so that kind carries its own `box` and a `tall` class, and `.tile
  .face.tall` is the only place the glyph grows.
- A strip just added says nothing about its USB ports, so the device list marks
  it: `_needsKinds()` is true while every key of a two-key-or-more device reads
  `outlet` and none has been marked, and tapping that row opens the settings
  rather than the keys. Marking one key is what silences it.
- A card has only a `hass` setter, so `this.hass` is undefined and `t(this.hass, …)`
  quietly falls back to English. Always pass `this._hass`, and never hardcode a
  label in the card: it shipped with English buttons on a pt-BR phone.
- A row in the device list wears what the device is, through `_deviceGlyph()`:
  a socket only when one of its keys is a socket or a USB port, a wall switch
  otherwise. Drawing the socket on every row made a house of wall switches look
  like a house of plugs.
- `outletNames()` lets a key that nobody named take the name of what it is, so
  a USB port reads "USB" and not "Tomada 3". A name given by hand in Home
  Assistant (`name` in the registry, not `original_name`) always wins, and two
  of a kind get numbered.

### Remote layouts and the keys they become

- The panel stores remotes in a `Store` named `tuya_selfhost_remote_layouts`,
  keyed by the remote entity id:
  `{controls: [{id, name, device, buttons: [{command, name, icon, taught}]}]}`.
- Pressing a key calls `remote.send_command` with `device` and `command`.
- `remote_keys.py` turns every **taught** key into a `button` entity, and a
  control's power pair into a `switch`, so voice assistants and automations can
  reach them. It re-syncs on the `tuya_selfhost_layouts_changed` dispatcher
  signal and once at startup. An entity adder belongs to one platform, so the
  pass takes a `kind` and `button.py` and `switch.py` each run their own.
- Platform forwarding in `__init__.py` is derived from the device config's
  entity list, so `button` and `switch` are added explicitly whenever `remote` is present —
  an emitter has neither of its own. `async_tuya_setup_platform` raises
  `ValueError` when a platform has no entities, so `button.py` checks the device
  config before calling it.

- Codes made instead of learned (2026.11.77): `tuya_selfhost/remote/save_codes`
  (admin; `entity_id`, `device`, `codes: {name: code}`) keeps them in the remote's
  code store as if learned (`TuyaLocalRemote.async_save_codes`), so a layout key
  can name them. A key's `command` must stay a short name: it is part of the button
  entity's unique id. `send_command` also takes a raw `b64:<code>` for one-off tests.
- Learned IR codes are base64 of little-endian uint16 durations in microseconds,
  mark first. The owner's AC remote is TCL112 (TCL and rebrands): header about
  3000/1600, bit mark 500, one 1080, zero 320, 14 bytes LSB first, sent as a
  special frame (type 2, kept as learned) then the state frame (type 1). State byte 5
  bit 2 is power, byte 6 the mode (3 = cool), byte 7 the temperature as 31 minus the
  degrees, byte 13 the sum of bytes 0-12. Learning 22 °C was enough to make 16-25:
  the 20 °C made from it matched, byte for byte, the "Ligar" code learned from the
  real remote. Change only the spaces of the bits that differ and keep the learned
  timings, so the code still looks like the remote's own.
- **Air conditioner as a `climate` entity (2026.11.90).** `ir_ac.py` reads a learned
  code (`recognize`) and writes any power/mode/temperature/fan into it (`encode`).
  Mode values heat 1, dry 2, cool 3, fan 7, auto 8; fan (byte 8 bits 0-2) auto 0,
  low 2, medium 3, high 5, from IRremoteESP8266 `ir_Tcl.h`. Only cool and 16-25 °C
  were confirmed on the owner's unit; the 12 codes on file come out bit for bit.
  `remote_keys.py` with kind `climate` adds a `RemoteAirConditioner` for every
  control with a recognizable code (power-on key first, `TuyaLocalRemote.async_codes`),
  `climate.tuya_remote_<control>`, attribute `tuya_control` = control id so the
  panel finds it. Assumed state, restored on restart (`last_mode` remembers the mode
  while off); changing temperature or fan while off only stores it, because every
  code carries power too. `climate` is now forwarded for emitters like `button` and
  `switch`, and the `climate.py` setup checks the device config first (the
  "fails if no climate" tests now expect a quiet no-op, as button and switch do).
  Alexa announcements now skip entities the filter does not expose.
- The remote page swaps its screen for the air conditioner's (temperature, mode,
  fan, −/power/+) when such an entity exists; the taught keys show only while
  editing (owner: "like a normal remote", 28/11), and the dashboard card never shows them. It re-renders when the climate state
  changes (`_acSignature`).
- The remote's look (`REMOTE_CSS`) and the air conditioner screen (`renderAc`, `acOf`,
  `acSignature`) live in `frontend/ac.js`, shared by the panel and
  `tuya-selfhost-remote-card.js` (2026.11.91). The panel's `STYLE` interpolates
  `${REMOTE_CSS}`, so a harness that slices `STYLE` out of the source must resolve it,
  or the screenshot comes out unstyled. The card draws the remote page itself when
  the control has an air conditioner, without the taught keys; otherwise it is
  the old flat key grid.
- **Swing (2026.12.9).** Byte 8 bits 3-5 move the vertical vanes: 0 still, 7 swinging,
  1-5 fixed positions (IRremoteESP8266 `SwingV`). The entity offers only on/off
  (`swing_mode`), so a code with a fixed position reads as off. Left-right vanes are
  byte 12 bit 3 (`SwingH`), not offered. No learned code had swing in it.
- **Turbo (2026.12.10).** Byte 6 bit 5, the remote's "strong"/"turbo" key, exposed as
  `preset_mode` boost/none. The code carries fan High; the entity keeps the earlier
  speed to go back to. Only in cool and heat; changing the mode or the fan, or turning
  off, ends it. IRremoteESP8266 also turns the swing on with it; we leave the swing
  as chosen. Not learned from the owner's remote, so it comes from the library alone.
- **Per-unit air conditioner settings (2026.11.92).** The TCL112 code carries the
  temperature in every mode (IRremoteESP8266 never drops it; its only per-mode rule is
  Fan mode forcing fan High), but units ignore it in some modes — the owner's Agratto
  in Dry. So it is data, not code: `control.ac = {modes, temp_modes}` in the layout
  store, set in the panel's Edit view ("This air conditioner": has it / temperature
  counts). Default all five modes, temperature in cool/heat/auto. The entity takes
  `hvac_modes` from it and exposes `temp_modes`; on a layout save `_sync` hands the new
  settings to the live entity (`apply_settings`) instead of recreating it. `renderAc`
  shows `--` and switches off − and + where the temperature does not count.
- **Every sent code is announced (2026.11.93).** Alexa drives the power pair
  (`switch.tuya_remote_*`, the `switch` domain is in its filter), so the climate entity
  never heard about it and stayed "off". `TuyaLocalRemote.async_send_command` now fires
  `SIGNAL_CODE_SENT` (remote entity id, device, command name or None for `b64:`/`rf:`,
  code) after each code. The climate entity decodes any TCL112 code for its control
  and takes that state; the power switch follows its own on/off names from anywhere
  and, for an air conditioner, the power bit of any code. Both filter on remote and
  `device`, so the climate now sends its raw codes with `device` too. The power switch
  restores its state across restarts (RestoreEntity).
- HA 2026.11 warns that `_attr_target_temperature` is deprecated for
  `_attr_native_target_temperature` (works until 2027.11). The test env is 2026.7,
  which has no `native_*` on `ClimateEntity`, so the switch waits for the test env.

### Home Assistant traps that cost real debugging time

- **`has_returned_state` means "ever", not "still".** It reads the cached
  state, and the cache outlives the device: a switch that fell off the network
  hours ago still reports true. Anything asking "is this device still there"
  must use `is_responding`, which requires a refresh within several times
  `_CACHE_TIMEOUT`. Getting this wrong once stranded a switch for eleven hours —
  the discovery sweep skips entries it believes are reachable, so the one device
  that was working at the moment the router reshuffled every address was the one
  it never went looking for.
- A DHCP reshuffle moves every device at once. The sweep handles it, but only
  for entries it considers unreachable, which is why the staleness test above is
  what makes the recovery work at all. On 29/11/2026 a router restart gave ten
  devices new addresses; with a sweep every 60 s they came back one minute at a
  time, up to 3 min later, and the owner blamed the internet. The sweep now runs
  every 20 s. A fixed address per device in the router's DHCP avoids the wait.
- Adding from the account fails with `not_on_lan` or `other_internet` when the
  LAN scan cannot find an online device (29/11/2026, "Luz guarita": not on
  172.16.0.0/24 at all, not even to port 6668). The cloud's `ip` is the public
  address, so one unlike the configured devices' means another internet. Setup
  scans also ask on port 7000 (`find_device`, `ask=True`) for protocol 3.5
  devices that stay silent; the sweep only listens.
- **A retry must not lose the open connection.** `_attempt_over_transport` used to
  call `set_socketPersistent(False)` before the next try and nobody turned it back
  on: `async_receive` keeps its own `persist` and only touches the socket when that
  changes. After one failed read followed by a good one, a 3.4/3.5 switch ran
  without its open connection for days, reopening it every 2 s, missing the
  device's own reports, and the key only moved at the next full poll (up to 57 s;
  0.2 s when healthy). Fixed 26/12/2026 with `_drop_connection`, which keeps the
  mode. To see it live, count distinct local ports to `<ip>:6668` in
  `/proc/net/tcp` for a minute: one is healthy, about 40 is this bug.
- **Update listeners belong in `entry.async_on_unload`.** They were registered on
  every setup and never removed, so each address change doubled the reloads:
  "Luz guarita" changes address daily and reached 24,000 reloads a day and 3.6 GB
  of Home Assistant memory by 26/12/2026.
- **A sent command is not a delivered one.** `set_multiple_values(nowait=True)`
  returns nothing even when nobody listens. The fence kept the address of a switch
  that had moved in (both on .2) and, when a command went out while the receive loop
  was halfway through the 3.4 handshake on the shared socket, it was written there
  and the automation said "Done": 7 false notices between 16 and 23/12/2026, with
  the fence unreachable since at least 02/12. Since 2026.12.2 a device that has gone
  quiet must answer a read first, under `_api_lock`; and while another working
  device holds its address (`_address_taken`) it is neither polled nor commanded
  there, the command goes straight to Bluetooth.
- **Home Assistant skips unavailable entities in silence**, so an automation over a dead
  device ended as "Done", for any integration. `_watch_offline` listens to the
  `call_service` events of the run (same context) and names them. Steps written by the
  panel carry `continue_on_error`, so one silent device does not hold back the rest; their
  errors are read from the trace per step, the last try counting.
- **Home Assistant records errors in English only** and drops the final period, so
  `notices.py` translates `not_answering` before it goes to the phones.
- The dev `.venv` runs the config-flow tests since 26/12/2026 (Bluetooth, USB and
  `aioesphomeapi` packages installed by hand). Six failures remain, none in the
  product: the venv's Home Assistant is older than the one at home. "Lingering
  timer" teardown errors come and go on their own.
- Some devices never answer the broadcast at all, not even the port 7000 ask.
  "Luz guarita" (3.5 bulb) moved .30 → .13 and sat "unknown" for two days on
  01/12/2026 while it answered the app through the cloud and answered us on
  6668 with the stored key. So when the broadcast misses a missing device, the
  sweep (at most every `PROBE_INTERVAL`, 5 min) connects to 6668 across the
  device's old /24, skips hosts held by working devices, and asks each new
  answer for a read-only status with the missing device's id and key
  (`scanner.answers_as`). The test suite patches `_open_port` so it never
  touches the real network. Diagnose by hand with the integration's own
  `helpers/scanner.py` from `.venv` (scan + `answers_as`), never printing keys.
- An emitter's setup forwards `EMITTER_PLATFORMS` (button, switch, climate) on
  top of its own entities, and unload must free them too. Until 29/11/2026 it did
  not: after a router or Umbrel restart the IR remote changed address, the sweep
  reloaded it, the platforms failed with "already been setup" and the air
  conditioner stayed unavailable, so the dashboard card fell back to the old key
  grid until Home Assistant restarted. The card and the panel also stopped
  depending on the live climate to pick the layout: `acIdOf` finds the climate by
  its registry unique id (`<entry>:<control>:climate`), so an unavailable,
  attribute-less restored state still draws the air conditioner ("Unavailable",
  keys off), and the card switches layout whenever that answer changes, either
  way. Test: `~/ha-work/tools/pw-tuya-ac-gone.mjs`.
- Lights (29/11/2026, owner's reference: the Tuya app's bulb screens) get
  `frontend/light.js`, a `<tuya-selfhost-light>` element used on the device page
  and inside `tuya-selfhost-device-card` (a lamp with no switch keys turns the card
  into its controls). It finds the scene select, the do-not-disturb switch and
  the timer by `translation_key` among `hass.entities` of the same device. Picking
  a scene writes the select and then `effect: Scene`, since DP 25 alone does not
  switch the work mode. Both hosts keep one element across redraws and forward
  `hass`, so a tab or a finger mid-drag survives a state change. Test without
  touching the bulb: `~/ha-work/tools/pw-tuya-light.mjs` and
  `pw-tuya-light-card.mjs` record service calls instead of sending them. The
  app's Music tab needs the phone's microphone streaming DP 28; not built.
- The vendored `TuyaBLEDevice.get_or_create_datapoint` was an empty stub that
  returned None, so a Bluetooth write to a datapoint the device had not reported
  (the IR blaster's send datapoint, always) died with `'NoneType' object has no
  attribute 'set_value'`. It now delegates to `datapoints.get_or_create`;
  `tests/test_ble_datapoints.py` runs without the USB deps `test_ble_reserve.py` needs.
- Known and unfixed: the sweep once accepted `192.168.0.3` — an address from a
  subnet this network does not use — for a device, and corrected itself two
  minutes later. Nothing validates that a discovered address is on the same
  network as Home Assistant.

- **Mark dispatcher and timer handlers with `@callback`.** Without it Home
  Assistant runs them in a `SyncWorker` thread and any `async_create_task` from
  there raises `RuntimeError: ... from a thread other than the event loop`. This
  has bitten this integration twice: the old `async_detect_reserve` and
  `remote_keys._schedule`.
- **`suggested_object_id` is only a base.** Home Assistant prefixes it with the
  area and the device, so `tuya_remote_ar_da_sala_frio_22` becomes
  `button.sala_de_estar_controle_remoto_..._tuya_remote_ar_da_sala_frio_22`.
  Where a stable prefix matters — the Alexa filter glob does — set
  `self.entity_id` outright in `__init__`.
- **The registry resurrects deleted entity ids.** A removed entity is kept under
  `deleted_entities`, and an entity re-added with the same `unique_id` gets its
  old entity_id back. When testing entity naming, change the unique_id or the
  old id will mask the fix.
- **`friendly_name` carries the device name** once the entity has `device_info`.
  That is why each control gets a **device of its own** (`_control_device`),
  named as the user named it and hung off the emitter with `via_device`: one
  blaster holds a TV, an air conditioner and a fan, so the blaster's name is the
  wrong one to inherit. The power switch then takes `_attr_name = None` and
  reads as the control; a key takes its own name and reads "<control> <key>".

### Cutting the cloud off, and knowing whether it worked

- The Network tab of the panel exists to get a device off the internet for good:
  it is set up locally here, so the only thing the cloud still gets is a
  description of your home. `network_report` lists every entry with its IP and
  the MAC from the ARP table, and says which ones are safe to block — a gateway
  is not, because its sub-devices reach it through the cloud.
- **Nothing on the LAN can tell you whether a device still has internet.** A
  device cut off at the router keeps answering us perfectly: same ARP, same
  port 6668, same state. The LAN discovery broadcast does not help either — its
  `active` field is 2 on every device whether or not the cloud is reachable, and
  `token`/`wf_cfg` describe the pairing method, not a live connection.
- **Tuya is the only side that can see it**, because the device's cloud session
  either reaches Tuya or it does not. That check was built, shipped and then
  removed: it cost a cloud account to answer a question the user was happy to
  answer by looking at their router, and every row said "not checked" until
  somebody logged in. The tab now says only whether a device answers *us*, which
  is what it can honestly know. Do not rebuild it without a reason the user
  asked for; `device.online` from `tuya_sharing`'s device list is where it was.
- What remains of that work and still earns its place: `is_responding`, which
  caught two dead switches in one afternoon.
- **The cloud login is now persisted** in `tuya_selfhost_cloud_auth`. It used to
  live only in `hass.data[DOMAIN]["auth_cache"]`, which made a verification a
  QR scan away every time Home Assistant restarted. `TokenListener.update_token`
  writes refreshed tokens back, or the stored login would die at expiry — and it
  runs on an executor thread, so the save goes through `call_soon_threadsafe`.
- A per-row sentence that repeats eleven times is noise, not help. The pill
  carries the state; the line underneath appears only for the exceptions worth
  reading: no answer, a gateway to leave online, a sub-device with no address of
  its own.
- **Sign in where you ask people to sign in.** Getting a Tuya account used to
  mean `/config/integrations/dashboard/add` — a form that adds a device — so
  people rightly asked what the login was even for. `cloud_api.py` serves
  `cloud/status`, `cloud/qr`, `cloud/login` and `cloud/logout`, and the add tab
  runs the whole QR dance in place, beside the manual form and looking like it.
  Signing in there also makes the add flow skip the code next time.
- **A poll must not call `async_login`.** It clears the stored account on every
  failure, which is right for a form someone just submitted and ruinous four
  seconds at a time while the code is still on screen. `async_poll_login` shares
  the success path and leaves a stored login alone when the answer is "not
  scanned yet".
- **`ha-qr-code` does not exist inside a custom panel.** Home Assistant loads
  its components per page, and `customElements.whenDefined("ha-qr-code")` in the
  panel never resolves — a test waiting on it hangs until it is killed. `segno`
  is already in the container, so the backend sends the matrix as rows of 0 and
  1 and the panel draws one `<path>`. Always black on white: a scanner needs the
  contrast whatever the theme is.
- Check a rendered QR by sampling the screenshot, not by trusting the encoder:
  take the bounding box of the pixels above 245 (the white card), divide by
  `size + 4` for the quiet zone, and read the centre of each module. The longest
  white *run* is not the square — the black modules cut it short, and the
  misalignment reads as a random 50% error rate.

### Alexa

- `button` maps to `AlexaSceneController` (no deactivation), display category
  `ACTIVITY_TRIGGER`. The phrase is "turn on <name>", and that is why remote
  keys are buttons rather than scripts.
- **Home Assistant does not tell a self-hosted skill about new entities.**
  `async_send_add_or_update_message` is only called from `cloud/alexa_config.py`
  (Nabu Casa). `remote_keys.async_announce_to_alexa` closes that gap by calling
  it ourselves whenever a key becomes an entity, and the `alexa_announce` action
  does it on demand.
- **Getting at the manual Alexa config is the catch.** `smart_home.async_setup`
  builds `AlexaConfig` and hands it to the HTTP view; it is in no `hass.data`,
  so `_alexa_config()` walks `hass.http.app.router` for the route whose
  canonical path is `/api/alexa/smart_home` and digs the view out of the
  handler's closure. That is an internal reach: keep every step guarded and
  fall back to "say discover devices" rather than failing.
- Check `config.should_report_state` first. Without proactive reporting there
  is no token to push with, and the call would only raise.
- The generated block carries `include_entity_globs` with
  `button.tuya_remote_*`, so keys learned later are already in the filter. A
  filter that only lists `include_domains: [switch]` — a common hand-written
  one — silently drops every key, and no amount of discovering will help.
- Proactive state reporting needs `endpoint`, `client_id` and `client_secret`,
  **and the skill relinked**: Amazon only sends the authorisation grant at the
  moment the account is linked. `.storage/alexa_auth` appearing is the proof it
  arrived. pt-BR is served by the North America gateway,
  `https://api.amazonalexa.com/v3/events`.
- A scene has no *off*: `supports_deactivation=False`, so "turn off <key>" never
  works. That is why a control can name a **power pair**: the two keys become
  one `switch` with `assumed_state`, which Alexa drives as a device through
  `PowerController`. The paired keys get no button of their own, or every
  assistant would list them twice. A lone key stays a scene and needs a name
  that reads after "turn on". The name Alexa gets comes from `entity_config`; from Home
  Assistant 2026.11, without one, it is the entity's **first registry alias**, where the
  computed entry is device name + entity name. So a `name:` in `entity_config` freezes the
  name: the `alexa_config` generator no longer writes any.
- **Renaming goes through `tuya_selfhost/rename`** (`names.py`, keys and devices). It writes
  the registry name and puts the same text first in the aliases, then sends AddOrUpdate for
  the renamed entities the filter exposes; the answer carries `exposed`, `alexa` and `pinned`
  (exposed ones a YAML name holds). A device rename only announces keys whose first alias is
  the computed one; keys with a name of their own do not change in Alexa. Never rename with
  `config/entity_registry/update` alone: the 2026.11 migration made the old name the first
  alias of every renamed entity, so a bare name change leaves voice on the old one.
- Renaming only reaches Alexa on the next AddOrUpdate, and a deleted key leaves
  a dead scene behind unless a DeleteReport goes out. Both are wired:
  `async_announce_to_alexa` and `async_forget_in_alexa`, plus the `forget` list
  on the `alexa_announce` action for scenes orphaned before that existed.
- `ALEXA_SKILL.md` (plus `.pt-BR` and `.es`) builds the skill, the Lambda and
  account linking from zero; `ALEXA.md` covers the entity side. Keep the Lambda
  code identical across the three translations.

### Scenes

- A panel scene is a **Home Assistant script** with id `tuya_scene_<slug>`, written
  through `config/script/config/<id>` (admin only) by `frontend/scenes.js`. No
  store and no entity of our own: the script engine already has delays, runs
  from anywhere and Alexa maps `script` to a scene. The id never changes on a
  rename, so the Alexa endpoint stays the same.
- Steps the editor does not know (anything edited elsewhere) are kept as `raw`
  and written back untouched; the rest of the saved config is kept too.
- `alexa_announce` sends the scenes along with the keys, but only when the filter
  exposes `script.tuya_scene_*`: a directive for an entity the filter drops is
  refused, so announcing it would leave a dead scene. The answer carries
  `alexa`, `scenes_exposed` and `sent`, and the panel words its message by them.
- The config API takes a moment to turn a saved script into a state; the panel
  waits for the state before announcing, or the report goes out without it.
- A test that saves a scene writes the real `scripts.yaml`. Use a wait-only scene
  so running it switches nothing, and delete it at the end.

- Scenes sit behind a pill in the header (`this._scenes`), not on the device list:
  the list is for devices, and the user asked for it that way.
- A key is renamed through `tuya_selfhost/rename` (see Alexa) with `name`; `null`
  restores the original and speaks the computed name again. While a name is being typed (`this._renaming`) the
  `hass` setter must not redraw, or the field loses focus on every state change.
  A blur that changed nothing redraws 150 ms later, so the tap that caused the
  blur still reaches its target.

### Automations

- A scene is not a trigger: it only runs when tapped or asked for. "Key 5 turns
  the lamp on" needs an automation, and users expect the scene to do it.
- `frontend/automations.js` builds When / If / Then on the scenes screen. Each is
  a Home Assistant automation with id `tuya_auto_<slug>`, written through
  `config/automation/config/<id>` and read with the `automation/config`
  websocket command. The entity id comes from the alias, so find them by
  `attributes.id`, never by entity id.
- Then reuses the scene steps (`_taskRows`, `decode`, `encode`). When knows a
  state trigger to `on`/`off` and a time; If knows a state and a time window.
  Anything else is kept as `raw` and written back untouched, as scenes do.
- Read both `triggers` and `trigger` (and the other two pairs), write the plural,
  and drop the singular keys from the kept config or Home Assistant gets both.
- On/off automations come in pairs. There is no "follow" step on purpose: two
  plain automations stay readable in Home Assistant's own editor.
- Test with a time trigger and a wait step only, and delete it at the end.
- The list also shows automations made elsewhere that touch the panel's devices
  (`_findRelatedAutos`): it reads every automation's config once and looks for a
  panel entity id or a Zigbee IEEE in it, because `search/related` misses a
  `zha_event` trigger. Those open with their steps as `raw`, so saving keeps them
  intact; a `zha_event` trigger is shown as "<button> is pressed".
- Each run gives a notice (`notices.py`, from 2026.11.74): a persistent
  notification in Home Assistant (one per automation, `tuya_selfhost_<id>`, the
  newest replaces the last) and a push to the phones with the Home Assistant app
  (`notify.mobile_app_*`, same `tag`). Tapping it opens Home Assistant's
  notifications. There is no address for them, so the link is `/tuya-selfhost?notifications`
  and the panel (`_showNotices`, on connect and on `location-changed`, as the app may
  already be on the panel) fires `hass-show-notifications`, the event the sidebar bell
  fires; `home-assistant-main` opens the drawer. The owner wanted the notifications
  screen, not the automation. Home Assistant forgets persistent notifications on a
  restart, so the drawer is empty after one until the next run. It listens to
  `automation_triggered`, which fires only after the conditions passed, then reads
  the run's trace (`trace.util.async_list_contexts` / `async_get_trace`, keyed by the
  event's context) until it stops, so the notice says done, failed with the error
  (our `not_answering` text) or stopped. A `cancelled` run (restart mode) stays
  quiet: the run that replaced it gives the notice. No trace within 5 s (traces
  off) and the notice only says it ran.
- The choice lives in a store (`tuya_selfhost.automation_notices`), not in the
  automation config: `tuya_auto_*` notify unless turned off, automations made
  elsewhere only when turned on there. `phones: null` means every phone, so a
  phone added later gets them too; the editor sends `null` when all are ticked.
  Websocket: `tuya_selfhost/notice/get` and `/set` (admin). Saving the notice
  happens after the automation is saved and its failure is ignored, or a retry
  would create the automation twice.

### Bluetooth

- **Detection belongs to the transport, not to the device.** `_switch_transport`
  used to clear `_api_protocol_working` and `_api_protocol_version_index`, so
  coming back to Wi-Fi meant walking 3.1 through 3.5 again. A device that
  blinked for one poll then spent minutes swapping back and forth while being
  perfectly reachable the whole time. Each transport now keeps its own state.
- **Bluetooth is on demand, never in the background** (2026.11.51). The reserve
  is used for one thing: a command sent while Wi-Fi does not answer
  (`_send_over_reserve`), and the session is closed right after. Polling never
  falls to Bluetooth. The old design swapped transports on any failed poll and
  nothing closed the session afterwards, so `TuyaBLEDevice` kept reconnecting
  for good; the host here has Wi-Fi and Bluetooth on one 2.4 GHz chip, and one
  power strip logged 300 broken packets in 15 minutes while working fine on
  Wi-Fi. There is no `_switch_transport` any more: `_api` is always the
  configured transport and the reserve is called directly, so the receive loop
  never finds itself on the other one mid-poll.
- **No Bluetooth command had ever worked before 2026.12.3**, and none had been tried on
  real hardware. The vendored `tuya_ble.py` picked the format before connecting, when the
  protocol version is still the default 2, and raised every time; an answer that never came
  was ignored; a mode went as text. Proven on 26/12/2026 against a real `wifi_m602` switch,
  with `device.py`, the transport and the radio together and a Wi-Fi address where nobody
  answers: the change showed in Home Assistant at once. The three modules that connected
  speak protocol 3.3; the version 4 layout comes from Tuya's own source
  (TuyaOpen v1.5.0, `ble_dp.c`) and has not met a real device.
- **A confirmation is not proof.** The module confirms even a datapoint that does not exist,
  so a mode is refused (`_for_radio`) until its number is known. The names of each mode, and
  which datapoints are raw or bitmap, come from the account once per device
  (`Radios.async_learn_types`) and stay in the `ble_radios` store.
- **A module that is online does not report its state over Bluetooth**: it confirms the
  request and sends nothing. Whether one off Wi-Fi does is not verified yet, so an empty
  read keeps what the last command said.
- **Order**: Wi-Fi first; once the receive loop has had no answer for 60 s and the radio is
  heard, Bluetooth goes first and is the only try, so a pulse never goes out twice. What
  Bluetooth says lives in `_reserve_state`, apart from `_cached_state`, or the next failed
  poll would erase it and `is_responding` would lie. The state is read every 5 minutes while
  Wi-Fi is gone and forgotten after 15 without contact; Wi-Fi answering clears it.
- A command given up is cancelled (`_run`) and never sent again from inside the library.
- To test without Home Assistant, the host can use the same adapter with `bleak` from the
  dev `.venv`; pick a setting nobody sees, such as the state after a power cut.
- **An entity whose device has a reserve stays available with Wi-Fi down**
  (`has_reserve`, state unknown). Home Assistant drops service calls to
  unavailable entities, so the command would never reach the reserve. For the
  same reason setup does not raise `ConfigEntryNotReady` for such a device.
- **`_set_values` used to swallow failures.** tinytuya answers a failed
  `nowait` command with an error dict, not an exception; the result is now
  returned so the attempts are retried and the reserve gets its turn.
- `TuyaBleTransport.close()` blocks on the event loop (`_run`), so call it
  through `async_add_executor_job`, never from the loop itself.
- When a device looks lost, prove it from outside Home Assistant before touching
  the code: listen for the UDP broadcast on 6666/6667 (AES-ECB with
  `md5(b"yGAdlopoPVldABfn")`) to see which device id is at which address, then
  open a `tinytuya` session with the stored key. Twice now that has shown the
  device to be fine and the integration to be the one at fault.


- **ARP only names a radio while the device answers at that address.** After a DHCP
  reshuffle the pump and the guard house lamp had learned the radios of the switches that
  took their old addresses. Since 2026.12.4 only a responding device is paired, and a
  learned radio that disagrees is dropped and learned again.
- **The owner picks how a device is reached** (`link` in the entry options, from 2026.12.5):
  `auto` (Wi-Fi, then Bluetooth), `wifi` or `ble`, only behind the gear inside the device
  (and in the options form): the owner did not want it in the Network tab, which just says
  "Wi-Fi cut". Option names stay short (`Wi-Fi - Bluetooth`, `Wi-Fi`, `Bluetooth`), with one
  line under the select saying what it does. It is applied to the running device (`set_link`, called by
  `async_update_entry` when nothing else changed), so entities never go unavailable for it.
  With `ble` nothing may touch Wi-Fi: the receive loop closes the socket, `async_refresh` and
  the LAN sweep skip the device, the options form saves without a test, and an answer already
  on its way is dropped. `is_responding` is false then; use `link` before calling it silent.
  `ble` is refused while no radio is known, because the radio is only learned through a
  working Wi-Fi. Sub-devices and their gateway have no choice (`can_choose_link`).
- **The reserve is automatic** (`ble/reserve.py`, from 2026.11.73). Every 10 minutes ARP
  says which radio each Wi-Fi device should have (MAC plus one); one Bluetooth callback on
  service data `a201` adopts it the moment it is heard, attaches it to the running device
  (`attach_reserve`) and keeps it in the store `tuya_selfhost.ble_radios`. The device reads
  it back at start (`reserve_address`). It used to be a check 90 s after setup and every 6 h
  that wrote `ble` into the entry options: a radio heard only now and then (the owner's
  fence at −92 dBm, heard once) was never caught, and writing options reloads the entry,
  which would cut a command in flight. A `ble` typed in the options still wins.
- **The uuid is kept the one time it gets through.** It rides in the scan response, which
  a faint radio rarely delivers (the fence's adverts came with service data and no
  manufacturer data while every nearer Tuya radio had both). The store keeps it per
  address and `TuyaBleTransport._credentials` falls back to it; the report's `ready` says
  whether it is known, and the panel says the reserve still waits for it.
- A command on a reserve whose radio is not in Home Assistant's list waits up to
  `HEAR_TIMEOUT` (20 s) for an advertisement before calling it out of range; `CALL_TIMEOUT`
  went to 60 s to leave room for that and the connection.
- Tuya combo modules advertise service `0000a201` at **the Wi-Fi MAC plus one**.
- The uuid is in the advertisement; `key = md5(service_data[1:])`, then AES-128-CBC
  (key used as iv) over `manufacturer_data[6:]`. `service_data[0]` is 0 for a
  product id and **1 for a product key** — upstream only handled 0.
- Keep **one shared session per address**. Two `TuyaBLEDevice` objects on the
  same radio produce duplicate and garbled packets.
- A weak signal is not a reason to give up: `bleak_retry_connector` has held
  GATT sessions at −98 dBm, where a single `bluetoothctl` attempt fails.
- The first status read comes back empty; wait `STATUS_SETTLE_STEPS` before
  deciding a device is mute.

- The panel's Network tab has Wi-Fi, Bluetooth and Zigbee sub-tabs (`this._net`).
  `network_report` answers `bluetooth: {available, radios}` from
  `bluetooth.async_discovered_service_info(hass, connectable=False)`: anything
  advertising a201/fd50 or manufacturer 0x07D0, plus any address a configured
  device owns (its reserve, typed or learned, or Wi-Fi MAC plus one from the ARP table). A
  reserve that is not heard is listed as out of reach.

- The sign-in block shows "Open Smart Life" (`smartlife://`) and "Open Tuya"
  (`tuyasmart://`) links on phones only, by user agent. A web page cannot tell
  which app is installed, so both are offered. The schemes are undocumented:
  `smartlife://` was confirmed by hand on the owner's iPhone (Safari asks to
  open the app), `tuyasmart://` was never tested.
- **A custom-scheme link needs `target="_blank"` inside the Home Assistant iOS
  app.** A plain `href="smartlife://"` does nothing there. The app's
  `createWebViewWith` passes new-window requests to `openURLInBrowser`, which
  hands any non-http scheme to the system (`WebViewController+WebKitDelegates.swift`,
  `Utils.swift` in home-assistant/iOS).
- The owner finds this screen self-explanatory: headings, field and buttons,
  with one short line for the path to the user code. Do not add paragraphs. It opens the app's home, not
  the User Code screen, and nothing found replaces the QR scan with a link.

- The last user code Tuya accepted is kept in its own store
  (`tuya_selfhost_last_user_code`), apart from `auth_cache`, which sign-out
  wipes. `cloud/status` answers it, so the field comes prefilled on any device.
  The owner asked for a visible choice: the "Save the code for next time" box
  (checked by default) sends `remember`; unchecked, the stored code is erased.

### Releasing

- This checkout has two remotes, and `gh` resolves to the **upstream**
  (`make-all/tuya-local`), not to the fork. A release created without
  `--repo constantini-ha/tuya-selfhost` is refused with a misleading message
  about a missing `workflow` scope. Always pass `--repo`, and `--target main`.
- Bump `manifest.json` in the same commit as the change, not afterwards: a
  release whose manifest names the previous version cannot be fixed without
  moving a published tag.
- Release notes are written in English, Portuguese and Spanish, in that order,
  separated by `---`.

### The Alexa tab

- Leads with what Home Assistant can see (`alexa_status.py`, WS `tuya_selfhost/alexa/status`, admin only): the address the skill's Lambda must call (external URL + `/api/alexa/smart_home`), the account link (refresh tokens whose `client_id` is an Alexa region: pitangui = North America, layla = Europe, alexa.amazon.co.jp = Far East; `last_used_at` is Alexa renewing its access, not each command), and whether state reports flow (`supports_auth`, `authorized`, `is_reporting_states`). The Lambda itself (ARN, env vars) lives in the user's AWS account and cannot be read from here; say so instead of guessing.
- The YAML generator sits folded under "Set up from scratch": the owner's `alexa:` block is hand-written, and pasting the generated one over it would lose his settings.
- Running the suite locally needs `uv run --with pycryptodome --with segno==1.6.6 pytest tests --ignore=tests/test_ble_reserve.py` (that file pulls a chain of USB/ESPHome deps). 58 tests already fail on main without any change (24/11/2026); compare against a stash before blaming a change.

### Zigbee in this panel

- Zigbee devices belong to Home Assistant's own ZHA integration, and the panel
  only borrows them: `zha/devices` over the websocket returns everything,
  including an `entities` list, so no device-registry lookup is needed. Skip the
  one with `active_coordinator` — that is the stick.
- They are folded into the panel under a synthetic `zha:<ieee>` entry id with
  the same shape as a config entry, so the device page, the tiles, all-on and
  all-off work unchanged. The dashboard card takes `entities` instead of
  `entry_id`, which it already supported.
- A silent Zigbee device (`available: false`) shows "Silent" on the device list and on its page, with when it was last heard and what brings it back. Its battery sensor keeps its last value, so without this the page looked healthy (owner's complaint, 24/11). `last_seen` comes as UTC without a zone: append `Z` before `new Date`.
- **ZHA lists a device only after its interview ends.** A battery button sleeps mid-interview, so the pairing screen used to show nothing and end with "nothing joined" although it had joined (24/11/2026, SNZB-01P). `zigbee_joins.py` follows ZHA's `zha_gateway_message` dispatcher signal (`device_joined` → `raw_device_initialized` → `device_fully_initialized`; names spelled out, not imported from `zha`) and WS `tuya_selfhost/zigbee/joins` returns them with the server clock; the panel shows the ones of this window still being set up and tells to press once a second.
- **A ZHA entry that failed to start is not "no Zigbee".** When the stick hangs, ZHA sits in `setup_retry` (seen 26/11/2026: `[Errno 5] I/O error` on the ZBT-1 after it stopped answering mid-day; reload did not help, only replugging does) and `zha/devices` throws. The panel used to say "No Zigbee network" and drop every Zigbee device from the list. Now `_zhaTrouble()` reads `config_entries/get` for `zha`; any entry not `loaded`/`not_loaded` shows "The Zigbee stick stopped answering" with the entry's `reason`, a row in the device list, and "Try again" (REST `POST config/config_entries/entry/<id>/reload`; there is no websocket reload). `_noZigbee` is reset on success, it used to stick until a page reload.
- **Pairing is a service, not a websocket command.** `zha/devices/permit` is
  gone; call `zha.permit` with a `duration`, and `zha.permit` with `duration: 0`
  to close the window early. Joins arrive through an in-process dispatcher
  signal, not the event bus, so the panel polls `zha/devices` and diffs instead
  of subscribing to ZHA internals.
- Zigbee keys are their rows from `config/entity_registry/list` (`this._registry`), so
  they carry `name` and `config_entry_id` and get the same rename pencil as Wi-Fi keys.
  `_refreshEntries` reloads Zigbee too: it rebuilds `_byEntry` and used to wipe their keys.
- Every device is renamed from its page title. `ha-card`'s `header` takes text only, so the
  title is a slotted `h1.card-header`, which `ha-card` styles like its own. Zigbee: `rename`
  with `device_id` = `device_reg_id` (`name_by_user`; empty restores ZHA's name). Wi-Fi:
  `rename` with `entry_id` sets the entry title, the running device's `name` (keys learned
  later are filed under it) and the registry `name`, clearing `name_by_user`; it cannot be
  emptied. Any entry update reloads the device, so setup keeps a snapshot of data + options
  (`LOADED_SETTINGS`) and `async_update_entry` skips the reload when only the title changed.

### Zigbee quirks

- `zigbee_quirks/` holds quirks for Tuya Zigbee devices that zha-quirks does not
  cover yet. They used to be a separate integration (`tuya_zha_quirks`); it was
  folded in here in 2026.11.48 and retired. Do not bring it back.
- One module per device. Importing it registers the quirk (`TuyaQuirkBuilder`
  ends in `add_to_registry()`), and its `DEVICES` tuple names the
  (manufacturer, model) pairs it covers, as Zigbee reports them.
- **Order matters.** ZHA picks a device's quirk when it loads its devices from
  its database, not when the quirk is registered. So the quirks are registered at
  the top of `async_setup_entry`, and once Home Assistant has started
  `_loaded_bare` checks whether ZHA loaded a covered device without a quirk; if
  so, the ZHA entry is reloaded once and a warning is logged. A reload is enough:
  the quirk is already in the registry, so no re-pairing and no restart.
- Do not import `homeassistant.components.zha`. hassfest would then demand `zha`
  in `after_dependencies`, which makes this integration load **after** ZHA, the
  one order that does not work. The check reads `hass.data["zha"]` instead, and
  swallows any error, because that is ZHA's private shape.
- A new module prefix (`_TZE28C1000000_` here) matches no existing fingerprint
  even when the datapoints are identical to a covered unit. Give gangs 2..n the
  device type of endpoint 1 (`SMART_PLUG`), or they come out as `light.*`.
- The quirk libraries are not on the host, and there is no Docker access. Read
  them from GitHub at the versions in Home Assistant's `zha/manifest.json`.

### Testing the frontend

- Playwright drives the real Home Assistant. Browsers live in
  `~/.cache/ms-playwright`; pass `executablePath` so nothing is downloaded, and
  set `LD_LIBRARY_PATH=~/.local/lib/chrome-deps`. That folder exists because the
  Umbrel's root filesystem is rebuilt at boot: the NSS libraries Chrome needs
  disappear with it, and the copy under `~` is what survives.
- `getByText` pierces shadow DOM; `document.body.innerText` does not, so walk
  `shadowRoot` when reading the panel's text.
- Save a storage state once and reuse it — repeated logins hit a 429.
- Home Assistant takes several seconds to paint after `domcontentloaded`. Waits
  under 9 s produce flaky, meaningless failures.
- Clean up anything a test creates: these runs go against the user's live
  installation.
- The device card rebuilds its whole DOM on every state change, so its animations (body
  unfolding, tiles rising, the pop and ring when a key flips) carry a start time and are
  resumed with a negative `animation-delay` (`--e`) on the next render. To try a flip
  without touching a device, hand the card a copy of `hass` with one state changed.
- Some relays (the garage one, product `keyjnuy4s3kre7m7` on `relay_switch_remote`) leave
  dp 1 out of a status reply, so after a restart the switch stayed unknown until someone
  pressed it. dp 1 there is `force: true`: the receive loop alternates `updatedps([1])` with
  `status()`. That is a read, nothing is switched.
- Home Assistant 2026.11 deprecates, for removal in 2027.5 / 2027.8: `CONN_CLASS_LOCAL_PUSH`
  (gone from the config flow), `CONCENTRATION_MICROGRAMS_PER_CUBIC_METER` (now
  `UnitOfDensity.MICROGRAMS_PER_CUBIC_METER`), `DeviceInfo(via_device=…)` (now
  `via_device_id`, the registry id of the parent) and `async_get_device(identifiers=…)` (now
  `async_get_device_by_identifier(identifier, entry_id)`, since identifiers are only unique
  within a config entry). The 2026.11.0 source of `helpers/device_registry.py` lists them in
  `_DEPRECATED_DEVICE_INFO_PARAMETERS`.
- The log line "device product id … is not listed in its config" comes from discovery every
  few minutes. `key5ckdnys3pqgec` is shared by a 1-gang (Varanda) and 2-gang switches, so it
  cannot be listed in one config without breaking the other match; those lines are expected.
- With the account signed in, the add tab lists the account's devices that are not set up
  (`cloud/devices`, no key in the answer) with an Add button. `cloud/add` runs the normal
  config flow on the server, answering each form with its own defaults (`_flow_defaults`),
  so the local key never reaches the browser. If the network search finds no address it
  stops at the `local` step: with an empty host the auto protocol test spends about 18 s
  per protocol version, three minutes in all.
- The account list costs three Tuya calls per device (spec, strategy, report type), about
  23 s for this account, so `Cloud.async_get_devices(max_age)` keeps it two minutes; the
  config flow and the panel share it, Refresh asks with `fresh`, and signing out drops it.
- Every Home Assistant switch goes to Alexa here (`include_domains: switch` in the owner's
  `configuration.yaml`), so a device added from the panel is exposed to voice at once.
- `callWS` rejects in three shapes: an `Error`, a `{code, message}` result error, and, when
  the socket drops (a restart), `{type: "result", success: false, error: {code: 3}}`, which
  `err.message || String(err)` printed as "[object Object]". Use `_errText(err)` for any
  error shown on screen; `_lost(err)` + `_whenBack(fn)` retry once the connection is ready.
- The panel follows `config_entries/subscribe` (this domain, skipping the initial snapshot)
  and `entity_registry_updated` create/remove, debounced 1.5 s, and `_refreshEntries()`
  rereads entries and registry, drops the network report and the account list so they are
  read again, and skips the redraw while an automation, a scene or a name is being edited.
  `connectedCallback` does the same when the panel comes back, since `_boot` only runs once:
  before this a new device needed a page reload to show in the list and in the network tab.
- Names given to each key in Smart Life do not reach Home Assistant: the QR sign-in only
  opens Tuya's whitelisted `/v1.0/m/life/ha/...` paths (others answer 1108 "uri path
  invalid", `/v1.0/devices/{id}/multiple-names` answers 2008), and the device object has no
  name per key (fields checked on the fence relay, 11/2026). Names are typed once here.
- Key kinds (`OUTLET_KINDS`) also come from the key's own name when nobody chose one
  (`words`, pt/en/es), but only for fence, siren and zone. Pump and light are manual only:
  the owner wants a wall key (the pump breaker, "Luz sala") to stay a rocker like the others.
  `keyOwnName` strips the device name and returns "" for an unnamed key, so a device called
  "Interruptor Bomba" does not turn its only key into a pump.
- The device icon comes from what the device is, never from what the house calls it:
  Tuya's `product_name` ("Eletrificador de cerca", "Din Rail Wi-Fi Switch with metering")
  is kept as `CONF_MODEL` when the device YAML has no model (config flow), and entries
  added before 2026.11.68 learn it whenever the account list is fetched
  (`Cloud._keep_product_names`, also updates the registry model). `deviceKind` reads it.
- Tests on this Umbrel (11/2026): `uv` lives in `~/.local/bin` (0.9.x only knows 3.14.0 and
  falls back to a 3.15 alpha; use a recent one) and needs `--python 3.14`. The BLE code pulls
  `homeassistant.components.bluetooth`, so add `--with pycryptodome --with segno==1.6.6`, the
  `bluetooth`, `usb`, `esphome` (aioesphomeapi) and `frontend` manifest requirements.
  Even then flow tests end with "Lingering timer ... BaseHaScanner" teardown errors and
  `test_async_setup_entry_cleans_up_failed_device` (x2) and `test_options_flow_modifies_config`
  fail on main: compare against a stash of main before blaming a change.
- The keys of a device are laid out by `tileGrid` in `outlets.js`, for the panel and the card:
  up to three a row, four in two pairs, never wider than 150 px, a short row in the middle.
  `~/ha-work/tools/pw-tuya-grid.mjs` measures the margins with 1 to 7 keys.
- Copy feedback is Home Assistant's own toast: `_copy` fires `hass-notification` (bubbles,
  composed) with a fixed `id`, so a second copy rewrites the open toast instead of stacking
  one more (`notification-manager` skips the hide when the id matches). The network list
  copies one IP or MAC per tap (`button.copyable`); the "copy every MAC" button is gone.
  Hover colors sit under `@media (hover:hover)`: on a phone a tapped value stayed lit.
- The Bluetooth tab lists every Wi-Fi device, not only radios heard: a device whose radio
  was never heard (the fence energizer and the pump breaker, 11/2026: the Umbrel's only
  adapter is its internal Intel one and hears nothing past -97 dBm) used to be missing, and
  the owner read that as "not added". Never heard = "Not heard", reserve not heard = "Out of
  reach", no ARP MAC yet = address "—"; sub-devices behind a gateway stay out.
- `async_update_entry` on data or options reloads the entry (update listener in
  `__init__`): the 2026.11.68 product-name backfill reloaded every entry once.
- With the devices' internet blocked, the Tuya app on the phone controls them over the
  LAN and competes with Home Assistant for the device's few local sessions (11/2026:
  Varanda and the pump breaker refused HA for seconds while the owner used the app).
  `_attempt_over_transport` now waits 1 s, then 2 s, between tries on a fixed protocol
  (not while rotating in auto mode), and `_send_pending_updates` raises a translated
  `HomeAssistantError` (`exceptions.not_answering`) when neither Wi-Fi nor the Bluetooth
  reserve delivered: before, the command vanished and the key flipped back on its own.
  `test_missing_translations` fails unless every language file has every key of en.json.
- The pickers of both editors hide the key list when a device has a single key named like
  itself (`_keySelect`): the same name twice read as a bug. A single key with another name
  (the air conditioner under the infrared remote) still shows.
- Save in the automation and scene editors takes what is filled in an open picker or
  adder as if Add had been pressed (`pickedClause`, `addedTask`/`takeAddedTask`, the same
  functions the Add buttons use). The owner filled 17:00 and "Cerca → Ligar", pressed Save
  and got "Add at least one thing under When": Add per block is not obvious on a phone.
