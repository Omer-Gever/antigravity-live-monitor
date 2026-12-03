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
- **4-Account Multi-Tier Quota Management:**
  - Track 5-hour and 7-day rolling windows across up to 4 independent Google accounts.
  - Assign each account its own subscription plan (**Google AI Pro 1×**, **Google AI Ultra 5×**, **Google AI Ultra 20×**, or **Custom**).
  - One-click account switching (`Aktif Yap`), inline renaming (`✎`), inline plan switching, and quick window resets.
  - All personal account settings and observations are stored locally in `accounts.json` (git-ignored, auto-created on first run).
- **Plan-Normalized Adaptive Quota Learning Engine:**
  - Record remaining `%` observations whenever you check your quota in Antigravity — from any account on any tier.
  - Automatically normalizes token deltas by each account's plan multiplier to learn a shared **Google AI Pro (1×)** baseline, fits token weights (input / cache / output), and scales discovered 5h / 7d limits automatically for **Ultra `5×`** and **Ultra `20×`** accounts (leaving `Custom` accounts untouched).
- **Localhost Only:** Binds to `127.0.0.1` by default — nothing leaves your machine.

---

## Subscription Plan Tiers (v1.1)

Each of the 4 account cards can independently be assigned a different Google AI subscription plan. For example, you can run **Account 1 on Pro `1×`**, **Account 2 on Ultra `5×`**, **Account 3 on Ultra `20×`**, and **Account 4 on Custom** — all tracked side by side in the same dashboard.

| Plan | Plan ID | Multiplier | Description |
| --- | --- | --- | --- |
| **Google AI Pro** | `pro` | `1×` | Default baseline tier (`1×`) |
| **Google AI Ultra 5×** | `ultra-5x` | `5×` | Google AI Ultra — 20 TB tier (`5×` Pro limit) |
| **Google AI Ultra 20×** | `ultra-20x` | `20×` | Google AI Ultra — 30 TB tier (`20×` Pro limit) |
| **Custom** | `custom` | Manual | Custom manual 5-hour and 7-day token limits |

### How Plan-Normalized Quota Learning Works
1. Whenever you record a remaining `%` observation on any account, the learning engine divides the observed token usage delta by that account's plan multiplier (`1`, `5`, or `20`).
2. All observations across your accounts contribute to a single, shared **Google AI Pro (`1×`) baseline** estimate (5h & 7d limits + best-fit token metric).
3. When learned limits are applied (automatically or with one click), each non-custom account's 5h and 7d limits are automatically scaled to `Pro baseline × plan multiplier`, while **Custom** accounts keep their manual limits untouched.
4. Switching an account's plan from its card immediately rescales its 5h / 7d limits proportionally to the new tier.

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

## Offline / Reboot Catch-Up & Account-Switch Caveat

- **"Unable to connect (`127.0.0.1:8765`)" after a reboot:** If your browser restores previous tabs when you restart your computer, the `http://127.0.0.1:8765` tab will show an **"Unable to connect"** error. This is completely normal — the local Python server stops when your PC shuts down and does not auto-start by default. **Fix:** simply launch `start.bat` (Windows) or `./start.sh` (macOS / Linux) once again and the dashboard will immediately reconnect.
- **Closing the tab:** `start.bat` / `start.sh` runs `server.py` silently in the background, so closing the browser tab does not stop monitoring until your machine shuts down or you run `stop.bat` / `stop.sh`.
- **Reboots & closed server (retroactive catch-up):** No token data is lost even if the monitor server is not running. Antigravity itself writes every turn's timestamp and token counts to local `transcript.jsonl` files. The next time you launch the dashboard, `server.py` automatically scans the last 7 days of transcripts and reconstructs all conversation totals, 5-hour sessions, and 7-day quota windows retroactively (while preserving your accounts, plans, switches, and observations from `accounts.json`).
- **⚠️ Important Exception — Switching Google Accounts While Closed:** Antigravity's local `transcript.jsonl` logs do **not** record which Google account was signed in. The monitor attributes each turn to whichever account was marked active (`Aktif Yap`) at that turn's timestamp:
  - If you stay on the **same account** while the monitor is closed, everything catches up accurately when you reopen it.
  - If you **switch to a different Google account** without clicking **`Aktif Yap`** in the dashboard at the time of the switch, any usage during that gap will be attributed to the previously active account. Click **`Aktif Yap`** when switching accounts (or use remaining `%` calibration afterward to adjust).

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

- **Çok Katmanlı Abonelik Planları (v1.1):** Her hesap kartı bağımsız olarak **Google AI Pro (`1×`)**, **Google AI Ultra `5×` (20 TB)**, **Google AI Ultra `20×` (30 TB)** veya **Özel Limit** seçebilir; öğrenen kota motoru tüm gözlemleri Pro (`1×`) temeline normalize ederek diğer planların limitlerini otomatik ölçekler.
- **Kurulum:** `pip install` gerekmez; yalnızca Python 3 yeterlidir.
- **Çalıştırma (Windows):** `start.bat` dosyasına çift tıklayın (durdurmak için `stop.bat`).
- **Çalıştırma (macOS/Linux):** `./start.sh` veya `python3 server.py --port 8765`.
- **Tarayıcı Adresi:** [http://127.0.0.1:8765](http://127.0.0.1:8765)
- **Bilgisayar Açılınca "Unable to connect (127.0.0.1:8765)" Hatası:** Bilgisayarı kapatıp açtığınızda tarayıcınız eski sekmeleri geri yüklüyorsa `127.0.0.1:8765` sekmesinde bağlantı hatası görmeniz tamamen normaldir; çünkü yerel sunucu bilgisayar kapanınca durur ve varsayılan olarak otomatik başlamaz. **Çözüm:** Yalnızca `start.bat` (macOS/Linux için `./start.sh`) dosyasını bir kez daha açmanız yeterlidir.
- **Kapalıyken Takip & Hesap Geçişi İstisnası:** Panel veya sunucu kapalıyken (ör. bilgisayar yeniden başlatıldığında) hiçbir token verisi kaybolmaz; Antigravity logları diske yazmaya devam ettiği için paneli tekrar açtığınızda son 7 günün verileri geriye dönük otomatik toparlanır. **⚠️ Tek istisna:** Antigravity yerel loglarında hangi Google hesabının aktif olduğu tutulmadığından, kapalıyken başka bir Google hesabına geçip panelden **`Aktif Yap`** demezseniz aradaki kullanımlar önceki aktif hesaba yazılır. Aynı hesapta kaldığınız sürece sorun oluşmaz; hesap değiştirirken **`Aktif Yap`** demeniz (veya sonradan kalan `%` kalibrasyonu yapmanız) yeterlidir.
- **Gizlilik:** Tüm veriler yalnızca kendi bilgisayarınızda okunur; `accounts.json` ilk çalıştırmada otomatik oluşturulur ve dışarıya hiçbir veri gönderilmez.

---

## License

MIT License — see [LICENSE](LICENSE).
