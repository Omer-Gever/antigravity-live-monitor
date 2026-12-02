# Antigravity Live Monitor

A zero-token, zero-dependency local web dashboard for monitoring **Google Antigravity** conversations, Swarm workers, subagents, token usage, context growth, and multi-account quota windows in real time.

> **UI Language Note:** The dashboard interface is currently in **Turkish** (`index.html`). All backend logic, APIs, and cross-platform launchers work out of the box on **Windows, macOS, and Linux**.

---

## Features

- **Zero Token Consumption:** Never calls any LLM API. Reads only local `~/.gemini/antigravity/brain/<id>/.system_generated/logs/transcript.jsonl` files via incremental byte-offset tailing (and optionally the local Antigravity `ConversationService` when `ANTIGRAVITY_LS_ADDRESS` & `ANTIGRAVITY_CSRF_TOKEN` are set).
- **Zero External Dependencies:** Backend (`server.py`) uses only the **Python 3 standard library** (`pip install` is not required). Frontend (`index.html`) is a single offline-ready HTML file.
- **Live Conversation, Swarm & Subagent Tree:**
  - Detects active states (`Düşünüyor…`, `Araç çalışıyor…`, `ALT AJAN (N)`).
  - Groups Swarm workers and subagents under their parent conversation with cumulative token stats (`Σ`) and expandable per-agent breakdown rows.
  - Slide-over detail drawer with turn-by-turn token usage and context sparklines.
- **4-Account Quota Management:**
  - Track 5-hour and 7-day rolling windows across up to 4 Google accounts.
  - One-click account switching (`Aktif Yap`), inline renaming (`✎`), and quick window resets.
  - All personal account settings and observations are stored locally in `accounts.json` (git-ignored, auto-created on first run).
- **Adaptive Quota Learning Engine:**
  - Record remaining `%` observations whenever you check your quota in Antigravity.
  - Automatically fits token weights (input / cache / output) and estimates 100% limits from reset-aware delta pairs.
- **Localhost Only:** Binds to `127.0.0.1` by default — nothing leaves your machine.

---

## Requirements

- **Python 3.10+**
- **Google Antigravity** installed locally (so `~/.gemini/antigravity/brain/` exists)

---

## Quick Start

```bash
git clone https://github.com/Omer-Gever/antigravity-live-monitor.git
cd antigravity-live-monitor
```

### Windows
Double-click `start.bat` (starts the server in the background and opens `http://127.0.0.1:8765`).
To stop the server, double-click `stop.bat`.

### macOS / Linux
```bash
chmod +x start.sh stop.sh
./start.sh
```
To stop the server:
```bash
./stop.sh
```

### Manual Run (Any OS)
```bash
python3 server.py --port 8765
```
Then open [http://127.0.0.1:8765](http://127.0.0.1:8765) in your browser.

---

## Project Structure

| File | Description |
| --- | --- |
| `server.py` | Python 3 stdlib HTTP + SSE (`/api/events`) server, incremental `transcript.jsonl` reader, multi-account tracker & quota learning engine |
| `index.html` | Single-file dark-themed live web UI |
| `start.bat` / `stop.bat` | Windows background launcher and stopper |
| `start.sh` / `stop.sh` | macOS / Linux background launcher and stopper |
| `accounts.json` | Auto-generated on first run (ignored by Git) to store your local account profiles and quota observations |
| `AGENTS.md` | Architecture notes and project guidelines (Turkish) |

---

## Türkçe Özet

**Antigravity Live Monitor**, Antigravity üzerinde çalışan tüm sohbetleri, Swarm işçilerini, alt ajanları ve **4 farklı Google hesabının 5 saatlik / 7 günlük kota durumunu** sıfır token tüketimiyle canlı izleyen yerel web panelidir.

- **Kurulum:** `pip install` gerekmez; yalnızca Python 3 yeterlidir.
- **Çalıştırma (Windows):** `start.bat` dosyasına çift tıklayın (durdurmak için `stop.bat`).
- **Çalıştırma (macOS/Linux):** `./start.sh` veya `python3 server.py --port 8765`.
- **Tarayıcı Adresi:** [http://127.0.0.1:8765](http://127.0.0.1:8765)
- **Gizlilik:** Tüm veriler yalnızca kendi bilgisayarınızda okunur; `accounts.json` ilk çalıştırmada otomatik oluşturulur ve dışarıya hiçbir veri gönderilmez.

---

## License

MIT License — see [LICENSE](LICENSE).
