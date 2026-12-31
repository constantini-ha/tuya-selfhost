<p align="center">
  <img src="custom_components/tuya_selfhost/brand/icon.svg" width="88" alt="">
</p>

<h1 align="center">Tuya Selfhost</h1>

<p align="center">
  Tus dispositivos Tuya y Smart&nbsp;Life controlados por tu propia red.<br>
  Sin nube, sin cuenta de desarrollador, sin internet para encender una luz.
</p>

<p align="center">
  <a href="https://github.com/constantini-ha/tuya-selfhost/releases"><img src="https://img.shields.io/github/v/release/constantini-ha/tuya-selfhost?style=flat-square&color=41BDF5" alt="versión"></a>
  <img src="https://img.shields.io/badge/Home_Assistant-2026.6+-41BDF5?style=flat-square" alt="Home Assistant 2026.6+">
  <img src="https://img.shields.io/badge/licencia-MIT-green?style=flat-square" alt="MIT">
  <img src="https://img.shields.io/badge/dispositivos-1676-orange?style=flat-square" alt="1676 dispositivos">
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.pt-BR.md">Português</a> · <b>Español</b>
</p>

---

## Qué cambia

```
         NUBE                               LOCAL

  📱 ──▶ ☁️  ──▶ 🏠 💡            📱 ──▶ 🏠 💡

  3 saltos, ~800 ms                 1 salto, ~40 ms
  cae cuando cae internet           sigue funcionando
  el fabricante lo ve todo          nada sale de tu red
```

Una vez configurado, puedes **bloquear el dispositivo en el router** y sigue
respondiendo. La acción `network_report` lista la MAC de cada uno justo para eso.

Y si el Wi-Fi se cae, el dispositivo cuyo módulo también tiene **Bluetooth** sigue
recibiendo la orden por él. La radio se encuentra sola; no hay nada que configurar.

Para elegirlo tú, abre el dispositivo y toca su engranaje: **Wi-Fi - Bluetooth**,
**Wi-Fi** o **Bluetooth**, que corta el Wi-Fi de ese dispositivo.

## Instalación

[![Abrir en Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=constantini-ha&repository=tuya-selfhost&category=integration)

En **Marketplace** (o HACS antes de 2026.11), añade `constantini-ha/tuya-selfhost`
como repositorio personalizado de tipo integración, instala y reinicia.

## Añadir un dispositivo

[![Añadir integración](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tuya_selfhost)

```
  ┌─ asistido por la nube (recomendado) ────────────────────┐
  │  login por QR en la app  →  eliges el dispositivo        │
  │  →  encuentra su IP solo  →  listo                       │
  └──────────────────────────────────────────────────────────┘
  ┌─ manual ────────────────────────────────────────────────┐
  │  tú indicas device id, local key, IP y protocolo         │
  └──────────────────────────────────────────────────────────┘
```

El login por QR solo sirve para obtener la `local_key`; la clave se guarda y la
sesión no. Campo a campo en **[CONFIGURATION.md](CONFIGURATION.md)**, y cómo
encontrar los datos a mano en **[DEVICE_DETAILS.md](DEVICE_DETAILS.md)**.

¿Ya entraste con la cuenta una vez? El engranaje del panel tiene la pestaña
**Añadir dispositivo**, con los dispositivos de la cuenta que aún no están aquí,
cada uno con su botón **Añadir**.

**¿Volviste a emparejar el dispositivo en la app?** Usa **Reconfigurar** en la
entrada en lugar de borrarla: entity ids, historial, área y códigos aprendidos
viajan con ella.

## Dispositivos compatibles

**[DEVICES.md](DEVICES.md) lista las 1676 configuraciones**, por categoría.

| Cómo conecta | Qué cubre |
| --- | --- |
| **Wi-Fi, directo** | El grueso del catálogo: interruptores, enchufes, luces, climatización, ventiladores, cerraduras, sensores, persianas, aspiradoras, termos |
| **Zigbee en el pendrive del propio Home Assistant** | Emparejados y listados desde el panel, junto con el resto. Los botones Zigbee tienen atajos — mira abajo |
| **Zigbee tras una pasarela Tuya** | Subdispositivos alcanzados por el hub, configurados con su `device_cid`. La pasarela mantiene su nube; los subdispositivos no la necesitan |
| **IR y RF por blaster** | Cualquier aparato, copiando su mando original — ver abajo |
| **Bluetooth, como reserva** | Aparatos Wi-Fi cuyo módulo también tiene Bluetooth. Cuando el Wi-Fi no responde, la orden va por el Bluetooth del propio aparato, encontrado solo; nada que configurar. Los aparatos solo Bluetooth aún no son compatibles: mira [tuya_ble](https://github.com/PlusPlus-ua/ha_tuya_ble/) |

¿Falta el tuyo? El log del config flow imprime lo necesario para abrir una
[issue](https://github.com/constantini-ha/tuya-selfhost/issues), y escribir una
configuración nueva es solo un YAML, documentado en
[custom_components/tuya_selfhost/devices/README.md](custom_components/tuya_selfhost/devices/README.md).

## Constructor de mandos IR y RF

Abre **Tuya Selfhost** en la barra lateral. ¿Ninguna integración de protocolo
funciona con tu aire acondicionado? Copia el mando de verdad.

```
  Tuya Selfhost                                   [Añadir al panel]
  ┌────────────┬────────────┬────────────┐
  │  ❄ Frío 22 │  ⏻ Apagar  │     +      │   toque sin código  → aprende
  │  aprendido │  aprendido │            │   toque con código  → prueba
  │  ← → ⟳ ✕   │  ← → ⟳ ✕   │            │   ← →  posición
  └────────────┴────────────┴────────────┘
       cada captura pregunta:  Probar · Conservar · Descartar
```

Funciona con cualquier marca, porque no depende de ningún protocolo — es tu propia
señal, grabada y repetida.

**Aire acondicionado.** Cuando una tecla aprendida está en un protocolo que la
integración sabe leer (por ahora TCL112: TCL, Agratto y otros fabricados por TCL),
el mando se convierte en un aire acondicionado de verdad: temperatura −/+, modo, oscilación de las lamas, turbo,
ventilación y encendido en la página del mando, y una entidad `climate` para paneles,
automatizaciones y voz. Basta una tecla aprendida; todas las demás combinaciones se
escriben a partir de ella. El infrarrojo no responde, así que lo que ves es lo último
que se envió. Receta completa en
**[LEARNED_REMOTES.es.md](LEARNED_REMOTES.es.md)** ·
[en](LEARNED_REMOTES.md) · [pt-BR](LEARNED_REMOTES.pt-BR.md)

## Red

El engranaje de arriba tiene la pestaña **Red**, con una subpestaña por radio.
**Wi-Fi** lista cada dispositivo con su dirección y MAC, listo para bloquear en
el router. **Bluetooth** muestra las radios Tuya que Home Assistant oye ahora,
con su señal — el dispositivo Wi-Fi que también tiene Bluetooth aparece ahí,
porque esa es su reserva cuando el Wi-Fi se cae. **Zigbee** empareja y lista lo
que cuelga de la red Zigbee del propio Home Assistant: el dispositivo que aún se
está configurando al emparejar aparece así, y el que dejó de responder aparece
como callado.

Algunos dispositivos Zigbee de Tuya se emparejan y no muestran ninguna tecla,
porque Home Assistant aún no conoce el modelo. La corrección para ellos viene
aquí dentro y se carga sola, sin nada que instalar ni configurar. Cubierto hoy:
el interruptor de seis teclas Nova Digital SA-6 (`_TZE28C1000000_gxbdnfrh`), que
gana las seis teclas.

## Nombres

En la página del dispositivo, el lápiz junto al título renombra el dispositivo, y
el nombre debajo de una tecla renombra la tecla; el mismo campo está en los ajustes
del dispositivo. El nombre va al registro de Home Assistant, así que los paneles
también lo reciben, y Alexa se entera al momento. Dejar vacío el nombre de la tecla
recupera el original.

## Botones Zigbee

Abre un botón Zigbee y toca **Nuevo atajo**: pulsa el botón como lo vas a usar
(un toque, dos toques o manteniendo), elige las teclas que acciona y si alterna,
enciende o apaga. Se guarda como una automatización normal de Home Assistant, y
**Editar** la reabre en el mismo formulario corto.

## Lámparas

La página de una lámpara, y su tarjeta en el panel, funcionan como la app de Tuya: encender, color,
blanco con su temperatura, brillo, las escenas de la propia lámpara, no molestar y apagar en.

## Panel

**Al panel**, en la página del dispositivo, o **Añadir al panel**, en un mando
montado en el panel, pone su tarjeta en tu panel principal (`custom:tuya-selfhost-device-card`,
`custom:tuya-selfhost-remote-card`). Una tarjeta que ya está no se añade otra vez.

## Escenas

El botón **Escenas**, arriba en el panel, abre su pantalla: un toque hace varias cosas a la vez, como el
Tap-to-Run de la app Smart Life. Elige un nombre y un icono, añade los pasos
— un dispositivo que encender o apagar, una tecla de mando aprendida que
pulsar, una espera — y guarda. La escena es un script normal de Home Assistant
cuyo id empieza por `tuya_scene_`, así que también sirve en paneles y
automatizaciones.

Al guardar, la escena llega a Alexa al momento cuando la skill self-hosted
informa del estado: di "Alexa, enciende" y el nombre de la escena. El filtro
de `alexa:` debe dejarla pasar, con `script.tuya_scene_*` en
`include_entity_globs`; el bloque generado ya trae esa línea.

## Automatizaciones

La escena se ejecuta cuando la tocas. La automatización funciona sola: debajo de
las escenas, **Nueva automatización** pide un **Cuando** (un dispositivo se
enciende o se apaga, o una hora), un **Si** opcional (un dispositivo está
encendido o apagado, o solo entre dos horas) y un **Entonces** (los mismos pasos
de una escena). "Cuando la tecla 5 se encienda, enciende la lámpara" es una
automatización; apagarla de nuevo es otra. Cada una es una automatización normal
de Home Assistant cuyo id empieza por `tuya_auto_`, así que sigue funcionando con
el panel cerrado y se puede pausar desde la lista.

## Alexa

La pestaña **Alexa** del engranaje muestra cómo llega Alexa a tu casa: la dirección
que debe llamar la Lambda de la skill, la vinculación de la cuenta y si los avisos
de cambios llegan a la app de Alexa. Las teclas aprendidas, las escenas y los
nombres nuevos llegan a Alexa en cuanto se guardan. En **Configurar desde cero**
genera el bloque `alexa:` completo a partir de tus entidades. La guía cubre la skill self-hosted sin Nabu Casa y
la trampa del informe proactivo, que es lo que hace que la app de Alexa siga el
estado de verdad: **[ALEXA.es.md](ALEXA.es.md)** · [en](ALEXA.md) ·
[pt-BR](ALEXA.pt-BR.md)

## Cuando algo falla

Errores 901, 905 y 914, dispositivos que desaparecen de la red, cerraduras,
pasarelas y blasters: **[TROUBLESHOOTING.md](TROUBLESHOOTING.md)**.

## Acciones

| Acción | Qué hace |
| --- | --- |
| `tuya_selfhost.network_report` | Lista IP y MAC de cada dispositivo y cuáles se pueden bloquear de internet |
| `tuya_selfhost.alexa_config` | Genera el bloque `alexa:` completo a partir de tus entidades |
| `tuya_selfhost.alexa_announce` | Entrega a Alexa todas las teclas aprendidas y las escenas del panel, sin esperar un descubrimiento |
| `tuya_selfhost.send_learned_ir_command` | Envía un código aprendido por un emisor infrarrojo |

## Contribuir

Issues y pull requests son bienvenidos. Una configuración de dispositivo nuevo es
la contribución más útil: un YAML en `custom_components/tuya_selfhost/devices/` y
una prueba.

## Licencia

[MIT](LICENSE.md).
