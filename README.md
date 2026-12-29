<div align="center">

<img src="brain/web/static/iconos/icono-192.png" width="112" alt="BRAIN logo">

# BRAIN

**A private, local-first AI assistant for your home — chat, pantry, shopping, solar energy and smart lights, running on your own PC. Works out of the box with its own bundled AI, or with Ollama if you already have it.**

[![Version](https://img.shields.io/badge/version-2.8.7-5CC8C0?style=for-the-badge)](CHANGELOG.md)
[![License](https://img.shields.io/badge/license-MIT-F6BE55?style=for-the-badge)](LICENSE)
[![Tests](https://img.shields.io/badge/tests-483%20passed%2C%2012%20skipped-2EA043?style=for-the-badge)](tests)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20Linux-0F1722?style=for-the-badge)](#-one-click-install-on-windows)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Core dependencies](https://img.shields.io/badge/pip%20dependencies-0%20core%20%2F%203%20optional-success?style=for-the-badge)](#-requirements--modules)
[![Ollama](https://img.shields.io/badge/LLM-Ollama-000000?style=for-the-badge)](https://ollama.com)

[Install](#-one-click-install-on-windows) · [Features](#-key-features) · [Requirements](#-requirements--modules) · [Docs](#-documentation) · [Español](README.es.md)

</div>

---

## 🖥️ See it running

BRAIN is a real desktop app: its own window, a tray icon, notifications with your own sounds, and a local web UI. Light and dark themes, responsive down to mobile. Phone access is disabled in this version.

<table>
  <tr>
    <td width="50%"><img src="docs/img/interfaz-oscuro.png" alt="BRAIN dark theme: chat, live solar energy, smart-home switches and shopping list"></td>
    <td width="50%"><img src="docs/img/interfaz-claro.png" alt="BRAIN light theme"></td>
  </tr>
  <tr>
    <td align="center"><sub>Dark theme</sub></td>
    <td align="center"><sub>Light theme</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/img/movil-chat.png" width="230" alt="BRAIN on a phone: chat">
  &nbsp;&nbsp;
  <img src="docs/img/movil-casa.png" width="230" alt="BRAIN on a phone: home panel">
</p>

> The screenshots use demo data against a fake Home Assistant and a stub Ollama, so they show the real UI without exposing anyone's house. The interface text is in Spanish for now.

---

## ✨ Key features

### 🪶 Ultralight core — practically zero pip dependencies
- Pure Python 3.9+ standard library: `http.server`, `sqlite3`, `threading`, `zipfile`. Nothing to `pip install` for the core.
- The one exception is the desktop window itself: [`pywebview`](https://pywebview.flowrl.com/), so BRAIN shows up in its own native window instead of launching Edge or Chrome. `INSTALAR.bat` installs it automatically; if it's ever missing, BRAIN still works, it just opens your default browser instead.
- Modular by design: drop a file in `brain/modules/` or `brain/tools/builtin/` and it is discovered automatically.
- Data stays on your disk: SQLite for time series, plain JSON you can open in Notepad for everything else. Atomic writes, daily ZIP backups (last 5 kept), one-sentence restore.

### 🧠 Local AI, bundled — no separate install needed
- **Works out of the box**: BRAIN ships with its own small, bundled AI engine (built on [llama.cpp](https://github.com/ggml-org/llama.cpp)); no Ollama required.
- **Already have Ollama?** BRAIN detects it automatically and prefers it — larger, better models if your PC can run them. You can force either one with `BRAIN_AI_ENGINE` (`auto`, `ollama` or `local`).
- **Hardware-aware model choice**: measures your RAM, NVIDIA VRAM and disk, then recommends one of three tiers for the bundled engine — slow-but-complete (~7B), in-between (~3.8B, Phi-4-mini), or fast-but-weaker (~1.5B) — with a one-line explanation of why; same idea for Ollama's larger catalog.
- **Automatic GPU acceleration on Windows**: if you have an NVIDIA card with enough VRAM for the chosen model, the bundled engine downloads llama.cpp's CUDA build and offloads the whole model to it; otherwise (no NVIDIA card, not enough VRAM, Linux/macOS, or the GPU build failing for any reason) it falls back to the plain CPU build automatically.
- Native **tool calling** (105 tools) with a JSON-in-text fallback for models without it; the model chains several tools in one answer. The bundled engine always uses the JSON-in-text path, for reliability across arbitrary model files.
- Only the tools relevant to the topic are sent on each turn, so a 16k context does not drown in schemas.
- **Parallel conversations** (e.g. one just for recipes), vision model support with Ollama (read a scale screenshot and store the numbers), local BM25 search over your own manuals and notes.

### 🏠 Smart home via Home Assistant — or directly for Tuya/Smart Life
- Lights, switches, fans, blinds, climate and scenes, with on/off switches in the panel.
- **Safety by design**: locks, garage doors, alarms and doors are never controllable.
- Natural-language automations: *"when the panels pass 3 kW, notify me"*, *"every night at 23:30 turn off the lights"*.
- BRAIN only talks to Home Assistant, not to each brand directly — Home Assistant's own auto-discovery is what finds devices on your network (Philips Hue, Tuya/Smart Life, Shelly, Chromecast, Sonos, Zigbee/Z-Wave and many more), the same way a voice assistant like Alexa would; whatever you expose there shows up in BRAIN with no separate setup.
- **No Home Assistant? For Tuya/Smart Life plugs and bulbs specifically**, BRAIN can link your Tuya/Smart Life **app account** directly (Settings → scan a QR code with your phone, no developer project, no Access ID/Secret) and then controls them straight over the local network, with no cloud in the loop afterwards. Tuya-local devices show up in the same panel and commands as Home Assistant ones, side by side.

### ☀️ Real-time solar energy
- Auto-detects your inverter and meter sensors: production, house consumption, grid import/export, battery.
- History in SQLite and an optimizer that tells you which hours have spare solar for the washing machine or dishwasher.

### 🥫 Pantry, recipes & shopping
- Paste a messy list (`Milk, 2 units` / `2 x eggs`) and it is parsed into your pantry, fridge or freezer.
- *"We ran out of rice"* → it lands on the shopping list. Recipes consider your pantry **plus** household basics (oil, salt, flour, water…); missing ingredients go to the shopping list in one step.

### 🔔 Real desktop app
- Own native window (via `pywebview` — no Edge, no Chrome, no browser profile or tabs), tray icon, starts with Windows, single instance.
- Native Windows toasts with **your own sounds** (`.wav`, `.mp3`, `.ogg`, uploaded from Settings), per-type sounds and a do-not-disturb window.
- Daily summary, reminders, calendar alerts and automation alerts that keep sounding when the window is closed.

### 🔒 Local access
- BRAIN currently listens on this PC only. Phone and remote access are not enabled in this version.

---

## 📋 Requirements & modules

**Python standard library only** means there is nothing to install for the rows marked ✅. The rows marked 🔌 need an optional service or program; BRAIN keeps working without them and tells you what is missing.

| Capability | Needs | Works with Python stdlib only? |
| --- | :---: | :---: |
| Web UI, desktop window logic, tray, installer scripts | Python 3.9+ | ✅ |
| Pantry · shopping list · calendar · memory · weight tracking | Python 3.9+ | ✅ (use the 105 tools from the console or the UI panels) |
| Backups & restore, SQLite storage, scheduler, reminders, sound notifications | Python 3.9+ | ✅ |
| Document search (BM25 over your `.txt`/`.md`/`.json`) | Python 3.9+ | ✅ |
| **Natural-language chat, recipes, tool calling, automations by voice/text** | 🔌 [Ollama](https://ollama.com) + one model | ❌ |
| Reading a scale screenshot | 🔌 Ollama + a vision-capable model | ❌ |
| **Smart home, solar energy and sensor alerts via Home Assistant** | 🔌 [Home Assistant](https://www.home-assistant.io) (URL + long-lived token) | ❌ |
| **Tuya/Smart Life plugs and bulbs, directly, without Home Assistant** | 🔌 `tinytuya` + `pyqrcode` (installed from `requirements.txt`) + your Tuya/Smart Life app account | ❌ |
| **Microphone (speech to text)** | 🔌 [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper) (+ `numpy`), installed on demand from the UI; local, model downloaded once | ❌ |
| Own native app window | 🔌 `pywebview` (installed automatically by `INSTALAR.bat`); falls back to your default browser if missing | ❌ |

**First thing to try (no Home Assistant, no microphone needed):** install, open BRAIN and say
*"Add 6 eggs and 2 litres of milk to the pantry"* → *"What can I cook with what I have?"* → *"Remind me in 20 minutes to take the chicken out"*.
Then connect Home Assistant (`CONFIGURAR_DOMOTICA.bat`) or the microphone when you want them.

Hardware: any PC that can run a 4B model works (8 GB RAM); a 12 GB+ NVIDIA GPU unlocks the 12B–27B models.

---

## 🚀 One-click install on Windows

No terminal, no `pip`, no config files.

**Release status:** the [v2.7.1 release](https://github.com/CafeConFenix/BRAIN/releases) will appear after its GitHub Actions workflow passes the Windows test suite and builds the installer. If you prefer to install from source, download the repository ZIP, extract it and run `INSTALAR.bat`.

1. **Download** the repo as ZIP and extract it (don't run from inside the ZIP).
2. **Double-click `INSTALAR.bat`.** It installs Python, measures your PC, downloads the best AI model that fits and creates the **BRAIN** icon on your desktop and Start menu (with the logo), set to start with Windows. If you already have Ollama it is used as before; if not, nothing else needs installing — BRAIN downloads and uses its own bundled AI engine instead.
3. **Double-click the BRAIN icon.** Done.

Prefer a wizard installer? Double-click **`CREAR_SETUP.bat`** once: it builds a single **`instalbrain (version).exe`** (with Inno Setup) you can copy to any PC. Python is bundled, there is no console window, it installs to `%LOCALAPPDATA%\BRAIN`, keeps your data on updates and registers an uninstaller under *Settings → Apps*.

| File | What it does |
| --- | --- |
| `INSTALAR.bat` | One-time setup: Python, AI engine (Ollama if present, bundled otherwise), model, shortcuts, autostart |
| `CREAR_SETUP.bat` | Builds a shareable `instalbrain (version).exe` wizard |
| `INICIAR.bat` | Starts BRAIN as a desktop app (own window + tray icon) |
| `INICIAR_NAVEGADOR.bat` | Starts BRAIN in your browser instead |
| `INICIAR_CONSOLA.bat` | Chat in a terminal window |
| `CERRAR_BRAIN.bat` | Fully quits BRAIN (also: tray icon → *Quit*, or Settings → *Close BRAIN*) |
| `MEJORAR_IA.bat` | Re-measures your PC and picks a better model |
| `CONFIGURAR_DOMOTICA.bat` | Connects Home Assistant ([guide](SMART_HOME_GUIDE.md)) |
| `CONFIGURAR_ENERGIA.bat` | Picks the inverter sensors for live energy |
| `DIAGNOSTICO.bat` | Shows what is installed and what is failing |

---

## 🐧 Install on Linux / macOS

BRAIN's core has zero pip dependencies, so it runs the same way on Linux and macOS as on Windows — just without the desktop window, tray icon and the one-click `.bat` installer, which are Windows-only conveniences.

### Option A — directly with Python

```bash
# 1. Install Ollama and pull a model (skip if you already have one)
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:4b          # a good fit for 8 GB of RAM; see the table above for bigger models

# 2. Run BRAIN
python3 main.py --web --no-browser
```

Then open `http://127.0.0.1:8765` yourself (there is no tray icon to tell you it's ready). Other useful flags: `--console` (chat in the terminal, no web UI at all), `--diagnose` (show what's installed and what's missing), `--upgrade-model` (re-measure your machine and pick a better model).

To keep BRAIN running after you close the terminal, use a terminal multiplexer (`tmux`, `screen`) or set it up as a `systemd` user service.

### Option B — Docker / Docker Compose (recommended if you don't already have Ollama)

This starts both Ollama and BRAIN, each in its own container, already wired together:

```bash
git clone https://github.com/CafeConFenix/BRAIN.git
cd BRAIN
docker compose up -d
```

Then:

```bash
# Pull a model the first time (only needed once; it's kept in the ollama_data volume)
docker compose exec ollama ollama pull qwen3:4b
```

Open `http://localhost:8765` — that's it. `docker compose logs -f brain` shows what BRAIN is doing, `docker compose down` stops it (your data and models stay in their volumes), and `docker compose up -d --build` rebuilds after you pull an update.

What the compose file does, in plain terms:
- **`ollama`**: runs Ollama itself, with its models stored in the `ollama_data` volume so they survive container rebuilds. If you have an NVIDIA GPU, uncomment the `deploy:` block in `docker-compose.yml` (needs the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) installed on the host) so it runs on the GPU instead of the CPU.
- **`brain`**: builds BRAIN's image from the included `Dockerfile` and talks to the `ollama` container over Docker's internal network (`BRAIN_OLLAMA_URL=http://ollama:11434`) — no setup needed on your part. Its own data (pantry, chat history, backups…) lives in the `brain_data` volume, and port `8765` is published to your machine so you can open it from a browser.

Home Assistant works the same way as on Windows: open the web UI's Settings panel and connect it there, no extra container needed.

**What doesn't apply in a container:** the desktop window, tray icon and Windows notifications (there's no desktop to show them on — you'll use the web UI instead), and the microphone (it would need the host's audio devices passed through, which varies a lot by setup; if you need voice, Option A above is simpler).

---

## 📱 Phone access

Remote access from a phone is not enabled yet. BRAIN's web layout remains responsive; a secure phone connection can be added in a later release.

---

## 🧰 What the assistant can do (105 tools)

| Area | Examples |
| --- | --- |
| 🥫 Pantry (8) | `add_many_to_inventory`, `ran_out`, `search_inventory` |
| 🛒 Shopping (6) | `add_to_shopping`, `add_recipe_missing_to_shopping`, `mark_bought` |
| 🍳 Recipes (5) | `available_ingredients`, `list_staples`, `add_staple` |
| 💡 Smart home (8) | `turn_on`, `turn_off`, `adjust_light`, `activate_scene`, `list_devices` |
| ⚡ Energy (4) | `show_energy_now`, `show_energy_tip`, `show_solar_production` |
| 🔔 Alerts (9) | `create_reminder`, `assign_sound`, `configure_notices` |
| ⚙️ Automations (5) | `create_automation`, `run_automation` |
| 🩺 Health (5) | `save_weight`, `show_body_measurements` (scale screenshots) |
| 🔧 Appliances (4) | `add_appliance`, `query_appliance` (diagnose with your manuals) |
| 📅 Calendar · 🧠 Memory · 📄 Documents · 🗂️ System · 📊 Summary | agenda, long-term memory, BM25 manual search, backups, daily summary |

Tool names are Spanish identifiers (the project's UI language); they are plain Python functions registered with an `@tool` decorator.

---

## 🧩 Architecture

```text
BRAIN/
├── main.py                     # --desktop | --web | --console | ...
├── brain/
│   ├── core/                   # Brain, config, SQLite (database.py), scheduler, notifier, hardware
│   ├── ai/                     # Ollama client, tool-calling loop, vision, tool filtering
│   ├── modules/                # pantry, shopping, energy, domotics, alerts, backups, documents...
│   ├── tools/builtin/          # the 105 tools exposed to the model
│   ├── integrations/           # Home Assistant REST client, Tuya/Smart Life local client
│   ├── voice/                  # conversations + local Whisper (windowed-sinc resampling)
│   ├── web/                    # local http.server UI and PWA
│   └── escritorio/             # app window, tray icon, autostart, single instance
├── instalador/                 # Inno Setup wizard script and its builder
├── scripts/instalar.ps1        # Python + Ollama + model setup
├── tests/                      # 495 tests executed (483 passed, 12 skipped), no Ollama or Home Assistant needed
└── datos/                      # your data (never committed): SQLite, JSON, sounds, backups
```

A change in one module never requires touching another. Tests use a stub Ollama and a stub Home Assistant, so the suite runs anywhere:

```bash
python -m unittest discover -s tests -t .
```

---

## ⚙️ Configuration

All optional, via environment variables:

| Variable | Purpose | Default |
| --- | --- | --- |
| `BRAIN_MODEL` | Force a specific model (e.g. `qwen3:8b`, or a bundled-engine key like `phi-4-mini`) | best installed |
| `BRAIN_DATA` | Data folder | `datos/` |
| `BRAIN_AI_ENGINE` | Which AI to use: `auto` (Ollama if already running, else the bundled engine), `ollama` or `local` | `auto` |
| `BRAIN_OLLAMA_URL` | Ollama address (`OLLAMA_HOST` also works) | `http://127.0.0.1:11434` |
| `BRAIN_HA_URL` / `BRAIN_HA_TOKEN` | Home Assistant (alternative to the setup script) | stored in `datos/domotica/` |
| `BRAIN_CONTEXT` | Context window in tokens | `16384` |
| `BRAIN_PORT` | Web UI port | `8765` |
| `BRAIN_VOICE_MODEL` | Whisper size (`base`, `small`, `medium`) | by RAM |
| `BRAIN_THINK` | `1` enables Qwen 3 thinking mode | off |
| `BRAIN_POLL_SECONDS` / `BRAIN_SCHEDULER` | Home Assistant polling interval / disable the scheduler | 120 / on |

---

## 🔒 Privacy & honesty

- BRAIN and its AI run locally, with no telemetry. If you connect Home Assistant, device status and commands go through it; model inference and other BRAIN data remain on your PC.
- BRAIN never operates locks, garage doors or alarms, whatever the model says.
- **Tested vs. unverified:** the latest CI run executed 523 tests: 511 passed and 12 were skipped. CI passed on Ubuntu and Windows. This automated coverage is not a substitute for a real Windows installer and desktop smoke test. The Windows-only shell pieces — tray icon, toast notifications, the native `pywebview` window, the installer `.exe` build and Whisper on real audio — were written to documented behaviour (Microsoft's for the Windows-only pieces, `pywebview`'s own for the window itself) but could not be exercised on a real Windows machine in CI. The `pywebview` window in particular needs real-world testing on Windows; if it fails to open for any reason, BRAIN falls back to your default browser automatically. The new direct Tuya/Smart Life link (v2.8.0) likewise could not be exercised against a real Tuya account or device — see the v2.8.0 changelog entry's "Known limitations". Bug reports from Windows users are very welcome.

---

## 📚 Documentation

- [`WINDOWS_GUIDE.md`](WINDOWS_GUIDE.md) — step-by-step Windows guide and troubleshooting
- [`SMART_HOME_GUIDE.md`](SMART_HOME_GUIDE.md) — connecting Home Assistant
- [`CHANGELOG.md`](CHANGELOG.md) · [`docs/ROADMAP.md`](docs/ROADMAP.md)
- [`README.es.md`](README.es.md) — the previous Spanish README

## 🗺️ Roadmap

Voice control without a screen · smarter energy automations · multi-room presence · English UI.

## 🤝 Contributing

Issues and PRs welcome. The golden rules: standard library only in the core, every feature ships with tests, and optional services must degrade gracefully.

---

<div align="center"><sub>BRAIN — your data, your hardware, your assistant.</sub></div>
