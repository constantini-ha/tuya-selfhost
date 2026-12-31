<p align="center">
  <img src="custom_components/tuya_selfhost/brand/icon.svg" width="88" alt="">
</p>

<h1 align="center">Tuya Selfhost</h1>

<p align="center">
  Seus aparelhos Tuya e Smart&nbsp;Life controlados pela sua própria rede.<br>
  Sem nuvem, sem conta de desenvolvedor, sem internet para acender uma luz.
</p>

<p align="center">
  <a href="https://github.com/constantini-ha/tuya-selfhost/releases"><img src="https://img.shields.io/github/v/release/constantini-ha/tuya-selfhost?style=flat-square&color=41BDF5" alt="versão"></a>
  <img src="https://img.shields.io/badge/Home_Assistant-2026.6+-41BDF5?style=flat-square" alt="Home Assistant 2026.6+">
  <img src="https://img.shields.io/badge/licença-MIT-green?style=flat-square" alt="MIT">
  <img src="https://img.shields.io/badge/aparelhos-1676-orange?style=flat-square" alt="1676 aparelhos">
</p>

<p align="center">
  <a href="README.md">English</a> · <b>Português</b> · <a href="README.es.md">Español</a>
</p>

---

## O que muda

```
         NUVEM                              LOCAL

  📱 ──▶ ☁️  ──▶ 🏠 💡            📱 ──▶ 🏠 💡

  3 saltos, ~800 ms                 1 salto, ~40 ms
  cai quando a internet cai         continua funcionando
  o fabricante vê tudo              nada sai da sua rede
```

Depois de configurado, você pode **bloquear o aparelho no roteador** e ele continua
respondendo. A ação `network_report` lista o MAC de cada um justamente para isso.

E se o Wi-Fi cair, o aparelho cujo módulo também tem **Bluetooth** continua
recebendo o comando por ele. O rádio é encontrado sozinho; não há nada a configurar.

Para escolher você mesmo, abra o aparelho e toque na engrenagem dele:
**Wi-Fi - Bluetooth**, **Wi-Fi** ou **Bluetooth**, que corta o Wi-Fi daquele aparelho.

## Instalação

[![Abrir no Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=constantini-ha&repository=tuya-selfhost&category=integration)

No **Marketplace** (ou HACS, antes do 2026.11), adicione `constantini-ha/tuya-selfhost`
como repositório personalizado do tipo integração, instale e reinicie.

## Adicionando um aparelho

[![Adicionar integração](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=tuya_selfhost)

```
  ┌─ pela nuvem (recomendado) ──────────────────────────────┐
  │  login por QR no app  →  escolhe o aparelho da lista     │
  │  →  acha o IP sozinho  →  pronto                         │
  └──────────────────────────────────────────────────────────┘
  ┌─ manual ────────────────────────────────────────────────┐
  │  você informa device id, local key, IP e protocolo       │
  └──────────────────────────────────────────────────────────┘
```

O login por QR serve só para buscar a `local_key`; ela fica salva e a sessão não.
Campo a campo em **[CONFIGURATION.md](CONFIGURATION.md)**, e como achar os dados na
mão em **[DEVICE_DETAILS.md](DEVICE_DETAILS.md)**.

Já entrou com a conta uma vez? A engrenagem do painel tem a aba **Adicionar
aparelho**, com os aparelhos da conta que ainda não estão aqui, cada um com o
seu botão **Adicionar**.

**Re-pareou o aparelho no app?** Use **Reconfigurar** na entrada em vez de apagá-la:
entity_ids, histórico, área e códigos aprendidos vão junto.

## Aparelhos suportados

**O [DEVICES.md](DEVICES.md) lista as 1.676 configurações**, por categoria.

| Como conecta | O que cobre |
| --- | --- |
| **Wi-Fi, direto** | O grosso do catálogo: interruptores, tomadas, luzes, climatização, ventiladores, fechaduras, sensores, cortinas, aspiradores, aquecedores |
| **Zigbee no pendrive do próprio Home Assistant** | Pareados e listados pelo painel, junto com o resto. Botões Zigbee ganham atalhos — veja abaixo |
| **Zigbee atrás de um gateway Tuya** | Sub-aparelhos alcançados pelo hub, configurados com o `device_cid`. O gateway mantém a nuvem dele; os sub-aparelhos não precisam |
| **IR e RF por blaster** | Qualquer aparelho, copiando o controle original — veja abaixo |
| **Bluetooth, como reserva** | Aparelhos Wi-Fi cujo módulo também tem Bluetooth. Quando o Wi-Fi não responde, o comando vai pelo Bluetooth do próprio aparelho, encontrado sozinho; nada a configurar. Aparelho só Bluetooth ainda não é suportado: veja o [tuya_ble](https://github.com/PlusPlus-ua/ha_tuya_ble/) |

Não achou o seu? O log do config flow mostra os dados para abrir uma
[issue](https://github.com/constantini-ha/tuya-selfhost/issues), e escrever uma
configuração nova é só um YAML, documentado em
[custom_components/tuya_selfhost/devices/README.md](custom_components/tuya_selfhost/devices/README.md).

## Construtor de controles IR e RF

Abra **Tuya Selfhost** na barra lateral. Nenhuma integração de protocolo funciona
com o seu ar-condicionado? Copie o controle de verdade.

```
  Tuya Selfhost                                   [Adicionar ao painel]
  ┌────────────┬────────────┬────────────┐
  │  ❄ Frio 22 │  ⏻ Desligar│     +      │   toque sem código  → aprende
  │  aprendido │  aprendido │            │   toque com código  → testa
  │  ← → ⟳ ✕   │  ← → ⟳ ✕   │            │   ← →  posição
  └────────────┴────────────┴────────────┘
       cada captura pergunta:  Testar · Manter · Descartar
```

Funciona com qualquer marca, porque não depende de protocolo nenhum — é o seu próprio
sinal, gravado e repetido.

**Ar-condicionado.** Quando uma tecla aprendida está num protocolo que a integração
sabe ler (por enquanto TCL112: TCL, Agratto e outros fabricados pela TCL), o controle
vira um ar-condicionado de verdade: temperatura −/+, modo, ventilação, oscilação das pás, turbo e liga/desliga
na página do controle, e uma entidade `climate` para painéis, automações e voz. Uma
tecla aprendida basta; todas as outras combinações são escritas a partir dela. O
infravermelho não responde de volta, então o que aparece é o último comando enviado. Receita completa em
**[LEARNED_REMOTES.pt-BR.md](LEARNED_REMOTES.pt-BR.md)** ·
[en](LEARNED_REMOTES.md) · [es](LEARNED_REMOTES.es.md)

## Rede

A engrenagem no topo tem a aba **Rede**, com uma sub-aba por rádio. **Wi-Fi**
lista cada aparelho com endereço e MAC, pronto para bloquear no roteador.
**Bluetooth** mostra os rádios Tuya que o Home Assistant está ouvindo agora,
com o sinal — o aparelho de Wi-Fi que também tem Bluetooth aparece ali, porque
essa é a reserva dele quando o Wi-Fi cai. **Zigbee** pareia e lista o que está
na rede Zigbee do próprio Home Assistant: o aparelho que ainda está sendo
configurado no pareamento aparece assim, e o que parou de responder aparece como
calado.

Alguns aparelhos Zigbee da Tuya pareiam e não mostram tecla nenhuma, porque o
Home Assistant ainda não conhece o modelo. A correção para eles vem aqui dentro
e carrega sozinha, sem nada para instalar ou configurar. Coberto hoje: o
interruptor de seis teclas Nova Digital SA-6 (`_TZE28C1000000_gxbdnfrh`), que
ganha as seis teclas.

## Nomes

Na página do aparelho, o lápis ao lado do título renomeia o aparelho, e o nome
embaixo de uma tecla renomeia a tecla; o mesmo campo está nas configurações do
aparelho. O nome vai para o registro do Home Assistant, então os dashboards também
o recebem, e a Alexa fica sabendo na hora. Deixar vazio o nome da tecla traz o
original de volta.

## Botões Zigbee

Abra um botão Zigbee e toque em **Novo atalho**: aperte o botão do jeito que vai
usar (um toque, dois toques ou segurando), escolha as teclas que ele aciona e se
alterna, liga ou desliga. Fica salvo como uma automação comum do Home Assistant, e
**Editar** reabre no mesmo formulário curto.

## Lâmpadas

A página de uma lâmpada, e o card dela no painel, funcionam como no app da Tuya: ligar, cor,
branco com a temperatura, brilho, as cenas da própria lâmpada, não perturbe e desligar em.

## Painel

**Ao painel**, na página do aparelho, ou **Adicionar ao painel**, num controle
montado no painel, põe o card dele no seu painel principal (`custom:tuya-selfhost-device-card`,
`custom:tuya-selfhost-remote-card`). Card que já está lá não é adicionado de novo.

## Cenas

O botão **Cenas**, no topo do painel, abre a tela delas: um toque faz várias coisas de uma vez, como o
Executar do aplicativo Smart Life. Escolha um nome e um ícone, adicione os
passos — um aparelho para ligar ou desligar, uma tecla de controle aprendida
para pressionar, uma espera — e salve. A cena é um script comum do Home
Assistant com id começando em `tuya_scene_`, então também serve em dashboards
e automações.

Ao salvar, a cena vai para a Alexa na hora quando a skill self-hosted reporta
estado: diga "Alexa, ligar" e o nome da cena. O filtro do `alexa:` precisa
deixar passar, com `script.tuya_scene_*` em `include_entity_globs`; o bloco
gerado já traz essa linha.

## Automações

A cena roda quando você toca nela. A automação roda sozinha: embaixo das cenas,
**Nova automação** pede um **Quando** (um aparelho ligar ou desligar, ou um
horário), um **Se** opcional (um aparelho estar ligado ou desligado, ou só entre
dois horários) e um **Então** (os mesmos passos de uma cena). "Quando a tecla 5
ligar, ligue o abajur" é uma automação; desligar de volta é uma segunda. Cada uma
é uma automação comum do Home Assistant com id começando em `tuya_auto_`, então
continua valendo com o painel fechado e pode ser pausada na lista.

## Alexa

A aba **Alexa** da engrenagem mostra como a Alexa chega na sua casa: o endereço que
a Lambda da skill precisa chamar, o vínculo da conta e se os avisos de mudança
chegam ao app da Alexa. Teclas aprendidas, cenas e nomes novos vão para a Alexa
assim que são salvos. Em **Configurar do zero** ela monta o bloco `alexa:` inteiro
a partir das suas entidades. O guia cobre a skill self-hosted sem Nabu Casa e a
pegadinha do relatório proativo, que é o que faz o app da Alexa acompanhar o estado
de verdade: **[ALEXA.pt-BR.md](ALEXA.pt-BR.md)** · [en](ALEXA.md) · [es](ALEXA.es.md)

## Quando algo não funciona

Erros 901, 905 e 914, aparelhos que somem da rede, fechaduras, hubs e blasters:
**[TROUBLESHOOTING.md](TROUBLESHOOTING.md)**.

## Ações

| Ação | O que faz |
| --- | --- |
| `tuya_selfhost.network_report` | Lista IP e MAC de cada aparelho e diz quais dá para bloquear na internet |
| `tuya_selfhost.alexa_config` | Gera o bloco `alexa:` completo a partir das suas entidades |
| `tuya_selfhost.alexa_announce` | Entrega à Alexa todas as teclas aprendidas e as cenas do painel, sem esperar uma descoberta |
| `tuya_selfhost.send_learned_ir_command` | Dispara um código aprendido por um emissor infravermelho |

## Contribuindo

Issues e pull requests são bem-vindos. Configuração de aparelho novo é a
contribuição mais útil: um YAML em `custom_components/tuya_selfhost/devices/` e um
teste.

## Licença

[MIT](LICENSE.md).
