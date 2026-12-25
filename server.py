#!/usr/bin/env python3
"""
Token Monitor — Zero-Token Chat & Token Tracker Backend.

Reads:
  1. Local Antigravity ConversationService (HTTP+JSON) when ANTIGRAVITY_LS_ADDRESS
     and ANTIGRAVITY_CSRF_TOKEN are present.
  2. Local transcript.jsonl files under ~/.gemini/antigravity/brain/<id>/
     using incremental byte-offset tailing (zero re-parsing of unchanged files).
  3. Codex session files and Claude Code project transcripts on local disk.

Claude v3 Phase 2 JSON contract (W expands to 5h and 7d, timestamps are Unix
seconds except ISO strings timestamp, startedAt, updatedAt and resetsWIso).
ClaudeTranscriptState.update deduplicates content blocks, is_running and
to_summary_dict report lifecycle and totals. ClaudeMonitor.set_projects_dir
rebinds the index, get_snapshot groups sessions and get_conversation_detail
expands one session. MonitorEngine persists Claude data under claudeAccounts,
claudeActiveAccountId, claudeSwitches [{at, accountId}] and claudeObservations.

GET /api/snapshot -> claude {available, projectsDir, sessionsCount, status,
activeAccountId, accounts[], plans[], warnThresholdPct, belowThreshold, quotaStatus,
quotaMode, localProfile, models[], summary, conversations[]}.
Plan {id, label, shortLabel, multiplier, defaultLimitW, defaultBudgetUsdW}.
Limits use Opus input equivalents. Each turn contributes round(costUsd * 250000).
localProfile may contain organizationType, seatTier, billingType, userRateLimitTier,
organizationRateLimitTier, accountUuid and organizationUuid.
Account {id, name, plan, accountUuid, organizationUuid, warnThresholdPct, limitW,
active, isActive, planType, planLabel, hasTelemetry, observations[], lastObservationW,
tokensW, netTokensW, weightedTokensW, costUsdW, learnedLimitW (nullable),
effectiveLimitW, budgetUsdW, isCalibrated, usedWPct, remainingWPct, resetsWAt, resetsWIso,
resetWExpired, quotaSourceW, belowThresholdW, belowThreshold, minRemainingPct,
quotaStatus: ok|warning|critical, quotaMode: exact|calibrated|budget|uncalibrated}.
quotaSourceW uses the same modes. providers.items.claude.quotaSummary also includes
weightedTokensW, costUsdW and isCalibrated for the active account.
Model {model, sessions, turns, inputTokens, cacheCreationTokens, cacheCreation1hTokens,
cacheCreation5mTokens, cacheReadTokens, outputTokens, thinkingTokens, totalTokens,
weightedTokens, costUsd}. Model usage omits model and
sessions. Totals use these same numeric fields plus cachedInputTokens, promptTokens
and cacheHitPct. Summary adds totalTracked, totalParents, totalSubagents,
totalSessions, runningCount, idleCount and contextTokens to totals.
Session adds id, provider, title, slug, cwd, projectName, cliVersion, gitBranch,
entrypoint, permissionMode, model, effort, advisorModel, accountId, accountUuid,
organizationUuid, status, isRunning, lastTaskEvent, startedAt, startedEpoch,
updatedAt, updatedEpoch, contextUsed, contextWindow, contextPct, peakContextUsed,
peakContextPct, promptCount, turnCount,
isSubagent, parentSessionId, agentId, sidechainTurns and sidechainTokens to totals.
Roots add subagents[], effectiveUpdatedEpoch and cumulative (totals plus contextUsed,
contextWindow, contextPct, peakContextUsed, peakContextPct, promptCount, subagentCount
and runningSubagents). Context and prompt count always describe the parent alone. Matched sessions
add crossLink. Cross runs add claudeAccountId, claudeAccountName, claudeCount,
claudeSessionIds[], claudeSessions[], providersInvolved[], externalSharePct and
raw/net/weighted Claude tokens and shares. Workers also include claudeSessions[].

Cross runs are provider agnostic: PROVIDER_REGISTRY holds one ProviderCrossSpec per
provider and build_cross_runs links any caller to any other provider's sessions.
providerMeta {<id>: {id, displayName, shortCode, color}}.
crossRuns[] {callerProvider, callerId, callerTitle, calleeProviders[], providersInvolved[],
directionCode, directionLabel, maxDepth, edges[], tree, providerTokens, netProviderTokens,
weightedProviderTokens, providerShares, netProviderShares, weightedProviderShares,
calleeSharePct, netCalleeSharePct, weightedCalleeSharePct, providerCounts,
providerAccounts, providerSessions} plus the per-provider antigravity*/codex*/claude* fields.
Edge {callerProvider, callerId, callerTitle, callerMemberId, callerRole, calleeProvider,
calleeId, calleeTitle, directionCode, directionLabel, confidence, matchSignal, deltaSeconds,
depth}. matchSignal: stdout_id | session_arg | task_log (100), log_id (95), scratch_log (92),
cwd+prompt, cwd, prompt. A conversation has crossRun when it launched a session and
crossLink when it was launched. crossSummary adds the provider maps and directions[].
GET /api/claude/conversation/<id> -> session with subagents[], cumulative,
modelUsage keyed by model, turns[] and history[] (same response records).
Turn {turn, messageId, epoch, timestamp, accountId, model, effort, advisorModel,
promptPreview, replyPreview, tools[], stopReason, thinkingDurationMs, isSidechain,
agentId, inputTokens, cacheCreationTokens, cacheReadTokens, cachedInputTokens,
promptTokens, outputTokens, thinkingTokens, totalTokens, cacheHitPct, contextUsed,
contextWindow, contextPct, cacheCreation1hTokens, cacheCreation5mTokens, speed,
promptCacheRequested, webSearchRequests, weightedTokens, costUsd}. Only unpriced
models use the remaining checkpoint cost apportioned by raw token count.
GET /api/accounts/switch/context?before=&short=1 -> {rev, baseAt, first, starts[{at, gap, turns, accountIds}],
more, recent[], accounts[], activeAccountId, canUndo}. Antigravity only, like the next three.
rev names the switch history that was shown. A changed history answers code "stale".
GET /api/accounts/switch/preview?accountId=&from=&to=&rev= -> {movedTurns, moved[], dropped[],
resets[], readings[], activeAccountId} without changing anything.
POST /api/accounts/switch/correct {accountId, from, to?, rev, confirmDrops?, moveResets?} and
POST /api/accounts/switch/undo {rev} return {ok, activeAccountId, rev, baseAt, movedTurns, canUndo} or {ok:false, code, error}.
The snapshot carries accountSwitch {accountId, at, accountCount, canUndo, fixedTurns}.
POST /api/claude/accounts/{add,rename,update,limits} accepts accountId (except add)
and optional name, plan, limit5h, limit7d, warnThresholdPct, accountUuid, organizationUuid.
activate|switch|delete takes {accountId}, reorder takes {accountIds: [id,...]}.
observe takes {accountId, window, remainingPct, resetsAt?, resetInMinutes?, isReset?, note?}.
isReset defaults remainingPct to 100 when omitted. Absolute resetsAt takes precedence.
Returns {ok, id, observation} with id, at, isReset, resetsAt, tokensAtObs,
weightedTokensAtObs and costUsdAtObs. Remove with {action:"delete",
id} or POST /api/claude/observations/delete {id}. Other POST results include ok
plus account and accountId for edits, activeAccountId for activation, accountIds
and changed for reorder, or deletedId (and activeAccountId for account deletion).
POST errors return {ok:false,error}. Missing conversations return 404 {error}.
MonitorEngine handlers are add_claude_account, rename_claude_account (also update),
update_claude_limits, activate_claude_account (also switch), delete_claude_account,
reorder_claude_accounts, observe_claude_quota and get_claude_conversation_detail.

Consumes 0 LLM tokens. Uses only Python 3 standard library.
"""

from __future__ import annotations

import argparse
import copy
from contextlib import contextmanager
import hashlib
import json
import math
import os
import posixpath
import re
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from bisect import bisect_left, bisect_right
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, NamedTuple
from urllib.parse import parse_qs, unquote, urlparse
from xml.sax.saxutils import escape as _xml_escape

APP_DIR = Path(__file__).resolve().parent
DEFAULT_BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
DEFAULT_CODEX_DIR = Path.home() / ".codex" / "sessions"
DEFAULT_CLAUDE_DIR = Path.home() / ".claude" / "projects"
ACCOUNTS_FILE = APP_DIR / "accounts.json"
TURNS_HISTORY_FILE = APP_DIR / "turns_history.jsonl"
LOG_DIR = APP_DIR / "logs"


# ── Live-server lifecycle: code/asset fingerprints (see launch_app.pyw --supervise) ──
def _code_fingerprint() -> str:
    """Backend fingerprint (*.py in APP_DIR). Must match launch_app.pyw::code_fingerprint."""
    parts: list[str] = []
    for p in sorted(APP_DIR.glob("*.py")):
        try:
            st = p.stat()
            parts.append(f"{p.name}:{st.st_mtime_ns}:{st.st_size}")
        except OSError:
            pass
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


def _asset_fingerprint() -> str:
    """Frontend fingerprint; when it changes, open app windows auto-reload (/__live.js)."""
    files: list[Path] = [APP_DIR / "index.html", APP_DIR / "favicon.svg"]
    for sub in ("themes", "themes/provider-skins"):
        d = APP_DIR / sub
        if d.is_dir():
            files.extend(sorted(x for x in d.iterdir() if x.suffix.lower() in (".html", ".js", ".css")))
    parts: list[str] = []
    for p in files:
        try:
            st = p.stat()
            parts.append(f"{p.name}:{st.st_mtime_ns}:{st.st_size}")
        except OSError:
            pass
    return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:12]


SERVER_CODE_FINGERPRINT = _code_fingerprint()
SERVER_BOOT_EPOCH = time.time()

# Injected into every served page: reconnect banner + auto-reload after server/asset updates.
LIVE_RELOAD_JS = r"""(() => {
  if (window.__tmLive) return; window.__tmLive = true;
  let base = null, down = 0, el = null;
  const show = (on) => {
    if (on && !el) {
      el = document.createElement('div');
      el.setAttribute('role', 'status');
      el.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:2147483647;' +
        'padding:8px 14px;border-radius:8px;font:500 12.5px/1.3 system-ui,-apple-system,"Segoe UI",sans-serif;' +
        'background:rgba(20,20,22,.88);color:#f2f2f2;border:1px solid rgba(255,255,255,.14);' +
        'box-shadow:0 4px 16px rgba(0,0,0,.25);pointer-events:none';
      el.textContent = (document.documentElement.lang || 'tr').startsWith('en')
        ? 'Server unreachable — reconnecting…' : 'Sunucuya ulaşılamıyor — yeniden bağlanılıyor…';
      document.body.appendChild(el);
    } else if (!on && el) { el.remove(); el = null; }
  };
  const tick = async () => {
    try {
      const r = await fetch('/api/health', { cache: 'no-store' });
      const h = await r.json();
      const sig = h.pid + ':' + h.code + ':' + h.assets;
      if (base === null) base = sig;
      else if (sig !== base) { location.reload(); return; }
      if (down) { show(false); }
      down = 0;
    } catch (e) {
      down++;
      if (down >= 2) show(true);
    }
    setTimeout(tick, down ? 2000 : 4000);
  };
  setTimeout(tick, 1500);
})();
"""

VALID_UI_TABS: tuple[str, ...] = ("overview", "antigravity", "codex", "claude")
VALID_PROVIDERS: tuple[str, ...] = ("antigravity", "codex", "claude")
VALID_PROVIDER_VISIBILITY: tuple[str, ...] = ("auto", "show", "hide")
VALID_SHARING_MODES: tuple[str, ...] = ("auto", "shared", "single")
PROVIDER_DISCOVERY_TTL: float = 10.0
DEFAULT_TAB_ORDER: list[str] = ["overview", "antigravity", "codex", "claude"]
DEFAULT_ACTIVE_TAB: str = "overview"

PLAN_TIERS: list[dict[str, Any]] = [
    {
        "id": "pro",
        "label": "AI Pro (1×)",
        "shortLabel": "Pro 1×",
        "multiplier": 1.0,
        "description": "Google AI Pro temel planı (1×)",
    },
    {
        "id": "ultra-5x",
        "label": "AI Ultra (5×)",
        "shortLabel": "Ultra 5×",
        "multiplier": 5.0,
        "description": "Google AI Ultra — Pro'ya göre 5× sınır",
    },
    {
        "id": "ultra-20x",
        "label": "AI Ultra (20×)",
        "shortLabel": "Ultra 20×",
        "multiplier": 20.0,
        "description": "Google AI Ultra — Pro'ya göre 20× sınır",
    },
    {
        "id": "custom",
        "label": "Özel Limit",
        "shortLabel": "Özel",
        "multiplier": None,
        "description": "Manuel 5s/7g limitleri",
    },
]
PLAN_BY_ID: dict[str, dict[str, Any]] = {p["id"]: p for p in PLAN_TIERS}

DEFAULT_UI_THEME = "02-linear-graphite"
DEFAULT_UI_LANG = "tr"
SUPPORTED_UI_LANGS: tuple[str, ...] = ("tr", "en")

UI_THEMES: list[dict[str, Any]] = [
    {
        "id": "01-swiss-editorial",
        "num": "01",
        "label": "01 · İsviçre Editoryal (Kağıt)",
        "shortLabel": "01 İsviçre",
        "mode": "light",
        "file": "01-swiss-editorial.html",
    },
    {
        "id": "02-linear-graphite",
        "num": "02",
        "label": "02 · Grafit Mühendislik",
        "shortLabel": "02 Grafit",
        "mode": "dark",
        "file": "02-linear-graphite.html",
    },
    {
        "id": "03-bloomberg-terminal",
        "num": "03",
        "label": "03 · Borsa & Telemetri Terminali",
        "shortLabel": "03 Terminal",
        "mode": "dark",
        "file": "03-bloomberg-terminal.html",
    },
    {
        "id": "04-teenage-engineering",
        "num": "04",
        "label": "04 · Endüstriyel Donanım (TE)",
        "shortLabel": "04 Endüstriyel",
        "mode": "light",
        "file": "04-teenage-engineering.html",
    },
    {
        "id": "05-nordic-daylight",
        "num": "05",
        "label": "05 · İskandinav Gün Işığı",
        "shortLabel": "05 İskandinav",
        "mode": "light",
        "file": "05-nordic-daylight.html",
    },
    {
        "id": "06-brutalist-mono",
        "num": "06",
        "label": "06 · Brutalist Teknik Katalog",
        "shortLabel": "06 Brutalist",
        "mode": "light",
        "file": "06-brutalist-mono.html",
    },
    {
        "id": "07-macos-native",
        "num": "07",
        "label": "07 · Masaüstü Sistem Monitörü",
        "shortLabel": "07 Masaüstü",
        "mode": "dark",
        "file": "07-macos-native.html",
    },
    {
        "id": "08-solarized-cockpit",
        "num": "08",
        "label": "08 · Sıcak Obsidyen & Bakır",
        "shortLabel": "08 Obsidyen",
        "mode": "dark",
        "file": "08-solarized-cockpit.html",
    },
    {
        "id": "09-classic",
        "num": "09",
        "label": "09 · Klasik Koyu (Orijinal)",
        "shortLabel": "09 Klasik",
        "mode": "dark",
        "file": "09-classic.html",
    },
    {
        "id": "10-japanese-washi",
        "num": "10",
        "label": "10 · Japon Washi & Hanko",
        "shortLabel": "10 Washi",
        "mode": "light",
        "file": "10-japanese-washi.html",
    },
    {
        "id": "11-nasa-apollo-fido",
        "num": "11",
        "label": "11 · 1969 Apollo FIDO Konsolu",
        "shortLabel": "11 Apollo",
        "mode": "dark",
        "file": "11-nasa-apollo-fido.html",
    },
    {
        "id": "12-tufte-sparkline",
        "num": "12",
        "label": "12 · Edward Tufte Monografi",
        "shortLabel": "12 Tufte",
        "mode": "light",
        "file": "12-tufte-sparkline.html",
    },
    {
        "id": "13-bauhaus-atelier",
        "num": "13",
        "label": "13 · 1926 Dessau Bauhaus",
        "shortLabel": "13 Bauhaus",
        "mode": "light",
        "file": "13-bauhaus-atelier.html",
    },
    {
        "id": "14-eink-carta",
        "num": "14",
        "label": "14 · E-Ink Carta 1300",
        "shortLabel": "14 E-Ink",
        "mode": "light",
        "file": "14-eink-carta.html",
    },
    {
        "id": "15-scada-isometric",
        "num": "15",
        "label": "15 · Endüstriyel SCADA HMI",
        "shortLabel": "15 SCADA",
        "mode": "dark",
        "file": "15-scada-isometric.html",
    },
    {
        "id": "16-french-atelier-zine",
        "num": "16",
        "label": "16 · Paris Mimarlık Atölyesi",
        "shortLabel": "16 Atölye",
        "mode": "dark",
        "file": "16-french-atelier-zine.html",
    },
    {
        "id": "17-amiga-workstation",
        "num": "17",
        "label": "17 · 1991 NeXTSTEP İş İstasyonu",
        "shortLabel": "17 NeXTSTEP",
        "mode": "light",
        "file": "17-amiga-workstation.html",
    },
    {
        "id": "18-apple-liquid-glass",
        "num": "18",
        "label": "18 · Apple Liquid Glass (Tahoe)",
        "shortLabel": "18 Liquid Glass",
        "mode": "light",
        "file": "18-apple-liquid-glass.html",
    },
    {
        "id": "19-apple-liquid-glass-dark",
        "num": "19",
        "label": "19 · Apple Liquid Glass Dark (Tahoe)",
        "shortLabel": "19 Liquid Glass Koyu",
        "mode": "dark",
        "file": "19-apple-liquid-glass-dark.html",
    },
    {
        "id": "20-apple-pro-studio",
        "num": "20",
        "label": "20 · Apple Pro Studio (Instruments)",
        "shortLabel": "20 Pro Studio",
        "mode": "dark",
        "file": "20-apple-pro-studio.html",
    },
]
THEME_BY_ID: dict[str, dict[str, Any]] = {t["id"]: t for t in UI_THEMES}
THEME_ALIASES: dict[str, str] = {
    "19-apple-pro-studio": "20-apple-pro-studio",
}
THEME_BY_NUM: dict[str, str] = {}
for _t in UI_THEMES:
    THEME_BY_NUM[_t["num"]] = _t["id"]
    THEME_BY_NUM[str(int(_t["num"]))] = _t["id"]


def _normalize_theme_id(raw: Any) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if not s:
        return None
    if s.endswith(".html"):
        s = s[:-5]
    if s in THEME_ALIASES:
        s = THEME_ALIASES[s]
    if s in THEME_BY_ID:
        return s
    if s in THEME_BY_NUM:
        return THEME_BY_NUM[s]
    return None


def _normalize_lang(raw: Any) -> str | None:
    if raw is None:
        return None
    s = str(raw).strip().lower()
    if not s:
        return None
    if s in SUPPORTED_UI_LANGS:
        return s
    if s.startswith("tr-") or s.startswith("tr_"):
        return "tr"
    if s.startswith("en-") or s.startswith("en_"):
        return "en"
    return None


def _parse_cookie_value(cookie_header: str | None, key: str) -> str | None:
    if not cookie_header:
        return None
    for chunk in cookie_header.split(";"):
        part = chunk.strip()
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        if k.strip() == key:
            return v.strip()
    return None

MAX_SWITCH_HISTORY = 5000
SWITCH_START_GAP = 600.0
# Turns that stay in memory per chat. The live windows are counted from them.
MAX_CHAT_HISTORY = 500
SWITCH_SHORT_GAP = 60.0  # Accounts are also changed in the middle of a chat, within a minute or two.
SWITCH_START_LIMIT = 40
SWITCH_RESET_GRACE = 300.0  # A reset is usually pressed right after the late switch.
MAX_OBSERVATION_HISTORY = 5000

USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SENDER_UUID_RE = re.compile(
    r"sender=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
)
SWARM_ROLE_RE = re.compile(r"for @([a-zA-Z0-9_-]+)\)")
SYS_CONTENT_RE = re.compile(r"content=(.*?)(?:</SYSTEM_MESSAGE>|$)", re.DOTALL)
_CODEX_SPAWN_RE = re.compile(
    r"session id:\s*([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
    re.IGNORECASE,
)


def _is_claude_model(model: Any) -> bool:
    """Return True if the model identifier belongs to Claude/Anthropic."""
    m = str(model or "").lower()
    return "claude" in m or "anthropic" in m


_EFFORT_SUFFIX_RE = re.compile(r"(?:[-_:](?:xhigh|high|medium|med|low|max|ultra|minimal|min|thinking|think|tiered|fast|reasoning|effort))+$", re.IGNORECASE)


def _extract_model_family(model: Any) -> str:
    norm = re.sub(r"[\s/]+", "-", str(model if model is not None else "").lower().strip())
    norm = re.sub(r"[^a-z0-9._:-]", "", norm).strip("-_:")
    fam = _EFFORT_SUFFIX_RE.sub("", norm).rstrip("-_:")
    return fam or norm or "unknown"


def _short_family_label(fam: str) -> str:
    return re.sub(r"^gemini-(?:\d+(?:\.\d+)?-)?", "", fam) or fam


def _infer_context_window(model: Any) -> int:
    """Infer effective Antigravity context window cap (tokens) from model ID."""
    m = str(model or "").lower()
    if not m:
        return 512_000
    if "1m" in m or "1000k" in m:
        return 1_000_000
    if "claude" in m or "anthropic" in m:
        if re.search(r"claude-(?:opus|sonnet|haiku)-5(?:\D|$)", m):
            return 1_000_000
        return 200_000
    if "gemini-4" in m or "neon" in m or "argon" in m or "carbon" in m:
        return 512_000
    if "gemini-3" in m or "gemini-2" in m or "gemini-1.5" in m:
        return 1_000_000
    if "gpt-4" in m or "o1" in m or "o3" in m:
        return 200_000
    return 512_000


def _clean_title(text: str, max_len: int = 80) -> str:
    if not text:
        return ""
    m = USER_REQ_RE.search(text)
    if m:
        text = m.group(1)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        return text[: max_len - 1].rstrip() + "…"
    return text


def _iso_to_epoch(ts: str | None) -> float:
    if not ts:
        return 0.0
    try:
        # Handle nanosecond precision from Go/RFC3339 timestamps
        s = re.sub(r"[Zz]$", "+00:00", ts.strip())
        s = re.sub(r"(?<=\d)\.(\d+)", lambda m: "." + m[1][:6].ljust(6, "0"), s, count=1)
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return 0.0


def _epoch_to_iso(ep: float) -> str:
    if not ep or ep <= 0.0:
        return ""
    try:
        return datetime.fromtimestamp(ep, tz=timezone.utc).isoformat()
    except Exception:
        return ""


def _parse_epoch_value(raw: Any) -> float:
    if raw is None or isinstance(raw, bool):
        return 0.0
    if isinstance(raw, (int, float)):
        try:
            val = float(raw)
        except OverflowError:
            return 0.0
        if not math.isfinite(val) or val <= 0.0:
            return 0.0
        # Handle milliseconds if ever passed
        return val / 1000.0 if val > 1e12 else val
    if isinstance(raw, str):
        s = raw.strip()
        if not s:
            return 0.0
        try:
            val = float(s)
            if math.isfinite(val) and val > 0.0:
                return val / 1000.0 if val > 1e12 else val
        except ValueError:
            pass
        return _iso_to_epoch(s)
    return 0.0


def _normalize_shared_mode(raw: Any) -> str:
    """Lenient normalization for stored values. API input is checked against VALID_SHARING_MODES."""
    mode = str(raw or "").strip().lower()
    return mode if mode in VALID_SHARING_MODES else "auto"


def _shared_mode_error(raw: Any) -> str:
    """Return an error message for an invalid API sharedMode value, or an empty string."""
    if isinstance(raw, str) and raw in VALID_SHARING_MODES:
        return ""
    return f"Invalid sharedMode: {raw} (expected auto|shared|single)"


def _resolve_shared_account(
    shared_mode: Any,
    external_detected: bool,
    jump_count: int = 0,
    last_jump_at: str = "",
    reason: str = "",
) -> dict[str, Any]:
    """Combine the user's choice with raw detection. 'single' overrides the effective state only."""
    mode = _normalize_shared_mode(shared_mode)
    detected = bool(external_detected)
    if mode == "auto":
        effective, source = detected, ("auto_detected" if detected else "default")
    else:
        effective, source = mode == "shared", "user"
    return {
        "sharedMode": mode,
        "sharedAccountEffective": effective,
        "sharedAccountSource": source,
        "externalUsageDetected": detected,
        "externalJumpCount": max(0, int(jump_count or 0)),
        "lastExternalJumpAt": str(last_jump_at or ""),
        "externalReason": str(reason or ""),
    }


def _sharing_fields(account: dict[str, Any]) -> dict[str, Any]:
    """Copy the resolved sharing fields of an account summary onto another projection."""
    return {
        "sharedMode": _normalize_shared_mode(account.get("sharedMode")),
        "sharedAccountEffective": bool(account.get("sharedAccountEffective")),
        "sharedAccountSource": str(account.get("sharedAccountSource") or "default"),
        "externalUsageDetected": bool(account.get("externalUsageDetected")),
        "externalJumpCount": int(account.get("externalJumpCount") or 0),
        "lastExternalJumpAt": str(account.get("lastExternalJumpAt") or ""),
        "externalReason": str(account.get("externalReason") or ""),
    }


# ── Cross-run engine: provider registry, outbound signal extraction, N-directional matching ──
class ProviderCrossSpec(NamedTuple):
    """Everything the cross-run engine needs to know about one provider CLI."""

    id: str
    display_name: str
    short_code: str = ""
    color: str = ""
    # Executable basenames, lowercase and without .exe/.cmd/.bat/.ps1
    cli_names: tuple[str, ...] = ()
    # Group 1 is the session ID this CLI prints or accepts
    spawn_id_re: re.Pattern[str] | None = None
    # Lowercase literals; text without any of them is never scanned for IDs. Empty = always scan.
    id_keywords: tuple[str, ...] = ()
    # `cli <subcommand>` or `cli <flag>` starts a run. With both empty, any real argument does.
    spawn_subcommands: tuple[str, ...] = ()
    spawn_flags: tuple[str, ...] = ()
    cwd_flags: tuple[str, ...] = ("-C", "--cd", "--cwd")
    # conversation -> (raw, net, weighted) tokens including its subagents
    token_metrics: Callable[[dict[str, Any]], tuple[int, int, int]] | None = None


class OutboundInvocation(NamedTuple):
    """One CLI launch of another provider, found in a caller's tool call."""

    provider: str
    epoch: float = 0.0
    cwd: str = ""
    prompt: str = ""
    command: str = ""
    log_paths: tuple[str, ...] = ()
    prompt_path: str = ""
    session_ids: tuple[str, ...] = ()
    call_id: str = ""
    index: int = 0


PROVIDER_REGISTRY: dict[str, ProviderCrossSpec] = {}
_CROSS_REGISTRY_REV = 0
_CROSS_LOCK = threading.RLock()
_CROSS_KEYWORD_CACHE: dict[str, tuple[int, tuple[str, ...], tuple[str, ...], tuple[bytes, ...]]] = {}
_CROSS_ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,31}")
_CROSS_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}")
_CROSS_FALLBACK_COLORS = ("#5B7C99", "#8A7A3D", "#4F8A6B", "#9A5F7A", "#6F6BA8", "#A0673F")
_CROSS_UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_CROSS_UUID_RE = re.compile(_CROSS_UUID, re.I)

_CROSS_LOG_HEAD_BYTES = 16384
_CROSS_LOG_CACHE_MAX = 512
_CROSS_LOG_CACHE: dict[tuple[str, int, int], str] = {}
_CROSS_MAX_COMMAND = 65536
_CROSS_WINDOW_BEFORE = 5.0
_CROSS_WINDOW_AFTER = 180.0


def register_provider_cross_spec(spec: ProviderCrossSpec) -> ProviderCrossSpec:
    """Add or replace a provider. It can then act as caller and callee in cross-runs."""
    global _CROSS_REGISTRY_REV
    if not _CROSS_ID_RE.fullmatch(spec.id):
        raise ValueError("provider id must match [a-z0-9][a-z0-9_-]{0,31}")
    with _CROSS_LOCK:
        PROVIDER_REGISTRY[spec.id] = spec._replace(
            cli_names=tuple(n.lower() for n in spec.cli_names),
            id_keywords=tuple(k.lower() for k in spec.id_keywords),
            spawn_subcommands=tuple(s.lower() for s in spec.spawn_subcommands),
            spawn_flags=tuple(f.lower() for f in spec.spawn_flags),
        )
        _CROSS_REGISTRY_REV += 1
        return PROVIDER_REGISTRY[spec.id]


def unregister_provider_cross_spec(pid: str) -> bool:
    """Remove a registered provider. Built-in providers are kept."""
    global _CROSS_REGISTRY_REV
    with _CROSS_LOCK:
        if pid in VALID_PROVIDERS or PROVIDER_REGISTRY.pop(pid, None) is None:
            return False
        _CROSS_REGISTRY_REV += 1
        return True


def _cross_provider_meta(spec: ProviderCrossSpec) -> dict[str, str]:
    name = spec.display_name or spec.id.replace("-", " ").replace("_", " ").title()
    code = spec.short_code or (re.sub(r"[^A-Za-z0-9]", "", name)[:3].upper() or "AI")
    color = spec.color
    if not _CROSS_COLOR_RE.fullmatch(color or ""):
        color = _CROSS_FALLBACK_COLORS[sum(map(ord, spec.id)) % len(_CROSS_FALLBACK_COLORS)]
    return {"id": spec.id, "displayName": name, "shortCode": code, "color": color}


def get_provider_meta() -> dict[str, dict[str, str]]:
    """Display metadata of every registered provider, keyed by provider ID."""
    return {spec.id: _cross_provider_meta(spec) for spec in _cross_specs().values()}


def _registry_snapshot():
    with _CROSS_LOCK:
        return _CROSS_REGISTRY_REV, PROVIDER_REGISTRY.copy()


def _cross_specs(specs: Any = None) -> dict[str, ProviderCrossSpec]:
    if specs is None or specs is PROVIDER_REGISTRY:
        return _registry_snapshot()[1]
    values = specs.values() if isinstance(specs, dict) else specs
    return {spec.id: spec for spec in list(values)}


def _cross_keywords(caller: str) -> tuple[int, tuple[str, ...], tuple[str, ...], tuple[bytes, ...]]:
    """(rev, command keywords, id keywords, both as bytes) for every provider except the caller."""
    with _CROSS_LOCK:
        cached = _CROSS_KEYWORD_CACHE.get(caller)
        if cached and cached[0] == _CROSS_REGISTRY_REV:
            return cached
        others = [s for s in list(PROVIDER_REGISTRY.values()) if s.id != caller]
        names = tuple(dict.fromkeys(n for s in others for n in s.cli_names))
        # A spec without id_keywords asks for a scan of all text, expressed as the empty literal.
        ids = tuple(dict.fromkeys(k for s in others if s.spawn_id_re for k in (s.id_keywords or ("",))))
        entry = (_CROSS_REGISTRY_REV, names, ids, tuple(k.encode() for k in dict.fromkeys(names + ids)))
        _CROSS_KEYWORD_CACHE[caller] = entry
        return entry


def _has_cross_keyword(line: bytes, caller: str) -> bool:
    low = line.lower()
    return any(k in low for k in _cross_keywords(caller)[3])


def normalize_shell_path(raw: Any, base: str = "") -> str:
    """Return one spelling for MSYS, WSL-mount, Cygwin and Windows paths. "" when unresolvable."""
    s = str(raw or "").strip().strip("\"'").strip()
    if not s or "$" in s or "`" in s or "\x00" in s or re.search(r"%\w+%", s):
        return ""
    s = s.replace("\\", "/")
    if s == "~" or s.startswith("~/"):
        s = str(Path.home()).replace("\\", "/") + s[1:]
    if _is_disallowed_unc_path(s):
        return ""
    s = re.sub(r"^/(?:(?:mnt|cygdrive)/)?([A-Za-z])(?=/|$)", lambda m: m[1].upper() + ":", s)
    if re.fullmatch(r"[A-Za-z]:", s):
        s += "/"
    if not re.match(r"[A-Za-z]:/|/", s):
        base = normalize_shell_path(base) if base else ""
        if not base:
            return ""
        s = f"{base}/{s}"
    s = posixpath.normpath(s)
    return s[0].upper() + s[1:] if s[1:2] == ":" else s


def _cross_path_key(raw: Any) -> str:
    return normalize_shell_path(raw).rstrip("/").casefold()


_HEREDOC_RE = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][\w-]*)\1")
_PS_HERESTRING_RE = re.compile(r"@(['\"])[ \t]*\r?\n(.*?)\r?\n\1@", re.S)
_SHELL_VAR_RE = re.compile(r"\$\{(?:env:)?([A-Za-z_]\w*)\}|\$(?:env:)?([A-Za-z_]\w*)", re.I)
_SHELL_ASSIGN_RE = re.compile(r"([A-Za-z_]\w*)=")
_PS_ASSIGN_RE = re.compile(r"\$(?:env:)?([A-Za-z_]\w*)(=?)", re.I)
_CAT_HEREDOC_RE = re.compile(
    r"\$\(\s*cat\s+<<-?[ \t]*(['\"]?)([A-Za-z_][\w-]*)\1[^\n]*\n(.*?)\n[ \t]*\2\s*\)", re.S
)
_CAT_FILE_RE = re.compile(r"\$\(\s*(?:cat\s+|<\s*)([^\s|;&]+|\"[^\"]+\"|'[^']+')\s*\)")
_WHICH_RE = re.compile(r"\$\(\s*(?:which|where|command\s+-v)\s+([^\s)]+)\s*\)")
_PLAIN_WRAPPERS = frozenset((
    "nohup", "time", "exec", "builtin", "winpty", "setsid", "call",
    "if", "elif", "then", "else", "while", "until", "do", "!",
))
# Wrappers with options; the set names the options whose value is a separate word.
_OPTION_WRAPPERS: dict[str, frozenset[str]] = {
    "timeout": frozenset(("-k", "-s", "--kill-after", "--signal")),
    "gtimeout": frozenset(("-k", "-s", "--kill-after", "--signal")),
    "env": frozenset(("-u", "--unset", "-C", "--chdir")),
    "nice": frozenset(("-n",)),
    "ionice": frozenset(("-c", "-n")),
    "stdbuf": frozenset(("-i", "-o", "-e")),
    "sudo": frozenset(("-u", "-g")),
    "doas": frozenset(("-u",)),
    "xargs": frozenset(("-I", "-n", "-P", "-L", "-d")),
    "npx": frozenset(("-p", "--package")),
    "bunx": frozenset(),
}
_CD_COMMANDS = frozenset(("cd", "chdir", "sl", "set-location", "pushd", "push-location"))
_SHELL_COMMANDS = frozenset(("bash", "sh", "zsh", "dash", "powershell", "pwsh", "cmd"))
_NON_SPAWN_SUBCOMMANDS = frozenset((
    "help", "version", "auth", "login", "logout", "update", "upgrade", "status", "mcp",
    "mcp-server", "app-server", "doctor", "config", "completion", "plugin", "plugins",
    "install", "setup-token", "features", "debug", "sandbox", "apply",
))


def _heredoc_end(text: str, delimiter: str, start: int, failed: set[str]) -> re.Match[str] | None:
    if delimiter in failed:
        return None
    closing = re.compile(rf"^[ \t]*{re.escape(delimiter)}[ \t]*\r?$", re.M).search(text, start)
    if closing is None:
        failed.add(delimiter)
    return closing


def _match_paren(text: str, i: int, failed: set[str]) -> int:
    """Index of the parenthesis closing the one at `i`, skipping quotes and heredoc bodies."""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "'":
            end = text.find("'", i + 1)
            i = n if end < 0 else end + 1
            continue
        if c == '"':
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
            i += 1
            continue
        if text.startswith("<<<", i):
            i += 3
            continue
        heredoc = _HEREDOC_RE.match(text, i) if c == "<" else None
        if heredoc:
            line_end = text.find("\n", heredoc.end())
            closing = _heredoc_end(text, heredoc[2], line_end + 1, failed) if line_end >= 0 else None
            i = closing.end() if closing else heredoc.end()
            continue
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return n


def _shell_tokens(text: str) -> tuple[list[tuple[Any, ...]], list[str]]:
    """Tokenize the common subset of sh and PowerShell.

    Returns tokens ("w", parts, quoted), ("op", operator), ("r", fd, operator, heredoc_body)
    and the source of nested command substitutions. A part is (text, expandable).
    """
    tokens: list[tuple[Any, ...]] = []
    nested: list[str] = []
    parts: list[tuple[str, bool]] = []
    buf: list[str] = []
    # Build the possible delimiter set once, including distinct unterminated heredocs.
    failed: set[str] = set()
    if "<<" in text:
        lines = {line.strip(" \t\r") for line in text.split("\n")}
        failed.update(m[2] for m in _HEREDOC_RE.finditer(text) if m[2] not in lines)
    pending: list[tuple[str, list[str]]] = []
    started = quoted = False
    i, n = 0, len(text)

    def flush_buf() -> None:
        if buf:
            parts.append(("".join(buf), True))
            buf.clear()

    def flush_word() -> None:
        nonlocal started, quoted
        flush_buf()
        if started:
            tokens.append(("w", tuple(parts), quoted))
        parts.clear()
        started = quoted = False

    while i < n:
        ch = text[i]
        nxt = text[i + 1:i + 2]
        if ch == "\r":
            i += 1
        elif ch in "\\`" and (nxt == "\n" or text.startswith("\r\n", i + 1)):
            i += 2 if nxt == "\n" else 3  # line continuation
        elif ch in " \t":
            flush_word()
            i += 1
        elif ch == "\n":
            flush_word()
            tokens.append(("op", "\n"))
            i += 1
            while pending:
                delimiter, holder = pending.pop(0)
                closing = _heredoc_end(text, delimiter, i, failed)
                if closing is None:
                    pending.clear()
                    break
                holder.append(text[i:closing.start()])
                i = min(n, closing.end() + 1)
        elif ch == "#" and not started:
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif ch == "@" and not started and _PS_HERESTRING_RE.match(text, i):
            here = _PS_HERESTRING_RE.match(text, i)
            parts.append((here[2], here[1] == '"'))
            started = quoted = True
            i = here.end()
        elif ch == "'" or (ch == "$" and nxt == "'"):
            i += ch == "$"
            end = text.find("'", i + 1)
            end = n if end < 0 else end
            flush_buf()
            parts.append((text[i + 1:end], False))
            started = quoted = True
            i = end + 1
        elif ch == '"':
            flush_buf()
            started = quoted = True
            i += 1
            while i < n and text[i] != '"':
                c, following = text[i], text[i + 1:i + 2]
                if c == "\\" and following == "\\":
                    buf.append("\\\\")
                    i += 2
                elif c in "\\`" and following and following in '"$`':
                    if c == "\\" and following == '"' and (i + 2 >= n or text[i + 2] in " \t\r\n;&|)"):
                        body = "".join(p for p, _ in parts) + "".join(buf)
                        if re.match(r"[A-Za-z]:[\\/]", body):
                            # PowerShell "C:\dir\": the backslash belongs to the path
                            buf.append("\\")
                            i += 1
                            break
                    flush_buf()
                    parts.append((following, False))
                    i += 2
                elif c == "$" and following == "(":
                    end = _match_paren(text, i + 1, failed)
                    nested.append(text[i + 2:end])
                    flush_buf()
                    parts.append((text[i:end + 1], False))
                    i = end + 1
                else:
                    buf.append(c)
                    i += 1
            flush_buf()
            i += 1
        elif ch == "$" and nxt == "(":
            end = _match_paren(text, i + 1, failed)
            nested.append(text[i + 2:end])
            flush_buf()
            parts.append((text[i:end + 1], False))
            started = True
            i = end + 1
        elif ch == "`" and text.find("`", i + 1) > 0:
            end = text.find("`", i + 1)
            nested.append(text[i + 1:end])
            flush_buf()
            parts.append((text[i:end + 1], False))
            started = True
            i = end + 1
        elif ch == "\\":
            started = True
            if nxt and nxt in " '\"$`;&|<>()#*?!":
                flush_buf()
                parts.append((nxt, False))
                i += 2
            else:
                buf.append("\\\\" if nxt == "\\" else "\\")
                i += 2 if nxt == "\\" else 1
        elif ch in "<>" or (ch == "&" and nxt == ">"):
            fd = ""
            if ch == "&":
                flush_word()
                fd = "&"
                i += 1
            elif started and not quoted and not parts and re.fullmatch(r"\d|\*", "".join(buf)):
                fd = "".join(buf)
                buf.clear()
                started = False
            else:
                flush_word()
            if ch == "<":
                heredoc = _HEREDOC_RE.match(text, i)
                if text.startswith("<<<", i):
                    tokens.append(("r", "", "<<<", None))
                    i += 3
                elif heredoc:
                    holder = []
                    pending.append((heredoc[2], holder))
                    tokens.append(("r", "", "<<", holder))
                    i = heredoc.end()
                elif nxt == "(":
                    i += 1
                else:
                    tokens.append(("r", "", "<", None))
                    i += 1
                continue
            i += 1
            if text[i:i + 1] in (">", "|"):
                i += 1
            duplicate = re.compile(r"&\s*(?:\d+|-)").match(text, i)
            if duplicate:
                i = duplicate.end()
                continue
            if text[i:i + 1] == "&":
                fd = "&"
                i += 1
            tokens.append(("r", fd, ">", None))
        elif ch in ";&|()":
            flush_word()
            op = ch + nxt if ch + nxt in ("&&", "||", "|&") else ch
            tokens.append(("op", op))
            i += len(op)
        elif ch in "{}" and not started and (ch == "}" or not nxt or nxt.isspace()):
            tokens.append(("op", ch))
            i += 1
        else:
            buf.append(ch)
            started = True
            i += 1
    flush_word()
    return tokens, nested


def _cli_base(name: str) -> str:
    base = name.replace("\\", "/").rstrip("/").rsplit("/", 1)[-1].lower()
    base = re.sub(r"\.(?:exe|cmd|bat|ps1)$", "", base)
    return base.split("@", 1)[0] or base


def _is_cli_spawn(spec: ProviderCrossSpec, args: list[tuple[str, bool]], piped: bool) -> bool:
    """Decide whether these arguments start a model run instead of an info/admin command."""
    plain = {text.lower() for text, quoted in args if not quoted}
    if plain & {"--help", "-h", "--version"} or (args and args[0][0].lower() in ("-v", "version", "help")):
        return False
    i = 0
    while i < len(args):
        text, quoted = args[i]
        if quoted or not text.startswith("-") or text == "-":
            break
        if text.lower().split("=", 1)[0] in spec.spawn_flags:
            return True
        following = args[i + 1][0].lower() if i + 1 < len(args) else ""
        takes_value = ("=" not in text and following and not following.startswith("-")
                       and following not in spec.spawn_subcommands
                       and following not in _NON_SPAWN_SUBCOMMANDS)
        i += 2 if takes_value else 1
    head = args[i][0].lower() if i < len(args) else ""
    if head in spec.spawn_subcommands or head in ("resume", "fork"):
        return not (i + 1 < len(args) and args[i + 1][0].lower() == "help")
    if head in _NON_SPAWN_SUBCOMMANDS:
        return False
    if spec.spawn_flags:
        return piped or any(text.lower().split("=", 1)[0] in spec.spawn_flags for text, _ in args[i:])
    return not spec.spawn_subcommands and bool(args or piped)


class _ShellScan:
    """Walk one command line in order, tracking cwd and variables, and collect CLI launches."""

    def __init__(self, targets: dict[str, ProviderCrossSpec], epoch: float, cwd: str, call_id: str) -> None:
        self.targets = targets
        self.epoch = epoch
        self.call_id = call_id
        self.cwd = normalize_shell_path(cwd)
        self.dirs: list[str] = []
        home = str(Path.home())
        self.variables: dict[str, str] = {"HOME": home, "USERPROFILE": home}
        for key in ("TEMP", "TMP", "TMPDIR"):
            if os.environ.get(key):
                self.variables[key] = os.environ[key]
        self.variables = {k: v for k, v in self.variables.items() if len(v) <= 2048}
        self.remaining = 65536
        self.found: list[OutboundInvocation] = []

    def expand(self, parts: Any) -> str:
        def value(match: re.Match[str]) -> str:
            name = match[1] or match[2]
            if name.upper() == "PWD":
                return self.cwd or match[0]
            if name in self.variables:
                return self.variables[name]
            low = name.lower()
            return next((v for k, v in self.variables.items() if k.lower() == low), match[0])

        out = []
        room = min(4096, self.remaining)
        for text, expandable in parts:
            if re.fullmatch(r"\$\(\s*pwd\s*\)", text):
                text, expandable = self.cwd or text, False
            pos = 0
            for match in _SHELL_VAR_RE.finditer(text) if expandable else ():
                replacement = value(match)
                size = match.start() - pos + len(replacement)
                if size > room or len(replacement) > 2048:
                    return ""
                out.extend((text[pos:match.start()], replacement))
                room -= size
                pos = match.end()
            if len(text) - pos > room:
                return ""
            room -= len(text) - pos
            out.append(text[pos:])
        self.remaining -= min(4096, self.remaining) - room
        return "".join(out)

    def scan(self, text: str, depth: int = 0, stdin: tuple[str, str] = ("", ""),
             logs: tuple[str, ...] = ()) -> None:
        tokens, nested = _shell_tokens(text)
        scopes: list[str] = []
        words: list[tuple[Any, bool]] = []
        redirects: list[tuple[str, str, Any]] = []
        awaiting: tuple[Any, ...] | None = None
        pipe_in = stdin
        pipeline_start = len(self.found)
        for token in [*tokens, ("op", "\n")]:
            if token[0] == "w":
                if awaiting:
                    redirects.append((awaiting[1], awaiting[2], token[1]))
                    awaiting = None
                else:
                    words.append((token[1], token[2]))
                continue
            if token[0] == "r":
                if token[2] == "<<":
                    redirects.append(("", "<<", token[3]))
                else:
                    awaiting = token
                continue
            awaiting = None
            op = token[1]
            if words or redirects:
                output = self._simple(words, redirects, pipe_in, op in ("|", "|&"), logs, depth, pipeline_start)
                words, redirects = [], []
                if op in ("|", "|&"):
                    pipe_in = output
                    continue
            elif op == "\n":
                continue  # a newline after `|` or `&&` continues the list
            if op == "(":
                scopes.append(self.cwd)
            elif op == ")" and scopes:
                self.cwd = scopes.pop()
            elif op != "{":
                pipe_in = stdin
            pipeline_start = len(self.found)
        if depth < 3:
            for inner in nested:
                self.scan(inner, depth + 1)

    def _assignments(self, words: list[tuple[Any, bool]]) -> int:
        """Apply leading assignments and return the index of the command word."""
        i = 0
        values: dict[str, str] = {}
        while i < len(words):
            parts = words[i][0]
            raw, expandable = parts[0] if parts else ("", False)
            if not expandable:
                break
            match = _SHELL_ASSIGN_RE.match(raw)
            if match:
                value = self.expand(parts)[match.end():]
                values[match[1]] = value if len(value) <= 2048 else ""
                i += 1
                continue
            if raw.lower() in ("export", "local", "declare", "readonly", "typeset", "set") and len(parts) == 1:
                i += 1
                continue
            match = _PS_ASSIGN_RE.match(raw) if i == 0 else None
            if match and match[2]:
                value = self.expand([(raw[match.end():], True), *parts[1:]])
                i += 1
            elif match and match.end() == len(raw) and len(parts) == 1 and i + 1 < len(words):
                following = words[i + 1][0]
                if not following or not following[0][1] or not following[0][0].startswith("="):
                    break
                value = self.expand([(following[0][0][1:], True), *following[1:]])
                i += 2
            else:
                break
            if not value and i < len(words):
                value = self.expand(words[i][0])
                i += 1
            if value.lower() == "join-path" and len(words) == i + 2:
                parent, child = (self.expand(w[0]) for w in words[i:])
                value = (parent.rstrip("/\\") + "/" + child.lstrip("/\\")
                         if parent and child and len(parent) + len(child) < 2048 else "")
            elif i < len(words):
                value = ""
            self.variables[match[1]] = value if len(value) <= 2048 else ""
            return i
        if i == len(words):
            self.variables.update(values)
        return i

    def _simple(self, words, redirects, pipe_in, piped_out, logs, depth, pipeline_start) -> tuple[str, str]:
        """Run one simple command; return the (text, file) it would write to a pipe."""
        i = self._assignments(words)
        args = [(self.expand(parts), quoted) for parts, quoted in words[i:]]
        text_in, file_in = pipe_in
        targets: list[str] = []
        for _, op, value in redirects:
            if op == "<<":
                text_in, file_in = (value[0] if value else ""), ""
            elif op == "<<<":
                text_in, file_in = self.expand(value), ""
            elif op == "<":
                text_in, file_in = "", normalize_shell_path(self.expand(value), self.cwd)
            else:
                path = normalize_shell_path(self.expand(value), self.cwd)
                if path:
                    targets.append(path)
        if not args:
            return text_in, file_in

        i = 0
        while i < len(args):
            which = _WHICH_RE.fullmatch(args[i][0])
            base = _cli_base(which[1] if which else args[i][0])
            if base in _PLAIN_WRAPPERS:
                i += 1
            elif base == "command":
                if i + 1 < len(args) and args[i + 1][0] in ("-v", "-V"):
                    return "", ""
                i += 1
            elif base in _OPTION_WRAPPERS:
                i += 1
                while i < len(args) and (args[i][0].startswith("-")
                                         or (base == "env" and _SHELL_ASSIGN_RE.match(args[i][0]))):
                    i += 2 if args[i][0] in _OPTION_WRAPPERS[base] else 1
                if base in ("timeout", "gtimeout"):
                    i += 1
            else:
                break
        if i >= len(args):
            return "", ""
        rest = args[i + 1:]

        if base in _CD_COMMANDS:
            if base in ("pushd", "push-location"):
                self.dirs.append(self.cwd)
            where = [t for t, _ in rest if t.lower() not in ("/d", "-path", "-literalpath", "--", "-p", "-l")]
            self.cwd = normalize_shell_path(where[0] if where else "~", self.cwd)
            return "", ""
        if base in ("popd", "pop-location"):
            self.cwd = self.dirs.pop() if self.dirs else ""
            return "", ""
        if base in _SHELL_COMMANDS and depth < 3:
            for pos, (option, _) in enumerate(rest):
                low = option.lower()
                if (low in ("/c", "/k") if base == "cmd" else low in ("-c", "-command")
                        or (base not in ("powershell", "pwsh") and re.fullmatch(r"-[a-z]*c", low))):
                    tail = rest[pos + 1:]
                    script = tail[0][0] if tail and (tail[0][1] or base in ("bash", "sh", "zsh", "dash")) \
                        else " ".join(t for t, _ in tail)
                    saved = self.cwd
                    self.scan(script, depth + 1, (text_in, file_in), (*logs, *targets))
                    self.cwd = saved
                    break
            return "", ""
        if base in ("echo", "printf", "write-output", "write-host"):
            texts = [t for t, quoted in rest if quoted or not t.startswith("-")]
            if base == "printf" and len(texts) > 1 and "%" in texts[0]:
                texts = texts[1:]
            return " ".join(texts), ""
        if base in ("cat", "type", "get-content", "gc"):
            files = [t for t, quoted in rest if quoted or not t.startswith("-")]
            return (text_in, file_in) if not files else ("", normalize_shell_path(files[0], self.cwd))
        if base in ("tee", "tee-object", "out-file", "set-content", "add-content"):
            files = [normalize_shell_path(t, self.cwd) for t, quoted in rest if quoted or not t.startswith("-")]
            files = [f for f in files if f][:1]
            for index in range(pipeline_start, len(self.found)):
                found = self.found[index]
                self.found[index] = found._replace(log_paths=(*found.log_paths, *files)[:4])
            return text_in, file_in

        spec = self.targets.get(base)
        if spec is None:
            # PowerShell: 'prompt text' | codex exec -
            return (args[i][0], "") if args[i][1] and not rest else ("", "")
        piped = bool(text_in or file_in or piped_out or targets or logs)
        if _is_cli_spawn(spec, rest, piped):
            self._launch(spec, rest, text_in, file_in, (*targets, *logs))
        return "", ""

    def _launch(self, spec: ProviderCrossSpec, args: list[tuple[str, bool]], text_in: str, file_in: str,
                logs: tuple[str, ...]) -> None:
        cwd = self.cwd
        skip: set[int] = set()
        for pos, (text, _) in enumerate(args):
            flag, sep, value = text.partition("=")
            if flag not in spec.cwd_flags:
                continue
            if sep:
                cwd = normalize_shell_path(value, self.cwd)
            elif pos + 1 < len(args):
                cwd = normalize_shell_path(args[pos + 1][0], self.cwd)
                skip.add(pos + 1)
        value_flags = {"-o", "--output", "--output-last-message", "--output-schema", "--add-dir",
                       "-m", "--model", "-c", "--config", "-s", "--sandbox", "--permission-mode",
                       "--output-format", "--effort", "--session-id", "--resume", "--cwd", "--cd",
                       "--profile", "--input-format", "--system-prompt", "--append-system-prompt",
                       "--allowedtools", "--disallowedtools", "--settings", "--image", "-i"}
        selectors = {"resume", "fork", "--resume", "--session-id", "--conversation", "--conversation-id"}
        session_ids = []
        free, after_option = [], []
        for pos, (text, quoted) in enumerate(args):
            flag, sep, arg = text.partition("=")
            if quoted and not sep or flag not in selectors:
                continue
            if not sep and pos + 1 < len(args):
                arg = args[pos + 1][0]
            if _CROSS_UUID_RE.fullmatch(arg):
                session_ids.append(arg.lower())
        for pos, (text, quoted) in enumerate(args):
            if pos in skip or not (quoted or re.search(r"\s", text)):
                continue
            before = args[pos - 1][0] if pos else ""
            if before.lower() in value_flags or text.partition("=")[0].lower() in value_flags:
                continue
            bucket = after_option if before.startswith("-") and before.lower() not in spec.spawn_flags else free
            bucket.append(text)
        prompt = max(free or ([] if file_in or text_in else after_option) or [""], key=len)
        body = _CAT_HEREDOC_RE.fullmatch(prompt.strip())
        if body:
            prompt = body[3]
        elif _CAT_FILE_RE.fullmatch(prompt.strip()):
            file_in = file_in or normalize_shell_path(_CAT_FILE_RE.fullmatch(prompt.strip())[1], self.cwd)
            prompt = ""
        self.found.append(OutboundInvocation(
            provider=spec.id,
            epoch=self.epoch,
            cwd=cwd,
            prompt=f"{prompt[:400]} {text_in[:600]}".strip(),
            command=" ".join(text for text, _ in args)[:400],
            log_paths=tuple(dict.fromkeys(logs))[:4],
            prompt_path=file_in,
            session_ids=tuple(session_ids),
            call_id=self.call_id,
            index=len(self.found),
        ))


def _command_text(command: Any) -> str:
    """Accept a command string or an argv list such as ["bash", "-lc", "..."]."""
    if isinstance(command, str):
        return command
    if not isinstance(command, (list, tuple)) or not all(isinstance(c, str) for c in command):
        return ""
    if len(command) >= 3 and _cli_base(command[0]) in _SHELL_COMMANDS \
            and command[-2].lower() in ("-c", "-lc", "-command", "/c"):
        return command[-1]
    return " ".join(
        c if re.fullmatch(r"[\w./:=@%+,\\-]+", c) else "'" + c.replace("'", "'\\''") + "'" for c in command
    )


def extract_outbound_signals(
    command: Any,
    *,
    epoch: float = 0.0,
    cwd: str = "",
    caller: str = "",
    call_id: str = "",
    specs: Any = None,
) -> list[OutboundInvocation]:
    """Find executable launches of other registered providers in one shell command."""
    text = _command_text(command)[:_CROSS_MAX_COMMAND]
    targets = {name: spec for spec in _cross_specs(specs).values() if spec.id != caller
               for name in spec.cli_names}
    low = text.lower()
    if not any(name in low for name in targets):
        return []
    scan = _ShellScan(targets, epoch, cwd, call_id)
    scan.scan(text)
    return scan.found


def extract_outbound_ids(text: str, *, caller: str = "", specs: Any = None) -> list[tuple[str, str]]:
    """Find explicit (provider, session ID) pairs of other registered providers in tool output."""
    low = text.lower()
    out: dict[tuple[str, str], None] = {}
    for spec in _cross_specs(specs).values():
        if spec.id == caller or spec.spawn_id_re is None:
            continue
        if spec.id_keywords and not any(k in low for k in spec.id_keywords):
            continue
        for match in spec.spawn_id_re.finditer(text):
            out[(spec.id, match[1].lower())] = None
    return list(out)


def _safe_log_head(raw_path: str) -> str:
    """Read at most 16 KB of a local regular file. Network paths, devices and bad links yield ""."""
    path = str(raw_path or "").strip()
    if not path or "\x00" in path or _is_disallowed_unc_path(path):
        return ""
    norm = path.replace("\\", "/")
    if _unsafe_path(norm):
        return ""
    if sys.platform == "win32" and norm.startswith("/tmp/"):
        norm = os.environ.get("TEMP", "").replace("\\", "/") + norm[4:]  # Git Bash mount
    if not os.path.isabs(norm):
        return ""
    try:
        real, st = _inspect_local(norm)
        key = (real, st.st_mtime_ns, st.st_size)
        cached = _CROSS_LOG_CACHE.get(key)
        if cached is not None:
            return cached
        with _open_local_file(real) as stream:
            head = stream.read(_CROSS_LOG_HEAD_BYTES)
    except (OSError, ValueError):
        return ""
    if head.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in head[:256]:
        text = head.decode("utf-16-be" if head.startswith(b"\xfe\xff") else "utf-16-le", errors="replace")
    else:
        text = head.decode("utf-8", errors="replace")
    if len(_CROSS_LOG_CACHE) >= _CROSS_LOG_CACHE_MAX:
        _CROSS_LOG_CACHE.clear()
    _CROSS_LOG_CACHE[key] = text
    return text


def _read_log_spawn_ids(log_path: str, specs: Any = None) -> list[tuple[str, str]]:
    """Session IDs printed at the start of a redirected CLI log."""
    head = _safe_log_head(log_path)
    return extract_outbound_ids(head, specs=specs)[:8] if head else []


def _tool_command(name: str, args: Any) -> tuple[Any, str]:
    """(command, cwd) of a shell-like tool call, or ("", "") for any other tool."""
    if not isinstance(args, dict) or not re.search(r"bash|shell|command|exec|terminal", name, re.I):
        return "", ""

    def pick(*keys: str) -> Any:
        return next((args[k] for k in keys if args.get(k)), "")

    command = pick("command", "cmd", "CommandLine", "commandLine", "script")
    cwd = pick("cwd", "Cwd", "workdir", "working_directory", "workingDirectory")
    if isinstance(command, str) and len(command) > 1 and command[0] == command[-1] == '"':
        # Antigravity stores arguments as JSON-encoded strings
        try:
            decoded = json.loads(command, strict=False)
            command = decoded if isinstance(decoded, str) else command
        except ValueError:
            if '"' not in command[1:-1]:
                command = command[1:-1]
    return command, str(cwd).strip('"')


_JS_COMMAND_RE = re.compile(r"""\b(?:cmd|command)["']?\s*:\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)""", re.S)
_JS_CWD_RE = re.compile(r"""\b(?:workdir|cwd)["']?\s*:\s*("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""", re.S)


def _js_string(literal: str) -> str:
    body = literal[1:-1]
    if literal[0] != '"':
        body = re.sub(r"\\(['`])", r"\1", body)
        body = re.sub(r'(?<!\\)"', r'\\"', body)
    try:
        return str(json.loads(f'"{body}"', strict=False))
    except ValueError:
        return body


def _flatten_text(value: Any, depth: int = 0) -> str:
    if isinstance(value, str):
        return value
    if depth > 4:
        return ""
    if isinstance(value, dict):
        value = [v for k, v in value.items() if k in ("text", "output", "content", "stdout", "stderr", "aggregated_output")]
    if isinstance(value, list):
        return "\n".join(filter(None, (_flatten_text(v, depth + 1) for v in value)))
    return ""


class OutboundRecorder:
    """Outbound launches and callee session IDs collected while one transcript is parsed."""

    __slots__ = ("caller", "rev", "ids", "invocations", "_seen", "_calls", "_specs")

    MAX_ITEMS = 400

    def __init__(self, caller: str) -> None:
        self.caller = caller
        self.rev, self._specs = _registry_snapshot()
        self.ids: dict[tuple[str, str], tuple[float, str]] = {}
        self.invocations: list[OutboundInvocation] = []
        self._seen: set[tuple[Any, ...]] = set()
        self._calls: dict[str, set[str]] = {}

    def call(self, name: str, command: Any, cwd: str, epoch: float, call_id: str = "") -> None:
        key = ("call", call_id) if call_id else (self.caller, _command_text(command), int(epoch))
        if key in self._seen:
            return
        launches = extract_outbound_signals(command, epoch=epoch, cwd=cwd, caller=self.caller,
                                            call_id=call_id, specs=self._specs) if command else []
        if call_id:
            self._calls[call_id] = {inv.provider for inv in launches}
        if launches:
            self._seen.add(key)
            self.invocations.extend(launches)
            del self.invocations[:-self.MAX_ITEMS]

    def output(self, text: str, epoch: float, call_id: str = "") -> None:
        for key in extract_outbound_ids(text, caller=self.caller, specs=self._specs):
            if call_id in self._calls and key[0] not in self._calls[call_id]:
                continue
            if key not in self.ids and len(self.ids) < self.MAX_ITEMS:
                self.ids[key] = (epoch, call_id)


def _cross_int(src: dict[str, Any], *keys: str) -> int:
    for key in keys:
        if src.get(key) is not None:
            return int(src[key] or 0)
    return 0


def _cross_total_source(conv: dict[str, Any]) -> dict[str, Any]:
    cumulative = conv.get("cumulative")
    if cumulative and cumulative.get("totalTokens") is not None:
        return cumulative
    return conv.get("cumulativeMetrics") or conv.get("metrics") or conv


def _cross_token_metrics(conv: dict[str, Any]) -> tuple[int, int, int]:
    """Default (raw, net, weighted) formula, used by Codex and new providers."""
    src = _cross_total_source(conv)
    total = _cross_int(src, "totalTokens")
    prompt = _cross_int(src, "totalInputTokens", "inputTokens")
    cached = _cross_int(src, "totalCacheReadTokens", "cachedInputTokens", "cacheReadTokens")
    output = _cross_int(src, "totalOutputTokens", "outputTokens")
    net = max(0, total - cached)
    # Ephemeral task logs only report a non-cached total; count it once.
    uncached = max(0, prompt - cached) if prompt > 0 else max(0, net - output)
    weighted = int(round(cached * 0.1 + uncached + output * 5.0))
    if src.get("netTokens") is not None:
        net = int(src["netTokens"])
    if src.get("weightedTokens") is not None:
        weighted = int(src["weightedTokens"])
    return total, net, weighted


def _cross_token_metrics_ag(conv: dict[str, Any]) -> tuple[int, int, int]:
    src = _cross_total_source(conv)
    total = _cross_int(src, "totalTokens")
    cache = _cross_int(src, "totalCacheReadTokens", "cacheReadTokens")
    output = _cross_int(src, "totalOutputTokens", "outputTokens")
    net = max(0, total - cache)
    uncached = (_cross_int(src, "totalInputTokens", "inputTokens")
                if "totalInputTokens" in src or "inputTokens" in src else max(0, net - output))
    return total, net, round(uncached + cache * 0.1 + output * 5)


def _cross_token_metrics_claude(conv: dict[str, Any]) -> tuple[int, int, int]:
    values = conv.get("cumulative")
    members = [values] if values else [conv, *(conv.get("subagents") or [])]
    total = sum(int(m.get("totalTokens") or 0) for m in members)
    read = sum(_cross_int(m, "cacheReadTokens", "cachedInputTokens") for m in members)

    def equivalent(m: dict[str, Any]) -> int:
        if m.get("weightedTokens") is not None:
            return int(m["weightedTokens"])
        if m.get("costUsd") is not None:
            return round(m["costUsd"] * _CLAUDE_TOKENS_PER_USD)
        return round(0.05 * _cross_int(m, "cacheReadTokens", "cachedInputTokens")
                     + (m.get("inputTokens") or 0) + 2 * (m.get("cacheCreationTokens") or 0)
                     + 5 * (m.get("outputTokens") or 0))

    if values and values.get("weightedTokens") is None and conv.get("weightedTokens") is not None:
        members = [conv, *(conv.get("subagents") or [])]
    return total, total - read, sum(equivalent(m) for m in members)


for _spec in (
    ProviderCrossSpec(
        id="antigravity", display_name="Antigravity", short_code="AG", color="#4C7DD9",
        cli_names=("agy", "antigravity"),
        spawn_id_re=re.compile(
            rf"(?:\b(?:agy|antigravity)\s+(?:conversation|session)[ _-]?id|--conversation(?:-id)?)"
            rf"[\s\\'\":=]+({_CROSS_UUID})\b", re.I),
        id_keywords=("agy", "antigravity", "--conversation"),
        spawn_flags=("-p", "--print", "--prompt"),
        token_metrics=_cross_token_metrics_ag,
    ),
    ProviderCrossSpec(
        id="codex", display_name="Codex", short_code="CDX", color="#2E9E83",
        cli_names=("codex",),
        spawn_id_re=_CODEX_SPAWN_RE,
        id_keywords=("session id:",),
        spawn_subcommands=("exec", "e", "review"),
        token_metrics=_cross_token_metrics,
    ),
    ProviderCrossSpec(
        id="claude", display_name="Claude", short_code="CLD", color="#C96F4A",
        cli_names=("claude", "claude-code"),
        spawn_id_re=re.compile(
            rf"(?:\bclaude(?:\.exe)?\s+session(?:[ _-]?id)?|\"session_id\\*\"|--session-id|--resume)"
            rf"[\s\\'\":=]+({_CROSS_UUID})\b", re.I),
        id_keywords=("claude session", "claude.exe session", "session_id", "--session-id", "--resume"),
        spawn_flags=("-p", "--print"),
        token_metrics=_cross_token_metrics_claude,
    ),
):
    register_provider_cross_spec(_spec)
del _spec


def _cross_running(conv: dict[str, Any]) -> bool:
    return bool(
        conv.get("isRunning")
        or conv.get("runState") == "RUN_STATE_RUNNING"
        or int(conv.get("activeChildrenCount") or 0) > 0
        or int((conv.get("cumulative") or {}).get("runningSubagents") or 0) > 0
    )


def _cross_started(conv: dict[str, Any]) -> float:
    for raw in (conv.get("startedEpoch"), conv.get("startedAt"), conv.get("createTime"),
                (conv.get("metrics") or {}).get("firstSeenAt")):
        epoch = _parse_epoch_value(raw)
        if epoch > 0.0:
            return epoch
    return 0.0


def _cross_updated(conv: dict[str, Any]) -> float:
    for key in ("effectiveUpdatedEpoch", "effectiveUpdateEpoch", "updatedEpoch", "updateEpoch",
                "updatedAt", "updateTime"):
        epoch = _parse_epoch_value(conv.get(key))
        if epoch > 0.0:
            return epoch
    return 0.0


def _cross_subs(conv: dict[str, Any]) -> list[dict[str, Any]]:
    return conv.get("subagents") or conv.get("children") or []


def _cross_member_key(spec, conv):
    return spec.id, str(conv.get("id") or id(conv)).lower()


def _has_cross_totals(item):
    return bool(item.get("cumulativeMetrics")) or (item.get("cumulative") or {}).get("totalTokens") is not None


def _cross_walk(spec, conv, *, stop_at_totals=False):
    stack = [conv]
    seen = set()
    while stack:
        item = stack.pop()
        key = _cross_member_key(spec, item)
        if key in seen:
            continue
        seen.add(key)
        yield item
        if not stop_at_totals or not _has_cross_totals(item):
            stack.extend(reversed(_cross_subs(item)))


def _cross_tree_metrics(spec, conv):
    metric = spec.token_metrics or _cross_token_metrics
    totals = [0, 0, 0]
    for item in _cross_walk(spec, conv, stop_at_totals=True):
        own = item
        if not _has_cross_totals(item) and _cross_subs(item):
            own = {**item, "subagents": [], "children": [], "cumulative": None}
        for i, value in enumerate(metric(own)):
            totals[i] += value
    return tuple(totals)


def _cross_compact_session(spec: ProviderCrossSpec, conv: dict[str, Any], seen=None) -> dict[str, Any]:
    """Small session record for the UI. Prompts, commands and paths are never included."""
    source = _cross_total_source(conv)
    own = conv.get("metrics") or conv
    total, net, weighted = _cross_tree_metrics(spec, conv)
    running = _cross_running(conv)
    if seen is None:
        seen = set()
    seen.add(_cross_member_key(spec, conv))
    subs = [_cross_compact_session(spec, sub, seen) for sub in _cross_subs(conv)
            if _cross_member_key(spec, sub) not in seen]
    cid = str(conv.get("id") or "")
    turns = source.get("turns", source.get("plannerTurns"))
    return {
        "id": cid,
        "title": str(conv.get("title") or cid[:8]),
        **{k: str(conv.get(k) or "") for k in
           ("projectName", "effort", "agentId", "accountId", "agentNickname", "agentRole")},
        "model": str(conv.get("model") or own.get("model") or ""),
        "status": "RUNNING" if running else "IDLE",
        "isRunning": running,
        "totalTokens": int(own.get("totalTokens") or 0),
        "cumulativeTokens": total,
        "netTokens": net,
        "weightedTokens": weighted,
        "cacheHitPct": float(source.get("cacheHitPct") or 0.0),
        "costUsd": source.get("costUsd") or 0,
        "turns": turns if isinstance(turns, int) else len(turns or []),
        "subagentCount": len(subs),
        "subagents": subs,
    }


class _CrossMember(NamedTuple):
    id: str
    conv: dict[str, Any]
    is_root: bool
    role: str
    title: str
    started: float
    ids: dict[tuple[str, str], tuple[float, str]]
    invocations: list[OutboundInvocation]


class _CrossNode:
    """One root conversation of any provider together with its subagents."""

    __slots__ = ("key", "provider", "id", "spec", "conv", "title", "cwd", "started", "updated",
                 "running", "tokens", "members", "parent", "children", "depth")

    def __init__(self, spec: ProviderCrossSpec, conv: dict[str, Any], members: list[_CrossMember]) -> None:
        self.spec = spec
        self.provider = spec.id
        self.id = str(conv["id"])
        self.key = (spec.id, self.id.lower())
        self.conv = conv
        self.title = str(conv.get("title") or self.id[:8])
        self.cwd = _cross_path_key(conv.get("cwd"))
        self.started = _cross_started(conv)
        self.updated = _cross_updated(conv) or self.started
        self.running = _cross_running(conv)
        self.tokens = _cross_tree_metrics(spec, conv)
        self.members = members
        self.parent: _CrossEdge | None = None
        self.children: list[_CrossEdge] = []
        self.depth = 0


class _CrossEdge(NamedTuple):
    caller: _CrossNode
    member: _CrossMember
    callee: _CrossNode
    confidence: int
    signal: str
    delta: float | None


def _coerce_outbound(conv: dict[str, Any], caller: str, specs: Any):
    """Read outbound data a provider adapter stored on the conversation itself."""
    ids: dict[tuple[str, str], tuple[float, str]] = {}
    raw_ids = conv.get("outboundIds") or {}
    if isinstance(raw_ids, dict):
        for pid, values in raw_ids.items():
            for sid in [values] if isinstance(values, str) else values:
                ids[(str(pid), str(sid).lower())] = (_cross_started(conv), "")
    invocations: list[OutboundInvocation] = []
    for raw in conv.get("outboundInvocations") or []:
        if isinstance(raw, OutboundInvocation):
            invocations.append(raw)
        elif isinstance(raw, dict):
            invocations.extend(extract_outbound_signals(
                raw.get("command"), epoch=_parse_epoch_value(raw.get("epoch")),
                cwd=str(raw.get("cwd") or conv.get("cwd") or ""), caller=caller,
                call_id=str(raw.get("callId") or ""), specs=specs))
    return ids, invocations


def _cross_node(spec: ProviderCrossSpec, conv: dict[str, Any], signals: Any, specs: Any) -> _CrossNode | None:
    if not conv.get("id"):
        return None
    members: list[_CrossMember] = []
    # Children first: a worker's launch must not be credited to the root that echoes it.
    for member in reversed(list(_cross_walk(spec, conv))):
        is_root = member is conv
        mid = str(member.get("id") or "")
        if not mid:
            continue
        member.pop("crossRun", None)
        member.pop("crossLink", None)
        ids, invocations = _coerce_outbound(member, spec.id, specs)
        recorded = signals(spec.id, mid) if signals else None
        if recorded:
            ids = {**recorded[0], **ids}
            invocations = [*recorded[1], *invocations]
        role = "ANA" if is_root else str(
            member.get("childLabel") or member.get("agentNickname") or member.get("agentRole")
            or member.get("title") or ("Swarm" if member.get("childKind") == "swarm" else "Alt Ajan")).strip()
        members.append(_CrossMember(mid, member, is_root, role, str(member.get("title") or mid[:8]),
                                    _cross_started(member), ids, invocations))
    return _CrossNode(spec, conv, members)


def _norm_prompt(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", re.sub(r"\\[nrt]", " ", text).casefold()))


def _prompt_matches(prompt: str, conv: dict[str, Any]) -> bool:
    sent = _norm_prompt(prompt)
    if not sent:
        return False
    for key in ("title", "taskTitle"):
        title = _norm_prompt(str(conv.get(key) or "").rstrip("…"))
        if len(title) >= 8 and title == sent:
            return True
        if len(title) >= 16 and len(sent) >= 16 and (title[:64] in sent or sent[:64] in title):
            return True
        first, second = set(sent.split()[:16]), set(title.split()[:16])
        shared = len(first & second)
        if shared >= 6 and shared / min(len(first), len(second)) >= 0.75:
            return True
    return False


def _match_cross_edges(nodes: dict[tuple[str, str], _CrossNode], specs: dict[str, ProviderCrossSpec]) -> None:
    """Link callers and callees. Every callee gets at most one caller; cycles are refused."""
    owner: dict[tuple[str, str], tuple[_CrossNode, _CrossMember]] = {}
    by_provider: dict[str, list[_CrossNode]] = {}
    for node in nodes.values():
        by_provider.setdefault(node.provider, []).append(node)
        for member in node.members:
            owner[(node.provider, member.id.lower())] = (node, member)

    def in_window(callee: _CrossNode, epoch: float) -> bool:
        return epoch > 0.0 and callee.started > 0.0 and \
            -_CROSS_WINDOW_BEFORE <= callee.started - epoch <= _CROSS_WINDOW_AFTER

    def plausible(
        node: _CrossNode,
        member: _CrossMember,
        callee: _CrossNode,
        corroborated: bool = True,
        obs_epoch: float = 0.0,
    ) -> bool:
        started = member.started or node.started
        if started > 0.0 and callee.updated > 0.0 and started > callee.updated + 60.0:
            return False
        if not corroborated:
            # A session or subagent created after the callee started, or observing its ID long
            # after the callee ended without any CLI launch, is inspecting a log rather than spawning.
            if started > 0.0 and callee.started > 0.0 and started > callee.started + 60.0:
                return False
            if not callee.started or not callee.started - 30 <= obs_epoch <= callee.updated + 120:
                return False
        return True

    # All evidence for one invocation competes for the same slot.
    candidates: list[tuple[tuple[Any, ...], _CrossEdge, Any]] = []

    def propose(node, member, callee, score, signal, epoch, corroborated, launch=None) -> None:
        if callee.provider == node.provider or not plausible(
            node, member, callee, corroborated=corroborated, obs_epoch=epoch
        ):
            return
        delta = callee.started - epoch if epoch > 0.0 and callee.started > 0.0 else None
        rank = (-score, not corroborated, abs(delta) if delta is not None else math.inf,
                member.is_root, callee.key, node.key, member.id)
        slot = None
        if launch is not None:
            slot = (node.provider, member.id, launch.call_id or id(launch), launch.index)
        candidates.append((rank, _CrossEdge(node, member, callee, score, signal, delta), slot))

    def nearest(member, callee, sid, call_id=""):
        pool = [inv for inv in member.invocations if inv.provider == callee.provider
                and (inv.call_id == call_id if call_id else
                     sid in inv.session_ids or in_window(callee, inv.epoch))]
        return min(pool, key=lambda inv: (sid not in inv.session_ids, abs(callee.started - inv.epoch)),
                   default=None)

    # A callee whose log lives in the caller's own task directory
    for callee in nodes.values():
        ref = callee.conv.get("callerRef") or {}
        if callee.conv.get("parentAgId"):
            ref = {"provider": "antigravity", "id": callee.conv["parentAgId"],
                   "signal": callee.conv.get("parentAgSignal")}
        hit = owner.get((str(ref.get("provider") or ""), str(ref.get("id") or "").lower()))
        if hit:
            launch = nearest(hit[1], callee, callee.key[1])
            scratch = ref.get("signal") == "scratch_log"
            score = 92 if scratch else (100 if launch else 82)
            propose(*hit, callee, score, "scratch_log" if scratch else "task_log",
                    launch.epoch if launch else callee.started, True, launch)

    for key, (node, member) in owner.items():
        for (pid, sid), (epoch, call_id) in member.ids.items():
            hit = owner.get((pid, sid))
            if hit:
                callee = hit[0]
                launch = nearest(member, callee, sid, call_id)
                propose(node, member, callee, 100 if launch else 50, "stdout_id",
                        launch.epoch if launch else epoch, launch is not None, launch)

        for inv in member.invocations:
            for sid in inv.session_ids:
                hit = owner.get((inv.provider, sid))
                if hit:
                    propose(node, member, hit[0], 100, "session_arg", inv.epoch, True, inv)
            spec = specs.get(inv.provider)
            active = [c for c in by_provider.get(inv.provider, ())
                      if inv.epoch <= 0.0 or (c.updated + 60.0 >= inv.epoch
                                              and c.started <= inv.epoch + _CROSS_WINDOW_AFTER)]
            if not spec or not active:
                continue
            for path in inv.log_paths:
                for _, sid in _read_log_spawn_ids(path, [spec]):
                    hit = owner.get((inv.provider, sid))
                    if hit and hit[0] in active:
                        propose(node, member, hit[0], 95, "log_id", inv.epoch, True, inv)
            cwd = _cross_path_key(inv.cwd)
            prompt = None
            for callee in active:
                if not in_window(callee, inv.epoch):
                    continue
                if prompt is None:
                    prompt = inv.prompt or _safe_log_head(inv.prompt_path)
                same_cwd = bool(cwd) and cwd == callee.cwd
                same_prompt = _prompt_matches(prompt, callee.conv)
                if not (same_cwd or same_prompt):
                    continue
                score = 74 if same_cwd and same_prompt else (65 if same_cwd else 55)
                score += round(15 * (1 - abs(callee.started - inv.epoch) / _CROSS_WINDOW_AFTER))
                signal = "cwd+prompt" if same_cwd and same_prompt else ("cwd" if same_cwd else "prompt")
                propose(node, member, callee, score, signal, inv.epoch, True, inv)

    used: set[Any] = set()
    for _, edge, launch in sorted(candidates, key=lambda c: c[0]):
        if edge.callee.parent or (launch is not None and launch in used):
            continue
        ancestor: _CrossNode | None = edge.caller
        while ancestor is not None and ancestor is not edge.callee:
            ancestor = ancestor.parent.caller if ancestor.parent else None
        if ancestor is not None:
            continue
        if launch is not None:
            used.add(launch)
        edge.callee.parent = edge
        edge.caller.children.append(edge)


_CROSS_METRICS = (("", 0), ("net", 1), ("weighted", 2))


def _cross_key(prefix: str, name: str) -> str:
    return prefix + name[0].upper() + name[1:] if prefix else name


def _cross_shares(tokens: dict[str, int]) -> dict[str, float]:
    total = sum(tokens.values())
    return {pid: round(value / total * 100.0, 1) if total else 0.0 for pid, value in tokens.items()}


def build_cross_runs(
    provider_conversations: dict[str, list[dict[str, Any]]],
    *,
    specs: Any = None,
    signals: Callable[[str, str], Any] | None = None,
    account_for: Callable[[str, dict[str, Any]], tuple[str, str]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Detect which sessions launched which, across all ordered provider pairs.

    `signals(provider, member_id)` returns (ids, invocations) recorded by a parser. Conversations
    may instead carry outboundIds {provider: [ids]} and outboundInvocations [{command, epoch, cwd}].
    Adds crossRun (caller side) and crossLink (callee side) to the conversations in place.
    """
    table = _cross_specs(specs)
    for pid in provider_conversations:
        table.setdefault(pid, ProviderCrossSpec(id=pid, display_name=""))
    rank = {pid: index for index, pid in enumerate(table)}
    names = {pid: _cross_provider_meta(spec)["displayName"] for pid, spec in table.items()}
    nodes: dict[tuple[str, str], _CrossNode] = {}
    for pid, conversations in provider_conversations.items():
        for conv in conversations or []:
            node = _cross_node(table[pid], conv, signals, table)
            if node:
                nodes[node.key] = node
    _match_cross_edges(nodes, table)

    def ordered(pids: Any) -> list[str]:
        return sorted(set(pids), key=rank.__getitem__)

    def recent_first(node: _CrossNode) -> tuple[bool, float]:
        return not node.running, -node.updated

    def direction(caller: str, callee_levels: list[list[str]]) -> tuple[str, str]:
        levels = [[caller], *callee_levels]
        return ("->".join("+".join(level) for level in levels),
                " → ".join(" + ".join(names[pid] for pid in level) for level in levels))

    def account(node: _CrossNode) -> dict[str, str]:
        aid, name = account_for(node.provider, node.conv) if account_for else (node.conv.get("accountId") or "", "")
        return {"id": str(aid or ""), "name": str(name or aid or "")}

    runs: list[dict[str, Any]] = []
    all_edges: list[_CrossEdge] = []
    totals: list[dict[str, int]] = [{}, {}, {}]
    for root in nodes.values():
        if root.parent or not root.children:
            continue
        members_of_run = [root]
        run_edges: list[_CrossEdge] = []
        for node in members_of_run:  # grows while iterating: breadth-first by depth
            node.children.sort(key=lambda e: recent_first(e.callee))
            for edge in node.children:
                edge.callee.depth = node.depth + 1
                members_of_run.append(edge.callee)
                run_edges.append(edge)
        all_edges.extend(run_edges)

        involved = [root.provider, *(p for p in ordered(n.provider for n in members_of_run) if p != root.provider)]
        by_provider = {pid: sorted((n for n in members_of_run if n.provider == pid), key=recent_first)
                       for pid in involved}
        levels: list[list[str]] = []
        for depth in range(1, max(n.depth for n in members_of_run) + 1):
            levels.append(ordered(n.provider for n in members_of_run if n.depth == depth))
        code, label = direction(root.provider, levels)
        cross_id = f"cross-{root.id}" if root.provider == "antigravity" else f"cross-{root.provider}-{root.id}"
        running = any(n.running for n in members_of_run)

        generic: dict[str, Any] = {}
        legacy: dict[str, Any] = {}
        for prefix, index in _CROSS_METRICS:
            tokens = {pid: sum(n.tokens[index] for n in group) for pid, group in by_provider.items()}
            shares = _cross_shares(tokens)
            combined = sum(tokens.values())
            if len(by_provider[root.provider]) == 1:
                callee_share = round(sum(v for pid, v in shares.items() if pid != root.provider), 1)
            else:
                callee_share = round((combined - root.tokens[index]) / combined * 100.0, 1) if combined else 0.0
            for pid, value in tokens.items():
                totals[index][pid] = totals[index].get(pid, 0) + value
            generic[_cross_key(prefix, "providerTokens")] = tokens
            generic[_cross_key(prefix, "providerShares")] = shares
            generic[_cross_key(prefix, "calleeSharePct")] = callee_share
            legacy[_cross_key(prefix, "combinedTokens")] = combined
            legacy[_cross_key(prefix, "targetBandOk")] = 30.0 <= callee_share <= 70.0
            for pid in VALID_PROVIDERS:
                legacy[_cross_key(prefix, f"{pid}Tokens")] = tokens.get(pid, 0)
                legacy[_cross_key(prefix, f"{pid}SharePct")] = shares.get(pid, 0.0)
        legacy["externalSharePct"] = generic["calleeSharePct"]
        for pid in ("codex", "claude"):
            legacy[f"{pid}Count"] = len(by_provider.get(pid, ()))
            legacy[f"{pid}SessionIds"] = [n.id for n in by_provider.get(pid, ())]

        def edge_record(edge: _CrossEdge) -> dict[str, Any]:
            edge_code, edge_label = direction(edge.caller.provider, [[edge.callee.provider]])
            return {
                "callerProvider": edge.caller.provider,
                "callerId": edge.caller.id,
                "callerTitle": edge.caller.title,
                "callerMemberId": edge.member.id,
                "callerRole": edge.member.role,
                "calleeProvider": edge.callee.provider,
                "calleeId": edge.callee.id,
                "calleeTitle": edge.callee.title,
                "directionCode": edge_code,
                "directionLabel": edge_label,
                "confidence": edge.confidence,
                "matchSignal": edge.signal,
                "deltaSeconds": round(edge.delta, 1) if edge.delta is not None else None,
                "depth": edge.callee.depth,
            }

        def tree_record(node: _CrossNode) -> dict[str, Any]:
            session = _cross_compact_session(node.spec, node.conv)
            record = {
                **{k: session[k] for k in ("id", "title", "projectName", "model", "effort", "status", "isRunning",
                                           "netTokens", "weightedTokens", "cacheHitPct", "turns", "subagentCount")},
                "provider": node.provider,
                "depth": node.depth,
                "totalTokens": node.tokens[0],
                "ownTokens": session["totalTokens"],
                "children": [tree_record(edge.callee) for edge in node.children],
            }
            if node.parent:
                record.update(callerMemberId=node.parent.member.id, callerRole=node.parent.member.role,
                              callerIsRoot=node.parent.member.is_root, callerMemberTitle=node.parent.member.title,
                              confidence=node.parent.confidence, matchSignal=node.parent.signal)
            return record

        shared = {**generic, **legacy, "providersInvolved": involved}
        for node in members_of_run:
            if node.children:
                launchers = {edge.member.id: edge.member.conv for edge in node.children}
                launchers[node.id] = node.conv
                for mid, conv in launchers.items():
                    own = [e for e in node.children if mid == node.id or e.member.id == mid]
                    callees = ordered(e.callee.provider for e in own)
                    own_code, own_label = direction(node.provider, [callees])
                    conv["crossRun"] = {
                        **shared,
                        "id": cross_id,
                        "crossId": cross_id,
                        "isRunning": running,
                        "callerProvider": node.provider,
                        "callerId": node.id,
                        "callerTitle": node.title,
                        "calleeProviders": callees,
                        "calleeIds": [e.callee.id for e in own],
                        "directionCode": own_code,
                        "directionLabel": own_label,
                    }
                    if node.provider == "antigravity" and mid != node.id:
                        for pid, key in (("codex", "spawnedCodexIds"), ("claude", "spawnedClaudeIds")):
                            spawned = [e.callee.id for e in own if e.callee.provider == pid]
                            if spawned:
                                conv[key] = spawned
            if node.parent:
                caller_is_ag = node.parent.caller.provider == "antigravity"
                link = {
                    **shared,
                    **edge_record(node.parent),
                    "crossId": cross_id,
                    "isRunning": running,
                    "rootProvider": root.provider,
                    "rootId": root.id,
                    "rootTitle": root.title,
                    "rootAgId": root.id if root.provider == "antigravity" else "",
                    "rootAgTitle": root.title if root.provider == "antigravity" else "",
                    "spawnerAgId": node.parent.member.id if caller_is_ag else "",
                    "spawnerRole": node.parent.member.role,
                }
                for conv in (node.conv, *_cross_subs(node.conv)):
                    conv["crossLink"] = link

        sessions = {pid: [_cross_compact_session(n.spec, n.conv) for n in group]
                    for pid, group in by_provider.items()}
        accounts = {pid: account(group[0]) for pid, group in by_provider.items()}
        workers: list[dict[str, Any]] = []
        if root.provider == "antigravity":
            for member in root.members:
                own = [e.callee for e in root.children if e.member.id == member.id]
                if not own:
                    continue
                raw, net, weighted = _cross_token_metrics_ag(member.conv.get("metrics") or member.conv)
                workers.append({
                    "agId": member.id, "agRole": member.role, "agTitle": member.title, "isRoot": member.is_root,
                    "isRunning": member.conv.get("runState") == "RUN_STATE_RUNNING",
                    "agTokens": raw, "agNetTokens": net, "agWeightedTokens": weighted,
                    **{f"{pid}Sessions": [_cross_compact_session(n.spec, n.conv) for n in own if n.provider == pid]
                       for pid in ("claude", "codex")},
                })
            workers.sort(key=lambda w: (not w["isRunning"], not w["isRoot"], -w["agTokens"]))
        started = [n.started for n in members_of_run if n.started > 0.0]
        updated = max(n.updated for n in members_of_run)
        runs.append({
            "id": cross_id,
            "title": root.title,
            "status": "RUNNING" if running else "IDLE",
            "isRunning": running,
            "startedAt": int(min(started) if started else updated),
            "updatedAt": int(updated),
            "callerProvider": root.provider,
            "callerId": root.id,
            "callerTitle": root.title,
            "calleeProviders": list(dict.fromkeys(pid for level in levels for pid in level)),
            "directionCode": code,
            "directionLabel": label,
            "maxDepth": len(levels),
            "edges": [edge_record(edge) for edge in run_edges],
            "tree": tree_record(root),
            "providerCounts": {pid: len(group) for pid, group in by_provider.items()},
            "providerAccounts": accounts,
            "providerSessions": sessions,
            **shared,
            "rootAntigravityId": root.id if root.provider == "antigravity" else "",
            **{f"{pid}Account{field.title()}": accounts.get(pid, {}).get(field, "")
               for pid in VALID_PROVIDERS for field in ("id", "name")},
            "claudeSessions": sessions.get("claude", []),
            "spawnerWorkers": workers,
        })
    runs.sort(key=lambda run: (not run["isRunning"], -run["updatedAt"]))

    directions: dict[tuple[str, str], int] = {}
    for edge in all_edges:
        pair = edge.caller.provider, edge.callee.provider
        directions[pair] = directions.get(pair, 0) + 1
    summary: dict[str, Any] = {
        "totalRuns": len(runs),
        "runningRuns": sum(run["isRunning"] for run in runs),
        "providersInvolved": ordered(totals[0]),
        "directions": [
            {"callerProvider": a, "calleeProvider": b, "count": count,
             **dict(zip(("directionCode", "directionLabel"), direction(a, [[b]])))}
            for (a, b), count in sorted(directions.items(), key=lambda d: (-d[1], rank[d[0][0]], rank[d[0][1]]))
        ],
    }
    for prefix, index in _CROSS_METRICS:
        tokens = {pid: totals[index][pid] for pid in summary["providersInvolved"]}
        shares = _cross_shares(tokens)
        summary[_cross_key(prefix, "providerTokens")] = tokens
        summary[_cross_key(prefix, "providerShares")] = shares
        summary[_cross_key(prefix, "combinedTokens")] = sum(tokens.values())
        for pid in VALID_PROVIDERS:
            summary[_cross_key(prefix, f"{pid}Tokens")] = tokens.get(pid, 0)
            if pid != "antigravity":
                summary["overall" + prefix.title() + pid.title() + "SharePct"] = shares.get(pid, 0.0)
    return runs, summary


_CODEX_ENV_CTX_RE = re.compile(
    r"<environment_context\b[^>]*>.*?</environment_context>", re.DOTALL | re.IGNORECASE
)
_CODEX_INSTR_RE = re.compile(
    r"<INSTRUCTIONS\b[^>]*>.*?</INSTRUCTIONS>", re.DOTALL | re.IGNORECASE
)
_CODEX_INJECTED_PREFIXES: tuple[str, ...] = (
    "# agents.md instructions",
    "agents.md instructions for",
    "<instructions>",
    "<environment_context>",
    "<permissions instructions>",
    "<collaboration_mode>",
    "<turn_aborted>",
    "<user_instructions>",
    "<system_instruction>",
    "<skill>",
)


def _extract_codex_message_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict):
                txt = item.get("text")
                if isinstance(txt, str) and txt:
                    parts.append(txt)
            elif isinstance(item, str) and item:
                parts.append(item)
        return "\n".join(parts)
    return ""


def _extract_codex_user_title(raw_text: str, max_len: int = 100) -> str:
    """Return a clean user prompt title or '' if the message is injected boilerplate."""
    if not raw_text:
        return ""
    stripped = raw_text.strip()
    if not stripped:
        return ""
    low = stripped.lower()
    for pref in _CODEX_INJECTED_PREFIXES:
        if low.startswith(pref):
            # Try stripping known XML wrappers in case a real prompt follows them
            cleaned = _CODEX_ENV_CTX_RE.sub("", stripped)
            cleaned = _CODEX_INSTR_RE.sub("", cleaned).strip()
            if not cleaned:
                return ""
            low_c = cleaned.lower()
            if any(low_c.startswith(p) for p in _CODEX_INJECTED_PREFIXES):
                return ""
            if pref.startswith("# agents.md") or pref.startswith("agents.md"):
                return ""
            stripped = cleaned
            break
    if "<instructions>" in stripped[:400].lower() and "# agents.md" in stripped[:200].lower():
        return ""
    return _clean_title(stripped, max_len=max_len)


def _normalize_codex_rate_limits(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    primary = raw.get("primary")
    secondary = raw.get("secondary")
    out: dict[str, Any] = {
        "planType": str(raw.get("plan_type") or ""),
        "limitId": str(raw.get("limit_id") or ""),
        "rateLimitReachedType": str(raw.get("rate_limit_reached_type") or ""),
    }
    for key, src in (("primary", primary), ("secondary", secondary)):
        if isinstance(src, dict):
            used = src.get("used_percent")
            used_f = None
            if used is not None and not isinstance(used, bool):
                try:
                    v = float(used)
                    if math.isfinite(v):
                        used_f = max(0.0, min(100.0, v))
                except (TypeError, ValueError, OverflowError):
                    used_f = None
            default = 300 if key == "primary" else 10080
            try:
                win_min = int(src.get("window_minutes") or default)
                if not 0 < win_min <= 525600:
                    win_min = default
            except (TypeError, ValueError, OverflowError):
                win_min = default
            resets_at = _parse_epoch_value(src.get("resets_at"))
            out[key] = {
                "usedPercent": used_f,
                "windowMinutes": win_min,
                "resetsAt": int(round(resets_at)) if resets_at > 0.0 else 0,
            }
        else:
            out[key] = None
    return out


def _is_primary_codex_limit_id(limit_id: str) -> bool:
    """The main Codex quota is reported as limit_id 'codex', or without an id by older CLIs."""
    return str(limit_id or "").strip().lower() in ("", "codex")


def _codex_window_valid(window: Any) -> bool:
    return isinstance(window, dict) and window.get("usedPercent") is not None


def _codex_account_fingerprint(account: dict[str, Any]) -> tuple[Any, ...]:
    """Fields whose change must push an SSE snapshot. snapshotAgeSeconds is left out on purpose:
    it ticks every second and clients derive the live age from lastUpdatedAt."""
    return tuple(
        account.get(key)
        for key in (
            "id", "name", "active", "planType",
            "remaining5hPct", "resets5hAt", "reset5hExpired",
            "remaining7dPct", "resets7dAt", "reset7dExpired",
            "tokens5h", "tokens7d",
            "hasPrimaryTelemetry", "hasSecondaryTelemetry", "primaryUpdatedAt", "secondaryUpdatedAt",
            "hasTelemetry", "lastUpdatedAt", "limitId", "rateLimitReachedType", "quotaSource",
            "externalUsageDetected", "externalJumpCount", "lastExternalJumpAt",
            "sharedMode", "sharedAccountEffective", "sharedAccountSource", "externalReason",
        )
    )


_CODEX_RESET_TOLERANCE = 120


def _merge_codex_rate_limits(
    prev_entry: tuple[float, str, dict[str, Any]] | None,
    new_ep: float,
    new_at: str,
    new_rl: dict[str, Any],
) -> tuple[float, str, dict[str, Any]]:
    """Merge two Codex rate_limits observations of one account.

    Each limit_id is its own quota bucket, so windows are only combined within one bucket. Between
    buckets, a side with real windows beats a null-window event (e.g. limit_id='premium') and the
    primary 'codex' bucket beats any other. Within a bucket the higher usedPercent of the same
    resetsAt window wins, because parallel codex exec processes emit slightly out-of-order headers.
    The returned epoch belongs to the observation that supplied the windows."""
    new_rl = dict(new_rl)
    for key in ("primary", "secondary"):
        if _codex_window_valid(new_rl.get(key)):
            new_rl.setdefault(key + "UpdatedAt", new_at)
    if prev_entry is None:
        return new_ep, new_at, new_rl

    prev_ep, prev_at, prev_rl = prev_entry
    new_is_later = new_ep >= prev_ep
    later, earlier = (new_rl, prev_rl) if new_is_later else (prev_rl, new_rl)
    prev_id = str(prev_rl.get("limitId") or "")
    new_id = str(new_rl.get("limitId") or "")
    prev_primary = _is_primary_codex_limit_id(prev_id)
    new_primary = _is_primary_codex_limit_id(new_id)
    same_bucket = (prev_primary and new_primary) or prev_id.strip().lower() == new_id.strip().lower()
    prev_has = any(_codex_window_valid(prev_rl.get(k)) for k in ("primary", "secondary"))
    new_has = any(_codex_window_valid(new_rl.get(k)) for k in ("primary", "secondary"))

    if prev_has != new_has:
        new_owns = new_has
    elif prev_primary != new_primary:
        new_owns = new_primary
    else:
        new_owns = new_is_later
    if new_owns:
        own_ep, own_at, own_rl, own_id, other_at, other_id = new_ep, new_at, new_rl, new_id, prev_at, prev_id
    else:
        own_ep, own_at, own_rl, own_id, other_at, other_id = prev_ep, prev_at, prev_rl, prev_id, new_at, new_id

    merged: dict[str, Any] = {
        "planType": later.get("planType") or earlier.get("planType") or "",
        "limitId": own_id or (other_id if same_bucket else ""),
        "rateLimitReachedType": later.get("rateLimitReachedType") or earlier.get("rateLimitReachedType") or "",
    }

    combine = same_bucket and prev_has and new_has
    for key in ("primary", "secondary"):
        pw, nw = prev_rl.get(key), new_rl.get(key)
        stamp = key + "UpdatedAt"
        source = own_rl
        if combine:
            if not _codex_window_valid(nw):
                source = prev_rl
            elif not _codex_window_valid(pw):
                source = new_rl
            else:
                pr, nr = pw["resetsAt"], nw["resetsAt"]
                if abs(nr - pr) > _CODEX_RESET_TOLERANCE:
                    source = new_rl if nr > pr else prev_rl
                    merged["rateLimitReachedType"] = source.get("rateLimitReachedType") or ""
                elif not pr and not nr:
                    source = new_rl if new_ep >= _parse_epoch_value(prev_rl.get(stamp)) else prev_rl
                elif pw["usedPercent"] != nw["usedPercent"]:
                    source = new_rl if nw["usedPercent"] > pw["usedPercent"] else prev_rl
        merged[key] = source.get(key)
        merged[stamp] = source.get(stamp) or ""

    return (own_ep, own_at or other_at, merged)


_CODEX_LIFECYCLE_EVENTS = ("task_started", "task_complete", "turn_aborted", "user_message")


def _codex_token_count_payload(rec: dict[str, Any]) -> dict[str, Any] | None:
    """Find the token_count body of a rollout record, whichever wrapper it is nested in."""
    if rec.get("type") in ("session_meta", "turn_context", "response_item"):
        return None
    payload = rec.get("payload")
    nested = payload.get("msg") if isinstance(payload, dict) else None
    for body in (payload, nested, rec.get("msg"), rec):
        if not isinstance(body, dict):
            continue
        kind = body.get("type")
        if kind == "token_count" or (
            rec.get("type") == "event_msg" and isinstance(body.get("rate_limits"), dict)
            and kind in (*_CODEX_LIFECYCLE_EVENTS, "quota_update", "rate_limits", "rate_limit_update")
        ):
            return body
    return None


class CodexTranscriptState:
    """Incrementally maintained telemetry for a single Codex rollout .jsonl session file."""

    __slots__ = (
        "path",
        "session_id",
        "offset",
        "size",
        "mtime_ns",
        "mtime",
        "meta_parsed",
        "started_at",
        "started_epoch",
        "cwd",
        "project_name",
        "originator",
        "cli_version",
        "source_type",
        "is_subagent",
        "parent_thread_id",
        "agent_nickname",
        "agent_path",
        "agent_role",
        "model",
        "effort",
        "user_title",
        "total_input_tokens",
        "total_cached_input_tokens",
        "total_output_tokens",
        "total_reasoning_tokens",
        "total_tokens",
        "context_used",
        "context_window",
        "last_task_event",
        "last_activity_at",
        "last_activity_epoch",
        "last_rate_limits",
        "last_rate_limits_epoch",
        "last_rate_limits_at",
        "rate_limit_events", "rate_buckets", "rate_history", "token_hours", "_file_id",
        "turn_count",
        "turns",
        "_pending_tools",
        "_prev_cum_in",
        "_prev_cum_cached",
        "_prev_cum_out",
        "_prev_cum_reasoning",
        "_prev_cum_total",
        "outbound",
    )

    @property
    def outbound_ids(self) -> dict[tuple[str, str], tuple[float, str]]:
        return self.outbound.ids

    @property
    def outbound_invocations(self) -> list[OutboundInvocation]:
        return self.outbound.invocations

    def __init__(self, path: Path) -> None:
        self.path = path
        self.session_id = ""
        self.reset()

    def _fallback_session_id(self) -> str:
        m = UUID_RE.findall(self.path.stem)
        if m:
            return m[-1]
        return self.path.stem

    def reset(self) -> None:
        self.session_id = self._fallback_session_id()
        self.offset = 0
        self.size = -1
        self.mtime_ns = -1
        self.mtime = 0.0
        self.meta_parsed = False
        self.started_at = ""
        self.started_epoch = 0.0
        self.cwd = ""
        self.project_name = ""
        self.originator = ""
        self.cli_version = ""
        self.source_type = ""
        self.is_subagent = False
        self.parent_thread_id = ""
        self.agent_nickname = ""
        self.agent_path = ""
        self.agent_role = ""
        self.model = ""
        self.effort = ""
        self.user_title = ""
        self.total_input_tokens = 0
        self.total_cached_input_tokens = 0
        self.total_output_tokens = 0
        self.total_reasoning_tokens = 0
        self.total_tokens = 0
        self.context_used = 0
        self.context_window = 0
        self.last_task_event = ""
        self.last_activity_at = ""
        self.last_activity_epoch = 0.0
        self.last_rate_limits: dict[str, Any] | None = None
        self.last_rate_limits_epoch = 0.0
        self.last_rate_limits_at = ""
        # Every rate_limits observation: (epoch, timestamp, normalized limits, tokens of its turn).
        # Tokens are 0 for info=null events, which report the quota before a turn has finished.
        self.rate_limit_events: list[tuple[float, str, dict[str, Any], int]] = []
        self.rate_buckets = {}
        self.rate_history = []
        # Compact numeric points within each hour retain exact switch and reset boundaries.
        self.token_hours = {}
        self._file_id = None
        self.turn_count = 0
        self.turns: list[dict[str, Any]] = []
        self._pending_tools: list[str] = []
        self._prev_cum_in = 0
        self._prev_cum_cached = 0
        self._prev_cum_out = 0
        self._prev_cum_reasoning = 0
        self._prev_cum_total = 0
        self.outbound = OutboundRecorder("codex")

    def _record_outbound(self, payload: dict[str, Any], epoch: float) -> None:
        """Collect launches and callee IDs from one tool call or tool output record."""
        kind = str(payload.get("type") or "")
        call_id = str(payload.get("call_id") or payload.get("id") or "")
        if kind.endswith("_output"):
            self.outbound.output(_flatten_text(payload.get("output")), epoch, call_id)
            return
        name = str(payload.get("name") or "shell")
        raw = payload.get("action") if kind == "local_shell_call" else payload.get("arguments", payload.get("input"))
        if isinstance(raw, str) and raw.lstrip().startswith("{"):
            try:
                raw = json.loads(raw)
            except ValueError:
                pass
        if isinstance(raw, dict):
            command, cwd = _tool_command(name, raw)
            self.outbound.call(name, command, cwd or self.cwd, epoch, call_id)
        elif isinstance(raw, str):
            # Code-mode tools wrap the shell command in a script: exec_command({cmd: "..."})
            raw = raw[:_CROSS_MAX_COMMAND]
            is_script = name != "apply_patch" and re.search(r"\b(?:exec_command|run_command|shell\w*)\s*\(", raw)
            commands = _JS_COMMAND_RE.findall(raw) if is_script else []
            cwd = _JS_CWD_RE.search(raw)
            where = _js_string(cwd[1]) if cwd else self.cwd
            if commands:
                self.outbound.call(name, "\n".join(map(_js_string, commands)), where, epoch, call_id)
            elif re.search(r"bash|shell|command|terminal", name, re.I):
                self.outbound.call(name, raw, where, epoch, call_id)
            else:
                self.outbound.call(name, "", where, epoch, call_id)

        else:
            self.outbound.call(name, "", self.cwd, epoch, call_id)

    def _set_cwd(self, raw_cwd: Any) -> None:
        c = str(raw_cwd or "").strip()
        if not c:
            return
        self.cwd = c
        cleaned = c.rstrip("/\\")
        if cleaned:
            base = os.path.basename(cleaned.replace("\\", "/"))
            self.project_name = base or cleaned

    def update(self, now=None) -> bool:
        """Read only newly appended lines from Codex rollout jsonl. Returns True if changed."""
        now = time.time() if now is None else now
        if self.outbound.rev != _cross_keywords(self.outbound.caller)[0]:
            self.reset()  # a provider was (un)registered: old lines may now hold signals
        try:
            st = self.path.stat()
        except OSError:
            return False

        identity = st.st_dev, st.st_ino
        if self._file_id == identity and st.st_size == self.size and st.st_mtime_ns == self.mtime_ns:
            return False
        if self._file_id != identity or st.st_size <= self.size:
            self.reset()
        self._file_id = identity

        is_zst = self.path.name.endswith(".zst")
        if is_zst:
            zstd_exe = shutil.which("zstd")
            if not zstd_exe:
                self.size = st.st_size
                self.mtime_ns = st.st_mtime_ns
                return False
            self.reset()
            self._file_id = identity
            try:
                proc = subprocess.run(
                    [zstd_exe, "-dc", "--", str(self.path)],
                    capture_output=True,
                    timeout=15,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0,
                )
                if proc.returncode != 0 or not proc.stdout:
                    self.size = st.st_size
                    self.mtime_ns = st.st_mtime_ns
                    return False
                raw = proc.stdout
            except Exception:
                return False
            self.mtime = float(st.st_mtime)
            chunk = raw
            self.offset = len(raw)
            self.size = st.st_size
            self.mtime_ns = st.st_mtime_ns
        else:
            if st.st_size < self.offset:
                self.reset()

            try:
                with self.path.open("rb") as f:
                    f.seek(self.offset)
                    raw = f.read()
            except OSError:
                return False

            self.mtime = float(st.st_mtime)
            if not raw:
                self.size = st.st_size
                self.mtime_ns = st.st_mtime_ns
                return False

            last_nl = raw.rfind(b"\n")
            if last_nl == -1:
                return False

            chunk = raw[: last_nl + 1]
            self.offset += len(chunk)
            self.size = st.st_size
            self.mtime_ns = st.st_mtime_ns

        changed = False
        for line_bytes in chunk.splitlines():
            if not line_bytes.strip():
                continue

            # Fast byte pre-filter: skip large tool outputs and assistant prose
            is_meta = (not self.meta_parsed) and (b'"session_meta"' in line_bytes)
            is_tc = b'"turn_context"' in line_bytes
            is_ev = b'"event_msg"' in line_bytes and (
                b'"token_count"' in line_bytes
                or b'"task_started"' in line_bytes
                or b'"task_complete"' in line_bytes
                or b'"turn_aborted"' in line_bytes
                or (not self.user_title and b'"user_message"' in line_bytes)
            )
            is_user_resp = (
                (not self.user_title)
                and (b'"response_item"' in line_bytes)
                and (b'"user"' in line_bytes)
            )
            is_tool_resp = (
                (b'"response_item"' in line_bytes)
                and (b'"function_call"' in line_bytes or b'"custom_tool_call"' in line_bytes)
            )
            # Tool outputs are only parsed when they mention another registered provider
            is_outbound = (
                b'"response_item"' in line_bytes
                and (is_tool_resp or b'_call_output"' in line_bytes or b'"local_shell_call"' in line_bytes)
                and (is_tool_resp or b'"local_shell_call"' in line_bytes or _has_cross_keyword(line_bytes, "codex"))
            )
            # Quota records are never skipped, whatever their spacing or event wrapper. Quoted copies
            # inside tool output are escaped (\"token_count\"), so they do not match.
            is_quota = b'"token_count"' in line_bytes or b'"rate_limits"' in line_bytes
            if not (is_meta or is_tc or is_ev or is_user_resp or is_tool_resp or is_outbound or is_quota):
                continue

            try:
                rec = json.loads(line_bytes.decode("utf-8", errors="replace"))
            except (ValueError, RecursionError):
                continue
            if not isinstance(rec, dict):
                continue

            try:
                changed = True
                token_payload = _codex_token_count_payload(rec) if is_quota else None
                rec_type = "event_msg" if token_payload is not None else (rec.get("type") or "")
                ts_str = str(rec.get("timestamp") or "")
                ts_ep = _iso_to_epoch(ts_str) if ts_str else 0.0
                if ts_ep > now + 30:
                    continue
                if ts_ep > self.last_activity_epoch:
                    self.last_activity_epoch = ts_ep
                    self.last_activity_at = ts_str
                payload = token_payload if token_payload is not None else rec.get("payload")
                if not isinstance(payload, dict):
                    continue

                if rec_type == "session_meta" and not self.meta_parsed:
                    self.meta_parsed = True
                    sid = str(payload.get("id") or "").strip()
                    if sid:
                        self.session_id = sid
                    meta_ts = str(payload.get("timestamp") or ts_str or "")
                    if meta_ts:
                        self.started_at = meta_ts
                        self.started_epoch = _iso_to_epoch(meta_ts)
                    self._set_cwd(payload.get("cwd"))
                    self.originator = str(payload.get("originator") or "")
                    self.cli_version = str(payload.get("cli_version") or "")
                    src = payload.get("source")
                    if isinstance(src, str):
                        self.source_type = src
                    elif isinstance(src, dict):
                        sub = src.get("subagent")
                        if isinstance(sub, dict):
                            tspawn = sub.get("thread_spawn")
                            if isinstance(tspawn, dict):
                                self.source_type = "thread_spawn"
                                self.is_subagent = True
                                self.parent_thread_id = str(tspawn.get("parent_thread_id") or "").strip()
                                self.agent_nickname = str(tspawn.get("agent_nickname") or "").strip()
                                self.agent_path = str(tspawn.get("agent_path") or "").strip()
                                self.agent_role = str(tspawn.get("agent_role") or "").strip()
                            else:
                                other = sub.get("other")
                                self.source_type = f"subagent:{other}" if other else "subagent"
                        else:
                            self.source_type = next(iter(src.keys()), "")

                elif rec_type == "turn_context":
                    mod = str(payload.get("model") or "").strip()
                    if mod:
                        self.model = mod
                    eff = str(payload.get("effort") or "").strip()
                    if eff:
                        self.effort = eff
                    if not self.cwd:
                        self._set_cwd(payload.get("cwd"))

                elif rec_type == "response_item":
                    if not self.user_title and payload.get("role") == "user":
                        raw_txt = _extract_codex_message_text(payload.get("content"))
                        title = _extract_codex_user_title(raw_txt, max_len=100)
                        if title:
                            self.user_title = title
                    elif payload.get("type") in ("function_call", "custom_tool_call"):
                        tname = str(payload.get("name") or "").strip()[:64]
                        if tname and len(self._pending_tools) < 24:
                            self._pending_tools.append(tname)
                    if is_outbound and str(payload.get("type") or "").endswith(("_call", "_call_output")):
                        self._record_outbound(payload, ts_ep)

                elif rec_type == "event_msg":
                    ev_type = str(payload.get("type") or "")
                    if ev_type in ("task_started", "task_complete", "turn_aborted"):
                        self.last_task_event = ev_type
                    elif ev_type == "user_message" and not self.user_title:
                        raw_txt = str(payload.get("message") or "")
                        title = _extract_codex_user_title(raw_txt, max_len=100)
                        if title:
                            self.user_title = title
                    if token_payload is not None:
                        rl_norm = _normalize_codex_rate_limits(payload.get("rate_limits"))
                        obs_ep = ts_ep if ts_ep > 0.0 else self.mtime
                        obs_at = ts_str or _epoch_to_iso(obs_ep)
                        if rl_norm is not None:
                            prev_entry = (
                                (self.last_rate_limits_epoch, self.last_rate_limits_at, self.last_rate_limits)
                                if self.last_rate_limits is not None
                                else None
                            )
                            m_ep, m_at, m_rl = _merge_codex_rate_limits(prev_entry, obs_ep, obs_at, rl_norm)
                            self.last_rate_limits = m_rl
                            self.last_rate_limits_epoch = m_ep
                            self.last_rate_limits_at = m_at

                        turn_tokens = 0
                        info = payload.get("info") if ev_type == "token_count" else None
                        if isinstance(info, dict):
                            tot_u = info.get("total_token_usage")
                            last_u = info.get("last_token_usage")
                            ctx_win = int(info.get("model_context_window") or 0)
                            if ctx_win > 0:
                                self.context_window = ctx_win

                            if isinstance(tot_u, dict):
                                cum_in = int(tot_u.get("input_tokens") or 0)
                                cum_cached = int(tot_u.get("cached_input_tokens") or 0)
                                cum_out = int(tot_u.get("output_tokens") or 0)
                                cum_reas = int(tot_u.get("reasoning_output_tokens") or 0)
                                cum_tot = int(tot_u.get("total_tokens") or (cum_in + cum_out))
                            else:
                                cum_in = self.total_input_tokens
                                cum_cached = self.total_cached_input_tokens
                                cum_out = self.total_output_tokens
                                cum_reas = self.total_reasoning_tokens
                                cum_tot = self.total_tokens

                            self.total_input_tokens = cum_in
                            self.total_cached_input_tokens = cum_cached
                            self.total_output_tokens = cum_out
                            self.total_reasoning_tokens = cum_reas
                            self.total_tokens = cum_tot

                            if isinstance(last_u, dict):
                                t_in = int(last_u.get("input_tokens") or 0)
                                t_cached = int(last_u.get("cached_input_tokens") or 0)
                                t_out = int(last_u.get("output_tokens") or 0)
                                t_reas = int(last_u.get("reasoning_output_tokens") or 0)
                                t_tot = int(last_u.get("total_tokens") or (t_in + t_out))
                            else:
                                t_in = max(0, cum_in - self._prev_cum_in)
                                t_cached = max(0, cum_cached - self._prev_cum_cached)
                                t_out = max(0, cum_out - self._prev_cum_out)
                                t_reas = max(0, cum_reas - self._prev_cum_reasoning)
                                t_tot = max(0, cum_tot - self._prev_cum_total)

                            if t_tot > 0:
                                self.context_used = t_tot
                            # Last-token usage can be replayed with refreshed quota headers.
                            turn_tokens = max(0, cum_tot - self._prev_cum_total)

                            if turn_tokens > 0:
                                if obs_ep >= now - 14 * 86400:
                                    self.token_hours.setdefault(int(obs_ep // 3600), []).append(
                                        (obs_ep, t_tot, t_in, t_cached, t_out))
                                self._prev_cum_in = cum_in
                                self._prev_cum_cached = cum_cached
                                self._prev_cum_out = cum_out
                                self._prev_cum_reasoning = cum_reas
                                self._prev_cum_total = cum_tot
                                self.turn_count += 1
                                eff_win = self.context_window
                                t_ctx_pct = (
                                    round(min(100.0, (t_tot / eff_win) * 100.0), 1)
                                    if eff_win > 0
                                    else 0.0
                                )
                                t_cache_pct = (
                                    round(min(100.0, (t_cached / t_in) * 100.0), 1)
                                    if t_in > 0
                                    else 0.0
                                )
                                self.turns.append(
                                    {
                                        "index": self.turn_count,
                                        "timestamp": obs_at,
                                        "epoch": obs_ep,
                                        "model": self.model,
                                        "effort": self.effort,
                                        "inputTokens": t_in,
                                        "cachedInputTokens": t_cached,
                                        "outputTokens": t_out,
                                        "reasoningTokens": t_reas,
                                        "totalTokens": t_tot,
                                        "cumulativeTotalTokens": cum_tot,
                                        "contextUsed": t_tot,
                                        "contextWindow": eff_win,
                                        "contextPct": t_ctx_pct,
                                        "cacheHitPct": t_cache_pct,
                                        "tools": list(self._pending_tools),
                                        "rateLimits": rl_norm,
                                    }
                                )
                                self._pending_tools = []
                                if len(self.turns) > 500:
                                    self.turns = self.turns[-500:]

                        if rl_norm is not None:
                            bucket = str(rl_norm.get("limitId") or "codex").lower().strip()
                            self.rate_buckets[bucket] = _merge_codex_rate_limits(
                                self.rate_buckets.get(bucket), obs_ep, obs_at, rl_norm)
                            event = obs_ep, obs_at, rl_norm, turn_tokens
                            self.rate_limit_events.append(event)
                            if obs_ep >= now - 14 * 86400:
                                self.rate_history.append(event)
                            if len(self.rate_limit_events) > 500:
                                del self.rate_limit_events[:-500]

            except (ValueError, TypeError, OverflowError):
                continue

        return changed

    def is_running(self, now: float) -> bool:
        ref_ep = max(self.last_activity_epoch, self.mtime)
        if ref_ep <= 0.0 or (now - ref_ep) > 600.0:
            return False
        return self.last_task_event == "task_started"

    def to_summary_dict(self, now: float, account_id: str) -> dict[str, Any]:
        running = self.is_running(now)
        eff_ep = max(self.last_activity_epoch, self.mtime, self.started_epoch)
        eff_at = self.last_activity_at or _epoch_to_iso(eff_ep)
        cache_hit = (
            round(min(100.0, (self.total_cached_input_tokens / self.total_input_tokens) * 100.0), 1)
            if self.total_input_tokens > 0
            else 0.0
        )
        ctx_pct = (
            round(min(100.0, (self.context_used / self.context_window) * 100.0), 1)
            if self.context_window > 0
            else 0.0
        )
        peak_ctx = max(
            (int(t.get("contextUsed") or 0) for t in self.turns),
            default=int(self.context_used or 0),
        )
        peak_ctx_pct = (
            round(min(100.0, (peak_ctx / self.context_window) * 100.0), 1)
            if self.context_window > 0
            else 0.0
        )
        task_title = self.user_title or self.project_name or self.session_id[:8]
        if self.is_subagent and self.agent_nickname:
            display_title = f"@{self.agent_nickname}"
            if self.agent_path:
                display_title = f"@{self.agent_nickname} ({self.agent_path})"
        elif self.is_subagent and self.agent_path:
            display_title = self.agent_path
        else:
            display_title = task_title

        sparkline = [int(t.get("contextUsed") or 0) for t in self.turns[-24:]]
        last_tools = list(self.turns[-1].get("tools") or []) if self.turns else []
        first_base = 0
        for t in self.turns:
            b_in = int(t.get("inputTokens") or 0)
            if b_in > 0:
                first_base = b_in
                break
        est_instr = min(first_base, int(self.context_used or 0))
        return {
            "id": self.session_id,
            "provider": "codex",
            "title": display_title,
            "taskTitle": task_title,
            "cwd": self.cwd,
            "projectName": self.project_name,
            "originator": self.originator,
            "cliVersion": self.cli_version,
            "sourceType": self.source_type,
            "accountId": account_id,
            "model": self.model,
            "effort": self.effort,
            "status": "RUNNING" if running else "IDLE",
            "isRunning": running,
            "lastTaskEvent": self.last_task_event,
            "startedAt": self.started_at or _epoch_to_iso(self.started_epoch),
            "startedEpoch": self.started_epoch,
            "updatedAt": eff_at,
            "updatedEpoch": eff_ep,
            "contextUsed": self.context_used,
            "contextWindow": self.context_window,
            "contextPct": ctx_pct,
            "peakContextUsed": peak_ctx,
            "peakContextPct": peak_ctx_pct,
            "estInstructionsTokens": est_instr,
            "sparkline": sparkline,
            "lastTools": last_tools,
            "inputTokens": self.total_input_tokens,
            "cachedInputTokens": self.total_cached_input_tokens,
            "outputTokens": self.total_output_tokens,
            "reasoningTokens": self.total_reasoning_tokens,
            "totalTokens": self.total_tokens,
            "cacheHitPct": cache_hit,
            "turns": self.turn_count,
            "turnCount": self.turn_count,
            "isSubagent": self.is_subagent,
            "parentThreadId": self.parent_thread_id,
            "agentNickname": self.agent_nickname,
            "agentPath": self.agent_path,
            "agentRole": self.agent_role,
        }


class CodexMonitor:
    """Incremental reader & aggregator for ~/.codex/sessions/**/*.jsonl."""

    def __init__(self, sessions_dir: Path = DEFAULT_CODEX_DIR, brain_dir: Path = DEFAULT_BRAIN_DIR) -> None:
        self.sessions_dir = sessions_dir
        self.brain_dir = brain_dir
        self._lock = threading.Lock()
        self._states_by_path: dict[str, CodexTranscriptState] = {}
        self._files_cache: list[Path] = []
        self._last_dir_scan = 0.0
        self._ephemeral_cache: dict[str, tuple[float, int, dict[str, Any] | None]] = {}
        self._ephemeral_items: list[dict[str, Any]] = []
        self._last_ephemeral_scan = 0.0

    def set_sessions_dir(self, new_dir: Path) -> bool:
        """Dynamically re-bind Codex sessions directory and clear stale caches."""
        with self._lock:
            if new_dir == self.sessions_dir:
                return False
            self.sessions_dir = new_dir
            self._states_by_path.clear()
            self._files_cache = []
            self._last_dir_scan = 0.0
            return True

    def set_brain_dir(self, new_dir: Path) -> bool:
        """Dynamically re-bind brain directory used for ephemeral Codex task logs."""
        with self._lock:
            if new_dir == self.brain_dir:
                return False
            self.brain_dir = new_dir
            self._ephemeral_cache.clear()
            self._ephemeral_items = []
            self._last_ephemeral_scan = 0.0
            return True

    @staticmethod
    def _account_for_epoch(
        ep: float,
        switches: list[dict[str, Any]],
        active_id: str,
    ) -> str:
        if not switches:
            return active_id
        if ep <= 0.0:
            return active_id
        chosen = str(switches[0].get("accountId") or active_id)
        for sw in switches:
            if float(sw.get("at") or 0.0) <= ep:
                chosen = str(sw.get("accountId") or chosen)
            else:
                break
        return chosen

    def _scan_files_locked(self, now: float, force: bool = False) -> tuple[bool, list[Path]]:
        if not self.sessions_dir.exists() or not self.sessions_dir.is_dir():
            self._files_cache = []
            self._states_by_path.clear()
            self._last_dir_scan = now
            return False, []
        if force or not self._last_dir_scan or (now - self._last_dir_scan) >= 2.5:
            found: list[Path] = []
            has_zstd = bool(shutil.which("zstd"))
            scan_roots: list[Path] = [self.sessions_dir]
            archived_dir = self.sessions_dir.parent / "archived_sessions"
            if archived_dir.is_dir() and archived_dir != self.sessions_dir:
                scan_roots.append(archived_dir)
            for sroot in scan_roots:
                try:
                    for root, _dirs, filenames in os.walk(sroot):
                        for fn in filenames:
                            if fn.endswith(".jsonl") or (has_zstd and fn.endswith(".jsonl.zst")):
                                found.append(Path(root) / fn)
                except OSError:
                    pass
            self._files_cache = found
            self._last_dir_scan = now
        return True, list(self._files_cache)

    def _refresh_locked(self, now: float, force_scan: bool = False) -> bool:
        available, files = self._scan_files_locked(now, force=force_scan)
        if not available:
            return False
        live_keys: set[str] = set()
        for fp in files:
            key = str(fp)
            live_keys.add(key)
            st = self._states_by_path.get(key)
            if st is None:
                st = CodexTranscriptState(fp)
                self._states_by_path[key] = st
            st.update(now)
        # Prune deleted files
        for stale in list(self._states_by_path.keys()):
            if stale not in live_keys:
                del self._states_by_path[stale]
        return True

    def outbound_signals(self) -> dict[str, tuple[dict[tuple[str, str], tuple[float, str]], list[OutboundInvocation]]]:
        """Recorded (ids, invocations) per session ID, only for sessions that have any."""
        with self._lock:
            return {
                st.session_id.lower(): (dict(st.outbound_ids), list(st.outbound_invocations))
                for st in self._unique_states_locked()
                if st.outbound_ids or st.outbound_invocations
            }

    def _unique_states_locked(self) -> list[CodexTranscriptState]:
        by_sid: dict[str, CodexTranscriptState] = {}
        for st in self._states_by_path.values():
            sid = st.session_id
            prev = by_sid.get(sid)
            if prev is None or (st.size, st.mtime) > (prev.size, prev.mtime):
                by_sid[sid] = st
        return list(by_sid.values())

    @staticmethod
    def _build_cumulative(parent: dict[str, Any], subagents: list[dict[str, Any]]) -> dict[str, Any]:
        members = [parent] + subagents
        cum_in = sum(int(m["inputTokens"]) for m in members)
        cum_cached = sum(int(m["cachedInputTokens"]) for m in members)
        cum_out = sum(int(m["outputTokens"]) for m in members)
        cum_reas = sum(int(m["reasoningTokens"]) for m in members)
        cum_tot = sum(int(m["totalTokens"]) for m in members)
        cum_ctx_used = sum(int(m["contextUsed"]) for m in members)
        cum_ctx_win = sum(int(m["contextWindow"]) for m in members)
        cum_turns = sum(
            int(
                m["turnCount"]
                if "turnCount" in m
                else (m["turns"] if isinstance(m.get("turns"), int) else len(m.get("turns") or []))
            )
            for m in members
        )
        cum_ctx_pct = (
            round(min(100.0, (cum_ctx_used / cum_ctx_win) * 100.0), 1)
            if cum_ctx_win > 0
            else 0.0
        )
        cum_cache_hit = (
            round(min(100.0, (cum_cached / cum_in) * 100.0), 1)
            if cum_in > 0
            else 0.0
        )
        running_subs = sum(1 for s in subagents if s["isRunning"])
        return {
            "totalTokens": cum_tot,
            "inputTokens": cum_in,
            "cachedInputTokens": cum_cached,
            "outputTokens": cum_out,
            "reasoningTokens": cum_reas,
            "contextUsed": cum_ctx_used,
            "contextWindow": cum_ctx_win,
            "contextPct": cum_ctx_pct,
            "cacheHitPct": cum_cache_hit,
            "subagentCount": len(subagents),
            "runningSubagents": running_subs,
            "turns": cum_turns,
        }

    @staticmethod
    def _parse_ephemeral_task_log(fp: Path, parent_ag_id: str, mtime: float, size: int) -> dict[str, Any] | None:
        if size < 64:
            return None
        try:
            with _open_local_file(fp) as f:
                st_stat = os.fstat(f.fileno())
                head_bytes = f.read(16384)
                is_utf16 = (
                    head_bytes.startswith((b"\xff\xfe", b"\xfe\xff"))
                    or b"\x00" in head_bytes[:256]
                )
                if is_utf16:
                    # PowerShell redirection writes UTF-16 LE with BOM; decode before checking markers
                    enc = "utf-16-be" if head_bytes.startswith(b"\xfe\xff") else "utf-16-le"
                    hb = head_bytes[2:] if head_bytes.startswith((b"\xff\xfe", b"\xfe\xff")) else head_bytes
                    if len(hb) % 2:
                        hb = hb[:-1]
                    head = hb.decode(enc, errors="replace")
                    if "OpenAI Codex v" not in head or "session id:" not in head:
                        return None
                    if size > 16384:
                        tail_len = min(size, 65536)
                        seek_pos = max(2, (size - tail_len) & ~1)
                        f.seek(seek_pos)
                        tb = f.read(65536)
                        if len(tb) % 2:
                            tb = tb[:-1]
                        tail = tb.decode(enc, errors="replace")
                    else:
                        tail = head
                else:
                    if b"OpenAI Codex v" not in head_bytes or b"session id:" not in head_bytes:
                        return None
                    tail_bytes = head_bytes
                    if size > 16384:
                        tail_len = min(size, 32768)
                        f.seek(size - tail_len)
                        tail_bytes = f.read(tail_len)
                    head = head_bytes.decode("utf-8", errors="replace")
                    tail = tail_bytes.decode("utf-8", errors="replace")
        except (OSError, ValueError):
            return None
        m_sid = re.search(
            r"session id:\s*([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
            head,
            re.IGNORECASE,
        )
        if not m_sid:
            return None
        sid = m_sid.group(1).lower()

        m_ver = re.search(r"OpenAI Codex v([0-9][^\r\n]*)", head)
        m_wd = re.search(r"(?m)^workdir:\s*(.+?)\s*$", head)
        m_mod = re.search(r"(?m)^model:\s*(.+?)\s*$", head)
        m_eff = re.search(r"(?m)^reasoning effort:\s*(.+?)\s*$", head)

        cwd = m_wd.group(1).strip() if m_wd else ""
        project_name = Path(cwd).name if cwd else ""
        model = m_mod.group(1).strip() if m_mod else "gpt-6.3-astra"
        effort = m_eff.group(1).strip() if m_eff else ""
        cli_version = m_ver.group(1).strip() if m_ver else ""

        # Extract a concise title from the first meaningful prompt line after "user\n"
        user_title = ""
        m_user = re.search(r"(?m)^user\s*\r?\n(.+)", head)
        if m_user:
            raw_line = m_user.group(1).strip().strip("#").strip()
            user_title = _clean_title(raw_line, 64)
        if not user_title:
            user_title = f"{project_name or 'Codex'} ({fp.stem})"

        tok_matches = re.findall(r"tokens used\s*\r?\n\s*(\d[\d,]*)", tail)
        has_finished_tokens = bool(tok_matches)
        try:
            total_tokens = int(tok_matches[-1].replace(",", "")) if tok_matches else 0
        except (ValueError, OverflowError):
            return None
        started_ep = min(mtime, float(getattr(st_stat, "st_ctime", mtime) or mtime))

        return {
            "session_id": sid,
            "parent_ag_id": parent_ag_id,
            "cwd": cwd,
            "project_name": project_name,
            "model": model,
            "effort": effort,
            "cli_version": cli_version,
            "user_title": user_title,
            "total_tokens": total_tokens,
            "has_finished_tokens": has_finished_tokens,
            "started_epoch": started_ep,
            "mtime": mtime,
            "task_file": str(fp),
            # scratch/ may also hold logs of sessions started by another tool, so it is weaker evidence
            "signal": "task_log" if fp.parent.name == "tasks" else "scratch_log",
        }

    def _scan_ephemeral_tasks_locked(self, now: float, force: bool = False) -> list[dict[str, Any]]:
        if not _safe_directory(self.brain_dir):
            self._ephemeral_items = []
            return []
        if not force and self._last_ephemeral_scan and (now - self._last_ephemeral_scan) < 2.5:
            return list(self._ephemeral_items)

        cutoff = now - 14 * 86400.0
        found: list[dict[str, Any]] = []
        live_paths: set[str] = set()
        try:
            with os.scandir(self.brain_dir) as convs:
                for entry in convs:
                    try:
                        _lstat_child(entry.path, directory=True)
                    except (OSError, ValueError):
                        continue
                    parent_ag_id = entry.name
                    # brain_dir is fully inspected above, so each level below only needs its own check
                    scan_dirs = (
                        (os.path.join(entry.path, ".system_generated"), "tasks"),
                        (entry.path, "scratch"),
                    )
                    for base_dir, leaf in scan_dirs:
                        tasks_dir = os.path.join(base_dir, leaf)
                        try:
                            if base_dir != entry.path:
                                _lstat_child(base_dir, directory=True)
                            _lstat_child(tasks_dir, directory=True)
                        except (OSError, ValueError):
                            continue
                        try:
                            with os.scandir(tasks_dir) as t_it:
                                for tf in t_it:
                                    if not tf.name.endswith(".log"):
                                        continue
                                    try:
                                        st = _lstat_child(tf.path)
                                    except (OSError, ValueError):
                                        continue
                                    if st.st_mtime < cutoff:
                                        continue
                                    key = tf.path
                                    live_paths.add(key)
                                    cached = self._ephemeral_cache.get(key)
                                    if cached and cached[0] == st.st_mtime and cached[1] == st.st_size:
                                        parsed = cached[2]
                                    else:
                                        try:
                                            parsed = self._parse_ephemeral_task_log(
                                                Path(tf.path), parent_ag_id, st.st_mtime, st.st_size
                                            )
                                        except (OSError, ValueError, TypeError, OverflowError):
                                            continue
                                        self._ephemeral_cache[key] = (st.st_mtime, st.st_size, parsed)
                                    if parsed is not None:
                                        found.append(parsed)
                        except OSError:
                            continue
        except OSError:
            pass

        for stale in list(self._ephemeral_cache.keys()):
            if stale not in live_paths:
                del self._ephemeral_cache[stale]

        self._ephemeral_items = found
        self._last_ephemeral_scan = now
        return list(found)

    @staticmethod
    def _ephemeral_to_summary(ep: dict[str, Any], now: float, account_id: str) -> dict[str, Any]:
        mtime = float(ep["mtime"])
        started_ep = float(ep["started_epoch"])
        running = (not ep["has_finished_tokens"]) and (now - mtime) <= 300.0
        tot = int(ep["total_tokens"] or 0)
        title = str(ep["user_title"] or ep["project_name"] or ep["session_id"][:8])
        return {
            "id": ep["session_id"],
            "provider": "codex",
            "title": title,
            "taskTitle": title,
            "cwd": ep["cwd"],
            "projectName": ep["project_name"],
            "originator": "codex_exec_ephemeral",
            "cliVersion": ep["cli_version"],
            "sourceType": "ag_task_log",
            "parentAgId": ep["parent_ag_id"],
            "parentAgSignal": ep["signal"],
            "accountId": account_id,
            "model": ep["model"],
            "effort": ep["effort"],
            "status": "RUNNING" if running else "IDLE",
            "isRunning": running,
            "lastTaskEvent": "task_started" if running else "task_complete",
            "startedAt": _epoch_to_iso(started_ep),
            "startedEpoch": started_ep,
            "updatedAt": _epoch_to_iso(mtime),
            "updatedEpoch": mtime,
            "contextUsed": 0,
            "contextWindow": 0,
            "contextPct": 0.0,
            "peakContextUsed": 0,
            "peakContextPct": 0.0,
            "inputTokens": 0,
            "cachedInputTokens": 0,
            "outputTokens": 0,
            "reasoningTokens": 0,
            "totalTokens": tot,
            "cacheHitPct": 0.0,
            "turns": 1 if (tot > 0 or not running) else 0,
            "turnCount": 1 if (tot > 0 or not running) else 0,
            "isSubagent": False,
            "parentThreadId": "",
            "agentNickname": "",
            "agentPath": "",
            "agentRole": "",
            "isEphemeralLog": True,
        }

    @staticmethod
    def _detect_external_usage(
        observations: list[tuple[float, dict[str, Any], int]],
        activity: list[float | tuple[float, int]],
        spans: list[tuple[float, float]],
        tokens_per_pct: dict[str, float] | None = None,
    ) -> tuple[int, float]:
        """Count quota jumps that no local work explains. Returns (count, epoch of the latest one).

        observations: (epoch, limits, turn tokens) of one account's primary bucket.
        activity: epochs (or (epoch, tokens)) of local turns. spans: (start, end) intervals of opaque local work."""
        observations = sorted(observations, key=lambda o: o[0])
        # Bare timestamps (legacy callers) and task spans indicate work of unknown size.
        points = sorted((a if isinstance(a, tuple) else (a, None) for a in activity), key=lambda a: a[0])
        times = [p[0] for p in points]

        def is_unexplained(start, end, turn_tokens, jump, min_tok_per_pct):
            if end - start <= 2 or (turn_tokens > 0 and end - start < 120):
                return False
            local = 0
            # Strictly after start (start < ep <= end): the turn at ep == start was already in high[0].
            for ep, tokens in points[bisect_right(times, start):bisect_right(times, end)]:
                if tokens is None:
                    return False
                local += tokens
            if max(local, turn_tokens) >= jump * min_tok_per_pct:
                return False
            return not any(s <= end and e >= start for s, e in spans)

        floors = {"primary": 25_000.0, "secondary": 80_000.0}
        rates = tokens_per_pct or {}
        jumps: set[float] = set()
        for key, threshold in (("primary", 4.0), ("secondary", 2.0)):
            observed_rate = float(rates.get(key) or 0.0)
            # Allow up to ~6.7x higher quota cost per token than window average (uncached/reasoning bursts).
            min_tok_per_pct = max(floors[key], 0.15 * observed_rate) if observed_rate > 0.0 else floors[key]
            # Highest usage seen in the current reset window: (used %, epoch, resetsAt)
            high: tuple[float, float, int] | None = None
            for ep, limits, turn_tokens in observations:
                window = limits.get(key)
                if not _codex_window_valid(window):
                    continue
                used = float(window["usedPercent"])
                resets = int(window.get("resetsAt") or 0)
                if resets <= 0:
                    continue
                if high is None or resets > high[2] + _CODEX_RESET_TOLERANCE:
                    high = (used, ep, resets)
                    continue
                # Late headers from parallel workers report an older window or a lower usage
                if resets < high[2] - _CODEX_RESET_TOLERANCE or used < high[0]:
                    continue
                if used - high[0] >= threshold - 1e-6 and is_unexplained(
                    high[1], ep, turn_tokens, used - high[0], min_tok_per_pct
                ):
                    jumps.add(ep)
                high = (used, ep, resets)
        return len(jumps), max(jumps, default=0.0)

    def get_snapshot(
        self,
        now: float,
        codex_accounts: list[dict[str, Any]],
        active_account_id: str,
        codex_switches: list[dict[str, Any]],
    ) -> dict[str, Any]:
        with self._lock:
            available = self._refresh_locked(now, force_scan=False)
            states = self._unique_states_locked() if available else []

            # Sort switches ascending once
            switches_sorted = sorted(
                codex_switches or [], key=lambda s: float(s.get("at") or 0.0)
            )

            # Build per-account latest rate_limits & turn records + global 7d rolling KPIs
            latest_rl: dict[str, tuple[float, str, dict[str, Any]]] = {}
            turns_by_acc: dict[str, list[tuple[float, int]]] = {
                str(a["id"]): [] for a in codex_accounts
            }
            cutoff_7d_global = now - 7 * 86400.0
            w7_in = 0
            w7_cached = 0
            w7_out = 0
            w7_tot = 0
            w7_ephemeral = 0

            # Evidence for spotting quota used outside this device's logs, per account
            cutoff_external = now - 14 * 86400.0
            quota_obs: dict[str, list[tuple[float, dict[str, Any], int]]] = {a: [] for a in turns_by_acc}
            local_activity: dict[str, list[tuple[float, int]]] = {a: [] for a in turns_by_acc}
            local_spans: dict[str, list[tuple[float, float]]] = {a: [] for a in turns_by_acc}

            raw_items: dict[str, dict[str, Any]] = {}
            for st in states:
                ref_ep = max(st.last_activity_epoch, st.mtime, st.started_epoch)
                sess_acc = self._account_for_epoch(ref_ep, switches_sorted, active_account_id)
                raw_items[st.session_id] = st.to_summary_dict(now, sess_acc)

                for hour, points in st.token_hours.items():
                    if hour < int(cutoff_external // 3600):
                        continue
                    for t_ep, total, inp, cached, output in points:
                        if t_ep > now + 30:
                            continue
                        aid = self._account_for_epoch(t_ep, switches_sorted, active_account_id)
                        if aid in turns_by_acc:
                            turns_by_acc[aid].append((t_ep, total))
                            if total > 0:
                                local_activity[aid].append((t_ep, total))
                        if t_ep >= cutoff_7d_global:
                            w7_in += inp
                            w7_cached += cached
                            w7_out += output
                            w7_tot += total

                # Covers info=null events too, which have no turn of their own
                for obs_ep, obs_at, rl, turn_tokens in st.rate_history:
                    if obs_ep > now + 30:
                        continue
                    rl_acc = self._account_for_epoch(obs_ep, switches_sorted, active_account_id)
                    latest_rl[rl_acc] = _merge_codex_rate_limits(latest_rl.get(rl_acc), obs_ep, obs_at, rl)
                    if (
                        rl_acc in quota_obs
                        and obs_ep >= cutoff_external
                        and _is_primary_codex_limit_id(rl.get("limitId") or "")
                    ):
                        quota_obs[rl_acc].append((obs_ep, rl, turn_tokens))

                # Keep even a dormant bucket after its detailed readings age out.
                for obs_ep, obs_at, rl in st.rate_buckets.values():
                    if obs_ep >= cutoff_external or obs_ep > now + 30:
                        continue
                    aid = self._account_for_epoch(obs_ep, switches_sorted, active_account_id)
                    latest_rl[aid] = _merge_codex_rate_limits(latest_rl.get(aid), obs_ep, obs_at, rl)

            # Merge Antigravity-spawned Codex task logs (covers --ephemeral & background codex exec runs)
            ephemeral_items = self._scan_ephemeral_tasks_locked(now, force=False)
            for ep in ephemeral_items:
                if ep["mtime"] > now + 30:
                    continue
                esid = ep["session_id"]
                if esid in raw_items:
                    # Attach parentAgId hint onto persisted JSONL item so Cross Runs links even if stdout was redirected
                    if ep.get("parent_ag_id") and (
                        not raw_items[esid].get("parentAgId")
                        or (ep["signal"] == "task_log" and raw_items[esid].get("parentAgSignal") == "scratch_log")
                    ):
                        raw_items[esid]["parentAgId"] = ep["parent_ag_id"]
                        raw_items[esid]["parentAgSignal"] = ep["signal"]
                    continue
                ref_ep = float(ep["mtime"])
                sess_acc = self._account_for_epoch(ref_ep, switches_sorted, active_account_id)
                ep_tot = int(ep["total_tokens"] or 0)
                if ep_tot > 0:
                    if sess_acc in local_activity:
                        local_activity[sess_acc].append((ref_ep, ep_tot))
                elif sess_acc in local_spans:
                    ep_start = float(ep.get("started_epoch") or 0.0)
                    if ep_start <= 0.0 or ep_start >= ref_ep:
                        ep_start = ref_ep - 600.0
                    local_spans[sess_acc].append((ep_start, ref_ep))
                raw_items[esid] = self._ephemeral_to_summary(ep, now, sess_acc)
                if sess_acc in turns_by_acc and ep_tot > 0:
                    turns_by_acc[sess_acc].append((ref_ep, ep_tot))
                if ref_ep >= cutoff_7d_global and ep_tot > 0:
                    w7_tot += ep_tot
                    w7_ephemeral += ep_tot
                if not available:
                    available = True

            # Build Codex account summaries with exact 5h/7d remaining % and expiry handling
            accounts_out: list[dict[str, Any]] = []
            for acc in codex_accounts:
                aid = str(acc["id"])
                rl_entry = latest_rl.get(aid)
                plan_type = ""
                last_updated_at = ""
                has_telemetry = False
                limit_id = ""
                reached_type = ""
                snapshot_age: int | None = None

                rl = {}
                rem_5h = used_5h = None
                resets_5h = 0
                exp_5h = False
                win5_sec = 5 * 3600.0

                rem_7d = used_7d = None
                resets_7d = 0
                exp_7d = False
                win7_sec = 7 * 86400.0

                if rl_entry is not None:
                    obs_ep, last_updated_at, rl = rl_entry
                    has_telemetry = any(_codex_window_valid(rl.get(k)) for k in ("primary", "secondary"))
                    if not has_telemetry:
                        obs_ep, last_updated_at = 0, ""
                    plan_type = str(rl.get("planType") or "")
                    limit_id = str(rl.get("limitId") or "")
                    reached_type = str(rl.get("rateLimitReachedType") or "")
                    if obs_ep > 0.0:
                        snapshot_age = max(0, int(round(now - obs_ep)))

                    p = rl.get("primary")
                    if _codex_window_valid(p):
                        win5_sec = max(60.0, float(p.get("windowMinutes") or 300) * 60.0)
                        resets_5h = int(p.get("resetsAt") or 0)
                        exp_5h = bool(resets_5h > 0 and now >= resets_5h)
                        if exp_5h:
                            used_5h = 0.0
                            rem_5h = 100.0
                        elif p.get("usedPercent") is not None:
                            used_5h = round(max(0.0, min(100.0, float(p["usedPercent"]))), 1)
                            rem_5h = round(max(0.0, min(100.0, 100.0 - used_5h)), 1)

                    s = rl.get("secondary")
                    if _codex_window_valid(s):
                        win7_sec = max(60.0, float(s.get("windowMinutes") or 10080) * 60.0)
                        resets_7d = int(s.get("resetsAt") or 0)
                        exp_7d = bool(resets_7d > 0 and now >= resets_7d)
                        if exp_7d:
                            used_7d = 0.0
                            rem_7d = 100.0
                        elif s.get("usedPercent") is not None:
                            used_7d = round(max(0.0, min(100.0, float(s["usedPercent"]))), 1)
                            rem_7d = round(max(0.0, min(100.0, 100.0 - used_7d)), 1)

                # Token totals for current 5h / 7d windows
                if resets_5h > 0:
                    cutoff_5h = float(resets_5h) if exp_5h else (float(resets_5h) - win5_sec)
                else:
                    cutoff_5h = now - 5 * 3600.0

                if resets_7d > 0:
                    cutoff_7d = float(resets_7d) if exp_7d else (float(resets_7d) - win7_sec)
                else:
                    cutoff_7d = now - 7 * 86400.0

                cutoff_5h = min(now, max(now - win5_sec, cutoff_5h))
                cutoff_7d = min(now, max(now - win7_sec, cutoff_7d))
                acc_turns = turns_by_acc.get(aid) or []
                tok_5h = sum(tot for ep, tot in acc_turns if ep >= cutoff_5h)
                tok_7d = sum(tot for ep, tot in acc_turns if ep >= cutoff_7d)
                turns_5h = sum(1 for ep, _tot in acc_turns if ep >= cutoff_5h)
                turns_7d = sum(1 for ep, _tot in acc_turns if ep >= cutoff_7d)

                tokens_per_pct = {
                    "primary": (tok_5h / used_5h) if (used_5h is not None and used_5h >= 10.0 and tok_5h > 0) else 0.0,
                    "secondary": (tok_7d / used_7d) if (used_7d is not None and used_7d >= 10.0 and tok_7d > 0) else 0.0,
                }
                jump_count, last_jump_ep = self._detect_external_usage(
                    quota_obs.get(aid) or [],
                    local_activity.get(aid) or [],
                    local_spans.get(aid) or [],
                    tokens_per_pct=tokens_per_pct,
                )
                external_reason = "gap_jump" if jump_count > 0 else ""

                is_act = aid == active_account_id
                accounts_out.append(
                    {
                        "id": aid,
                        "name": str(acc.get("name") or aid),
                        "active": is_act,
                        "isActive": is_act,
                        "planType": plan_type,
                        "limitId": limit_id,
                        "rateLimitReachedType": reached_type,
                        "quotaSource": "local_jsonl",
                        "snapshotAgeSeconds": snapshot_age,
                        **_resolve_shared_account(
                            acc.get("sharedMode"), jump_count > 0, jump_count,
                            _epoch_to_iso(last_jump_ep), external_reason,
                        ),
                        "hasTelemetry": has_telemetry,
                        "hasPrimaryTelemetry": rem_5h is not None,
                        "hasSecondaryTelemetry": rem_7d is not None,
                        "primaryUpdatedAt": rl.get("primaryUpdatedAt") or None,
                        "secondaryUpdatedAt": rl.get("secondaryUpdatedAt") or None,
                        "remaining5hPct": rem_5h,
                        "used5hPct": used_5h,
                        "resets5hAt": resets_5h,
                        "resets5hIso": _epoch_to_iso(float(resets_5h)) if resets_5h > 0 else "",
                        "reset5hExpired": exp_5h,
                        "remaining7dPct": rem_7d,
                        "used7dPct": used_7d,
                        "resets7dAt": resets_7d,
                        "resets7dIso": _epoch_to_iso(float(resets_7d)) if resets_7d > 0 else "",
                        "reset7dExpired": exp_7d,
                        "tokens5h": tok_5h,
                        "tokens7d": tok_7d,
                        "turns5h": turns_5h,
                        "turns7d": turns_7d,
                        "lastUpdatedAt": last_updated_at,
                    }
                )

            # Group thread_spawn subagents under their root parent if parent exists
            def _resolve_root(sid: str) -> str:
                cur = sid
                visited: set[str] = {cur}
                while True:
                    item = raw_items.get(cur)
                    if not item:
                        break
                    pid = str(item.get("parentThreadId") or "")
                    if not pid or pid in visited or pid not in raw_items:
                        break
                    visited.add(pid)
                    cur = pid
                return cur if cur != sid else ""

            children_by_root: dict[str, list[dict[str, Any]]] = {}
            top_ids: list[str] = []
            for sid, item in raw_items.items():
                root_id = _resolve_root(sid) if item.get("parentThreadId") else ""
                if root_id:
                    children_by_root.setdefault(root_id, []).append(item)
                else:
                    top_ids.append(sid)

            conversations: list[dict[str, Any]] = []
            total_subagents = 0
            for tid in top_ids:
                parent = dict(raw_items[tid])
                subs = children_by_root.get(tid, [])
                subs.sort(key=lambda s: (0 if s["isRunning"] else 1, -float(s["updatedEpoch"])))
                cum = self._build_cumulative(parent, subs)
                eff_ep = max(
                    [float(parent["updatedEpoch"])] + [float(s["updatedEpoch"]) for s in subs]
                )
                parent["cumulative"] = cum
                parent["subagents"] = subs
                parent["effectiveUpdatedEpoch"] = eff_ep
                total_subagents += len(subs)
                conversations.append(parent)

            conversations.sort(
                key=lambda c: (
                    0 if (c["isRunning"] or c["cumulative"]["runningSubagents"] > 0) else 1,
                    -float(c["effectiveUpdatedEpoch"]),
                )
            )

            all_flat = list(raw_items.values())
            running_count = sum(1 for x in all_flat if x["isRunning"])
            sum_in = sum(int(x["inputTokens"]) for x in all_flat)
            sum_cached = sum(int(x["cachedInputTokens"]) for x in all_flat)
            sum_out = sum(int(x["outputTokens"]) for x in all_flat)
            sum_reas = sum(int(x["reasoningTokens"]) for x in all_flat)
            sum_tot = sum(int(x["totalTokens"]) for x in all_flat)
            sum_ctx = sum(int(x["contextUsed"]) for x in all_flat)
            active_ctx = sum(int(x["contextUsed"]) for x in all_flat if x["isRunning"])
            active_tot = sum(int(x["totalTokens"]) for x in all_flat if x["isRunning"])
            sum_hit = round(min(100.0, (sum_cached / sum_in) * 100.0), 1) if sum_in > 0 else 0.0

            return {
                "available": available,
                "sessionsDir": str(self.sessions_dir),
                "activeAccountId": active_account_id,
                "accounts": accounts_out,
                "summary": {
                    "totalTracked": len(conversations),
                    "totalParents": len(conversations),
                    "totalSubagents": total_subagents,
                    "totalSessions": len(all_flat),
                    "runningCount": running_count,
                    "idleCount": len(all_flat) - running_count,
                    "totalTokens": sum_tot,
                    "inputTokens": sum_in,
                    "cachedInputTokens": sum_cached,
                    "outputTokens": sum_out,
                    "reasoningTokens": sum_reas,
                    "contextTokens": sum_ctx,
                    "activeContextTokens": active_ctx,
                    "activeTotalTokens": active_tot,
                    "window7dTokens": w7_tot,
                    "window7dInputTokens": w7_in,
                    "window7dCacheReadTokens": w7_cached,
                    "window7dCacheWriteTokens": 0,
                    "window7dOutputTokens": w7_out,
                    # Ephemeral task logs only record a total, so it cannot appear in the breakdown above
                    "window7dEphemeralTokens": w7_ephemeral,
                    "window7dBreakdownTokens": w7_tot - w7_ephemeral,
                    "ephemeralTokens": sum(
                        int(x["totalTokens"]) for x in all_flat if x.get("isEphemeralLog")
                    ),
                    "window7dKind": "rolling_7d",
                    "resetWindow7dTokens": next(
                        (int(a["tokens7d"]) for a in accounts_out if a["isActive"]), 0
                    ),
                    "cacheHitPct": sum_hit,
                },
                "conversations": conversations,
            }

    @staticmethod
    def _build_context_breakdown(detail: dict[str, Any], turns: list[dict[str, Any]]) -> dict[str, int]:
        last = turns[-1] if turns else None
        if last is not None:
            ctx_used = int(last.get("contextUsed") or detail.get("contextUsed") or 0)
            ctx_win = int(last.get("contextWindow") or detail.get("contextWindow") or 0)
            in_tok = int(last.get("inputTokens") or 0)
            cached_tok = int(last.get("cachedInputTokens") or 0)
            if in_tok > 0:
                cached_tok = min(cached_tok, in_tok)
            new_in = max(0, in_tok - cached_tok)
        else:
            ctx_used = int(detail.get("contextUsed") or 0)
            ctx_win = int(detail.get("contextWindow") or 0)
            cached_tok = 0
            new_in = 0
        free_tok = max(0, ctx_win - ctx_used) if ctx_win > 0 else 0
        return {
            "contextUsed": ctx_used,
            "contextWindow": ctx_win,
            "cachedTokens": cached_tok,
            "newInputTokens": new_in,
            "freeTokens": free_tok,
        }

    def get_conversation_detail(
        self,
        conv_id: str,
        now: float,
        active_account_id: str,
        codex_switches: list[dict[str, Any]],
    ) -> dict[str, Any] | None:
        if not re.fullmatch(r"[a-zA-Z0-9_.-]{4,120}", conv_id):
            return None
        with self._lock:
            available = self._refresh_locked(now, force_scan=False)
            if not available:
                return None
            states = self._unique_states_locked()
            target = next((s for s in states if s.session_id == conv_id), None)
            if target is None:
                # Try one forced rescan in case the file just appeared
                self._refresh_locked(now, force_scan=True)
                states = self._unique_states_locked()
                target = next((s for s in states if s.session_id == conv_id), None)
                if target is None:
                    ep_list = self._scan_ephemeral_tasks_locked(now, force=True)
                    ep_hit = next((e for e in ep_list if e["session_id"] == conv_id.lower()), None)
                    if ep_hit is None:
                        return None
                    switches_sorted = sorted(
                        codex_switches or [], key=lambda s: float(s.get("at") or 0.0)
                    )
                    acc_id = self._account_for_epoch(float(ep_hit["mtime"]), switches_sorted, active_account_id)
                    detail = self._ephemeral_to_summary(ep_hit, now, acc_id)
                    detail["subagents"] = []
                    detail["cumulative"] = self._build_cumulative(detail, [])
                    detail["turns"] = [
                        {
                            "turn": 1,
                            "timestamp": _epoch_to_iso(float(ep_hit["mtime"])),
                            "epoch": float(ep_hit["mtime"]),
                            "model": ep_hit["model"],
                            "effort": ep_hit["effort"],
                            "totalTokens": int(ep_hit["total_tokens"] or 0),
                            "inputTokens": 0,
                            "cachedInputTokens": 0,
                            "outputTokens": 0,
                            "reasoningTokens": 0,
                            "contextUsed": 0,
                            "contextWindow": 0,
                            "contextPct": 0.0,
                            "cacheHitPct": 0.0,
                            "tools": [],
                        }
                    ] if int(ep_hit["total_tokens"] or 0) > 0 else []
                    detail["history"] = detail["turns"]
                    detail["turnCount"] = len(detail["turns"])
                    detail["peakContextUsed"] = int(detail.get("peakContextUsed") or 0)
                    detail["contextBreakdown"] = self._build_context_breakdown(detail, detail["turns"])
                    detail["rateLimits"] = None
                    return detail

            switches_sorted = sorted(
                codex_switches or [], key=lambda s: float(s.get("at") or 0.0)
            )
            ref_ep = max(target.last_activity_epoch, target.mtime, target.started_epoch)
            acc_id = self._account_for_epoch(ref_ep, switches_sorted, active_account_id)
            detail = target.to_summary_dict(now, acc_id)

            # Attach direct/nested subagents if this is a parent session
            by_sid = {s.session_id: s for s in states}
            subs: list[dict[str, Any]] = []
            for s in states:
                if s.session_id == conv_id or not s.parent_thread_id:
                    continue
                cur = s.parent_thread_id
                visited = {s.session_id}
                matched = False
                while cur and cur not in visited:
                    if cur == conv_id:
                        matched = True
                        break
                    visited.add(cur)
                    nxt = by_sid.get(cur)
                    cur = nxt.parent_thread_id if nxt else ""
                if matched:
                    s_ep = max(s.last_activity_epoch, s.mtime, s.started_epoch)
                    s_acc = self._account_for_epoch(s_ep, switches_sorted, active_account_id)
                    subs.append(s.to_summary_dict(now, s_acc))
            subs.sort(key=lambda x: (0 if x["isRunning"] else 1, -float(x["updatedEpoch"])))

            turns_copy = [{**t, "tools": list(t.get("tools") or [])} for t in target.turns]
            peak_ctx = max(
                (int(t.get("contextUsed") or 0) for t in turns_copy),
                default=int(detail.get("contextUsed") or 0),
            )
            detail["subagents"] = subs
            detail["cumulative"] = self._build_cumulative(detail, subs)
            detail["turns"] = turns_copy
            detail["history"] = turns_copy
            detail["turnCount"] = len(turns_copy)
            detail["peakContextUsed"] = peak_ctx
            detail["contextBreakdown"] = self._build_context_breakdown(detail, turns_copy)
            detail["rateLimits"] = target.last_rate_limits
            return detail


_CLAUDE_TOKENS_PER_USD = 250_000
CLAUDE_PLAN_TIERS = [
    {"id": pid, "label": label, "shortLabel": short, "multiplier": mult,
     "defaultBudgetUsd5h": 25 * (mult or 3), "defaultBudgetUsd7d": 175 * (mult or 3),
     "defaultLimit5h": 25 * _CLAUDE_TOKENS_PER_USD * (mult or 3),
     "defaultLimit7d": 175 * _CLAUDE_TOKENS_PER_USD * (mult or 3)}
    for pid, label, short, mult in (
        ("pro", "Claude Pro", "Pro", 1),
        ("max-5x", "Claude Max (5×)", "Max 5×", 5),
        ("max-20x", "Claude Max (20×)", "Max 20×", 20),
        ("team", "Claude Team", "Team", 3),
        ("enterprise", "Claude Enterprise", "Enterprise", 10),
        ("custom", "Özel Limit", "Özel", None),
    )
]
_CLAUDE_PLANS = {p["id"]: p for p in CLAUDE_PLAN_TIERS}
_CLAUDE_WINDOWS = {"5h": 18_000, "7d": 604_800}
_CLAUDE_COUNTS = ("inputTokens", "cacheCreationTokens", "cacheCreation1hTokens",
                  "cacheCreation5mTokens", "cacheReadTokens", "outputTokens",
                  "thinkingTokens", "totalTokens", "weightedTokens")
_CLAUDE_RATE_KEYS = ("inputTokens", "outputTokens", "promptCacheWriteTokens",
                     "promptCacheWrite1hTokens", "promptCacheReadTokens", "webSearchRequests")
_CLAUDE_DEFAULT_COSTS = {
    model: dict(zip(_CLAUDE_RATE_KEYS, (*prices, 0.01)))
    for models, prices in (
        (("opus", "claude-opus-5-6", "claude-opus-5-5"), (4, 20, 5, 8, 0.2)),
        (("claude-opus-5", "claude-opus-4-6", "claude-opus-4-7", "claude-opus-4-8"),
         (5, 25, 6.25, 10, 0.5)),
        (("sonnet", "claude-sonnet-5-6", "claude-sonnet-5-5"), (2, 10, 2.5, 4, 0.1)),
        (("claude-sonnet-5",), (2, 10, 2.5, 4, 0.2)),
        (("claude-sonnet-4-6",), (3, 15, 3.75, 6, 0.3)),
        (("claude-haiku-5-5",), (0.1, 0.5, 0.125, 0.2, 0.01)),
        (("haiku", "claude-haiku-4-5-20251001"), (1, 5, 1.25, 2, 0.1)),
    )
    for model in models
}
_CLAUDE_DEFAULT_COSTS["claude-haiku-5-5"]["longPrompt"] = {
    "abovePromptTokens": 100_000, **dict(zip(_CLAUDE_RATE_KEYS, (0.5, 2.5, 0.625, 1, 0.05, 0.01)))
}
_CLAUDE_PROFILE_KEYS = (b"organizationType", b"seatTier", b"billingType", b"userRateLimitTier",
                        b"organizationRateLimitTier", b"accountUuid", b"organizationUuid")
_CLAUDE_PROFILE_TOKEN = re.compile(
    rb'"(?P<key>' + b"|".join(_CLAUDE_PROFILE_KEYS) + rb')"(?=\s*:)'
    rb'|"[^"\\]*(?:\\.[^"\\]*)*"|(?P<delimiter>[{}\[\]])'
)
_CLAUDE_PROFILE_VALUE = re.compile(rb'\s*:\s*"([a-zA-Z0-9_.:/ -]{1,160})"')
_CLAUDE_SKIP = re.compile(
    rb'"type"\s*:\s*"(?:api-request-blob|api-request-shape|attachment|atis-latch|api-request-route)"'
)
_CLAUDE_WRAPPERS = re.compile(
    r"<(system-reminder|command-message)\b[^>]*>.*?</\1>", re.I | re.S
)


def _claude_profile(projects: Path) -> dict[str, str]:
    """Select only allowlisted scalar metadata. Never deserialize the user config."""
    for path in (projects.parent / ".claude.json", Path.home() / ".claude.json"):
        try:
            if path.is_symlink():
                continue
            data = path.read_bytes()
        except OSError:
            continue
        start = re.search(rb'(?<!\\)"oauthAccount"\s*:\s*\{', data)
        if not start:
            continue
        # Skip strings (including escaped quotes) and nested values without decoding them.
        result = {}
        depth = 1
        for token in _CLAUDE_PROFILE_TOKEN.finditer(data, start.end()):
            if token["delimiter"] in (b"}", b"]"):
                depth -= 1
                if not depth:
                    break
            elif token["delimiter"] in (b"{", b"["):
                depth += 1
            elif depth == 1 and token["key"]:
                value = _CLAUDE_PROFILE_VALUE.match(data, token.end())
                if value:
                    result[token["key"].decode()] = value[1].decode()
        if result:
            return result
    return {}


def _claude_number(raw: Any, default: float = 0.0) -> float:
    try:
        value = float(raw)
        if math.isfinite(value) and not isinstance(raw, bool):
            return value
    except (TypeError, ValueError, OverflowError):
        pass
    return default


def _claude_cached_prices(data: bytes) -> dict:
    """Decode only the top-level cache object. Ignore braces and key names inside strings."""
    depth = 0
    start = None
    for token in _CLAUDE_PROFILE_TOKEN.finditer(data):
        if token["delimiter"] in (b"{", b"["):
            depth += 1
        elif token["delimiter"] in (b"}", b"]"):
            depth -= 1
            if start is not None and depth == 1:
                value = json.loads(data[start:token.end()])
                return value if isinstance(value, dict) else {}
        elif depth == 1 and token[0] == b'"additionalModelCostsCache"':
            match = re.compile(rb'\s*:\s*(?=\{)').match(data, token.end())
            if match:
                start = match.end()
    return {}


def _claude_rates(costs: dict, model: str) -> dict:
    name = model.lower()
    if name in costs:
        return costs[name]
    # Dated releases and context suffixes can share the canonical model's rates.
    canonical = re.sub(r"(?:-\d{8}|\[1m\])$", "", name)
    if canonical in costs:
        return costs[canonical]
    family = re.search(r"\b(opus|sonnet|haiku)\b", name)
    return costs.get(family[1], {}) if family else {}


def _claude_model_costs(projects: Path) -> dict[str, dict]:
    """Merge only finite numeric rates. Never load the surrounding config as JSON."""
    def numeric(obj, keys):
        return {k: obj[k] for k in keys if type(obj.get(k)) in (float, int)
                and 0 <= obj[k] <= 1_000_000_000}

    costs = {k: dict(v) for k, v in _CLAUDE_DEFAULT_COSTS.items()}
    for path in (projects.parent / ".claude.json", Path.home() / ".claude.json"):
        try:
            if path.is_symlink() or not path.is_file():
                continue
            cache = _claude_cached_prices(path.read_bytes())
        except (OSError, ValueError, RecursionError):
            continue
        if not cache:
            continue
        for model, entry in cache.items():
            if not re.fullmatch(r"claude-[a-z0-9_.-]{1,100}", model) or not isinstance(entry, dict):
                continue
            rates = {**_claude_rates(costs, model), **numeric(entry, _CLAUDE_RATE_KEYS)}
            if not all(k in rates for k in _CLAUDE_RATE_KEYS[:5]):
                continue
            rates.setdefault("webSearchRequests", 0.01)
            for mode in ("fast", "longPrompt"):
                if not isinstance(entry.get(mode), dict):
                    continue
                keys = _CLAUDE_RATE_KEYS + (("abovePromptTokens",) if mode == "longPrompt" else ())
                overrides = numeric(entry[mode], keys)
                if overrides:
                    variant = {**{k: rates[k] for k in _CLAUDE_RATE_KEYS}, **rates.get(mode, {}), **overrides}
                    if mode == "fast" or "abovePromptTokens" in variant:
                        rates[mode] = variant
            costs[model] = rates
        break
    return costs


def _claude_price_turn(turn: dict, costs: dict) -> bool:
    rates = _claude_rates(costs, turn["model"])
    if not rates:
        turn.update(costUsd=0.0, weightedTokens=0)
        return False
    if turn["speed"] == "fast" and "fast" in rates:
        rates = rates["fast"]
    elif "longPrompt" in rates and turn["promptTokens"] > rates["longPrompt"]["abovePromptTokens"]:
        rates = rates["longPrompt"]
    # Output already includes thinking. Cache reads are part of the prompt, not fresh input.
    cost = (turn["inputTokens"] * rates["inputTokens"]
            + turn["cacheCreation5mTokens"] * rates["promptCacheWriteTokens"]
            + turn["cacheCreation1hTokens"] * rates["promptCacheWrite1hTokens"]
            + turn["cacheReadTokens"] * rates["promptCacheReadTokens"]
            + turn["outputTokens"] * rates["outputTokens"]) / 1_000_000
    cost += turn["webSearchRequests"] * rates["webSearchRequests"]
    turn.update(costUsd=cost, weightedTokens=round(cost * _CLAUDE_TOKENS_PER_USD))
    return True


def _claude_account(raw: dict[str, Any]) -> dict[str, Any]:
    plan = _CLAUDE_PLANS.get(str(raw.get("plan"))) or _CLAUDE_PLANS["pro"]
    acc = {
        "id": raw["id"], "name": str(raw.get("name") or raw["id"]).strip()[:40],
        "plan": plan["id"],
        "warnThresholdPct": max(1.0, min(50.0, _claude_number(raw.get("warnThresholdPct"), 15.0))),
        "accountUuid": str(raw.get("accountUuid") or "").strip(),
        "organizationUuid": str(raw.get("organizationUuid") or "").strip(),
        "sharedMode": _normalize_shared_mode(raw.get("sharedMode")),
    }
    for win in _CLAUDE_WINDOWS:
        limit = int(_claude_number(raw.get("limit" + win)))
        acc["limit" + win] = limit if limit > 0 else plan["defaultLimit" + win]
    return acc


def _claude_plan_multiplier(acc: dict[str, Any] | None, window: str = "5h") -> float:
    """Return effective plan multiplier relative to Pro (1x) for a Claude account."""
    plan = _CLAUDE_PLANS.get(str((acc or {}).get("plan") or "pro")) or _CLAUDE_PLANS["pro"]
    mult = plan.get("multiplier")
    if mult is not None:
        return float(mult)
    if acc:
        win = window if window in _CLAUDE_WINDOWS else "5h"
        lim = _claude_number(acc.get("limit" + win))
        pro_def = float(_CLAUDE_PLANS["pro"]["defaultLimit" + win])
        if lim > 0.0 and pro_def > 0.0:
            return max(0.05, lim / pro_def)
    return 1.0


def _claude_model_family(model: str) -> str:
    name = str(model or "").strip().lower()
    if not name:
        return "other"
    m = re.search(r"(?:^|[^a-z])(opus|sonnet|haiku)(?:[^a-z]|$)", name)
    if m:
        return m.group(1)
    canonical = re.sub(r"(?:-\d{8}|\[1m\])$", "", name)
    return canonical or "other"


def _claude_ols_priors(
    costs: dict[str, dict[str, Any]],
    turns_by_acc: dict[str, list[dict[str, Any]]],
) -> tuple[dict[str, float], dict[str, float]]:
    """Derive bounded token-weight and model-family multiplier priors from cost tables."""
    ref_usd_per_m = 1_000_000.0 / _CLAUDE_TOKENS_PER_USD  # 4.0 USD/M => 1.0x weighted token
    model_vol: dict[str, float] = {}
    fam_models: dict[str, dict[str, float]] = {}
    for acc_turns in turns_by_acc.values():
        for t in acc_turns:
            mod = str(t.get("model") or "").strip().lower()
            if not mod:
                continue
            vol = float(t.get("totalTokens") or 0) or 1.0
            model_vol[mod] = model_vol.get(mod, 0.0) + vol
            fam = _claude_model_family(mod)
            fam_models.setdefault(fam, {})
            fam_models[fam][mod] = fam_models[fam].get(mod, 0.0) + vol

    ref_rates: dict[str, Any] = {}
    if model_vol:
        top_model = max(model_vol, key=model_vol.get)
        ref_rates = _claude_rates(costs, top_model)
    if not ref_rates:
        ref_rates = _claude_rates(costs, "opus") or _CLAUDE_DEFAULT_COSTS["opus"]

    base_in = max(0.01, _claude_number(ref_rates.get("inputTokens"), 4.0))
    prior_weights = {
        "input": 1.0,
        "cacheWrite": round(max(0.05, min(5.0, _claude_number(ref_rates.get("promptCacheWriteTokens"), 5.0) / base_in)), 3),
        "cacheRead": round(max(0.0, min(1.0, _claude_number(ref_rates.get("promptCacheReadTokens"), 0.2) / base_in)), 3),
        "output": round(max(1.0, min(15.0, _claude_number(ref_rates.get("outputTokens"), 20.0) / base_in)), 2),
    }

    families = ["opus", "sonnet", "haiku"]
    for fam in sorted(fam_models):
        if fam not in families:
            families.append(fam)

    prior_mults: dict[str, float] = {}
    for fam in families:
        mods = fam_models.get(fam) or {}
        weighted_sum = 0.0
        vol_sum = 0.0
        for mod, vol in mods.items():
            rates = _claude_rates(costs, mod)
            inp_rate = _claude_number(rates.get("inputTokens"), -1.0)
            if inp_rate > 0.0:
                weighted_sum += (inp_rate / ref_usd_per_m) * vol
                vol_sum += vol
        if vol_sum > 0.0:
            raw_m = weighted_sum / vol_sum
        else:
            rates = _claude_rates(costs, fam)
            inp_rate = _claude_number(rates.get("inputTokens"), -1.0)
            raw_m = (inp_rate / ref_usd_per_m) if inp_rate > 0.0 else 1.0
        prior_mults[fam] = round(max(0.05, min(10.0, raw_m)), 3)

    return prior_weights, prior_mults


def _claude_preview(content: Any) -> str:
    if isinstance(content, list):
        content = " ".join(b["text"] for b in content if isinstance(b, dict)
                           and b.get("type") == "text" and isinstance(b.get("text"), str))
    if not isinstance(content, str):
        return ""
    return _clean_title(_CLAUDE_WRAPPERS.sub(" ", content.replace("\ufeff", "")), 300)


def _claude_pct(part: float, whole: float) -> float:
    return round(min(100.0, 100.0 * part / whole), 1) if whole > 0 else 0.0


def _claude_token_fields(counts: dict[str, Any]) -> None:
    prompt = counts["inputTokens"] + counts["cacheCreationTokens"] + counts["cacheReadTokens"]
    counts.update(promptTokens=prompt, cachedInputTokens=counts["cacheReadTokens"],
                  totalTokens=prompt + counts["outputTokens"],
                  cacheHitPct=_claude_pct(counts["cacheReadTokens"], prompt))


def _claude_reset(source):
    for key in ("resetsAt", "resets_at"):
        if key in source:
            reset = int(_parse_epoch_value(source[key]))
            return reset if reset > 0 else None
    return 0  # Missing is a legitimate resetless reading.


def _corrected_observations(samples, pct_key, now):
    corrected = []
    for row in sorted(samples, key=lambda o: o["at"]):
        if row["at"] > now + 30:
            continue
        while (corrected and not row.get("isReset") and not corrected[-1].get("isReset")
               and row["at"] - corrected[-1]["at"] <= 60
               and _claude_number(row.get(pct_key)) > _claude_number(corrected[-1].get(pct_key))):
            corrected.pop()
        corrected.append(row)
    return corrected


def _confirmed_resets(events, win, now):
    return sorted({reset for ep, window, reset in events or ()
                   if window == win and ep <= now + 30 and ep < reset <= now})


class ClaudeTranscriptState:
    """One append-only Claude Code transcript. A response can span many content records."""

    def __init__(self, path: Path, catalog: dict[str, int] | None = None,
                 costs: dict[str, dict] | None = None) -> None:
        self.path = path
        self.catalog = catalog if catalog is not None else {}
        self.costs = costs if costs is not None else _CLAUDE_DEFAULT_COSTS
        self.reset()

    def reset(self) -> None:
        self.offset = 0
        self.size = self.mtime_ns = -1
        self.mtime = self.started_epoch = self.last_activity_epoch = 0.0
        parts = self.path.parts
        stem = re.sub(r"\.jsonl(?:\.record)?$", "", self.path.name)
        self.session_id = stem
        self.account_uuid = self.organization_uuid = ""
        self.is_subagent = stem.startswith("agent-") or "subagents" in parts
        self.parent_session_id = ""
        self.agent_id = stem if self.is_subagent else ""
        project = self.path.parent.name
        if "subagents" in parts:
            idx = parts.index("subagents")
            self.parent_session_id = parts[idx - 1] if idx else ""
            project = parts[idx - 2] if idx >= 2 else ""
            self.agent_id = "/".join(parts[idx + 1:-1]) or stem
            self.session_id = f"{self.parent_session_id}:sub:{self.agent_id}"
        self.project_name = project.rstrip("-").rsplit("-", 1)[-1]
        self.cwd = self.slug = self.cli_version = self.git_branch = ""
        self.entrypoint = self.permission_mode = self.model = self.effort = self.advisor_model = ""
        self.first_prompt = self.last_prompt = self.last_task_event = ""
        self.prompt_count = 0
        self._pending_model_call: dict[str, Any] = {}
        self._model_calls: dict[str, dict[str, Any]] = {}
        self.turns: list[dict[str, Any]] = []
        self._by_id: dict[str, dict[str, Any]] = {}
        self._cache_splits: dict[str, tuple[int, int]] = {}
        self._unpriced: set[str] = set()
        self._blocks: dict[str, dict[Any, tuple[str, list[str]]]] = {}
        self.rate_samples: list[tuple[float, str, float, int]] = []
        self.quota_429_events: list[tuple[float, str, int]] = []  # (epoch, window, resets_at)
        self.model_usage: dict[str, dict[str, Any]] = {}
        self._cost_checkpoints: dict[int, float] = {}
        self._checkpoint_epochs: dict[int, float] = {}
        self._child_costs: dict[int, float] = {}
        self.cost_usd = 0.0
        self.outbound = OutboundRecorder("claude")
        self._rebuild()

    @property
    def outbound_ids(self) -> dict[tuple[str, str], tuple[float, str]]:
        return self.outbound.ids

    @property
    def outbound_invocations(self) -> list[OutboundInvocation]:
        return self.outbound.invocations

    @property
    def title(self) -> str:
        if self.is_subagent and not self.first_prompt:
            return ("Auto-Compaction (model-calls)" if self.agent_id == "model-calls"
                    else f"Subagent · {self.agent_id}")
        return _clean_title(self.first_prompt or self.last_prompt or self.slug
                            or self.project_name or self.session_id[:8], 100)

    @property
    def context_window(self) -> int:
        return self.catalog.get(self.model) or _infer_context_window(self.model)

    def update(self) -> bool:
        if self.outbound.rev != _cross_keywords(self.outbound.caller)[0]:
            self.reset()  # a provider was (un)registered: old lines may now hold signals
        try:
            st = self.path.stat()
            if (st.st_size, st.st_mtime_ns) == (self.size, self.mtime_ns):
                return False
            if st.st_size < self.offset or st.st_size == self.size:
                self.reset()
            self.mtime = st.st_mtime
            with self.path.open("rb") as stream:
                stream.seek(self.offset)
                for raw in stream:
                    if not raw.endswith(b"\n"):
                        break
                    self.offset += len(raw)
                    # M4: Never skip usage-bearing, assistant, user, owner, or cost-state lines even if nested text contains "type":"attachment"
                    if (
                        b'"usage"' not in raw
                        and b'"cost-state"' not in raw
                        and b'"session-owner"' not in raw
                        and b'"assistant"' not in raw
                        and b'"user"' not in raw
                        and b'"model_call"' not in raw
                        and b'"environment"' not in raw
                        and b'"quotaLimits"' not in raw
                        and _CLAUDE_SKIP.search(raw)
                    ):
                        continue
                    try:
                        rec = json.loads(raw)
                        if isinstance(rec, dict):
                            self._consume(rec)
                    except (ValueError, TypeError, AttributeError, OverflowError, RecursionError):
                        # A malformed complete line must not poison the next tail read.
                        continue
            self.size, self.mtime_ns = st.st_size, st.st_mtime_ns
        except OSError:
            return False
        self._rebuild()
        return True

    def _anchor_cwd(self, cwd: Any) -> None:
        if not self.cwd and isinstance(cwd, str) and cwd.strip():
            self.cwd = cwd.strip()
            self.project_name = re.split(r"[\\/]", self.cwd.rstrip("\\/"))[-1] or self.project_name

    def _consume_quota_429(self, rec: dict[str, Any], msg: dict[str, Any], ep: float) -> None:
        """Record a rejected request's quotaLimits as an exact 0% remaining sample, once per record."""
        for source in (rec, msg, rec.get("payload"), rec.get("data")):
            if not isinstance(source, dict):
                continue
            limits = source.get("quotaLimits")
            if not isinstance(limits, dict) or str(limits.get("status") or "").strip().lower() != "rejected":
                continue
            api_error = str(rec.get("apiError") or source.get("apiError") or "").strip().lower()
            if (api_error != "usage_limit_reached" and rec.get("apiErrorStatus") != 429
                    and source.get("apiErrorStatus") != 429):
                continue
            kind = str(limits.get("rateLimitType") or limits.get("rate_limit_type") or "").strip().lower()
            win = {"five_hour": "5h", "seven_day": "7d", "weekly": "7d"}.get(kind)
            if win is None:
                continue
            reset = _claude_reset(limits)
            if reset is None or (reset and reset <= ep):
                continue
            self.rate_samples.append((ep, win, 100.0, reset))
            self.quota_429_events.append((ep, win, reset))
            return

    def _consume(self, rec: dict[str, Any]) -> None:
        kind = rec.get("type")
        sid = str(rec.get("sessionId") or "")
        if rec.get("isSidechain") and not self.turns and not self.first_prompt:
            self.is_subagent = True
        if self.is_subagent:
            self.agent_id = self.agent_id or str(rec.get("agentId") or self.session_id)
            if sid and sid != self.session_id and not self.parent_session_id:
                self.parent_session_id = sid
                self.session_id = f"{sid}:sub:{self.agent_id}"
        elif sid:
            self.session_id = sid
        ep = _parse_epoch_value(rec.get("timestamp"))
        start = _parse_epoch_value(rec.get("startTime")) if kind == "cost-state" else 0
        for stamp in (ep, start):
            if stamp and (not self.started_epoch or stamp < self.started_epoch):
                self.started_epoch = stamp
        self.last_activity_epoch = max(self.last_activity_epoch, ep)
        ep = ep or self.last_activity_epoch or self.mtime
        self._anchor_cwd(rec.get("cwd"))
        for key, attr in (("slug", "slug"), ("version", "cli_version"),
                          ("gitBranch", "git_branch"), ("entrypoint", "entrypoint"),
                          ("permissionMode", "permission_mode"), ("advisorModel", "advisor_model")):
            if isinstance(rec.get(key), str) and rec[key]:
                setattr(self, attr, rec[key])
        # Follow sent -> intermediate event(s) -> came without retaining request payloads.
        parent_call = self._model_calls.get(rec.get("parentUuid"))
        if parent_call and rec.get("uuid"):
            self._model_calls[rec["uuid"]] = parent_call
        msg = rec.get("message") if isinstance(rec.get("message"), dict) else {}
        for source in (rec, msg, rec.get("payload"), rec.get("data"), rec.get("usage"), msg.get("usage")):
            if not isinstance(source, dict):
                continue
            limits = source.get("rate_limits") or source.get("rateLimits")
            if isinstance(limits, dict):
                for win, key in (("5h", "primary"), ("7d", "secondary")):
                    entry = limits.get(key)
                    if isinstance(entry, dict):
                        used = _claude_number(entry.get("used_percent", entry.get("usedPercent")), -1)
                        reset = _claude_reset(entry)
                        if used >= 0 and reset is not None and (not reset or reset > ep):
                            self.rate_samples.append((ep, win, min(100.0, used), int(reset)))
        self._consume_quota_429(rec, msg, ep)

        if kind == "session-owner":
            self.account_uuid = str(rec.get("accountUuid") or "")
            self.organization_uuid = str(rec.get("organizationUuid") or "")
        elif kind == "attachment" and isinstance(rec.get("attachment"), dict):
            att = rec["attachment"]
            if att.get("type") == "environment" and isinstance(att.get("snapshot"), dict):
                cwd = att["snapshot"].get("workingDirectory")
                if isinstance(cwd, dict):
                    cwd = cwd.get("path") or cwd.get("cwd")
                self._anchor_cwd(cwd)
            elif att.get("type") == "model_call":
                self._model_call(rec, att, parent_call, ep)
        elif kind == "user":
            content = msg.get("content")
            for block in content if isinstance(content, list) else ():
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    self.outbound.output(_flatten_text(block.get("content")), ep, str(block.get("tool_use_id") or ""))
            if not rec.get("isMeta") and not (isinstance(content, list) and content and all(
                    isinstance(b, dict) and b.get("type") == "tool_result" for b in content)):
                self.prompt_count += 1
                text = _claude_preview(content)
                if text:
                    self.first_prompt = self.first_prompt or text
                    self.last_prompt = text
            self.last_task_event = "user"
        elif kind == "last-prompt":
            self.last_prompt = _claude_preview(rec.get("lastPrompt")) or self.last_prompt
        elif kind == "queue-operation":
            self.last_task_event = "queued" if rec.get("operation") == "enqueue" else "user"
        elif kind == "api-request":
            params = rec.get("params") or {}
            self.model = str(params.get("model") or self.model)
            self.effort = str((params.get("output_config") or {}).get("effort") or self.effort)
            self.last_task_event = "api_request"
        elif kind == "assistant":
            self._assistant(rec, msg, ep)
        elif kind == "cost-state":
            self.last_task_event = "finished"
            if "totalCostUSD" in rec:
                self._cost_checkpoints[len(self.turns)] = max(0.0, _claude_number(rec["totalCostUSD"]))
                self._checkpoint_epochs[len(self.turns)] = ep
        elif kind == "system" and rec.get("subtype") == "stop_hook_summary":
            self.last_task_event = "finished"

    def _model_call(self, rec, att, parent_call, ep) -> None:
        sent, came = att.get("sent"), att.get("came")
        call = parent_call or self._pending_model_call
        if isinstance(sent, dict):
            config = sent.get("output_config")
            call = {"model": sent.get("model"), "epoch": ep, "uuid": rec.get("uuid"),
                    "effort": config.get("effort") if isinstance(config, dict) else None,
                    "promptCacheRequested": sent.get("promptCacheRequested") or rec.get("promptCacheRequested")}
            self._pending_model_call = call
            if rec.get("uuid"):
                self._model_calls[rec["uuid"]] = call
            self.last_task_event = "api_request"
        if isinstance(came, dict) and isinstance(came.get("usage"), dict):
            req_id = str(came.get("requestId") or rec.get("requestId") or "").strip()
            response = {"id": req_id or rec.get("uuid"),
                        "model": call.get("model") or came.get("model") or self.model,
                        "usage": came["usage"], "stop_reason": came.get("stop_reason")}
            event = dict(rec, requestId=req_id or rec.get("requestId"),
                         perTurnEffort=call.get("effort") or self.effort,
                         isSidechain=rec.get("isSidechain", True),
                         promptCacheRequested=rec.get("promptCacheRequested") or call.get("promptCacheRequested"))
            self._assistant(event, response, ep if rec.get("timestamp") else call.get("epoch", ep))

    def _assistant(self, rec: dict[str, Any], msg: dict[str, Any], ep: float) -> None:
        req_id = str(rec.get("requestId") or "").strip()
        mid = str(msg.get("id") or req_id or rec.get("uuid") or f"line-{self.offset}")
        self.model = str(msg.get("model") or rec.get("requestedModel") or self.model)
        self.effort = str(rec.get("perTurnEffort") or rec.get("effort") or self.effort)
        turn = self._by_id.get(mid) or (self._by_id.get(req_id) if req_id else None)
        if turn is None:
            turn = {"turn": len(self.turns) + 1, "messageId": mid, "epoch": ep,
                    "timestamp": rec.get("timestamp") or _epoch_to_iso(ep),
                    "promptPreview": self.last_prompt, "replyPreview": "", "tools": [],
                    "stopReason": None, "thinkingDurationMs": 0,
                    "isSidechain": bool(rec.get("isSidechain", self.is_subagent)),
                    "speed": "standard", "webSearchRequests": 0, "promptCacheRequested": "",
                    "agentId": self.agent_id, **dict.fromkeys(_CLAUDE_COUNTS, 0)}
            self.turns.append(turn)
        self._by_id[mid] = turn
        if req_id:
            self._by_id[req_id] = turn
        if req_id and turn.get("messageId") == req_id and mid != req_id:
            turn["messageId"] = mid
        turn.update(model=self.model, effort=self.effort, advisorModel=self.advisor_model,
                    isSidechain=bool(rec.get("isSidechain") or turn["isSidechain"]),
                    agentId=str(rec.get("agentId") or turn["agentId"]),
                    stopReason=msg.get("stop_reason") or turn["stopReason"],
                    thinkingDurationMs=max(turn["thinkingDurationMs"],
                                           int(_claude_number(rec.get("thinkingDurationMs")))))
        content = msg.get("content") or []
        if not isinstance(content, (list, str)):
            content = []
        text = _claude_preview(content)
        tool_blocks = [b for b in content if isinstance(b, dict)
                       and b.get("type") == "tool_use" and isinstance(b.get("name"), str)]
        tools = [b["name"] for b in tool_blocks]
        for block in tool_blocks:
            command, cwd = _tool_command(block["name"], block.get("input"))
            self.outbound.call(block["name"], command, cwd or str(rec.get("cwd") or self.cwd), ep,
                               str(block.get("id") or ""))
        if text or tools:
            blocks = self._blocks.setdefault(turn["messageId"], {})
            index = rec.get("apiBlockIndex")
            key = str(index) if index is not None else str(rec.get("uuid") or (text, tools))
            blocks[key] = (text, tools)
            turn["replyPreview"] = _claude_preview(" ".join(t for t, _ in blocks.values()))
            turn["tools"] = [name for _, names in blocks.values() for name in names]

        usage = msg["usage"] if isinstance(msg.get("usage"), dict) else {}
        details = usage.get("output_tokens_details")
        if not isinstance(details, dict):
            details = {}
        cc = usage.get("cache_creation")
        tools_used = usage.get("server_tool_use")
        turn["speed"] = str(usage.get("speed") or turn["speed"])
        turn["promptCacheRequested"] = str(rec.get("promptCacheRequested") or usage.get("promptCacheRequested")
                                           or turn["promptCacheRequested"])
        if isinstance(tools_used, dict):
            turn["webSearchRequests"] = max(turn["webSearchRequests"],
                                            int(_claude_number(tools_used.get("web_search_requests"))))
        for key, raw in (("inputTokens", usage.get("input_tokens")),
                         ("cacheCreationTokens", usage.get("cache_creation_input_tokens")),
                         ("cacheReadTokens", usage.get("cache_read_input_tokens")),
                         ("outputTokens", usage.get("output_tokens")),
                         ("thinkingTokens", details.get("thinking_tokens", usage.get("thinking_tokens")))):
            turn[key] = max(turn[key], int(_claude_number(raw)))
        if isinstance(cc, dict):
            hour = max(0, int(_claude_number(cc.get("ephemeral_1h_input_tokens"))))
            short = max(0, int(_claude_number(cc.get("ephemeral_5m_input_tokens"))))
            if hour + short >= sum(self._cache_splits.get(mid, ())):
                self._cache_splits[mid] = hour, short
        hour, short = self._cache_splits.get(mid, (0, 0))
        turn["cacheCreationTokens"] = max(turn["cacheCreationTokens"], hour + short)
        remainder = turn["cacheCreationTokens"] - hour - short
        if turn["promptCacheRequested"] == "1h":
            hour += remainder
        else:
            short += remainder
        turn.update(cacheCreation1hTokens=hour, cacheCreation5mTokens=short)
        _claude_token_fields(turn)
        self._price_turn(turn)
        self.last_task_event = turn["stopReason"] or "streaming"

    def _price_turn(self, turn) -> None:
        if _claude_price_turn(turn, self.costs):
            self._unpriced.discard(turn["messageId"])
        else:
            self._unpriced.add(turn["messageId"])

    def reconcile_child_costs(self, children) -> None:
        """Exclude child spend from the fallback for unknown parent models."""
        if not self._unpriced or not self._cost_checkpoints:
            return
        totals = {}
        if children:
            events = sorted((t["epoch"], t["costUsd"]) for child in children for t in child.turns)
            running = 0.0
            pos = 0
            for end, ep in sorted(self._checkpoint_epochs.items(), key=lambda item: item[1]):
                while pos < len(events) and events[pos][0] <= ep:
                    running += events[pos][1]
                    pos += 1
                totals[end] = running
        if totals != self._child_costs:
            self._child_costs = totals
            self._rebuild()

    def _rebuild(self) -> None:
        # Checkpoints can include other sessions. Never replace known per-turn costs
        # with a share of the parent's running total.
        begin, previous = 0, 0.0
        for end, checkpoint in self._cost_checkpoints.items():
            if not self._unpriced:
                break
            cost = checkpoint - self._child_costs.get(end, 0.0)
            batch = self.turns[begin:end]
            unknown = [t for t in batch if t["messageId"] in self._unpriced]
            if unknown:
                known = sum(t["costUsd"] for t in batch if t["messageId"] not in self._unpriced)
                residual = max(0.0, cost - previous - known)
                tokens = sum(t["totalTokens"] for t in unknown)
                for t in unknown:
                    share = t["totalTokens"] / tokens if tokens else 1 / len(unknown)
                    t["costUsd"] = residual * share
                    t["weightedTokens"] = round(t["costUsd"] * _CLAUDE_TOKENS_PER_USD)
            begin, previous = end, cost
        self.model_usage = {}
        self.totals = dict.fromkeys(_CLAUDE_COUNTS, 0)
        self.sidechain_turns = self.sidechain_tokens = 0
        for turn in self.turns:
            model = turn["model"]
            usage = self.model_usage.setdefault(model, dict.fromkeys(_CLAUDE_COUNTS, 0))
            usage["turns"] = usage.get("turns", 0) + 1
            usage["costUsd"] = usage.get("costUsd", 0.0) + turn["costUsd"]
            for key in _CLAUDE_COUNTS:
                usage[key] += turn[key]
                self.totals[key] += turn[key]
            if turn["isSidechain"]:
                self.sidechain_turns += 1
                self.sidechain_tokens += turn["totalTokens"]
        self.cost_usd = math.fsum(t["costUsd"] for t in self.turns)
        _claude_token_fields(self.totals)
        self.turn_count = len(self.turns)
        self.total_tokens = self.totals["totalTokens"]
        self.total_input_tokens = self.totals["inputTokens"]
        self.total_cache_creation_tokens = self.totals["cacheCreationTokens"]
        self.total_cache_read_tokens = self.totals["cacheReadTokens"]
        self.total_output_tokens = self.totals["outputTokens"]
        self.total_thinking_tokens = self.totals["thinkingTokens"]
        self.context_used = self.turns[-1]["totalTokens"] if self.turns else 0
        self.peak_context_used = max((t["totalTokens"] for t in self.turns), default=0)

    def is_running(self, now: float) -> bool:
        return (now - max(self.last_activity_epoch, self.mtime) <= 300.0
                and self.last_task_event in ("user", "queued", "api_request", "tool_use", "streaming"))

    def to_summary_dict(self, now: float, account_id: str) -> dict[str, Any]:
        running = self.is_running(now)
        updated = max(self.last_activity_epoch, self.mtime)
        sparkline = [int(t.get("totalTokens") or 0) for t in self.turns[-24:]]
        last_tools = list(self.turns[-1].get("tools") or []) if self.turns else []
        first_base = 0
        for t in self.turns:
            p_tok = int(t.get("promptTokens") or (t.get("inputTokens", 0) + t.get("cacheCreationTokens", 0) + t.get("cacheReadTokens", 0)))
            if p_tok > 0:
                first_base = p_tok
                break
        est_instr = min(first_base, int(self.context_used or 0))
        return {
            "id": self.session_id, "provider": "claude", "title": self.title, "slug": self.slug,
            "cwd": self.cwd, "projectName": self.project_name, "cliVersion": self.cli_version,
            "gitBranch": self.git_branch, "entrypoint": self.entrypoint, "permissionMode": self.permission_mode,
            "model": self.model, "effort": self.effort, "advisorModel": self.advisor_model,
            "accountId": account_id, "accountUuid": self.account_uuid, "organizationUuid": self.organization_uuid,
            "status": "RUNNING" if running else "IDLE", "isRunning": running, "lastTaskEvent": self.last_task_event,
            "startedAt": _epoch_to_iso(self.started_epoch or self.mtime), "startedEpoch": self.started_epoch or self.mtime,
            "updatedAt": _epoch_to_iso(updated), "updatedEpoch": updated,
            "contextUsed": self.context_used, "contextWindow": self.context_window,
            "contextPct": _claude_pct(self.context_used, self.context_window),
            "peakContextUsed": self.peak_context_used,
            "peakContextPct": _claude_pct(self.peak_context_used, self.context_window),
            "estInstructionsTokens": est_instr,
            "sparkline": sparkline,
            "lastTools": last_tools,
            "promptCount": self.prompt_count,
            **self.totals, "costUsd": self.cost_usd, "turns": len(self.turns), "turnCount": len(self.turns),
            "isSubagent": self.is_subagent, "parentSessionId": self.parent_session_id,
            "agentId": self.agent_id, "sidechainTurns": self.sidechain_turns, "sidechainTokens": self.sidechain_tokens,
        }


class ClaudeMonitor:
    """Read-only local project index. Only the engine persists account edits."""

    def __init__(self, projects_dir: Path = DEFAULT_CLAUDE_DIR) -> None:
        self._lock = threading.Lock()
        self.projects_dir = projects_dir
        self._states_by_path: dict[Path, ClaudeTranscriptState] = {}
        self._catalog: dict[str, int] = {}
        self._costs: dict[str, dict] = {}
        self._profile: dict[str, str] = {}
        self._last_dir_scan = -math.inf
        self._metadata_key = None

    def set_projects_dir(self, new_dir: Path) -> bool:
        with self._lock:
            if new_dir == self.projects_dir:
                return False
            self.projects_dir = new_dir
            self._states_by_path.clear()
            self._catalog.clear()
            self._profile = {}
            self._last_dir_scan = -math.inf
            self._metadata_key = None
            return True

    def _metadata(self) -> None:
        base = self.projects_dir.parent
        directory = base / "cache" / "model-catalog"
        files = []
        try:
            if not directory.is_symlink() and not directory.parent.is_symlink():
                files = sorted(p for p in directory.glob("*.json")
                               if not p.is_symlink() and p.name.lower() != ".credentials.json")
        except OSError:
            pass
        key = []
        for path in [*files, base / ".claude.json", Path.home() / ".claude.json"]:
            try:
                if path.is_symlink():
                    continue
                stat = path.stat()
                key.append((path, stat.st_size, stat.st_mtime_ns))
            except OSError:
                continue
        if key == self._metadata_key:
            return
        self._metadata_key = key
        self._profile = _claude_profile(self.projects_dir)
        costs = _claude_model_costs(self.projects_dir)
        if costs != self._costs:
            self._costs = costs
            for state in self._states_by_path.values():
                state.costs = costs
                for turn in state.turns:
                    state._price_turn(turn)
                state._rebuild()
        self._catalog.clear()
        for path in files:
            try:
                data = json.loads(path.read_bytes())
                for entry in data["catalog"]["config"]["models"]:
                    if not isinstance(entry, dict) or not isinstance(entry.get("runtime"), dict):
                        continue
                    limit = int(_claude_number(entry["runtime"].get("max_input_tokens")))
                    if limit > 0 and entry.get("id"):
                        self._catalog[str(entry["id"])] = limit
            except (OSError, KeyError, TypeError, ValueError, OverflowError, RecursionError):
                continue

    @staticmethod
    def _scan(directory: Path, depth: int = 0):
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    if entry.is_symlink() or getattr(entry, "is_junction", lambda: False)():
                        continue
                    if entry.name.endswith((".jsonl", ".jsonl.record")) and entry.is_file(follow_symlinks=False):
                        yield Path(entry.path)
                    elif depth < 4 and entry.is_dir(follow_symlinks=False):
                        yield from ClaudeMonitor._scan(Path(entry.path), depth + 1)
        except OSError:
            return

    def _refresh_locked(self, now: float, force: bool = False) -> dict[str, ClaudeTranscriptState]:
        if force or now - self._last_dir_scan >= 2.5:
            self._metadata()
            self._states_by_path = {
                path: self._states_by_path.get(path) or ClaudeTranscriptState(path, self._catalog, self._costs)
                for path in sorted(self._scan(self.projects_dir))
            }
            self._last_dir_scan = now
        states = {}
        for state in self._states_by_path.values():
            state.update()
            prev = states.get(state.session_id)
            if prev is None or state.mtime > prev.mtime:
                states[state.session_id] = state
        children = {}
        for state in states.values():
            if state.parent_session_id:
                children.setdefault(state.parent_session_id, []).append(state)
        for sid, state in states.items():
            state.reconcile_child_costs(children.get(sid))
        return states

    def outbound_signals(self) -> dict[str, tuple[dict[tuple[str, str], tuple[float, str]], list[OutboundInvocation]]]:
        """Recorded (ids, invocations) per session ID, only for sessions that have any."""
        with self._lock:
            newest: dict[str, ClaudeTranscriptState] = {}
            for state in self._states_by_path.values():
                prev = newest.get(state.session_id)
                if prev is None or state.mtime > prev.mtime:
                    newest[state.session_id] = state
            return {
                sid.lower(): (dict(state.outbound_ids), list(state.outbound_invocations))
                for sid, state in newest.items()
                if state.outbound_ids or state.outbound_invocations
            }

    @staticmethod
    def _build_cumulative(parent: dict[str, Any], subs: list[dict[str, Any]]) -> dict[str, Any]:
        members = [parent, *subs]
        cum = {k: sum(m[k] for m in members) for k in _CLAUDE_COUNTS}
        _claude_token_fields(cum)
        cum.update({k: parent[k] for k in ("contextUsed", "contextWindow", "contextPct",
                                           "peakContextUsed", "peakContextPct", "promptCount")})
        cum.update(turns=sum(m["turnCount"] for m in members), subagentCount=len(subs),
                   runningSubagents=sum(s["isRunning"] for s in subs),
                   costUsd=round(sum(m["costUsd"] for m in members), 6))
        return cum

    @staticmethod
    def _learned_limit(samples, recent):
        """Fit weighted tokens per 100 percentage points through the origin."""
        if len(samples) < 2:
            return None
        # Prefix at each observation includes turns at its timestamp, so subtraction
        # measures (earlier.at, later.at] without scanning the transcript for each pair.
        ordered = sorted(recent, key=lambda t: t["epoch"])
        prefix = []
        pos = running = 0
        numerator = denominator = 0.0
        cycle = 0
        for i, later in enumerate(samples):
            if i:
                prev = samples[i - 1]
                if (later.get("isReset") or later["remainingPct"] > prev["remainingPct"]
                        or prev.get("planMultiplier", 1) != later.get("planMultiplier", 1)
                        or 0 < (prev.get("resetsAt") or 0) <= later["at"]
                        or (prev.get("resetsAt") and later.get("resetsAt")
                            and prev["resetsAt"] != later["resetsAt"])):
                    cycle = i
            while pos < len(ordered) and ordered[pos]["epoch"] <= later["at"]:
                running += ordered[pos]["weightedTokens"]
                pos += 1
            prefix.append(running)
            for j in range(cycle, i):
                earlier = samples[j]
                drop = earlier["remainingPct"] - later["remainingPct"]
                if drop < 2 or earlier["at"] >= later["at"]:
                    continue
                delta = running - prefix[j]
                if not delta and "weightedTokensAtObs" in earlier and "weightedTokensAtObs" in later:
                    delta = (_claude_number(later["weightedTokensAtObs"])
                             - _claude_number(earlier["weightedTokensAtObs"]))
                if delta > 0:
                    numerator += delta * drop
                    denominator += drop * drop
        if not denominator:
            return None
        return round(max(100_000, min(5_000_000_000, 100 * numerator / denominator)))

    @staticmethod
    def _detect_external_usage(acc, now, all_turns_for_acc, observations_for_acc,
                               events_429_for_acc) -> tuple[int, float, str]:
        """Find quota use that this device's transcripts cannot explain.

        Only two high-confidence signals count: a manual % drop without any local tokens, and a
        429 while the calibrated estimate still had at least 20% left.
        Returns (event count, epoch of the latest event, its reason)."""
        events: set[tuple[float, str]] = set()
        epochs: list[float] = []
        ordered: list[dict[str, Any]] | None = None

        def turns_between(start: float, end: float, include_start: bool = False) -> list[dict[str, Any]]:
            nonlocal ordered, epochs
            if ordered is None:
                ordered = sorted(all_turns_for_acc or [], key=lambda t: float(t.get("epoch") or 0.0))
                epochs = [float(t.get("epoch") or 0.0) for t in ordered]
            lo = bisect_left(epochs, start) if include_start else bisect_right(epochs, start)
            return ordered[lo:bisect_right(epochs, end)]

        obs_by_win: dict[str, list[dict[str, Any]]] = {}
        for win, max_span, threshold in (("5h", 18_000, 2.0), ("7d", 604_800, 1.5)):
            samples = _corrected_observations(
                (o for o in observations_for_acc or [] if o.get("window") == win), "remainingPct", now)
            boundaries = _confirmed_resets(events_429_for_acc, win, now)
            obs_by_win[win] = samples
            fallback_mult = _claude_plan_multiplier(acc, win)
            for a, b in zip(samples, samples[1:]):
                if b.get("isReset"):
                    continue
                t_a, t_b = _claude_number(a.get("at")), _claude_number(b.get("at"))
                dt = t_b - t_a
                # Ignore rapid re-entries (<60s), which are typically manual typo corrections
                if (dt < 60.0 or dt > max_span or t_b < now - 14 * 86400
                        or any(t_a < reset <= t_b for reset in boundaries)):
                    continue
                # Observations on either side of a reset belong to different cycles
                reset_a, reset_b = _claude_number(a.get("resetsAt")), _claude_number(b.get("resetsAt"))
                if (reset_a > 0.0 and reset_a <= t_b) or (reset_b > 0.0 and t_a < reset_b - max_span - 60.0):
                    continue
                mult_a = _claude_number(a.get("planMultiplier")) or fallback_mult
                mult_b = _claude_number(b.get("planMultiplier")) or fallback_mult
                if abs(mult_a - mult_b) > 1e-6:
                    continue
                pct_a = _claude_number(a.get("remainingPct"), -1.0)
                pct_b = _claude_number(b.get("remainingPct"), -1.0)
                if pct_b < 0.0 or pct_a - pct_b < threshold - 1e-9:
                    continue
                # Turns of a model without a price weigh 0 but are still local activity
                if sum(t.get("weightedTokens") or t.get("totalTokens") or 0 for t in turns_between(t_a, t_b)) > 0:
                    continue
                if ("weightedTokensAtObs" in a and "weightedTokensAtObs" in b
                        and _claude_number(b["weightedTokensAtObs"]) > _claude_number(a["weightedTokensAtObs"])):
                    continue
                events.add((round(t_b, 3), "zero_token_drop"))

        counted_cycles = set()
        for ep_429, win, reset_429 in sorted(events_429_for_acc or []):
            if win not in _CLAUDE_WINDOWS or not now - 14 * 86400 <= ep_429 <= now + 30:
                continue
            max_span = _CLAUDE_WINDOWS[win]
            cutoff = ep_429 - max_span
            samples = [o for o in obs_by_win[win] if _claude_number(o.get("at")) < ep_429]
            cycle_start = max((o["resetsAt"] for o in samples if o.get("resetsAt")
                               and cutoff <= o["resetsAt"] <= ep_429), default=cutoff)
            prior = _confirmed_resets(events_429_for_acc, win, ep_429)
            cycle_start = max(cycle_start, max(prior, default=0))
            if reset_429 > 0:
                cycle_start = max(cycle_start, reset_429 - max_span - 60.0)
            cycle_before: list[dict[str, Any]] = []
            for o in samples:
                if o["at"] >= cycle_start:
                    if o.get("isReset"):
                        cycle_before.clear()
                    if not o.get("resetsAt") or o["resetsAt"] > ep_429:
                        cycle_before.append(o)
            if not cycle_before:
                continue  # without a baseline the default limit alone proves nothing
            valid_before = cycle_before[-1]
            recent_before = turns_between(cutoff, ep_429, include_start=True)
            learned = ClaudeMonitor._learned_limit(cycle_before, recent_before)
            limit_before = learned or acc["limit" + win]
            since = [t for t in recent_before if t["epoch"] > valid_before["at"]]
            if any(t.get("totalTokens", 0) > 0 and not t.get("weightedTokens") for t in since):
                continue
            delta_before = sum(t["weightedTokens"] for t in since)
            if limit_before <= 0 or (not learned and delta_before / limit_before > 0.05):
                continue
            cycle_key = (win, reset_429 or valid_before["at"])
            if cycle_key not in counted_cycles and valid_before["remainingPct"] - delta_before / limit_before * 100.0 >= 20.0:
                counted_cycles.add(cycle_key)
                events.add((round(ep_429, 3), "early_429"))

        if not events:
            return 0, 0.0, ""
        latest_ep, latest_reason = max(events)
        return len(events), latest_ep, latest_reason

    @staticmethod
    def _quota(acc, now, turns, rates, observations, active_id, shared_info=None, events_429=()):
        aid = acc["id"]
        obs = [o for o in observations if o.get("accountId") == aid and o["at"] <= now + 30]
        rates = {win: sample for win, sample in rates.items()
                 if sample[0] <= now + 30 and sample[2] >= 0}
        if shared_info is None:
            shared_info = _resolve_shared_account(acc.get("sharedMode"), False)
        shared = shared_info["sharedAccountEffective"]
        last_sync = max((_claude_number(o.get("at")) for o in obs if not o.get("isReset")), default=0.0)
        out = {**acc, "active": aid == active_id, "isActive": aid == active_id,
               "observations": obs, "planType": acc["plan"], "hasTelemetry": bool(rates),
               "planLabel": _CLAUDE_PLANS[acc["plan"]]["label"],
               **shared_info, "lastSyncAt": _epoch_to_iso(last_sync)}
        threshold = acc["warnThresholdPct"]
        sources = []
        for win, seconds in _CLAUDE_WINDOWS.items():
            cutoff = now - seconds
            recent = [t for t in turns if cutoff <= t["epoch"] <= now]
            tokens = sum(t["totalTokens"] for t in recent)
            weighted = sum(t["weightedTokens"] for t in recent)
            samples = sorted((o for o in obs if o["window"] == win), key=lambda o: o["at"])
            latest = samples[-1] if samples else None
            # An expired reset also invalidates older observations with no expiry.
            cycle_start = max((o["resetsAt"] for o in samples if o.get("resetsAt")
                               and o["at"] <= now and cutoff <= o["resetsAt"] <= now), default=cutoff)
            cycle_start = max(cycle_start, max(_confirmed_resets(events_429, win, now), default=0),
                              max((o["at"] for o in samples if o.get("isReset") and o["at"] <= now), default=0))
            epoch, used, reset = rates.get(win, (0, 0, 0))
            if reset and epoch <= now and cutoff <= reset <= now:
                cycle_start = max(cycle_start, reset)
            cycle = []
            for o in samples:
                if cycle_start <= o["at"] <= now:
                    if o.get("isReset"):
                        cycle.clear()
                    if not o.get("resetsAt") or o["resetsAt"] > now:
                        cycle.append(o)
            valid = cycle[-1] if cycle else None
            # Local tokens explain only part of a shared account's quota, so never learn from it.
            learned = None if shared else ClaudeMonitor._learned_limit(cycle, recent)
            limit = learned or acc["limit" + win]
            expired = bool(reset and reset <= now)
            if (win in rates and epoch >= cycle_start and (not valid or valid["at"] <= epoch)
                    and (reset > now or not reset)):
                source = "exact"
                remaining = 100.0 - used
            elif valid:
                source = "calibrated"
                delta = sum(t["weightedTokens"] for t in recent if t["epoch"] > valid["at"])
                remaining = valid["remainingPct"] - delta / limit * 100.0
                reset, expired = int(valid.get("resetsAt") or 0), False
            else:
                source = "budget" if acc["plan"] == "custom" else "uncalibrated"
                current = sum(t["weightedTokens"] for t in recent if t["epoch"] >= cycle_start)
                remaining = 100.0 - current / limit * 100.0
                if epoch < cycle_start and not expired:
                    reset = 0
            remaining = round(max(0.0, min(100.0, remaining)), 1)
            sources.append(source)
            out.update({
                f"tokens{win}": tokens, f"netTokens{win}": tokens - sum(t["cacheReadTokens"] for t in recent),
                f"weightedTokens{win}": weighted, f"costUsd{win}": round(math.fsum(t["costUsd"] for t in recent), 6),
                f"turns{win}": len(recent),
                f"learnedLimit{win}": learned, f"effectiveLimit{win}": limit,
                f"budgetUsd{win}": round(limit / _CLAUDE_TOKENS_PER_USD, 2),
                f"remaining{win}Pct": remaining, f"used{win}Pct": round(100.0 - remaining, 1),
                f"resets{win}At": reset, f"resets{win}Iso": _epoch_to_iso(reset),
                f"reset{win}Expired": expired, f"quotaSource{win}": source,
                f"belowThreshold{win}": remaining <= threshold, f"lastObservation{win}": latest,
            })
        minimum = min(out["remaining5hPct"], out["remaining7dPct"])
        below = minimum <= threshold
        out.update(minRemainingPct=minimum, belowThreshold=below,
                   quotaStatus="critical" if below else ("warning" if minimum <= threshold + 10 else "ok"),
                   isCalibrated="exact" in sources or "calibrated" in sources,
                   quotaMode=next(mode for mode in ("exact", "calibrated", "budget", "uncalibrated")
                                  if mode in sources))
        return out

    @staticmethod
    def _account_resolver(states, accounts, switches, active_id, deleted_owners=None):
        owners = {a["accountUuid"].lower(): a["id"] for a in accounts if a.get("accountUuid")}
        tombstones = {
            str(k).lower(): str(v)
            for k, v in (deleted_owners or {}).items()
            if k and v and str(k).lower() not in owners
        }
        switches = sorted(switches, key=lambda sw: sw["at"])
        times = [s["at"] for s in switches]

        def resolve(state, ep):
            parent = states.get(state.parent_session_id)
            owner = (state.account_uuid or (parent.account_uuid if parent else "")).lower()
            if owner in owners:
                return owners[owner]
            if owner in tombstones:
                return tombstones[owner]
            if switches and ep > 0:
                return switches[max(0, bisect_right(times, ep) - 1)]["accountId"]
            return active_id

        return resolve

    @classmethod
    def _groups(cls, states, now, resolve):
        items = {sid: s.to_summary_dict(now, resolve(s, s.last_activity_epoch or s.mtime))
                 for sid, s in states.items()}
        children = {}
        roots = []
        for sid, state in states.items():
            root = sid
            seen = {sid}
            while states[root].parent_session_id in states:
                parent = states[root].parent_session_id
                if parent in seen:
                    root = sid
                    break
                seen.add(parent)
                root = parent
            if root == sid:
                roots.append(items[sid])
            else:
                children.setdefault(root, []).append(items[sid])
        for item in roots:
            subs = children.get(item["id"], [])
            subs.sort(key=lambda s: (not s["isRunning"], -s["updatedEpoch"]))
            item.update(subagents=subs, cumulative=cls._build_cumulative(item, subs),
                        effectiveUpdatedEpoch=max(m["updatedEpoch"] for m in [item, *subs]))
        roots.sort(key=lambda m: (not (m["isRunning"] or m["cumulative"]["runningSubagents"]),
                                  -m["effectiveUpdatedEpoch"]))
        return roots, items

    @staticmethod
    def _ols_estimate(
        accounts: list[dict[str, Any]],
        turns_by_acc: dict[str, list[dict[str, Any]]],
        observations: list[dict[str, Any]],
        now: float,
        costs: dict[str, dict[str, Any]] | None = None,
        excluded_account_ids: set[str] | None = None,
        events_429_by_acc=None,
    ) -> dict[str, Any]:
        """
        Plan-Normalize OLS estimator for Claude accounts (pure Python stdlib).

        Shared accounts (excluded_account_ids) contribute neither pairs nor priors.

        Normalizes token deltas across Claude plans (pro=1, team=3, max-5x=5,
        enterprise=10, max-20x=20) to a Pro 1x reference base, honors reset
        markers and expired reset windows, and fits regularized token component
        weights + model-family multipliers anchored to cost-table priors.
        """
        eff_costs = costs if costs else _CLAUDE_DEFAULT_COSTS
        excluded = {str(aid) for aid in excluded_account_ids or ()}
        if excluded:
            turns_by_acc = {aid: rows for aid, rows in turns_by_acc.items() if aid not in excluded}
        prior_weights, prior_mults = _claude_ols_priors(eff_costs, turns_by_acc)

        acc_by_id = {str(a["id"]): a for a in accounts}
        acc_names = {str(a["id"]): str(a.get("name") or a["id"]) for a in accounts}

        valid_obs: list[dict[str, Any]] = []
        for o in observations or []:
            if not isinstance(o, dict):
                continue
            aid = str(o.get("accountId") or "")
            win = str(o.get("window") or "")
            at = _claude_number(o.get("at"), -1.0)
            pct = _claude_number(o.get("remainingPct"), -1.0)
            if aid in acc_by_id and win in _CLAUDE_WINDOWS and 0.0 < at <= now + 30.0 and 0.0 <= pct <= 100.0:
                valid_obs.append(o)
        valid_obs.sort(key=lambda o: _claude_number(o.get("at")))

        # Pre-sort turns per account for O(log N) interval lookup
        sorted_turns: dict[str, tuple[list[float], list[dict[str, Any]]]] = {}
        for aid, acc_turns in turns_by_acc.items():
            ordered = sorted(acc_turns, key=lambda t: float(t.get("epoch") or 0.0))
            sorted_turns[aid] = ([float(t.get("epoch") or 0.0) for t in ordered], ordered)

        # Pair structure: (dpct, fam_deltas {fam: (di, dcw, dcr, do)}, fallback_weighted)
        pairs_by_win: dict[str, list[tuple[float, dict[str, tuple[float, float, float, float]], float]]] = {
            "5h": [],
            "7d": [],
        }
        fam_vol: dict[str, float] = {}
        fam_pair_count: dict[str, int] = {}

        for win, max_span in _CLAUDE_WINDOWS.items():
            by_acc: dict[str, list[dict[str, Any]]] = {}
            for o in valid_obs:
                if o.get("window") == win and str(o["accountId"]) not in excluded:
                    by_acc.setdefault(str(o["accountId"]), []).append(o)

            for aid, acc_obs in by_acc.items():
                acc_obj = acc_by_id.get(aid)
                fallback_mult = _claude_plan_multiplier(acc_obj, win)
                epochs, acc_turns = sorted_turns.get(aid, ([], []))
                boundaries = _confirmed_resets((events_429_by_acc or {}).get(aid), win, now)

                for i in range(1, len(acc_obs)):
                    a, b = acc_obs[i - 1], acc_obs[i]
                    # Never end a delta pair on a reset marker
                    if b.get("isReset"):
                        continue
                    t_a = _claude_number(a.get("at"))
                    t_b = _claude_number(b.get("at"))
                    dt = t_b - t_a
                    if dt <= 0.0 or dt > max_span or any(t_a < r <= t_b for r in boundaries):
                        continue
                    # Honor expired resets: if a's window expired before b, they are different cycles
                    reset_a = _claude_number(a.get("resetsAt"))
                    if reset_a > 0.0 and reset_a <= t_b:
                        continue
                    reset_b = _claude_number(b.get("resetsAt"))
                    if reset_b > 0.0 and t_a < reset_b - max_span - 60.0:
                        continue
                    mult_a = _claude_number(a.get("planMultiplier")) or fallback_mult
                    mult_b = _claude_number(b.get("planMultiplier")) or fallback_mult
                    if abs(mult_a - mult_b) > 1e-6:
                        continue
                    mult = max(0.05, mult_b)

                    pct_a = _claude_number(a.get("remainingPct"))
                    pct_b = _claude_number(b.get("remainingPct"))
                    # Never form a pair when remaining % increased or drop is too tiny
                    if pct_b > pct_a:
                        continue
                    dpct = pct_a - pct_b
                    if dpct < 1.0:
                        continue

                    lo = bisect_right(epochs, t_a)
                    hi = bisect_right(epochs, t_b)
                    totals: dict[str, list[float]] = {}
                    for idx_t in range(lo, hi):
                        trn = acc_turns[idx_t]
                        fam = _claude_model_family(str(trn.get("model") or ""))
                        bucket = totals.get(fam)
                        if bucket is None:
                            bucket = [0.0, 0.0, 0.0, 0.0]
                            totals[fam] = bucket
                        bucket[0] += float(trn.get("inputTokens") or 0)
                        bucket[1] += float(trn.get("cacheCreationTokens") or 0)
                        bucket[2] += float(trn.get("cacheReadTokens") or 0)
                        bucket[3] += float(trn.get("outputTokens") or 0)

                    fam_deltas: dict[str, tuple[float, float, float, float]] = {}
                    fallback_w = 0.0
                    for fam, (ti, tcw, tcr, to) in totals.items():
                        di, dcw, dcr, do = ti / mult, tcw / mult, tcr / mult, to / mult
                        vol = (
                            di
                            + prior_weights["cacheWrite"] * dcw
                            + prior_weights["cacheRead"] * dcr
                            + prior_weights["output"] * do
                        )
                        if vol > 0.0:
                            fam_deltas[fam] = (di, dcw, dcr, do)
                            fam_vol[fam] = fam_vol.get(fam, 0.0) + vol
                            fam_pair_count[fam] = fam_pair_count.get(fam, 0) + 1
                            if fam not in prior_mults:
                                rates = _claude_rates(eff_costs, fam)
                                inp_r = _claude_number(rates.get("inputTokens"), -1.0)
                                ref_m = 1_000_000.0 / _CLAUDE_TOKENS_PER_USD
                                prior_mults[fam] = round(max(0.05, min(10.0, (inp_r / ref_m) if inp_r > 0 else 1.0)), 3)

                    if not fam_deltas:
                        sa = a.get("snap") if isinstance(a.get("snap"), dict) else None
                        sb = b.get("snap") if isinstance(b.get("snap"), dict) else None
                        if sa and sb:
                            di = max(0.0, _claude_number(sb.get("inputTokens")) - _claude_number(sa.get("inputTokens"))) / mult
                            dcw = max(0.0, _claude_number(sb.get("cacheCreationTokens")) - _claude_number(sa.get("cacheCreationTokens"))) / mult
                            dcr = max(0.0, _claude_number(sb.get("cacheReadTokens")) - _claude_number(sa.get("cacheReadTokens"))) / mult
                            do = max(0.0, _claude_number(sb.get("outputTokens")) - _claude_number(sa.get("outputTokens"))) / mult
                            if (di + dcw + dcr + do) > 0.0:
                                fam_deltas["opus"] = (di, dcw, dcr, do)
                                vol = di + prior_weights["cacheWrite"] * dcw + prior_weights["cacheRead"] * dcr + prior_weights["output"] * do
                                fam_vol["opus"] = fam_vol.get("opus", 0.0) + vol
                                fam_pair_count["opus"] = fam_pair_count.get("opus", 0) + 1
                        if not fam_deltas and "weightedTokensAtObs" in a and "weightedTokensAtObs" in b:
                            dw = (_claude_number(b.get("weightedTokensAtObs")) - _claude_number(a.get("weightedTokensAtObs"))) / mult
                            if dw > 0.0:
                                fallback_w = dw

                    if fam_deltas or fallback_w > 0.0:
                        pairs_by_win[win].append((dpct, fam_deltas, fallback_w))

        p5 = pairs_by_win["5h"]
        p7 = pairs_by_win["7d"]
        total_pairs = len(p5) + len(p7)

        prior_cw = prior_weights["cacheWrite"]
        prior_cr = prior_weights["cacheRead"]
        prior_out = prior_weights["output"]

        anchor_family = max(fam_vol, key=fam_vol.get, default="opus")
        tot_vol = max(sum(fam_vol.values()), 1.0)
        active_fams = [
            f for f in sorted(fam_vol, key=fam_vol.get, reverse=True)
            if total_pairs >= 3 and f != anchor_family and fam_vol[f] / tot_vol >= 0.005
        ]

        def pair_u(
            pair: tuple[float, dict[str, tuple[float, float, float, float]], float],
            w_cw: float,
            w_cr: float,
            w_out: float,
            mults: dict[str, float],
        ) -> float:
            _dpct, fdeltas, fb_w = pair
            if not fdeltas:
                return fb_w
            u = 0.0
            for fam, (di, dcw, dcr, do) in fdeltas.items():
                m_f = mults.get(fam, prior_mults.get(fam, 1.0))
                u += m_f * (di + w_cw * dcw + w_cr * dcr + w_out * do)
            return u

        def _fit_alpha(
            pairs: list[tuple[float, dict[str, tuple[float, float, float, float]], float]],
            w_cw: float,
            w_cr: float,
            w_out: float,
            mults: dict[str, float],
        ) -> float:
            num = den = 0.0
            for p in pairs:
                u = pair_u(p, w_cw, w_cr, w_out, mults)
                num += u * p[0]
                den += u * u
            return num / den if den > 0.0 else 0.0

        best_cw, best_cr, best_out = prior_cw, prior_cr, prior_out
        prior_log_f = [math.log(max(0.05, prior_mults.get(f, 1.0))) for f in active_fams]
        log_f = list(prior_log_f)

        if total_pairs >= 3:
            windows = [(ps, sum(p[0] ** 2 for p in ps)) for ps in (p5, p7) if ps]
            lam_cw, lam_cr, lam_out = 0.25, 0.25, 0.25
            lam_f_list = [1.0 if fam_pair_count.get(f, 0) >= 2 else 4.0 for f in active_fams]

            def _loss(w_cw: float, w_cr: float, w_out: float, lf_vec: list[float]) -> float:
                err = (
                    lam_cw * (w_cw - prior_cw) ** 2
                    + lam_cr * ((w_cr - prior_cr) / 0.25) ** 2
                    + lam_out * ((w_out - prior_out) / 5.0) ** 2
                )
                mults = dict(prior_mults)
                for f, lf, plf, lam_f in zip(active_fams, lf_vec, prior_log_f, lam_f_list):
                    err += lam_f * (lf - plf) ** 2
                    mults[f] = math.exp(lf)
                for pairs, sum_sq in windows:
                    num = den = 0.0
                    for p in pairs:
                        u = pair_u(p, w_cw, w_cr, w_out, mults)
                        num += u * p[0]
                        den += u * u
                    err += (sum_sq - num * num / den) if den > 0.0 else sum_sq
                return err

            grid_cw = (0.25, 0.75, 1.25, 2.0)
            grid_cr = (0.0, 0.05, 0.15, 0.35)
            grid_out = (2.0, 4.0, 5.0, 8.0, 12.0)
            best_loss = _loss(best_cw, best_cr, best_out, log_f)
            for gcw in grid_cw:
                for gcr in grid_cr:
                    for gout in grid_out:
                        lv = _loss(gcw, gcr, gout, log_f)
                        if lv < best_loss:
                            best_loss = lv
                            best_cw, best_cr, best_out = gcw, gcr, gout

            weight_bounds = [
                (0.05, 5.0, 0.2),
                (0.0, 1.0, 0.05),
                (1.0, 15.0, 0.8),
            ]
            log_bounds = [(math.log(0.05), math.log(10.0), 0.15)] * len(active_fams)
            n_alt = 4 if active_fams else 1
            for _ in range(n_alt):
                if active_fams:
                    log_f = _nelder_mead(
                        lambda x: _loss(best_cw, best_cr, best_out, x),
                        log_f,
                        log_bounds,
                        100,
                    )
                best_cw, best_cr, best_out = _nelder_mead(
                    lambda x: _loss(x[0], x[1], x[2], log_f),
                    [best_cw, best_cr, best_out],
                    weight_bounds,
                    90,
                )
            if 0 < len(active_fams) <= 6:
                res_joint = _nelder_mead(
                    lambda x: _loss(x[0], x[1], x[2], x[3:]),
                    [best_cw, best_cr, best_out] + log_f,
                    weight_bounds + log_bounds,
                    180,
                )
                best_cw, best_cr, best_out = res_joint[0], res_joint[1], res_joint[2]
                log_f = res_joint[3:]

        token_weights = {
            "input": 1.0,
            "cacheWrite": round(max(0.05, min(5.0, best_cw)), 3),
            "cacheRead": round(max(0.0, min(1.0, best_cr)), 3),
            "output": round(max(1.0, min(15.0, best_out)), 2),
        }
        model_multipliers: dict[str, float] = {
            f: round(max(0.05, min(10.0, v)), 3) for f, v in prior_mults.items()
        }
        for f, lf in zip(active_fams, log_f):
            model_multipliers[f] = round(max(0.05, min(10.0, math.exp(lf))), 3)

        def _estimate_base(pairs: list[tuple[float, dict[str, tuple[float, float, float, float]], float]]) -> int:
            if not pairs:
                return 0
            alpha = _fit_alpha(
                pairs,
                token_weights["cacheWrite"],
                token_weights["cacheRead"],
                token_weights["output"],
                model_multipliers,
            )
            if alpha <= 0.0:
                return 0
            return max(100_000, min(5_000_000_000, int(round(100.0 / alpha))))

        pro_base_5h = _estimate_base(p5)
        pro_base_7d = _estimate_base(p7)

        # Compute pooled origin R² fitPct (0-100) across overdetermined windows
        sse_total = 0.0
        sst_total = 0.0
        for pairs, lim in ((p5, pro_base_5h), (p7, pro_base_7d)):
            if len(pairs) >= 2 and lim > 0:
                for p in pairs:
                    dp = p[0]
                    u = pair_u(
                        p,
                        token_weights["cacheWrite"],
                        token_weights["cacheRead"],
                        token_weights["output"],
                        model_multipliers,
                    )
                    pred_dp = (u / lim) * 100.0
                    sse_total += (dp - pred_dp) ** 2
                    sst_total += dp ** 2

        if sst_total > 0.0:
            r2 = max(0.0, min(1.0, 1.0 - sse_total / sst_total))
            fit_pct = round(r2 * 100.0, 1)
        elif total_pairs >= 2:
            fit_pct = 60.0
        elif total_pairs == 1:
            fit_pct = 55.0
        else:
            fit_pct = 0.0

        non_reset_obs = [o for o in valid_obs if not o.get("isReset")]
        obs_count = sum(o["accountId"] not in excluded for o in non_reset_obs)
        has_learned = total_pairs >= 1 and (pro_base_5h > 0 or pro_base_7d > 0)
        status = "learned" if has_learned else "insufficient"

        recent_obs = []
        for o in reversed(valid_obs[-30:]):
            aid = str(o.get("accountId") or "")
            acc_obj = acc_by_id.get(aid)
            win = str(o.get("window") or "5h")
            recent_obs.append({
                "id": str(o.get("id") or ""),
                "at": _claude_number(o.get("at")),
                "accountId": aid,
                "accountName": acc_names.get(aid, aid),
                "plan": str(o.get("plan") or (acc_obj or {}).get("plan") or "pro"),
                "planMultiplier": _claude_number(o.get("planMultiplier")) or _claude_plan_multiplier(acc_obj, win),
                "window": win,
                "remainingPct": _claude_number(o.get("remainingPct")),
                "resetsAt": int(_claude_number(o.get("resetsAt"))),
                "isReset": bool(o.get("isReset")),
                "note": str(o.get("note") or ""),
            })

        return {
            "status": status,
            "canApply": has_learned,
            "hasLearnedLimit": has_learned,
            "totalHistoryCount": len(valid_obs),
            "basePlan": "pro",
            "observationCount": obs_count,
            "totalObservationCount": len(valid_obs),
            "pairCount": total_pairs,
            "pairCount5h": len(p5),
            "pairCount7d": len(p7),
            "fitPct": fit_pct,
            "proBase5h": pro_base_5h,
            "proBase7d": pro_base_7d,
            "proBaseUsd5h": round(pro_base_5h / _CLAUDE_TOKENS_PER_USD, 2) if pro_base_5h > 0 else 0.0,
            "proBaseUsd7d": round(pro_base_7d / _CLAUDE_TOKENS_PER_USD, 2) if pro_base_7d > 0 else 0.0,
            "tokenWeights": token_weights,
            "modelMultipliers": model_multipliers,
            "anchorFamily": anchor_family,
            "excludedSharedAccountIds": sorted(excluded),
            "excludedSharedCount": len(excluded),
            "recent": recent_obs,
        }

    def get_snapshot(self, now: float, claude_accounts: list[dict[str, Any]], active_account_id: str,
                     claude_switches: list[dict[str, Any]], claude_observations=None,
                     claude_deleted_owners: dict[str, str] | None = None) -> dict[str, Any]:
        with self._lock:
            states = self._refresh_locked(now)
            available = self.projects_dir.is_dir()
            accounts = [_claude_account(a) for a in claude_accounts]
            resolve = self._account_resolver(states, accounts, claude_switches, active_account_id, claude_deleted_owners)
            roots, items = self._groups(states, now, resolve)
            turns = {a["id"]: [] for a in accounts}
            all_turns = {a["id"]: [] for a in accounts}
            rates = {a["id"]: {} for a in accounts}
            events_429 = {a["id"]: [] for a in accounts}
            models = {}
            cutoff_7d = now - _CLAUDE_WINDOWS["7d"]
            w7_in = w7_cw = w7_cr = w7_out = w7_tot = 0
            for state in states.values():
                for t in state.turns:
                    aid = resolve(state, t["epoch"])
                    if aid in all_turns:
                        all_turns[aid].append(t)
                    if cutoff_7d <= t["epoch"] <= now:
                        w7_in += int(t["inputTokens"])
                        w7_cw += int(t["cacheCreationTokens"])
                        w7_cr += int(t["cacheReadTokens"])
                        w7_out += int(t["outputTokens"])
                        w7_tot += int(t["totalTokens"])
                        if aid in turns:
                            turns[aid].append(t)
                for ep, win, used, reset in state.rate_samples:
                    if ep > now + 30:
                        continue
                    samples = rates.get(resolve(state, ep))
                    if samples is not None and (win not in samples or ep >= samples[win][0]):
                        samples[win] = (ep, used, reset)
                for event in state.quota_429_events:
                    if event[0] > now + 30:
                        continue
                    acc_events = events_429.get(resolve(state, event[0]))
                    if acc_events is not None:
                        acc_events.append(event)
                for model, usage in state.model_usage.items():
                    row = models.setdefault(model, {"model": model, "sessions": 0,
                                                   "turns": 0, "costUsd": 0.0, **dict.fromkeys(_CLAUDE_COUNTS, 0)})
                    row["sessions"] += 1
                    for key in (*_CLAUDE_COUNTS, "turns", "costUsd"):
                        row[key] += usage[key]
            for row in models.values():
                row["costUsd"] = round(row["costUsd"], 6)
            obs_list = claude_observations or []
            sharing = {}
            for a in accounts:
                aid = a["id"]
                count, last_ep, reason = self._detect_external_usage(
                    a, now, all_turns[aid], [o for o in obs_list if o.get("accountId") == aid], events_429[aid])
                sharing[aid] = _resolve_shared_account(
                    a["sharedMode"], count > 0, count, _epoch_to_iso(last_ep), reason)
            excluded_ids = {aid for aid, info in sharing.items() if info["sharedAccountEffective"]}
            quotas = [self._quota(a, now, turns[a["id"]], rates[a["id"]], obs_list,
                                  active_account_id, sharing[a["id"]], events_429[a["id"]]) for a in accounts]
            ols_estimate = self._ols_estimate(accounts, all_turns, obs_list, now, self._costs, excluded_ids, events_429)
            active = next(a for a in quotas if a["active"])
            running = sum(i["isRunning"] for i in items.values())
            active_ctx = sum(int(i["contextUsed"]) for i in items.values() if i["isRunning"])
            active_tot = sum(int(i["totalTokens"]) for i in items.values() if i["isRunning"])
            summary = {key: sum(i[key] for i in items.values()) for key in _CLAUDE_COUNTS}
            _claude_token_fields(summary)
            summary.update(totalTracked=len(roots), totalParents=len(roots), totalSessions=len(items),
                           totalSubagents=len(items) - len(roots), runningCount=running, idleCount=len(items) - running,
                           turns=sum(i["turns"] for i in items.values()),
                           contextTokens=sum(i["contextUsed"] for i in items.values()),
                           activeContextTokens=active_ctx,
                           activeTotalTokens=active_tot,
                           window7dTokens=w7_tot,
                           window7dInputTokens=w7_in,
                           window7dCacheReadTokens=w7_cr,
                           window7dCacheWriteTokens=w7_cw,
                           window7dOutputTokens=w7_out,
                           costUsd=round(math.fsum(i["costUsd"] for i in items.values()), 6))
            return {
                "available": available, "status": "ready" if available else "not_installed",
                "projectsDir": str(self.projects_dir), "sessionsCount": len(items),
                "activeAccountId": active_account_id, "accounts": quotas, "plans": CLAUDE_PLAN_TIERS,
                "olsEstimate": ols_estimate,
                **{k: active[k] for k in ("warnThresholdPct", "belowThreshold", "quotaStatus", "quotaMode")},
                "localProfile": dict(self._profile), "summary": summary, "conversations": roots,
                "models": sorted(models.values(), key=lambda row: -row["totalTokens"]),
            }

    def get_conversation_detail(self, conv_id, now, active_account_id, claude_switches, claude_accounts,
                                claude_deleted_owners=None):
        if not re.fullmatch(r"[a-zA-Z0-9_.:-]+(?:/[a-zA-Z0-9_.-]+)*", conv_id):
            return None
        with self._lock:
            states = self._refresh_locked(now)
            if conv_id not in states:
                states = self._refresh_locked(now, force=True)
            target = states.get(conv_id)
            if target is None:
                return None
            resolve = self._account_resolver(states, claude_accounts, claude_switches, active_account_id, claude_deleted_owners)
            _, items = self._groups(states, now, resolve)
            detail = items[conv_id]
            if "subagents" not in detail:
                detail.update(subagents=[], cumulative=self._build_cumulative(detail, []))
            turns = []
            for t in target.turns:
                turn = dict(t, accountId=resolve(target, t["epoch"]))
                turn["contextUsed"] = t["totalTokens"]
                turn["contextWindow"] = self._catalog.get(t["model"]) or _infer_context_window(t["model"])
                turn["contextPct"] = _claude_pct(turn["contextUsed"], turn["contextWindow"])
                turns.append(turn)
            if turns:
                last = turns[-1]
                ctx_used = int(last["contextUsed"])
                ctx_win = int(last["contextWindow"])
                ctx_bd = {
                    "contextUsed": ctx_used,
                    "contextWindow": ctx_win,
                    "cacheReadTokens": int(last["cacheReadTokens"]),
                    "cacheWriteTokens": int(last["cacheCreationTokens"]),
                    "newInputTokens": int(last["inputTokens"]),
                    "freeTokens": max(0, ctx_win - ctx_used) if ctx_win > 0 else 0,
                }
            else:
                ctx_win = int(detail.get("contextWindow") or 0)
                ctx_bd = {
                    "contextUsed": 0,
                    "contextWindow": ctx_win,
                    "cacheReadTokens": 0,
                    "cacheWriteTokens": 0,
                    "newInputTokens": 0,
                    "freeTokens": max(0, ctx_win),
                }
            detail.update(
                turns=turns,
                history=turns,
                modelUsage=target.model_usage,
                contextBreakdown=ctx_bd,
                peakContextUsed=int(detail.get("peakContextUsed") or target.peak_context_used),
                turnCount=len(turns),
            )
            return detail


def _detect_claude_projects(claude_dir: Path) -> dict[str, Any]:
    """Lightweight detection of Claude Code local projects directory (zero file parsing)."""
    available = claude_dir.exists() and claude_dir.is_dir()
    sessions_count = sum(1 for _ in ClaudeMonitor._scan(claude_dir)) if available else 0
    return {
        "available": available,
        "projectsDir": str(claude_dir),
        "sessionsCount": sessions_count,
        "status": "ready" if available else "not_installed",
    }


def _is_disallowed_unc_path(raw: str) -> bool:
    norm = str(raw or "").strip().replace("\\", "/")
    return norm.startswith(("//", "/??/")) or norm == "/??"


_DEVICE_NAME = re.compile(r"(?:NUL|CON|CONIN\$|CONOUT\$|PRN|AUX|COM[\d¹²³]|LPT[\d¹²³])", re.I)


def _unsafe_path(raw: str) -> bool:
    if not raw or "\x00" in raw or _is_disallowed_unc_path(raw):
        return True
    norm = raw.replace("\\", "/")
    if re.match(r"^/(?:dev|proc|sys)(?:/|$)", norm, re.I):
        return True
    for part in re.sub(r"^[A-Za-z]:/", "", norm).split("/"):
        if part == ".." or ":" in part or _DEVICE_NAME.fullmatch(part.split(".", 1)[0].rstrip()):
            return True
    return False


def _inspect_local(raw, *, directory=False):
    """Check ancestors before descendants. Never resolve through a link or reparse point."""
    def walk(path):
        if _unsafe_path(str(path)):
            raise ValueError("Unsafe local path")
        for component in (*reversed(path.parents), path):
            st = os.lstat(component)
            if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
                raise ValueError("Links and junctions are not allowed")
            if component != path and not stat.S_ISDIR(st.st_mode):
                raise ValueError("Invalid ancestor")
        if not (stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode):
            raise ValueError("Unexpected file type")
        return st

    name = str(raw).strip()
    if _unsafe_path(name):
        raise ValueError("Unsafe local path")
    path = Path(name).expanduser().absolute()
    st = walk(path)
    real = os.path.realpath(path)
    if _unsafe_path(real):
        raise ValueError("Unsafe resolved path")
    if real != str(path):
        st = walk(Path(real))
    return real, st


@contextmanager
def _open_local_file(path):
    real, expected = _inspect_local(path)
    with open(real, "rb") as stream:
        actual = os.fstat(stream.fileno())
        if not stat.S_ISREG(actual.st_mode) or not os.path.samestat(actual, expected):
            raise ValueError("File changed during inspection")
        yield stream


def _safe_directory(raw):
    try:
        _inspect_local(raw, directory=True)
        return True
    except (OSError, ValueError, RuntimeError):
        return False


def _lstat_child(path: str, *, directory: bool = False) -> os.stat_result:
    """Cheap _inspect_local for a direct child of an already inspected directory.

    Only the new path component is checked, because every ancestor was checked just before.
    Files are still opened through _open_local_file, which repeats the full inspection."""
    if _unsafe_path(path):
        raise ValueError("Unsafe local path")
    st = os.lstat(path)
    if stat.S_ISLNK(st.st_mode) or getattr(st, "st_file_attributes", 0) & 0x400:
        raise ValueError("Links and junctions are not allowed")
    if not (stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode):
        raise ValueError("Unexpected file type")
    return st


def _is_disallowed_custom_path(raw: str) -> bool:
    return bool(raw) and not _safe_directory(raw)


def _default_provider_sources() -> dict[str, dict[str, str]]:
    return {
        pid: {"customPath": "", "visibility": "auto"}
        for pid in VALID_PROVIDERS
    }


def _normalize_provider_sources(raw: Any) -> dict[str, dict[str, str]]:
    out = _default_provider_sources()
    if not isinstance(raw, dict):
        return out
    for pid in VALID_PROVIDERS:
        entry = raw.get(pid)
        if not isinstance(entry, dict):
            continue
        cp = str(entry.get("customPath") or "").strip()
        if cp and _is_disallowed_unc_path(cp):
            cp = ""
        vis = str(entry.get("visibility") or "auto").strip().lower()
        if vis not in VALID_PROVIDER_VISIBILITY:
            vis = "auto"
        out[pid] = {"customPath": cp, "visibility": vis}
    return out


def _resolve_provider_candidate(provider: str, raw_dir: Path) -> Path:
    """Resolve either a provider root dir or direct sessions/brain/projects subdir."""
    try:
        if provider == "antigravity":
            c1 = raw_dir / "antigravity" / "brain"
            if _safe_directory(c1):
                return c1
            c2 = raw_dir / "brain"
            if _safe_directory(c2):
                return c2
            return raw_dir
        if provider == "codex":
            c1 = raw_dir / "sessions"
            if _safe_directory(c1):
                return c1
            return raw_dir
        if provider == "claude":
            c1 = raw_dir / "projects"
            if _safe_directory(c1):
                return c1
            c2 = raw_dir / "claude" / "projects"
            if _safe_directory(c2):
                return c2
            c3 = raw_dir / "claude"
            if _safe_directory(c3):
                return c3
            return raw_dir
    except OSError:
        return raw_dir
    return raw_dir


def _antigravity_dir_stats(d: Path) -> tuple[bool, int]:
    """Return (has_data, subdir_count) for an Antigravity brain directory."""
    try:
        if not d.is_dir():
            return False, 0
        count = 0
        with os.scandir(d) as it:
            for entry in it:
                try:
                    if entry.is_dir():
                        count += 1
                except OSError:
                    continue
        return count >= 1, count
    except OSError:
        return False, 0


def _codex_dir_stats(d: Path) -> tuple[bool, int]:
    """Return (has_data, jsonl_count) for a Codex sessions directory."""
    try:
        if not d.is_dir():
            return False, 0
    except OSError:
        return False, 0
    count = 0
    try:
        for _root, _dirs, filenames in os.walk(d):
            for fn in filenames:
                if fn.endswith(".jsonl"):
                    count += 1
    except OSError:
        pass
    has_marker = False
    if count > 0:
        has_marker = True
    else:
        try:
            parent = d.parent
            if parent.name.lower() == ".codex" and (
                (parent / "config.toml").is_file()
                or (parent / "auth.json").is_file()
                or (parent / "sessions").is_dir()
            ):
                has_marker = True
            elif (
                (d / "config.toml").is_file()
                or (d / "auth.json").is_file()
                or (d / "sessions").is_dir()
            ):
                has_marker = True
        except OSError:
            pass
    return has_marker, count


def _claude_dir_stats(d: Path) -> tuple[bool, int]:
    """Return (has_data, jsonl_count) for a Claude Code projects directory."""
    info = _detect_claude_projects(d)
    if not info["available"]:
        return False, 0
    count = int(info.get("sessionsCount") or 0)
    if count > 0:
        return True, count
    try:
        parent = d.parent
        if parent.name.lower() == ".claude" and (
            (parent / ".claude.json").is_file()
            or (parent / "settings.json").is_file()
            or (parent / "projects").is_dir()
        ):
            return True, 0
        if (
            (d / ".claude.json").is_file()
            or (d / "settings.json").is_file()
            or (d / "projects").is_dir()
        ):
            return True, 0
    except OSError:
        pass
    return False, 0


def _get_wsl_distros() -> list[str]:
    """Safely enumerate installed WSL distros via HKCU registry (zero stall if WSL absent)."""
    if sys.platform != "win32":
        return []
    try:
        import winreg  # type: ignore[import-not-found]
    except Exception:
        return []
    distros: list[str] = []
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Lxss",
        ) as key:
            idx = 0
            while True:
                try:
                    sub_name = winreg.EnumKey(key, idx)
                except OSError:
                    break
                idx += 1
                try:
                    with winreg.OpenKey(key, sub_name) as sub_key:
                        val, _vtype = winreg.QueryValueEx(sub_key, "DistributionName")
                        if isinstance(val, str) and val.strip():
                            distros.append(val.strip())
                except OSError:
                    continue
    except OSError:
        return []
    return distros


def _provider_dir_has_data(provider: str, d: Path) -> tuple[bool, int]:
    if provider == "antigravity":
        return _antigravity_dir_stats(d)
    if provider == "codex":
        return _codex_dir_stats(d)
    return _claude_dir_stats(d)


def _find_alt_provider_dir(provider: str) -> tuple[Path, str, int] | None:
    """Shallow check of OS AppData, alternate drives (D:..G:), and safe WSL locations."""
    if sys.platform != "win32":
        return None

    candidates_alt: list[Path] = []
    appdata = os.environ.get("APPDATA", "").strip()
    localappdata = os.environ.get("LOCALAPPDATA", "").strip()
    username = os.environ.get("USERNAME", "").strip() or Path.home().name

    for base_str in (appdata, localappdata):
        if not base_str:
            continue
        base = Path(base_str)
        if provider == "antigravity":
            candidates_alt.extend([
                base / "antigravity" / "brain",
                base / ".gemini" / "antigravity" / "brain",
            ])
        elif provider == "codex":
            candidates_alt.extend([
                base / "codex" / "sessions",
                base / ".codex" / "sessions",
            ])
        elif provider == "claude":
            candidates_alt.extend([
                base / "Claude" / "projects",
                base / "claude" / "projects",
                base / ".claude" / "projects",
            ])

    # Shallow fixed drives D:\ .. G:\ (NO recursive scan)
    for drive in ("D", "E", "F", "G"):
        root = Path(f"{drive}:\\")
        try:
            if not root.exists():
                continue
        except OSError:
            continue
        if provider == "antigravity":
            candidates_alt.append(root / ".gemini" / "antigravity" / "brain")
            if username:
                candidates_alt.append(root / "Users" / username / ".gemini" / "antigravity" / "brain")
        elif provider == "codex":
            candidates_alt.append(root / ".codex")
            if username:
                candidates_alt.append(root / "Users" / username / ".codex")
        elif provider == "claude":
            candidates_alt.append(root / ".claude")
            if username:
                candidates_alt.append(root / "Users" / username / ".claude")

    for cand in candidates_alt:
        resolved = _resolve_provider_candidate(provider, cand)
        has_data, cnt = _provider_dir_has_data(provider, resolved)
        if has_data:
            return resolved, "alt_drive", cnt

    # Safe WSL check ONLY if registry lists at least one installed distro
    for distro in _get_wsl_distros():
        wsl_home = Path(f"\\\\wsl.localhost\\{distro}\\home")
        try:
            if not wsl_home.is_dir():
                continue
            with os.scandir(wsl_home) as it:
                for entry in it:
                    try:
                        if not entry.is_dir():
                            continue
                    except OSError:
                        continue
                    uhome = Path(entry.path)
                    if provider == "antigravity":
                        cand = uhome / ".gemini" / "antigravity" / "brain"
                    elif provider == "codex":
                        cand = uhome / ".codex"
                    else:
                        cand = uhome / ".claude"
                    resolved = _resolve_provider_candidate(provider, cand)
                    has_data, cnt = _provider_dir_has_data(provider, resolved)
                    if has_data:
                        return resolved, "wsl", cnt
        except OSError:
            continue
    return None


_CLAUDE_COMMAND = re.compile(r"""\bclaude(?:\.exe)?\b["']?(?=\s|$|\|)""", re.I)
_CLAUDE_CWD = re.compile(
    r"""(?:\bcd(?:\s+/d)?|\b(?:Set|Push)-Location(?:\s+(?:-LiteralPath|-Path))?|--cwd)\s+(?:"([^"]+)"|'([^']+)'|([^\s;&|]+))""", re.I
)


def _claude_command_hint(args: dict[str, Any]) -> tuple[str, str] | None:
    cmd = str(args.get("CommandLine") or "").replace('\\"', '"').strip()
    if len(cmd) > 1 and cmd[0] == cmd[-1] == '"' and '"' not in cmd[1:-1]:
        cmd = cmd[1:-1]
    matched = False
    for match in _CLAUDE_COMMAND.finditer(cmd):
        tail = cmd[match.end():].lstrip()
        if re.match(r"(?:auth|--version|-v|update|login|logout)\b", tail, re.I):
            continue
        if "|" in cmd or re.search(r"(?:^|\s)(?:-p|--print)(?=\s|=|$)", tail):
            matched = True
            break
    if not matched:
        return None
    cd = _CLAUDE_CWD.search(cmd)
    hint = next(filter(None, cd.groups())) if cd else args.get("Cwd") or args.get("cwd") or ""
    return str(hint).strip('"'), cmd[:400]


class TranscriptState:
    """Incrementally maintained telemetry for a single conversation's transcript.jsonl."""

    __slots__ = (
        "conv_id",
        "line_index", "_full_cursor", "_pending_calls",
        "path",
        "offset",
        "size",
        "mtime_ns",
        "model",
        "total_input_tokens",
        "total_cache_read_tokens",
        "total_output_tokens",
        "current_context_tokens",
        "base_instructions_tokens",
        "last_input_tokens",
        "last_cache_read_tokens",
        "last_output_tokens",
        "planner_turns",
        "user_messages",
        "step_count",
        "last_step_type",
        "last_step_status",
        "last_tools",
        "last_planner_had_tools",
        "last_activity_at",
        "last_activity_epoch",
        "first_seen_at",
        "inferred_title",
        "detected_kind",
        "child_label",
        "parent_id_hint",
        "spawned_child_ids",
        "claude_invocations",
        "killed_swarm_workers",
        "killed_child_ids",
        "history",
        "pending_ledger_turns",
        "outbound",
    )

    @property
    def outbound_ids(self) -> dict[tuple[str, str], tuple[float, str]]:
        return self.outbound.ids

    @property
    def outbound_invocations(self) -> list[OutboundInvocation]:
        return self.outbound.invocations

    def __init__(self, conv_id: str, path: Path) -> None:
        self.conv_id = conv_id
        self.path = path
        self.offset = 0
        self.size = -1
        self.mtime_ns = -1
        self.model = ""
        self.total_input_tokens = 0
        self.total_cache_read_tokens = 0
        self.total_output_tokens = 0
        self.current_context_tokens = 0
        self.base_instructions_tokens = 0
        self.last_input_tokens = 0
        self.last_cache_read_tokens = 0
        self.last_output_tokens = 0
        self.planner_turns = 0
        self.user_messages = 0
        self.step_count = 0
        self.last_step_type = ""
        self.last_step_status = ""
        self.last_tools: list[str] = []
        self.last_planner_had_tools = False
        self.last_activity_at = ""
        self.last_activity_epoch = 0.0
        self.first_seen_at = ""
        self.inferred_title = ""
        self.detected_kind = ""
        self.child_label = ""
        self.parent_id_hint = ""
        self.spawned_child_ids: set[str] = set()
        self.claude_invocations: list[tuple[float, str, str]] = []
        self.killed_swarm_workers: set[str] = set()
        self.killed_child_ids: set[str] = set()
        self.history: list[dict[str, Any]] = []
        self.pending_ledger_turns: list[dict[str, Any]] = []
        self.outbound = OutboundRecorder("antigravity")
        self.line_index = 0
        self._full_cursor = (None, 0, 0)
        self._pending_calls = []

    def reset(self) -> None:
        self.offset = 0
        self.size = -1
        self.mtime_ns = -1
        self.model = ""
        self.total_input_tokens = 0
        self.total_cache_read_tokens = 0
        self.total_output_tokens = 0
        self.current_context_tokens = 0
        self.base_instructions_tokens = 0
        self.last_input_tokens = 0
        self.last_cache_read_tokens = 0
        self.last_output_tokens = 0
        self.planner_turns = 0
        self.user_messages = 0
        self.step_count = 0
        self.last_step_type = ""
        self.last_step_status = ""
        self.last_tools = []
        self.last_planner_had_tools = False
        self.last_activity_at = ""
        self.last_activity_epoch = 0.0
        self.first_seen_at = ""
        self.inferred_title = ""
        self.detected_kind = ""
        self.child_label = ""
        self.parent_id_hint = ""
        self.spawned_child_ids = set()
        self.claude_invocations.clear()
        self.killed_swarm_workers = set()
        self.killed_child_ids = set()
        self.history = []
        self.pending_ledger_turns = []
        self.outbound = OutboundRecorder("antigravity")
        self.line_index = 0
        self._full_cursor = (None, 0, 0)
        self._pending_calls = []

    def _full_tool_calls(self, rec, index):
        calls = rec.get("tool_calls") or []
        if "tool_calls" not in (rec.get("truncated_fields") or ()) and not any(
            isinstance(tc, dict) and tc.get("name") == "run_command"
            and "<truncated " in str(tc.get("args") or "") for tc in calls
        ):
            return calls
        # Requests are in physical line order. A single forward cursor suffices even
        # for huge sibling files, including gaps with very large GENERIC records.
        try:
            with _open_local_file(self.path.with_name("transcript_full.jsonl")) as stream:
                st = os.fstat(stream.fileno())
                identity = st.st_dev, st.st_ino
                previous, line, offset = self._full_cursor
                if previous != identity or index < line or offset > st.st_size:
                    line = offset = 0
                stream.seek(offset)
                while line <= index:
                    data = stream.readline(4 * 1024 * 1024)
                    if not data:
                        return calls
                    oversized = not data.endswith(b"\n")
                    while not data.endswith(b"\n"):
                        data = stream.readline(65536)
                        if not data:
                            return calls
                    line += 1
                    self._full_cursor = identity, line, stream.tell()
                if oversized:
                    return calls
                full = json.loads(data)
                if (isinstance(full, dict) and full.get("type") == "PLANNER_RESPONSE"
                        and full.get("step_index") == rec.get("step_index")
                        and isinstance(full.get("tool_calls"), list)):
                    return full["tool_calls"]
        except (OSError, ValueError, RecursionError):
            pass
        return calls

    def _record_cross_step(self, rec, index):
        kind = rec.get("type")
        epoch = _iso_to_epoch(rec.get("created_at"))
        if kind == "PLANNER_RESPONSE":
            calls = self._full_tool_calls(rec, index)
            self._pending_calls.clear()
            for pos, tc in enumerate(calls):
                if not isinstance(tc, dict):
                    continue
                call_id = str(tc.get("id") or tc.get("call_id") or tc.get("tool_call_id") or f"{index}:{pos}")
                name = str(tc.get("name") or "")
                command, cwd = _tool_command(name, tc.get("args"))
                self.outbound.call(name, command, cwd, epoch, call_id)
                self._pending_calls.append(call_id)
            return calls
        if kind in ("GENERIC", "TOOL_OUTPUT", "TOOL_RESULT", "COMMAND_OUTPUT"):
            call_id = str(rec.get("tool_call_id") or rec.get("call_id") or rec.get("toolCallId") or "")
            if not call_id and self._pending_calls:
                call_id = self._pending_calls[0]
            if call_id in self._pending_calls:
                self._pending_calls.remove(call_id)
            if call_id or kind != "GENERIC" or "output" in rec:
                self.outbound.output(_flatten_text(rec), epoch, call_id)
        return []

    def update(self) -> bool:
        """Read only newly appended lines from transcript.jsonl. Returns True if changed."""
        try:
            st = self.path.stat()
        except OSError:
            return False

        changed = False
        if st.st_size < self.offset:
            self.reset()
        try:
            if self.outbound.rev != _cross_keywords("antigravity")[0]:
                # Rebuild signals only. Turn counters and pending ledger writes stay intact.
                with self.path.open("rb") as stream:
                    self.outbound = OutboundRecorder("antigravity")
                    self._pending_calls.clear()
                    for index, line in enumerate(stream):
                        if index >= self.line_index:
                            break
                        if b'"PLANNER_RESPONSE"' in line or _has_cross_keyword(line, "antigravity") or self._pending_calls:
                            try:
                                rec = json.loads(line)
                            except ValueError:
                                continue
                            if isinstance(rec, dict):
                                self._record_cross_step(rec, index)
                changed = True
            if st.st_size == self.size and st.st_mtime_ns == self.mtime_ns:
                return changed
            with self.path.open("rb") as f:
                f.seek(self.offset)
                raw = f.read()
        except OSError:
            return False

        if not raw:
            self.size = st.st_size
            self.mtime_ns = st.st_mtime_ns
            return changed

        # Only consume complete newline-terminated lines so partial writes aren't corrupted
        last_nl = raw.rfind(b"\n")
        if last_nl == -1:
            return False

        chunk = raw[: last_nl + 1]
        self.offset += len(chunk)
        self.size = st.st_size
        self.mtime_ns = st.st_mtime_ns

        for line_bytes in chunk.split(b"\n")[:-1]:
            index = self.line_index
            self.line_index += 1
            if not line_bytes.strip():
                continue
            # Lightweight UUID scan on raw bytes for parent->child link discovery (even in Disk Mode)
            if (
                b"conversationId" in line_bytes
                or b"invoke_subagent" in line_bytes
                or b"[swarm]" in line_bytes
                or b"swarm" in line_bytes[:300]
            ):
                try:
                    txt = line_bytes.decode("utf-8", errors="ignore")
                    for u in UUID_RE.findall(txt):
                        if u != self.conv_id:
                            self.spawned_child_ids.add(u)
                except Exception:
                    pass
            cross_output = _has_cross_keyword(line_bytes, "antigravity")
            if not cross_output and self._pending_calls and b'"GENERIC"' in line_bytes:
                self._pending_calls.pop(0)
            # Fast pre-filter: skip heavy json.loads on large GENERIC tool-output lines
            need_sys = not (self.detected_kind and self.parent_id_hint and self.child_label)
            if (
                b'"PLANNER_RESPONSE"' not in line_bytes
                and b'"USER_INPUT"' not in line_bytes
                and not cross_output
                and (not need_sys or b'"SYSTEM_MESSAGE"' not in line_bytes)
            ):
                self.step_count += 1
                self.last_step_type = "GENERIC"
                self.last_step_status = "DONE"
                changed = True
                continue
            try:
                rec = json.loads(line_bytes.decode("utf-8", errors="replace"))
            except json.JSONDecodeError:
                continue

            if not isinstance(rec, dict):
                continue
            calls = self._record_cross_step(rec, index)
            changed = True
            self.step_count += 1
            step_type = rec.get("type", "") or ""
            status = rec.get("status", "") or ""
            created_at = rec.get("created_at", "") or ""

            self.last_step_type = step_type
            self.last_step_status = status
            if created_at:
                if not self.first_seen_at:
                    self.first_seen_at = created_at
                self.last_activity_at = created_at
                self.last_activity_epoch = _iso_to_epoch(created_at)

            if step_type == "USER_INPUT":
                self.user_messages += 1
                if not self.inferred_title:
                    self.inferred_title = _clean_title(rec.get("content", ""))

            elif step_type == "SYSTEM_MESSAGE":
                content = str(rec.get("content") or "")
                if (
                    "[swarm]" in content
                    or "recorded on the board as #" in content
                    or "swarm" in content[:400].lower()
                ):
                    self.detected_kind = "swarm"
                elif not self.detected_kind:
                    self.detected_kind = "subagent"

                sm = SENDER_UUID_RE.search(content)
                if not self.parent_id_hint and sm and sm.group(1) != self.conv_id:
                    self.parent_id_hint = sm.group(1)

                if not self.child_label:
                    rm = SWARM_ROLE_RE.search(content)
                    if rm:
                        self.child_label = "@" + rm.group(1)
                    elif sm and sm.group(1) != self.conv_id:
                        cm = SYS_CONTENT_RE.search(content)
                        if cm:
                            raw_msg = cm.group(1).strip()
                            if not raw_msg.startswith("[swarm]"):
                                self.child_label = _clean_title(raw_msg, 64)

            elif step_type == "PLANNER_RESPONSE":
                self.planner_turns += 1
                model = rec.get("model")
                if model:
                    self.model = str(model)

                inp = int(rec.get("input_tokens") or 0)
                cache = int(rec.get("cache_read_tokens") or 0)
                out = int(rec.get("output_tokens") or 0)

                self.total_input_tokens += inp
                self.total_cache_read_tokens += cache
                self.total_output_tokens += out
                self.last_input_tokens = inp
                self.last_cache_read_tokens = cache
                self.last_output_tokens = out
                ctx = inp + cache + out
                if ctx > 0:
                    self.current_context_tokens = ctx
                if self.base_instructions_tokens == 0 and (inp + cache) > 0:
                    self.base_instructions_tokens = inp + cache

                tool_calls = calls
                tools = [
                    str(tc.get("name", ""))
                    for tc in tool_calls
                    if isinstance(tc, dict) and tc.get("name")
                ]
                self.last_tools = tools
                self.last_planner_had_tools = bool(tools)

                for tc in tool_calls:
                    if not isinstance(tc, dict):
                        continue
                    tname = tc.get("name") or ""
                    args = tc.get("args") or {}
                    if not isinstance(args, dict):
                        continue
                    if tname == "run_command":
                        hint = _claude_command_hint(args)
                        if hint:
                            self.claude_invocations.append((_iso_to_epoch(created_at), *hint))
                            del self.claude_invocations[:-100]
                    elif tname == "swarm":
                        raw_act = str(args.get("action") or "").strip().strip('"')
                        raw_nm = str(args.get("name") or "").strip().strip('"')
                        if raw_nm:
                            w_label = "@" + raw_nm.lstrip("@")
                            if raw_act == "kill":
                                self.killed_swarm_workers.add(w_label)
                            elif raw_act == "add":
                                self.killed_swarm_workers.discard(w_label)
                    elif tname == "manage_subagents":
                        raw_act = str(args.get("action") or "").strip().strip('"')
                        if raw_act == "kill_all":
                            self.killed_child_ids.update(self.spawned_child_ids)
                        elif raw_act == "kill":
                            cids_raw = args.get("ConversationIds")
                            if isinstance(cids_raw, str):
                                try:
                                    cids_raw = json.loads(cids_raw)
                                except Exception:
                                    cids_raw = []
                            if isinstance(cids_raw, list):
                                for cid_k in cids_raw:
                                    if cid_k:
                                        self.killed_child_ids.add(str(cid_k).strip().strip('"'))

                ep_turn = _iso_to_epoch(created_at)
                step_idx = rec.get("step_index", self.step_count)
                self.history.append(
                    {
                        "step": step_idx,
                        "at": created_at,
                        "epoch": ep_turn,
                        "model": self.model,
                        "input": inp,
                        "cache": cache,
                        "output": out,
                        "context": ctx,
                        "tools": tools,
                    }
                )
                if ctx > 0:
                    self.pending_ledger_turns.append(
                        {
                            "ts": round(ep_turn, 2),
                            "conv": self.conv_id,
                            "turn": self.planner_turns,
                            "step": step_idx,
                            "model": self.model,
                            "in": inp,
                            "cache": cache,
                            "out": out,
                        }
                    )
                # Keep the last turns in memory per conversation for accurate 5h/7d windows
                if len(self.history) > MAX_CHAT_HISTORY:
                    self.history = self.history[-MAX_CHAT_HISTORY:]

        return changed

    def to_metrics(self) -> dict[str, Any]:
        prompt_total = self.total_input_tokens + self.total_cache_read_tokens
        cache_hit_pct = (
            round((self.total_cache_read_tokens / prompt_total) * 100.0, 1)
            if prompt_total > 0
            else 0.0
        )
        sparkline = [h["context"] for h in self.history[-24:]]
        ctx_limit = _infer_context_window(self.model)
        est_instr = min(self.base_instructions_tokens, self.current_context_tokens)
        est_conv = max(0, self.current_context_tokens - est_instr)
        return {
            "model": self.model,
            "totalInputTokens": self.total_input_tokens,
            "totalCacheReadTokens": self.total_cache_read_tokens,
            "totalOutputTokens": self.total_output_tokens,
            "totalTokens": (
                self.total_input_tokens
                + self.total_cache_read_tokens
                + self.total_output_tokens
            ),
            "currentContextTokens": self.current_context_tokens,
            "contextWindowLimit": ctx_limit,
            "estInstructionsTokens": est_instr,
            "estConversationTokens": est_conv,
            "lastTurn": {
                "input": self.last_input_tokens,
                "cache": self.last_cache_read_tokens,
                "output": self.last_output_tokens,
            },
            "cacheHitPct": cache_hit_pct,
            "plannerTurns": self.planner_turns,
            "userMessages": self.user_messages,
            "stepCount": self.step_count,
            "lastStepType": self.last_step_type,
            "lastStepStatus": self.last_step_status,
            "lastTools": self.last_tools,
            "lastPlannerHadTools": self.last_planner_had_tools,
            "lastActivityAt": self.last_activity_at,
            "lastActivityEpoch": self.last_activity_epoch,
            "firstSeenAt": self.first_seen_at,
            "inferredTitle": self.inferred_title,
            "detectedKind": self.detected_kind,
            "childLabel": self.child_label,
            "sparkline": sparkline,
        }


def _fmt_compact_tok(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.2f}B"
    if n >= 10_000_000:
        return f"{round(n / 1_000_000)}M"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{round(n / 1_000)}K"
    return str(n)


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_LOCAL_API_OPENER = urllib.request.build_opener(
    urllib.request.ProxyHandler({}),
    _NoRedirectHandler(),
)


def _normalize_ls_address(raw: str) -> str:
    """Validate and normalize ANTIGRAVITY_LS_ADDRESS to a strict loopback host:port."""
    addr = (raw or "").strip()
    if not addr:
        return ""
    if addr.lower().startswith(("http://", "https://")):
        addr = addr.split("://", 1)[1]
    if any(ch in addr for ch in ("/", "?", "#", "@", "\\", " ", "\t", "\r", "\n")):
        return ""
    try:
        parsed = urlparse(f"http://{addr}")
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError:
        return ""
    if host not in ("127.0.0.1", "localhost", "::1"):
        return ""
    if port is None or not (1 <= port <= 65535):
        return ""
    norm_host = "127.0.0.1" if host == "localhost" else (f"[{host}]" if ":" in host else host)
    return f"{norm_host}:{port}"


_Turn = tuple[float, str, int, int, int]
_AccountTurns = dict[str, tuple[list[float], list[_Turn]]]


def _add_family_turn(
    by_family: dict[str, Any], fam: str, inp: int, cache: int, out: int
) -> None:
    if fam not in by_family:
        by_family[fam] = {"inputTokens": 0, "cacheReadTokens": 0, "outputTokens": 0, "turns": 0}
    bucket = by_family[fam]
    bucket["inputTokens"] += inp
    bucket["cacheReadTokens"] += cache
    bucket["outputTokens"] += out
    bucket["turns"] += 1


def _active_5h_session(turns: list[_Turn], now: float) -> list[_Turn]:
    """Return the active fixed session from sorted, reset-filtered turns."""
    if not turns:
        return []
    start = 0
    for i, turn in enumerate(turns):
        if turn[0] >= turns[start][0] + 5 * 3600:
            start = i
    return turns[start:] if now < turns[start][0] + 5 * 3600 else []


def _owner_at(switches: list[dict[str, Any]], epoch: float) -> str:
    """Account of the latest switch at or before epoch. The first switch also covers all earlier time."""
    chosen = switches[0]["accountId"]
    for sw in switches:
        if sw["at"] > epoch:
            break
        chosen = sw["accountId"]
    return chosen


def _assign_switch_interval(
    switches: list[dict[str, Any]], account_id: str, start: float, end: float | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Give [start, end) to account_id. Returns the new sorted timeline and the switches that vanish.

    Without an end, the account's own last switch moves to start in either direction.
    With an end, whoever owned that moment takes over again there.
    """
    old = sorted(switches, key=lambda sw: sw["at"])
    kept = old
    if end is None and old[-1]["accountId"] == account_id:
        kept = old[:-1]
    out = [sw for sw in kept if sw["at"] < start] + [{"accountId": account_id, "at": start}]
    resumed = None
    if end is not None:
        resumed = _owner_at(old, end)
        out += [{"accountId": resumed, "at": end}] + [sw for sw in old if sw["at"] > end]
    merged: list[dict[str, Any]] = []
    for sw in out:
        if not merged or merged[-1]["accountId"] != sw["accountId"]:
            merged.append(sw)
    gone = [sw for sw in kept if start <= sw["at"] and (end is None or sw["at"] <= end)]
    if resumed is not None and gone and gone[-1]["accountId"] == resumed:
        # This switch is not lost: its account resumes at the end of the interval.
        gone = gone[:-1]
    return merged, [sw for sw in gone if sw["accountId"] != account_id]


def _switch_rev(switches: list[dict[str, Any]]) -> str:
    """Short name of a switch history, so a request can say which one its user was looking at."""
    return hashlib.sha1(json.dumps([[sw["accountId"], sw["at"]] for sw in switches]).encode("utf-8")).hexdigest()[:12]


def _valid_switch_fix(fix: Any) -> bool:
    """Whether lastSwitchFix from disk is complete. A damaged one only costs the undo."""
    def number(value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

    try:
        return (
            all(number(fix[k]) for k in ("at", "since", "baseAt", "turns"))
            and isinstance(fix["accountIds"], list) and all(isinstance(i, str) for i in fix["accountIds"])
            and bool(fix["switches"])
            and all(isinstance(s["accountId"], str) and number(s["at"]) for s in fix["switches"])
            and all(isinstance(r["id"], str) and isinstance(r["accountId"], str) and number(r["from"]) and number(r["to"])
                    for r in fix["resets"])
            and all(isinstance(a["accountId"], str) and a["window"] in ("5h", "7d") and number(a["from"]) and number(a["to"])
                    for a in fix["added"])
            and all(isinstance(s["id"], str) and isinstance(s["accountId"], str) and isinstance(s["snap"], dict)
                    for s in fix["snaps"])
        )
    except (KeyError, TypeError, OverflowError):
        return False


class _QuotaPair(NamedTuple):
    inp: float
    cache: float
    out: float
    dpct: float
    fam_deltas: dict[str, tuple[float, float, float]]


def _nelder_mead(
    loss: Callable[[list[float]], float],
    start: list[float],
    bounds: list[tuple[float, float, float]],
    iterations: int,
) -> list[float]:
    """Bounded simplex search. Each coordinate has a lower/upper bound and initial step."""
    n = len(start)

    def evaluate(point: list[float]) -> tuple[float, list[float]]:
        x = [max(lo, min(hi, v)) for v, (lo, hi, _) in zip(point, bounds)]
        return loss(x), x

    simplex = [evaluate(start)]
    for i, (_, hi, step) in enumerate(bounds):
        x = start.copy()
        x[i] += step if x[i] + step <= hi else -step
        simplex.append(evaluate(x))

    for _ in range(iterations):
        simplex.sort(key=lambda item: item[0])
        best_loss, best = simplex[0]
        worst_loss, worst = simplex[-1]
        if worst_loss - best_loss < 1e-9 and all(
            abs(p - q) < 1e-5 for _, vertex in simplex[1:] for p, q in zip(vertex, best)
        ):
            break
        center = [sum(v[i] for _, v in simplex[:-1]) / n for i in range(n)]
        reflected = evaluate([2 * c - w for c, w in zip(center, worst)])
        if reflected[0] < best_loss:
            expanded = evaluate([2 * r - c for c, r in zip(center, reflected[1])])
            simplex[-1] = expanded if expanded[0] < reflected[0] else reflected
        elif reflected[0] < simplex[-2][0]:
            simplex[-1] = reflected
        else:
            contracted = evaluate([(c + w) * 0.5 for c, w in zip(center, worst)])
            if contracted[0] < worst_loss:
                simplex[-1] = contracted
            else:
                for i in range(1, n + 1):
                    simplex[i] = evaluate([(b + v) * 0.5 for b, v in zip(best, simplex[i][1])])
    return min(simplex, key=lambda item: item[0])[1]


class MonitorEngine:
    """Combines ConversationService API + incremental transcript.jsonl tailing."""

    PRIOR_W_IN = 1.0
    PRIOR_W_CACHE = 0.034
    PRIOR_W_OUT = 4.53
    DEFAULT_LIMIT_5H = 9_026_146
    DEFAULT_LIMIT_7D = 34_517_672
    DEFAULT_ANCHOR_FAMILY = "gemini-4-neon"
    DEFAULT_MODEL_MULTIPLIERS: dict[str, float] = {
        "gemini-4-neon": 1.0,
        "gemini-4-hydrogen": 0.53,
        "gemini-helium": 0.61,
        "gemini-4-carbon": 4.24,
    }
    MIN_ACCOUNTS = 1
    MAX_ACCOUNTS = 16

    def __init__(
        self,
        brain_dir: Path,
        accounts_file: Path = ACCOUNTS_FILE,
        turns_history_file: Path = TURNS_HISTORY_FILE,
        codex_dir: Path = DEFAULT_CODEX_DIR,
        claude_dir: Path = DEFAULT_CLAUDE_DIR,
        cli_brain_explicit: bool = False,
        cli_codex_explicit: bool = False,
        cli_claude_explicit: bool = False,
    ) -> None:
        self._cli_brain_dir = brain_dir
        self._cli_codex_dir = codex_dir
        self._cli_claude_dir = claude_dir
        self._cli_brain_explicit = bool(cli_brain_explicit)
        self._cli_codex_explicit = bool(cli_codex_explicit)
        self._cli_claude_explicit = bool(cli_claude_explicit)
        self.brain_dir = brain_dir
        self.accounts_file = accounts_file
        self.turns_history_file = turns_history_file
        self.codex_dir = codex_dir
        self.claude_dir = claude_dir
        self.port = 8765
        self.ls_address = _normalize_ls_address(
            os.environ.get("ANTIGRAVITY_LS_ADDRESS", "")
        )
        self.csrf_token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
        self._lock = threading.RLock()
        self._codex_monitor = CodexMonitor(self.codex_dir, brain_dir=self.brain_dir)
        self._claude_monitor = ClaudeMonitor(claude_dir)
        self._source_revision = 0
        self._discovery_raw_cache = None
        self._transcripts: dict[str, TranscriptState] = {}
        self._conv_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._last_api_convs: tuple[float, list[dict[str, Any]]] | None = None
        self._known_parents: dict[str, tuple[str, str]] = {}
        self._window_cache: tuple[float, dict[str, Any]] | None = None
        self._snapshot_cache: dict[tuple[str, int, bool], tuple[float, dict[str, Any]]] = {}
        # One build at a time per cache key: streams and requests that arrive together share its result, while a
        # slow first "all" build does not hold up the other ranges. Always taken before self._lock.
        self._snapshot_build_locks: dict[tuple[str, int, bool], threading.Lock] = {}
        self._last_dir_scan: float = 0.0
        self._disk_entries: list[tuple[float, str]] = []
        self._recent_disk_ids: list[str] = []
        self._all_loaded: bool = False
        self._api_ok = False
        self._api_error = ""
        self._api_retry_after: float = 0.0
        self._last_scan_epoch = 0.0
        self._state_rev = 0
        self._state_cv = threading.Condition()
        self._accounts_cfg: dict[str, Any] = self._load_accounts_cfg()
        self._ensure_providers_bound(time.time(), force=True)
        self._ledger_lock = threading.Lock()
        self._ledger_key: tuple[int, int] | None = None
        self._ledger_turns: list[_Turn] = []
        self._ledger_seen: set[tuple[str, int]] = set()
        self._ledger_retired: dict[_Turn, float] = {}
        self._grouped_turns: tuple[Any, list[_Turn], _AccountTurns] | None = None
        self._ledger_max_turn: dict[str, int] = self._load_ledger_index()

    def _load_ledger_index(self) -> dict[str, int]:
        """Build the append index and quota cache together in a single ledger scan."""
        index: dict[str, int] = {}
        turns: list[_Turn] = []
        seen: set[tuple[str, int]] = set()
        chats: dict[str, list[tuple[int, float, _Turn | None]]] = {}
        try:
            stat = self.turns_history_file.stat()
            with self.turns_history_file.open("r", encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        rec = json.loads(line)
                        if not isinstance(rec, dict):
                            continue
                        cid, trn = rec.get("conv"), rec.get("turn")
                        if not isinstance(cid, str) or not cid or not isinstance(trn, int) or isinstance(trn, bool):
                            continue
                        if trn > index.get(cid, 0):
                            index[cid] = trn
                        if (cid, trn) in seen:
                            continue
                        model = rec.get("model")
                        ts = float(rec["ts"])
                        turn: _Turn | None = None
                        if not _is_claude_model(model):
                            if not math.isfinite(ts):
                                continue
                            turn = (
                                ts, _extract_model_family(model), int(rec.get("in") or 0),
                                int(rec.get("cache") or 0), int(rec.get("out") or 0),
                            )
                            turns.append(turn)
                        seen.add((cid, trn))
                        chats.setdefault(cid, []).append((trn, ts, turn))
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
        except OSError:
            self._ledger_key = None
            self._ledger_turns = []
            self._ledger_seen = set()
            self._ledger_retired = {}
        else:
            turns.sort(key=lambda t: t[0])
            self._ledger_key = (stat.st_mtime_ns, stat.st_size)
            self._ledger_turns = turns
            self._ledger_seen = seen
            # When each turn of a long chat left the memory that the live windows are counted from.
            self._ledger_retired = {}
            for cid, rows in chats.items():
                if index[cid] <= MAX_CHAT_HISTORY:
                    continue
                rows.sort(key=lambda r: r[0])
                numbers = [r[0] for r in rows]
                for trn, _, turn in rows:
                    i = bisect_left(numbers, trn + MAX_CHAT_HISTORY)
                    if turn and i < len(rows):
                        self._ledger_retired[turn] = rows[i][1]
        self._grouped_turns = None
        return index

    def _load_non_claude_turns(self) -> list[tuple[float, str, int, int, int]]:
        """Merge cached ledger turns with any turns still only in transcript memory."""
        try:
            stat = self.turns_history_file.stat()
            key = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            key = None
        if not hasattr(self, "_ledger_key") or key != self._ledger_key:
            self._load_ledger_index()

        extra: list[_Turn] = []
        for cid, state in self._transcripts.items():
            # History retains only the last 500 planner turns. Step numbers are
            # transcript-wide and are not ledger turn numbers.
            history = state.history
            first = max(0, getattr(state, "planner_turns", 0) - len(history)) + 1
            for idx, h in enumerate(history, first):
                if (cid, h.get("turn", idx)) in self._ledger_seen:
                    continue
                model = h.get("model")
                if _is_claude_model(model):
                    continue
                ep = h.get("epoch") or _iso_to_epoch(h.get("at"))
                extra.append((ep, _extract_model_family(model), h["input"], h["cache"], h["output"]))
        if not extra:
            return self._ledger_turns
        return sorted(self._ledger_turns + extra, key=lambda t: t[0])

    def _turns_by_account(self) -> _AccountTurns:
        """Group sorted turns with parallel timestamps for interval queries."""
        turns = self._load_non_claude_turns()
        switches = self._accounts_cfg.get("switches") or []
        key = (
            self._accounts_cfg.get("activeAccountId"),
            tuple((s["at"], s["accountId"]) for s in switches),
        )
        # A transcript can contain unlogged turns even when the file is unchanged.
        # Compare the merged rows as well as the account timeline before reusing it.
        cached = self._grouped_turns
        if cached and cached[0] == key and cached[1] == turns:
            return cached[2]
        grouped: _AccountTurns = {}
        times_of_switches = [s["at"] for s in switches]
        for turn in turns:
            i = max(bisect_right(times_of_switches, turn[0]) - 1, 0)
            aid = switches[i]["accountId"] if switches else self._accounts_cfg.get("activeAccountId", "acc-1")
            if aid not in grouped:
                grouped[aid] = ([], [])
            times, rows = grouped[aid]
            times.append(turn[0])
            rows.append(turn)
        self._grouped_turns = (key, turns, grouped)
        return grouped

    def _flush_ledger_turns(self, state: TranscriptState) -> int:
        """Append unseen numeric turn records from state to turns_history.jsonl."""
        pending = state.pending_ledger_turns
        if not pending:
            return 0
        state.pending_ledger_turns = []
        cid = state.conv_id
        with self._ledger_lock:
            prev_max = self._ledger_max_turn.get(cid, 0)
            to_write: list[str] = []
            new_max = prev_max
            for item in pending:
                trn = int(item.get("turn") or 0)
                if trn <= prev_max:
                    continue
                rec = {
                    "ts": item["ts"],
                    "conv": cid,
                    "turn": trn,
                    "step": item["step"],
                    "acc": self._account_for_epoch(float(item["ts"] or 0.0)),
                    "model": item["model"],
                    "in": item["in"],
                    "cache": item["cache"],
                    "out": item["out"],
                }
                to_write.append(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))
                if trn > new_max:
                    new_max = trn
            if not to_write:
                return 0
            try:
                with self.turns_history_file.open("a", encoding="utf-8") as f:
                    f.write("\n".join(to_write) + "\n")
                self._ledger_max_turn[cid] = new_max
                return len(to_write)
            except OSError:
                return 0

    def backfill_turns_history(self) -> dict[str, Any]:
        """Scan all transcript.jsonl files under brain_dir and append any unseen turns."""
        collected: list[dict[str, Any]] = []
        scanned_convs = 0
        if self.brain_dir.exists():
            try:
                entries = list(os.scandir(self.brain_dir))
            except OSError:
                entries = []
            for entry in entries:
                if not entry.is_dir():
                    continue
                cid = entry.name
                t_path = Path(entry.path) / ".system_generated" / "logs" / "transcript.jsonl"
                if not t_path.exists():
                    continue
                scanned_convs += 1
                st = TranscriptState(cid, t_path)
                st.update()
                prev_max = self._ledger_max_turn.get(cid, 0)
                for item in st.pending_ledger_turns:
                    trn = int(item.get("turn") or 0)
                    if trn <= prev_max:
                        continue
                    collected.append(
                        {
                            "ts": item["ts"],
                            "conv": cid,
                            "turn": trn,
                            "step": item["step"],
                            "acc": self._account_for_epoch(float(item["ts"] or 0.0)),
                            "model": item["model"],
                            "in": item["in"],
                            "cache": item["cache"],
                            "out": item["out"],
                        }
                    )
        collected.sort(key=lambda r: (float(r.get("ts") or 0.0), str(r.get("conv") or ""), int(r.get("turn") or 0)))
        written = 0
        if collected:
            with self._ledger_lock:
                lines = [
                    json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
                    for rec in collected
                ]
                with self.turns_history_file.open("a", encoding="utf-8") as f:
                    f.write("\n".join(lines) + "\n")
                for rec in collected:
                    cid = rec["conv"]
                    trn = rec["turn"]
                    if trn > self._ledger_max_turn.get(cid, 0):
                        self._ledger_max_turn[cid] = trn
                written = len(collected)

        total_lines = 0
        size_bytes = 0
        if self.turns_history_file.exists():
            try:
                size_bytes = self.turns_history_file.stat().st_size
                with self.turns_history_file.open("r", encoding="utf-8", errors="replace") as f:
                    for ln in f:
                        if ln.strip():
                            total_lines += 1
            except OSError:
                pass
        return {
            "scannedConversations": scanned_convs,
            "newTurnsWritten": written,
            "totalTurnsInLedger": total_lines,
            "fileSizeBytes": size_bytes,
            "path": str(self.turns_history_file),
        }

    def _bump_state_rev(self) -> int:
        with self._state_cv:
            self._state_rev += 1
            rev = self._state_rev
            self._state_cv.notify_all()
            return rev

    def get_state_rev(self) -> int:
        with self._state_cv:
            return self._state_rev

    def wait_for_state_change(self, last_rev: int, timeout: float = 1.5) -> int:
        with self._state_cv:
            if self._state_rev == last_rev:
                self._state_cv.wait(timeout=timeout)
            return self._state_rev

    def _invalidate_caches(self) -> None:
        self._window_cache = None
        self._snapshot_cache.clear()
        self._bump_state_rev()

    def warmup(self) -> None:
        """Preload 7-day transcripts, recent disk conversations, and Codex logs in background."""
        try:
            now = time.time()
            self._discover_recent_disk_conversations(limit=60)
            with self._lock:
                self._compute_window_usage(now)
                codex_accs, codex_active, codex_sw = self._get_codex_cfg_copy_locked()
            self._codex_monitor.get_snapshot(now, codex_accs, codex_active, codex_sw)
        except Exception:
            pass

    def start_warmup(self) -> threading.Thread:
        t = threading.Thread(target=self.warmup, name="monitor-warmup", daemon=True)
        t.start()
        return t

    def _default_accounts_cfg(self) -> dict[str, Any]:
        now = time.time()
        return {
            "activeAccountId": "acc-1",
            "uiTheme": DEFAULT_UI_THEME,
            "uiLang": DEFAULT_UI_LANG,
            "autoStart": True,
            "quotaModel": "weighted-v2",
            "modelMultipliers": dict(self.DEFAULT_MODEL_MULTIPLIERS),
            "anchorFamily": self.DEFAULT_ANCHOR_FAMILY,
            "weights": {
                "input": self.PRIOR_W_IN,
                "cache": self.PRIOR_W_CACHE,
                "output": self.PRIOR_W_OUT,
            },
            "accounts": [
                {
                    "id": f"acc-{i}",
                    "name": f"Hesap {i}",
                    "plan": "pro",
                    "limit5h": self.DEFAULT_LIMIT_5H,
                    "limit7d": self.DEFAULT_LIMIT_7D,
                    "reset5hEpoch": now if i > 1 else 0.0,
                    "reset7dEpoch": now if i > 1 else 0.0,
                    "offset5h": 0,
                    "offset7d": 0,
                    "offset5hAt": 0.0,
                    "offset7dAt": 0.0,
                    "sharedMode": "auto",
                }
                for i in range(1, 5)
            ],
            "switches": [{"accountId": "acc-1", "at": now}],
            "observations": [],
            "tabOrder": list(DEFAULT_TAB_ORDER),
            "activeTab": DEFAULT_ACTIVE_TAB,
            "codexAccounts": [{"id": "codex-1", "name": "Codex 1", "sharedMode": "auto"}],
            "codexActiveAccountId": "codex-1",
            "codexSwitches": [{"at": now, "accountId": "codex-1"}],
            **self._claude_defaults({}, now),
            "providerSources": _default_provider_sources(),
        }

    @staticmethod
    def _normalize_tab_order(raw: Any) -> list[str]:
        result: list[str] = []
        if isinstance(raw, list):
            for item in raw:
                t = str(item or "").strip().lower()
                if t in VALID_UI_TABS and t not in result:
                    result.append(t)
        for t in DEFAULT_TAB_ORDER:
            if t not in result:
                result.append(t)
        return result

    @staticmethod
    def _normalize_active_tab(raw: Any) -> str:
        t = str(raw or "").strip().lower()
        return t if t in VALID_UI_TABS else DEFAULT_ACTIVE_TAB

    def _ensure_v3_defaults(self, data: dict[str, Any]) -> None:
        """Populate v3 tab, Codex and Claude defaults without touching Antigravity data."""
        now = time.time()
        data["tabOrder"] = self._normalize_tab_order(data.get("tabOrder"))
        data["activeTab"] = self._normalize_active_tab(data.get("activeTab"))

        raw_codex = data.get("codexAccounts")
        clean_codex: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        if isinstance(raw_codex, list):
            for item in raw_codex:
                if not isinstance(item, dict):
                    continue
                cid = str(item.get("id") or "").strip()
                if not cid or cid in seen_ids:
                    continue
                seen_ids.add(cid)
                name = str(item.get("name") or cid).strip()[:40] or cid
                clean_codex.append({
                    "id": cid, "name": name, "sharedMode": _normalize_shared_mode(item.get("sharedMode")),
                })
        if not clean_codex:
            clean_codex = [{"id": "codex-1", "name": "Codex 1", "sharedMode": "auto"}]
            seen_ids = {"codex-1"}
        data["codexAccounts"] = clean_codex

        active_codex = str(data.get("codexActiveAccountId") or "").strip()
        if active_codex not in seen_ids:
            active_codex = clean_codex[0]["id"]
        data["codexActiveAccountId"] = active_codex

        raw_sw = data.get("codexSwitches")
        clean_sw: list[dict[str, Any]] = []
        if isinstance(raw_sw, list):
            for sw in raw_sw:
                if not isinstance(sw, dict):
                    continue
                aid = str(sw.get("accountId") or "").strip()
                if not aid:
                    continue
                try:
                    at = float(sw.get("at") or 0.0)
                except (TypeError, ValueError):
                    at = 0.0
                if not math.isfinite(at):
                    at = 0.0
                clean_sw.append({"at": at, "accountId": aid})
        if not clean_sw:
            clean_sw = [{"at": now, "accountId": active_codex}]
        else:
            clean_sw.sort(key=lambda s: float(s.get("at") or 0.0))
        data["codexSwitches"] = clean_sw
        data.update(self._claude_defaults(data, now))
        data["providerSources"] = _normalize_provider_sources(data.get("providerSources"))

    def _get_plan_info(self, acc: dict[str, Any] | None) -> dict[str, Any]:
        plan_id = str((acc or {}).get("plan") or "pro")
        return PLAN_BY_ID.get(plan_id, PLAN_BY_ID["pro"])

    def _get_account_multiplier(
        self, acc: dict[str, Any] | None, window: str = "5h"
    ) -> float:
        """Return effective plan multiplier relative to Pro (1x) for an account."""
        plan_info = self._get_plan_info(acc)
        mult = plan_info.get("multiplier")
        if mult is not None:
            return float(mult)
        if acc:
            lim_key = "limit5h" if window == "5h" else "limit7d"
            def_lim = self.DEFAULT_LIMIT_5H if window == "5h" else self.DEFAULT_LIMIT_7D
            try:
                lim = float(acc.get(lim_key) or 0)
                if lim > 0 and def_lim > 0:
                    return max(0.05, lim / def_lim)
            except (TypeError, ValueError):
                pass
        return 1.0

    def _upgrade_legacy_ag_defaults(self, data: dict[str, Any]) -> bool:
        """Upgrade untouched pre-v3.1.1 Antigravity defaults when no observations exist."""
        if data.get("observations"):
            return False
        changed = False
        w = data.get("weights")
        if not isinstance(w, dict):
            data["weights"] = {
                "input": self.PRIOR_W_IN,
                "cache": self.PRIOR_W_CACHE,
                "output": self.PRIOR_W_OUT,
            }
            changed = True
        else:
            try:
                wt = (float(w.get("input", 1.0)), float(w.get("cache", -1.0)), float(w.get("output", -1.0)))
            except (TypeError, ValueError):
                wt = None
            if wt in ((1.0, 0.027, 1.0), (1.0, 0.1, 5.0)):
                data["weights"] = {
                    "input": self.PRIOR_W_IN,
                    "cache": self.PRIOR_W_CACHE,
                    "output": self.PRIOR_W_OUT,
                }
                changed = True
        if not data.get("modelMultipliers"):
            data["modelMultipliers"] = dict(self.DEFAULT_MODEL_MULTIPLIERS)
            if not data.get("anchorFamily"):
                data["anchorFamily"] = self.DEFAULT_ANCHOR_FAMILY
            changed = True
        for acc in data.get("accounts") or []:
            plan = PLAN_BY_ID.get(str(acc.get("plan") or "pro"), PLAN_BY_ID["pro"])
            mult = plan.get("multiplier")
            if mult is None:
                continue
            mult_f = float(mult)
            if (acc.get("limit5h"), acc.get("limit7d")) == (round(10_100_000 * mult_f), round(29_500_000 * mult_f)):
                acc["limit5h"] = round(self.DEFAULT_LIMIT_5H * mult_f)
                acc["limit7d"] = round(self.DEFAULT_LIMIT_7D * mult_f)
                changed = True
        return changed

    def _load_accounts_cfg(self) -> dict[str, Any]:
        self._accounts_load_failed = False
        existed = self.accounts_file.exists()
        if existed:
            try:
                data = json.loads(self.accounts_file.read_text(encoding="utf-8"))
                def _valid_acc_list(val: Any) -> bool:
                    if not isinstance(val, list) or not (1 <= len(val) <= self.MAX_ACCOUNTS):
                        return False
                    ids: set[str] = set()
                    for a in val:
                        if not isinstance(a, dict) or not isinstance(a.get("id"), str):
                            return False
                        aid = a["id"].strip()
                        if not aid or aid in ids:
                            return False
                        ids.add(aid)
                    return True

                if (
                    isinstance(data, dict)
                    and _valid_acc_list(data.get("accounts"))
                    and ("codexAccounts" not in data or _valid_acc_list(data["codexAccounts"]))
                    and ("claudeAccounts" not in data or _valid_acc_list(data["claudeAccounts"]))
                ):
                    for acc in data["accounts"]:
                        if acc.get("plan") not in PLAN_BY_ID:
                            acc["plan"] = "pro"
                        acc["sharedMode"] = _normalize_shared_mode(acc.get("sharedMode"))
                    valid_ids = {
                        a["id"] for a in data["accounts"] if isinstance(a, dict) and a.get("id")
                    }
                    if valid_ids and data.get("activeAccountId") not in valid_ids:
                        data["activeAccountId"] = data["accounts"][0]["id"]
                    if isinstance(data.get("switches"), list):
                        # A clock that was set back leaves them out of order, but every reader expects time order.
                        data["switches"].sort(key=lambda sw: sw["at"])
                    if "lastSwitchFix" in data and not _valid_switch_fix(data["lastSwitchFix"]):
                        del data["lastSwitchFix"]
                    data["uiTheme"] = _normalize_theme_id(data.get("uiTheme")) or DEFAULT_UI_THEME
                    data["uiLang"] = _normalize_lang(data.get("uiLang")) or DEFAULT_UI_LANG
                    if not isinstance(data.get("autoStart"), bool):
                        data["autoStart"] = True
                    self._ensure_v3_defaults(data)
                    if self._upgrade_legacy_ag_defaults(data):
                        self._save_accounts_cfg(data)
                    return data
                self._accounts_load_failed = True
                print(
                    f"[WARN] Existing {self.accounts_file} is invalid or missing accounts; "
                    "locking disk writes and using in-memory defaults without overwriting disk.",
                    file=sys.stderr,
                )
            except Exception as exc:
                self._accounts_load_failed = True
                print(
                    f"[WARN] Failed to load existing {self.accounts_file} ({exc}); "
                    "preserving file on disk (writes locked) and using in-memory defaults.",
                    file=sys.stderr,
                )
        cfg = self._default_accounts_cfg()
        if not existed:
            self._save_accounts_cfg(cfg)
        return cfg

    def _save_accounts_cfg(self, cfg: dict[str, Any]) -> bool:
        if getattr(self, "_accounts_load_failed", False):
            return False
        tmp_path: Path | None = None
        try:
            self.accounts_file.parent.mkdir(parents=True, exist_ok=True)
            payload = json.dumps(cfg, ensure_ascii=False, indent=2)
            tmp_name = f".{self.accounts_file.name}.{os.getpid()}.{threading.get_ident()}.tmp"
            tmp_path = self.accounts_file.parent / tmp_name
            with tmp_path.open("w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            last_err: OSError | None = None
            for attempt in range(3):
                try:
                    os.replace(tmp_path, self.accounts_file)
                    tmp_path = None
                    last_err = None
                    break
                except PermissionError as exc:
                    last_err = exc
                    if attempt < 2:
                        time.sleep(0.015)
            if last_err is not None:
                raise last_err
            return True
        except OSError:
            if tmp_path is not None:
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except OSError:
                    pass
            return False

    def get_ui_theme(self) -> str:
        with self._lock:
            return _normalize_theme_id(self._accounts_cfg.get("uiTheme")) or DEFAULT_UI_THEME

    def set_ui_theme(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw = payload.get("theme") or payload.get("uiTheme") or payload.get("id") or ""
        norm = _normalize_theme_id(raw)
        if not norm:
            return {"ok": False, "error": "Invalid theme id", "themes": UI_THEMES}
        with self._lock:
            if self._accounts_cfg.get("uiTheme") != norm:
                self._accounts_cfg["uiTheme"] = norm
                self._save_accounts_cfg(self._accounts_cfg)
                self._invalidate_caches()
        return {"ok": True, "uiTheme": norm, "theme": THEME_BY_ID[norm]}

    def get_ui_lang(self) -> str:
        with self._lock:
            return _normalize_lang(self._accounts_cfg.get("uiLang")) or DEFAULT_UI_LANG

    def set_ui_lang(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw = payload.get("lang") or payload.get("uiLang") or ""
        norm = _normalize_lang(raw)
        if not norm:
            return {
                "ok": False,
                "error": "Invalid language code (supported: tr, en)",
                "supported": list(SUPPORTED_UI_LANGS),
            }
        with self._lock:
            if self._accounts_cfg.get("uiLang") != norm:
                self._accounts_cfg["uiLang"] = norm
                self._save_accounts_cfg(self._accounts_cfg)
                self._invalidate_caches()
        return {
            "ok": True,
            "lang": norm,
            "uiLang": norm,
            "supported": list(SUPPORTED_UI_LANGS),
        }

    # ── Token Monitor v3: UI Tabs, Isolated Codex Accounts & Claude Detection ─
    def _get_ui_tabs_locked(self) -> dict[str, Any]:
        return {
            "tabOrder": self._normalize_tab_order(self._accounts_cfg.get("tabOrder")),
            "activeTab": self._normalize_active_tab(self._accounts_cfg.get("activeTab")),
        }

    def get_ui_tabs(self) -> dict[str, Any]:
        with self._lock:
            tabs = self._get_ui_tabs_locked()
            return {"ok": True, "tabOrder": tabs["tabOrder"], "activeTab": tabs["activeTab"], "uiTabs": tabs}

    def set_ui_tabs(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/ui/tabs — Persist draggable tab order and/or active tab without touching Antigravity data."""
        has_order = "tabOrder" in payload and payload["tabOrder"] is not None
        has_active = "activeTab" in payload and payload["activeTab"] is not None
        if not has_order and not has_active:
            return {"ok": False, "error": "tabOrder or activeTab required"}

        new_order: list[str] | None = None
        if has_order:
            raw_order = payload.get("tabOrder")
            if not isinstance(raw_order, list) or not raw_order:
                return {"ok": False, "error": "tabOrder must be a non-empty list"}
            cleaned: list[str] = []
            seen: set[str] = set()
            for item in raw_order:
                if not isinstance(item, str):
                    return {"ok": False, "error": "tabOrder items must be strings"}
                t = item.strip().lower()
                if t not in VALID_UI_TABS:
                    return {"ok": False, "error": f"Invalid tab id: {item}"}
                if t in seen:
                    return {"ok": False, "error": f"Duplicate tab id: {t}"}
                seen.add(t)
                cleaned.append(t)
            for t in DEFAULT_TAB_ORDER:
                if t not in seen:
                    cleaned.append(t)
            new_order = cleaned

        new_active: str | None = None
        if has_active:
            raw_active = payload.get("activeTab")
            if not isinstance(raw_active, str):
                return {"ok": False, "error": "activeTab must be a string"}
            t = raw_active.strip().lower()
            if t not in VALID_UI_TABS:
                return {"ok": False, "error": f"Invalid activeTab: {raw_active}"}
            new_active = t

        with self._lock:
            changed = False
            candidate_cfg = dict(self._accounts_cfg)
            if new_order is not None and self._accounts_cfg.get("tabOrder") != new_order:
                candidate_cfg["tabOrder"] = list(new_order)
                changed = True
            if new_active is not None and self._accounts_cfg.get("activeTab") != new_active:
                candidate_cfg["activeTab"] = new_active
                changed = True
            if changed:
                if not self._save_accounts_cfg(candidate_cfg):
                    return {"ok": False, "error": "Tab preferences could not be saved"}
                self._accounts_cfg["tabOrder"] = candidate_cfg["tabOrder"]
                self._accounts_cfg["activeTab"] = candidate_cfg["activeTab"]
                self._invalidate_caches()
            tabs = self._get_ui_tabs_locked()
            return {
                "ok": True,
                "tabOrder": tabs["tabOrder"],
                "activeTab": tabs["activeTab"],
                "uiTabs": tabs,
                "changed": changed,
            }

    def _get_codex_cfg_copy_locked(
        self,
    ) -> tuple[list[dict[str, Any]], str, list[dict[str, Any]]]:
        accs = [dict(a) for a in (self._accounts_cfg.get("codexAccounts") or [])]
        if not accs:
            accs = [{"id": "codex-1", "name": "Codex 1"}]
        active_id = str(self._accounts_cfg.get("codexActiveAccountId") or accs[0]["id"])
        valid_ids = {str(a["id"]) for a in accs}
        if active_id not in valid_ids:
            active_id = str(accs[0]["id"])
        sw = [dict(s) for s in (self._accounts_cfg.get("codexSwitches") or [])]
        return accs, active_id, sw

    def switch_codex_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/codex/accounts/switch — Switch active Codex account (isolated from Antigravity)."""
        account_id = str(payload.get("accountId") or payload.get("id") or "").strip()
        if not account_id:
            return {"ok": False, "error": "accountId required"}
        with self._lock:
            accounts = self._accounts_cfg.get("codexAccounts") or []
            valid_ids = {str(a.get("id") or "") for a in accounts}
            if account_id not in valid_ids:
                return {"ok": False, "error": "Codex account not found"}
            if self._accounts_cfg.get("codexActiveAccountId") != account_id:
                new_switches = list(self._accounts_cfg.get("codexSwitches") or [])
                new_switches.append({"at": time.time(), "accountId": account_id})
                if len(new_switches) > MAX_SWITCH_HISTORY:
                    new_switches = new_switches[-MAX_SWITCH_HISTORY:]
                candidate_cfg = dict(self._accounts_cfg)
                candidate_cfg["codexActiveAccountId"] = account_id
                candidate_cfg["codexSwitches"] = new_switches
                if not self._save_accounts_cfg(candidate_cfg):
                    return {"ok": False, "error": "Codex hesap geçişi diske kaydedilemedi"}
                self._accounts_cfg["codexActiveAccountId"] = account_id
                self._accounts_cfg["codexSwitches"] = new_switches
                self._invalidate_caches()
            return {"ok": True, "activeAccountId": account_id}

    @staticmethod
    def _account_patch_error(payload, *, adding=False, codex=False):
        if adding and ("accountId" in payload or "id" in payload):
            return "Account IDs are assigned automatically"
        if "sharedMode" in payload and _shared_mode_error(payload["sharedMode"]):
            return _shared_mode_error(payload["sharedMode"])
        if "name" in payload and (not isinstance(payload["name"], str) or not payload["name"].strip()):
            return "Invalid account name"
        if "plan" in payload and (codex or not isinstance(payload["plan"], str)
                                  or payload["plan"].strip() not in PLAN_BY_ID):
            return "Invalid plan"
        for key in ("limit5h", "limit7d"):
            if key in payload:
                value = payload[key]
                try:
                    if (codex or isinstance(value, bool) or not 0 < int(value) <= 2**53 - 1
                            or isinstance(value, float) and not value.is_integer()):
                        return f"Invalid {key}"
                except (ValueError, TypeError, OverflowError):
                    return f"Invalid {key}"
        return ""

    def _commit_candidate(self, candidate, *, learn=False, manual=None):
        """Called under the engine lock. Learning must never expose uncommitted accounts."""
        if learn or manual:
            view = copy.copy(self)
            view._accounts_cfg = candidate
            if learn:
                view._apply_learned_to_cfg(view._analyze_observations(), manual)
            else:
                view._reanchor_active_offsets()
        if not self._save_accounts_cfg(candidate):
            return False
        self._accounts_cfg = candidate
        self._invalidate_caches()
        return True

    def add_codex_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/codex/accounts/add — Create a new Codex account profile (1-16 dynamic)."""
        error = self._account_patch_error(payload, adding=True, codex=True)
        if error:
            return {"ok": False, "error": error}
        with self._lock:
            candidate_cfg = copy.deepcopy(self._accounts_cfg)
            accounts = candidate_cfg.setdefault("codexAccounts", [])
            if len(accounts) >= self.MAX_ACCOUNTS:
                return {"ok": False, "error": f"En fazla {self.MAX_ACCOUNTS} Codex hesabı eklenebilir"}

            used_ids = {str(a.get("id") or "") for a in accounts}
            for sw in self._accounts_cfg.get("codexSwitches") or []:
                used_ids.add(str(sw.get("accountId") or ""))

            next_num = 1
            while f"codex-{next_num}" in used_ids:
                next_num += 1
            new_id = f"codex-{next_num}"

            raw_name = str(payload.get("name") or "").strip()[:40]
            if not raw_name:
                existing_names = {str(a.get("name") or "").strip().lower() for a in accounts}
                name_num = len(accounts) + 1
                while f"codex {name_num}" in existing_names:
                    name_num += 1
                raw_name = f"Codex {name_num}"

            new_acc = {
                "id": new_id, "name": raw_name,
                "sharedMode": _normalize_shared_mode(payload.get("sharedMode")),
            }
            accounts.append(new_acc)
            if not candidate_cfg.get("codexActiveAccountId"):
                candidate_cfg["codexActiveAccountId"] = new_id
                switches = candidate_cfg.setdefault("codexSwitches", [])
                switches.append({"at": time.time(), "accountId": new_id})
                del switches[:-MAX_SWITCH_HISTORY]
            if not self._commit_candidate(candidate_cfg):
                return {"ok": False, "error": "Codex account could not be saved"}
            return {"ok": True, "account": dict(new_acc)}

    def update_codex_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/codex/accounts/update — Rename a Codex account and/or set its sharedMode."""
        acc_id = str(payload.get("accountId") or payload.get("id") or "").strip()
        if not acc_id:
            return {"ok": False, "error": "accountId required"}
        error = self._account_patch_error(payload, codex=True)
        if error:
            return {"ok": False, "error": error}
        changes = {k: payload[k].strip()[:40] for k in ("name", "sharedMode") if k in payload}
        if not changes:
            return {"ok": False, "error": "No account changes supplied"}
        with self._lock:
            accounts = self._accounts_cfg.get("codexAccounts") or []
            idx = next((i for i, a in enumerate(accounts) if a.get("id") == acc_id), -1)
            if idx == -1:
                return {"ok": False, "error": "Codex account not found"}
            target = accounts[idx]
            if any(target.get(k) != v for k, v in changes.items()):
                candidate = copy.deepcopy(self._accounts_cfg)
                target = candidate["codexAccounts"][idx]
                target.update(changes)
                if not self._commit_candidate(candidate):
                    return {"ok": False, "error": "Codex account could not be saved"}
            return {
                "ok": True,
                "accountId": acc_id,
                "name": target["name"],
                "account": dict(target),
            }

    def delete_codex_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/codex/accounts/delete — Remove a Codex account (min 1 must remain)."""
        acc_id = str(payload.get("accountId") or payload.get("id") or "").strip()
        if not acc_id:
            return {"ok": False, "error": "accountId required"}
        with self._lock:
            accounts = self._accounts_cfg.get("codexAccounts") or []
            if len(accounts) <= self.MIN_ACCOUNTS:
                return {"ok": False, "error": "En az 1 Codex hesabı kalmalıdır"}
            idx = next((i for i, a in enumerate(accounts) if a.get("id") == acc_id), -1)
            if idx == -1:
                return {"ok": False, "error": "Codex account not found"}

            new_accounts = [dict(a) for i, a in enumerate(accounts) if i != idx]
            new_active_id = self._accounts_cfg.get("codexActiveAccountId")
            new_switches = list(self._accounts_cfg.get("codexSwitches") or [])
            if new_active_id == acc_id:
                new_active_id = new_accounts[0]["id"]
                new_switches.append({"at": time.time(), "accountId": new_active_id})
                if len(new_switches) > MAX_SWITCH_HISTORY:
                    new_switches = new_switches[-MAX_SWITCH_HISTORY:]

            candidate_cfg = dict(self._accounts_cfg)
            candidate_cfg["codexAccounts"] = new_accounts
            candidate_cfg["codexActiveAccountId"] = new_active_id
            candidate_cfg["codexSwitches"] = new_switches
            if not self._save_accounts_cfg(candidate_cfg):
                return {"ok": False, "error": "Codex hesabı silinirken diske kaydedilemedi"}

            self._accounts_cfg["codexAccounts"] = new_accounts
            self._accounts_cfg["codexActiveAccountId"] = new_active_id
            self._accounts_cfg["codexSwitches"] = new_switches
            self._invalidate_caches()
            return {
                "ok": True,
                "deletedAccountId": acc_id,
                "activeAccountId": new_active_id,
            }

    def reorder_codex_accounts(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/codex/accounts/reorder — Reorder Codex accounts atomically."""
        raw_ids = payload.get("accountIds")
        if not isinstance(raw_ids, list) or not raw_ids:
            return {
                "ok": False,
                "error": "Geçersiz istek: accountIds boş olmayan bir hesap kimliği listesi olmalıdır",
            }
        cleaned_ids: list[str] = []
        seen: set[str] = set()
        for item in raw_ids:
            if not isinstance(item, str) or not item.strip():
                return {
                    "ok": False,
                    "error": "Geçersiz hesap kimliği: tüm accountIds öğeleri boş olmayan metin olmalıdır",
                }
            if item in seen:
                return {
                    "ok": False,
                    "error": f"Tekrarlanan hesap kimliği gönderilemez: {item}",
                }
            seen.add(item)
            cleaned_ids.append(item)

        with self._lock:
            accounts = self._accounts_cfg.get("codexAccounts") or []
            acc_by_id: dict[str, dict[str, Any]] = {
                str(a["id"]): a for a in accounts if isinstance(a, dict) and a.get("id")
            }
            unknown = [aid for aid in cleaned_ids if aid not in acc_by_id]
            if unknown:
                return {"ok": False, "error": f"Bilinmeyen Codex hesap kimliği: {', '.join(unknown)}"}
            missing = [aid for aid in acc_by_id if aid not in seen]
            if missing:
                return {"ok": False, "error": f"Eksik Codex hesap kimliği: {', '.join(missing)}"}
            current_order = [str(a["id"]) for a in accounts if isinstance(a, dict) and a.get("id")]
            changed = cleaned_ids != current_order
            if changed:
                reordered = [acc_by_id[aid] for aid in cleaned_ids]
                candidate_cfg = dict(self._accounts_cfg)
                candidate_cfg["codexAccounts"] = reordered
                if not self._save_accounts_cfg(candidate_cfg):
                    return {"ok": False, "error": "Codex hesap sıralaması diske kaydedilemedi"}
                self._accounts_cfg["codexAccounts"] = reordered
                self._invalidate_caches()
            return {"ok": True, "accountIds": cleaned_ids, "changed": changed}

    def _claude_defaults(self, data: dict[str, Any], now: float) -> dict[str, Any]:
        accounts = []
        ids = set()
        raw = data.get("claudeAccounts")
        for item in raw if isinstance(raw, list) else []:
            if not isinstance(item, dict):
                continue
            aid = str(item.get("id") or "").strip()
            if aid and aid not in ids and len(accounts) < self.MAX_ACCOUNTS:
                ids.add(aid)
                account = _claude_account(dict(item, id=aid))
                plan = _CLAUDE_PLANS[account["plan"]]
                mult = plan["multiplier"]
                if mult and (item.get("limit5h"), item.get("limit7d")) == (5_000_000 * mult, 40_000_000 * mult):
                    account.update(limit5h=plan["defaultLimit5h"], limit7d=plan["defaultLimit7d"])
                accounts.append(account)
        profile = {}
        if not accounts or (len(accounts) == 1 and not accounts[0]["accountUuid"]
                            and not accounts[0]["organizationUuid"]):
            sources = _normalize_provider_sources(data.get("providerSources"))
            # Optional metadata must never cause the existing account file to fail loading.
            try:
                custom = sources["claude"]["customPath"]
                env = os.environ.get("CLAUDE_CONFIG_DIR", "").strip()
                path = self.claude_dir
                if custom and not _is_disallowed_custom_path(custom):
                    path = Path(custom).expanduser()
                elif not self._cli_claude_explicit and env and not _is_disallowed_custom_path(env):
                    path = Path(env).expanduser()
                profile = _claude_profile(_resolve_provider_candidate("claude", path))
            except (OSError, RuntimeError, ValueError):
                pass
        if not accounts:
            plan = "team" if profile.get("organizationType") == "claude_team" else "pro"
            accounts.append(_claude_account({"id": "claude-1", "name": "Claude 1", "plan": plan}))
            ids.add("claude-1")
        active = str(data.get("claudeActiveAccountId") or "")
        if active not in ids:
            active = accounts[0]["id"]
        raw = data.get("claudeSwitches")
        switches = [{"accountId": sw["accountId"], "at": _claude_number(sw.get("at"))}
                    for sw in (raw if isinstance(raw, list) else [])
                    if isinstance(sw, dict) and isinstance(sw.get("accountId"), str)]
        switches.sort(key=lambda sw: sw["at"])
        raw = data.get("claudeObservations")
        obs = []
        for o in raw if isinstance(raw, list) else []:
            if not isinstance(o, dict) or str(o.get("accountId")) not in ids:
                continue
            pct = _claude_number(o.get("remainingPct"), -1)
            if str(o.get("window")) in _CLAUDE_WINDOWS and 0 <= pct <= 100:
                obs.append(dict(o, remainingPct=pct, at=_claude_number(o.get("at")),
                                resetsAt=int(_claude_number(o.get("resetsAt")))))
        raw_del_owners = data.get("claudeDeletedOwners")
        deleted_owners = {}
        if isinstance(raw_del_owners, dict):
            for k, v in raw_del_owners.items():
                ks = str(k or "").strip().lower()
                vs = str(v or "").strip()
                if ks and vs:
                    deleted_owners[ks] = vs
        if profile and profile.get("accountUuid", "").lower() not in deleted_owners:
            for key in ("accountUuid", "organizationUuid"):
                value = profile.get(key, "").strip()
                if re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
                    accounts[0][key] = value
        return {"claudeAccounts": accounts, "claudeActiveAccountId": active,
                "claudeSwitches": switches or [{"accountId": active, "at": now}],
                "claudeObservations": obs[-200:],
                "claudeDeletedOwners": deleted_owners}

    def _claude_cfg_locked(self) -> tuple:
        # These collections are replaced, never modified in place.
        cfg = self._accounts_cfg
        return (cfg["claudeAccounts"], cfg["claudeActiveAccountId"],
                cfg["claudeSwitches"], cfg["claudeObservations"],
                cfg.get("claudeDeletedOwners") or {})

    def _commit_claude_locked(self, changes: dict[str, Any], **result) -> dict[str, Any]:
        candidate_cfg = {**self._accounts_cfg, **changes}
        if not self._save_accounts_cfg(candidate_cfg):
            return {"ok": False, "error": "Claude settings could not be saved"}
        self._accounts_cfg.update(changes)
        self._invalidate_caches()
        return {"ok": True, **result}

    @staticmethod
    def _claude_patch(account, payload):
        changes = dict(account)
        if "name" in payload:
            if not isinstance(payload["name"], str) or not payload["name"].strip():
                raise ValueError("Claude account name required")
            changes["name"] = payload["name"].strip()[:40]
        plan = str(payload.get("plan", account["plan"]))
        if plan not in _CLAUDE_PLANS:
            raise ValueError("Invalid Claude plan")
        if plan != account["plan"] and plan != "custom":
            for win in _CLAUDE_WINDOWS:
                changes["limit" + win] = _CLAUDE_PLANS[plan]["defaultLimit" + win]
        changes["plan"] = plan
        for key in ("limit5h", "limit7d", "warnThresholdPct"):
            if key in payload:
                value = _claude_number(payload[key], math.nan)
                if not math.isfinite(value) or (key != "warnThresholdPct" and
                                                (value < 1 or not value.is_integer())):
                    raise ValueError("Invalid " + key)
                changes[key] = value
        for key in ("accountUuid", "organizationUuid"):
            if key in payload:
                value = payload[key]
                if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{0,128}", value.strip()):
                    raise ValueError("Invalid " + key)
                changes[key] = value.strip()
        if payload.get("sharedMode") is not None:
            mode_error = _shared_mode_error(payload["sharedMode"])
            if mode_error:
                raise ValueError(mode_error)
            changes["sharedMode"] = payload["sharedMode"]
        return _claude_account(changes)

    def _edit_claude_account(self, payload, *, add=False):
        with self._lock:
            accounts, _, switches, _, deleted_owners = self._claude_cfg_locked()
            by_id = {a["id"]: a for a in accounts}
            if add:
                if len(accounts) >= self.MAX_ACCOUNTS:
                    return {"ok": False, "error": "Maximum 16 Claude accounts"}
                used = set(by_id) | {s["accountId"] for s in switches} | set(deleted_owners.values())
                n = 1
                while f"claude-{n}" in used:
                    n += 1
                aid = f"claude-{n}"
                current = _claude_account({"id": aid, "name": f"Claude {n}", "plan": payload.get("plan")})
            else:
                aid = str(payload.get("accountId") or payload.get("id") or "")
                if aid not in by_id:
                    return {"ok": False, "error": "Claude account not found"}
                current = by_id[aid]
            try:
                account = self._claude_patch(current, payload)
            except ValueError as exc:
                return {"ok": False, "error": str(exc)}
            owner = account["accountUuid"].lower()
            if owner and any(a["accountUuid"].lower() == owner and a["id"] != aid for a in accounts):
                return {"ok": False, "error": "Claude owner already assigned"}
            by_id[aid] = account
            changes: dict[str, Any] = {"claudeAccounts": list(by_id.values())}
            if owner and owner in deleted_owners:
                new_del = dict(deleted_owners)
                new_del.pop(owner, None)
                changes["claudeDeletedOwners"] = new_del
            return self._commit_claude_locked(changes,
                                              account=dict(account), accountId=aid, name=account["name"])

    def add_claude_account(self, payload):
        return self._edit_claude_account(payload, add=True)

    def rename_claude_account(self, payload):
        return self._edit_claude_account(payload)

    def update_claude_limits(self, payload):
        return self._edit_claude_account(payload)

    def delete_claude_account(self, payload):
        aid = str(payload.get("accountId") or payload.get("id") or "")
        with self._lock:
            accounts, active, switches, obs, deleted_owners = self._claude_cfg_locked()
            target = next((a for a in accounts if a["id"] == aid), None)
            remaining = [a for a in accounts if a["id"] != aid]
            if target is None or not remaining:
                return {"ok": False, "error": "Unknown or last Claude account"}
            # Retain historical switches and deleted owner UUID tombstones so deleted
            # accounts' usage cannot migrate to surviving profiles.
            new_del_owners = dict(deleted_owners)
            owner_uuid = str(target.get("accountUuid") or "").strip().lower()
            if owner_uuid:
                new_del_owners[owner_uuid] = aid
            if active == aid:
                active = remaining[0]["id"]
                switches = [*switches, {"at": time.time(), "accountId": active}]
            return self._commit_claude_locked({
                "claudeAccounts": remaining, "claudeActiveAccountId": active,
                "claudeSwitches": switches, "claudeObservations": [o for o in obs if o["accountId"] != aid],
                "claudeDeletedOwners": new_del_owners,
            }, activeAccountId=active, deletedId=aid)

    def activate_claude_account(self, payload):
        aid = str(payload.get("accountId") or payload.get("id") or "")
        with self._lock:
            accounts, active, switches, _, _ = self._claude_cfg_locked()
            if not any(a["id"] == aid for a in accounts):
                return {"ok": False, "error": "Claude account not found"}
            if aid == active:
                return {"ok": True, "activeAccountId": active}
            return self._commit_claude_locked({
                "claudeActiveAccountId": aid,
                "claudeSwitches": [*switches, {"at": time.time(), "accountId": aid}],
            }, activeAccountId=aid)

    def reorder_claude_accounts(self, payload):
        ids = payload.get("accountIds")
        with self._lock:
            accounts = self._accounts_cfg["claudeAccounts"]
            by_id = {a["id"]: a for a in accounts}
            if (not isinstance(ids, list) or not all(isinstance(i, str) for i in ids)
                    or len(ids) != len(accounts) or set(ids) != set(by_id)):
                return {"ok": False, "error": "Expected every Claude account ID exactly once"}
            return self._commit_claude_locked({"claudeAccounts": [by_id[i] for i in ids]},
                                              accountIds=ids, changed=ids != list(by_id))

    def observe_claude_quota(self, payload):
        now = time.time()
        self._ensure_providers_bound(now)
        with self._lock:
            accounts, active, switches, obs, deleted_owners = self._claude_cfg_locked()
            if payload.get("action") == "delete":
                oid = str(payload.get("id") or payload.get("observationId") or "")
                remaining = [o for o in obs if o.get("id") != oid]
                if not oid or len(remaining) == len(obs):
                    return {"ok": False, "error": "Claude observation not found"}
                snap_after = self._claude_monitor.get_snapshot(now, accounts, active, switches, remaining, deleted_owners)
                return self._commit_claude_locked(
                    {"claudeObservations": remaining},
                    deletedId=oid,
                    olsEstimate=snap_after["olsEstimate"],
                )
            aid = str(payload.get("accountId") or active)
            win = str(payload.get("window") or "")
            is_reset = bool(payload.get("isReset"))
            pct = _claude_number(payload.get("remainingPct", 100.0 if is_reset else None), -1)
            reset = _claude_number(payload.get("resetsAt") or 0, -1)
            if "resetInMinutes" in payload and payload["resetInMinutes"] not in (None, ""):
                minutes = _claude_number(payload["resetInMinutes"], -1)
                if minutes <= 0 or not _epoch_to_iso(now + minutes * 60):
                    return {"ok": False, "error": "Invalid Claude resetInMinutes"}
                if not reset:
                    reset = now + minutes * 60
            acc_obj = next((a for a in accounts if a["id"] == aid), None)
            if (win not in _CLAUDE_WINDOWS or acc_obj is None
                    or not 0 <= pct <= 100 or reset < 0 or (reset and not _epoch_to_iso(reset))):
                return {"ok": False, "error": "Invalid Claude account, window, remainingPct or resetsAt"}
            snap = self._claude_monitor.get_snapshot(now, accounts, active, switches, obs, deleted_owners)
            account = next(a for a in snap["accounts"] if a["id"] == aid)
            mult = _claude_plan_multiplier(acc_obj, win)
            item = {
                "id": "cl-" + os.urandom(12).hex(),
                "accountId": aid,
                "plan": acc_obj["plan"],
                "planMultiplier": mult,
                "window": win,
                "remainingPct": pct,
                "resetsAt": int(reset),
                "isReset": is_reset,
                "at": now,
                "note": str(payload.get("note") or "")[:500],
                "tokensAtObs": 0 if is_reset else account["tokens" + win],
                "weightedTokensAtObs": 0 if is_reset else account["weightedTokens" + win],
                "costUsdAtObs": 0.0 if is_reset else account["costUsd" + win],
            }
            new_obs = [*obs, item][-200:]
            snap_after = self._claude_monitor.get_snapshot(now, accounts, active, switches, new_obs, deleted_owners)
            return self._commit_claude_locked(
                {"claudeObservations": new_obs},
                observation=dict(item),
                id=item["id"],
                olsEstimate=snap_after["olsEstimate"],
            )

    def calibrate_claude_quota(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/claude/calibrate — atomically record 5h and/or 7d Claude quota observations."""
        now = time.time()
        self._ensure_providers_bound(now)
        with self._lock:
            accounts, active, switches, obs, deleted_owners = self._claude_cfg_locked()
            aid = str(payload.get("accountId") or payload.get("id") or active).strip()
            acc_obj = next((a for a in accounts if a["id"] == aid), None)
            if acc_obj is None:
                return {"ok": False, "error": "Claude account not found"}

            note = str(payload.get("note") or "")[:500]
            entries: list[tuple[str, float, int]] = []
            for win, pct_keys, min_key, at_key in (
                ("5h", ("remaining5hPct", "remainPct5h"), "resetIn5hMin", "resetsAt5h"),
                ("7d", ("remaining7dPct", "remainPct7d"), "resetIn7dMin", "resetsAt7d"),
            ):
                raw_pct = None
                for pk in pct_keys:
                    if pk in payload and payload[pk] not in (None, ""):
                        raw_pct = payload[pk]
                        break
                if raw_pct is None:
                    continue
                pct = _claude_number(raw_pct, -1.0)
                if not 0.0 <= pct <= 100.0:
                    return {"ok": False, "error": f"Invalid Claude remaining{win}Pct"}
                reset_at = 0.0
                if at_key in payload and payload[at_key] not in (None, ""):
                    reset_at = _claude_number(payload[at_key], -1.0)
                    if reset_at < 0.0 or (reset_at and not _epoch_to_iso(reset_at)):
                        return {"ok": False, "error": f"Invalid Claude {at_key}"}
                if min_key in payload and payload[min_key] not in (None, ""):
                    minutes = _claude_number(payload[min_key], -1.0)
                    if minutes <= 0.0 or not _epoch_to_iso(now + minutes * 60.0):
                        return {"ok": False, "error": f"Invalid Claude {min_key}"}
                    if not reset_at:
                        reset_at = now + minutes * 60.0
                entries.append((win, round(pct, 1), int(reset_at)))

            if not entries:
                return {"ok": False, "error": "remaining5hPct or remaining7dPct required"}

            snap = self._claude_monitor.get_snapshot(now, accounts, active, switches, obs, deleted_owners)
            account = next(a for a in snap["accounts"] if a["id"] == aid)
            created: list[dict[str, Any]] = []
            updated_wins: list[str] = []
            for idx, (win, pct, reset_at) in enumerate(entries):
                item = {
                    "id": "cl-" + os.urandom(12).hex(),
                    "accountId": aid,
                    "plan": acc_obj["plan"],
                    "planMultiplier": _claude_plan_multiplier(acc_obj, win),
                    "window": win,
                    "remainingPct": pct,
                    "resetsAt": reset_at,
                    "isReset": False,
                    "at": now + idx * 0.001,
                    "note": note,
                    "tokensAtObs": account["tokens" + win],
                    "weightedTokensAtObs": account["weightedTokens" + win],
                    "costUsdAtObs": account["costUsd" + win],
                }
                created.append(item)
                updated_wins.append(win)

            new_obs = [*obs, *created][-200:]
            snap_after = self._claude_monitor.get_snapshot(now, accounts, active, switches, new_obs, deleted_owners)
            return self._commit_claude_locked(
                {"claudeObservations": new_obs},
                accountId=aid,
                updated=updated_wins,
                observations=[dict(x) for x in created],
                olsEstimate=snap_after["olsEstimate"],
            )

    def reset_claude_quota(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/claude/reset-quota — record a clean 100% reset observation for 5h, 7d, or both."""
        now = time.time()
        self._ensure_providers_bound(now)
        with self._lock:
            accounts, active, switches, obs, deleted_owners = self._claude_cfg_locked()
            aid = str(payload.get("accountId") or payload.get("id") or active).strip()
            acc_obj = next((a for a in accounts if a["id"] == aid), None)
            if acc_obj is None:
                return {"ok": False, "error": "Claude account not found"}
            win_req = str(payload.get("window") or "").strip().lower()
            if win_req not in ("5h", "7d", "both"):
                return {"ok": False, "error": "window must be 5h, 7d, or both"}
            targets = ["5h", "7d"] if win_req == "both" else [win_req]
            note = str(payload.get("note") or "")[:500]
            created: list[dict[str, Any]] = []
            for idx, win in enumerate(targets):
                item = {
                    "id": "cl-reset-" + os.urandom(10).hex(),
                    "accountId": aid,
                    "plan": acc_obj["plan"],
                    "planMultiplier": _claude_plan_multiplier(acc_obj, win),
                    "window": win,
                    "remainingPct": 100.0,
                    "resetsAt": 0,
                    "isReset": True,
                    "at": now + idx * 0.001,
                    "note": note,
                    "tokensAtObs": 0,
                    "weightedTokensAtObs": 0,
                    "costUsdAtObs": 0.0,
                }
                created.append(item)
            new_obs = [*obs, *created][-200:]
            snap_after = self._claude_monitor.get_snapshot(now, accounts, active, switches, new_obs, deleted_owners)
            return self._commit_claude_locked(
                {"claudeObservations": new_obs},
                accountId=aid,
                reset=targets,
                observations=[dict(x) for x in created],
                olsEstimate=snap_after["olsEstimate"],
            )

    def apply_claude_learned_limits(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/claude/apply-learned — scale Pro 1x OLS base limits across non-custom Claude accounts."""
        now = time.time()
        self._ensure_providers_bound(now)
        with self._lock:
            accounts, active, switches, obs, deleted_owners = self._claude_cfg_locked()
            target_aid = str(payload.get("accountId") or payload.get("id") or "").strip()
            if target_aid and not any(a["id"] == target_aid for a in accounts):
                return {"ok": False, "error": "Claude account not found"}

            snap = self._claude_monitor.get_snapshot(now, accounts, active, switches, obs, deleted_owners)
            ols = snap["olsEstimate"]
            pro_5h = int(ols.get("proBase5h") or 0)
            pro_7d = int(ols.get("proBase7d") or 0)
            if not ols.get("canApply") or (pro_5h <= 0 and pro_7d <= 0):
                return {
                    "ok": False,
                    "error": "Insufficient observations to apply learned Claude limits",
                    "olsEstimate": ols,
                }

            updated_accounts: list[dict[str, Any]] = []
            applied: list[dict[str, Any]] = []
            for acc in accounts:
                acc_copy = dict(acc)
                if target_aid and acc_copy["id"] != target_aid:
                    updated_accounts.append(acc_copy)
                    continue
                plan_info = _CLAUDE_PLANS.get(str(acc_copy.get("plan") or "pro")) or _CLAUDE_PLANS["pro"]
                mult = plan_info.get("multiplier")
                if mult is None:
                    if target_aid:
                        return {
                            "ok": False,
                            "error": "Custom plan accounts keep manual limits",
                            "olsEstimate": ols,
                        }
                    updated_accounts.append(acc_copy)
                    continue
                mult_f = float(mult)
                if pro_5h > 0:
                    acc_copy["limit5h"] = max(100_000, min(5_000_000_000, int(round(pro_5h * mult_f))))
                if pro_7d > 0:
                    acc_copy["limit7d"] = max(100_000, min(5_000_000_000, int(round(pro_7d * mult_f))))
                applied.append({
                    "accountId": acc_copy["id"],
                    "plan": acc_copy["plan"],
                    "multiplier": mult_f,
                    "limit5h": acc_copy["limit5h"],
                    "limit7d": acc_copy["limit7d"],
                })
                updated_accounts.append(acc_copy)

            if not applied:
                return {
                    "ok": False,
                    "error": "No plan-scaled Claude accounts to update",
                    "olsEstimate": ols,
                }

            return self._commit_claude_locked(
                {"claudeAccounts": updated_accounts},
                applied=applied,
                proBase5h=pro_5h,
                proBase7d=pro_7d,
                olsEstimate=ols,
            )

    def get_claude_conversation_detail(self, conv_id: str) -> dict[str, Any] | None:
        now = time.time()
        self._ensure_providers_bound(now)
        with self._lock:
            accounts, active, switches, _, deleted_owners = self._claude_cfg_locked()
        return self._claude_monitor.get_conversation_detail(conv_id, now, active, switches, accounts, deleted_owners)

    # ── 3-Layer Provider Discovery + Visibility + Custom Folder Settings ──────
    def _resolve_single_provider_raw(self, pid: str, custom_path: str) -> dict[str, Any]:
        """Resolve active path, detection source, binary presence, and disk stats for one provider."""
        if pid == "antigravity":
            default_path = DEFAULT_BRAIN_DIR
            cli_explicit = self._cli_brain_explicit
            cli_dir = self._cli_brain_dir
            env_vars: tuple[tuple[str, bool], ...] = (
                ("ANTIGRAVITY_BRAIN_DIR", False),
                ("ANTIGRAVITY_DATA_DIR", False),
                ("GEMINI_CONFIG_DIR", True),
            )
            bin_name = "agy"
        elif pid == "codex":
            default_path = DEFAULT_CODEX_DIR
            cli_explicit = self._cli_codex_explicit
            cli_dir = self._cli_codex_dir
            env_vars = (("CODEX_HOME", False),)
            bin_name = "codex"
        else:
            default_path = DEFAULT_CLAUDE_DIR
            cli_explicit = self._cli_claude_explicit
            cli_dir = self._cli_claude_dir
            env_vars = (
                ("CLAUDE_CONFIG_DIR", False),
                ("XDG_CONFIG_HOME", True),
            )
            bin_name = "claude"

        binary_found = bool(shutil.which(bin_name))
        active_path = default_path
        detection_source = "none"
        has_data = False
        sessions_count = 0

        # Layer 1: Persisted customPath
        cp = str(custom_path or "").strip()
        if cp and not _is_disallowed_custom_path(cp):
            resolved = _resolve_provider_candidate(pid, Path(cp).expanduser())
            active_path = resolved
            detection_source = "custom"
            has_data, sessions_count = _provider_dir_has_data(pid, resolved)
            try:
                is_dir_ok = resolved.is_dir()
            except OSError:
                is_dir_ok = False
            return {
                "id": pid,
                "activePath": active_path,
                "defaultPath": default_path,
                "detectionSource": detection_source,
                "binaryFound": binary_found,
                "hasData": has_data or is_dir_ok,
                "isDir": is_dir_ok,
                "sessionsCount": sessions_count,
            }

        # Layer 2: Explicit CLI flag
        if cli_explicit:
            resolved = _resolve_provider_candidate(pid, cli_dir.expanduser())
            active_path = resolved
            detection_source = "cli"
            has_data, sessions_count = _provider_dir_has_data(pid, resolved)
            try:
                is_dir_ok = resolved.is_dir()
            except OSError:
                is_dir_ok = False
            return {
                "id": pid,
                "activePath": active_path,
                "defaultPath": default_path,
                "detectionSource": detection_source,
                "binaryFound": binary_found,
                "hasData": has_data,
                "isDir": is_dir_ok,
                "sessionsCount": sessions_count,
            }

        # Layer 3: Official Environment Variables
        env_matched = False
        for env_key, require_existing in env_vars:
            raw_env = os.environ.get(env_key, "").strip()
            if not raw_env or _is_disallowed_unc_path(raw_env):
                continue
            cand_raw = Path(raw_env).expanduser()
            resolved = _resolve_provider_candidate(pid, cand_raw)
            if require_existing:
                try:
                    if not resolved.is_dir():
                        continue
                except OSError:
                    continue
                if env_key == "XDG_CONFIG_HOME" and resolved == cand_raw:
                    # Generic XDG_CONFIG_HOME without claude/ subdir is not a Claude dir
                    continue
                if env_key == "GEMINI_CONFIG_DIR" and resolved == cand_raw:
                    # Generic GEMINI_CONFIG_DIR without antigravity/brain or brain subdir
                    continue
            active_path = resolved
            detection_source = "env"
            has_data, sessions_count = _provider_dir_has_data(pid, resolved)
            env_matched = True
            break

        if not env_matched:
            # Layer 4a: Standard home location
            has_data, sessions_count = _provider_dir_has_data(pid, default_path)
            if has_data:
                active_path = default_path
                detection_source = "default"
            else:
                # Layer 4b: Alternate OS / shallow fixed drive / safe WSL
                alt = _find_alt_provider_dir(pid)
                if alt is not None:
                    active_path, detection_source, sessions_count = alt
                    has_data = True
                else:
                    active_path = default_path
                    if binary_found:
                        detection_source = "binary"
                    else:
                        try:
                            detection_source = "default" if default_path.is_dir() else "none"
                        except OSError:
                            detection_source = "none"

        try:
            is_dir_ok = active_path.is_dir()
        except OSError:
            is_dir_ok = False

        return {
            "id": pid,
            "activePath": active_path,
            "defaultPath": default_path,
            "detectionSource": detection_source,
            "binaryFound": binary_found,
            "hasData": has_data,
            "isDir": is_dir_ok,
            "sessionsCount": sessions_count,
        }

    def _probe_providers_raw(
        self,
        now: float,
        sources: dict[str, dict[str, str]],
        force: bool = False,
    ) -> dict[str, dict[str, Any]]:
        """Cached (~10s TTL) raw provider discovery across all 3 providers."""
        sources = _normalize_provider_sources(sources)
        key = tuple((pid, row["customPath"], row["visibility"]) for pid, row in sorted(sources.items()))
        with self._lock:
            revision = self._source_revision
            cached = self._discovery_raw_cache
            if (not force and cached and cached[1:3] == (revision, key)
                    and 0 <= now - cached[0] < PROVIDER_DISCOVERY_TTL):
                return cached[3]
        raw_map: dict[str, dict[str, Any]] = {}
        for pid in VALID_PROVIDERS:
            cp = str((sources.get(pid) or {}).get("customPath") or "")
            raw_map[pid] = self._resolve_single_provider_raw(pid, cp)
        with self._lock:
            if revision == self._source_revision and sources == _normalize_provider_sources(
                    self._accounts_cfg.get("providerSources")):
                self._discovery_raw_cache = (now, revision, key, raw_map)
        return raw_map

    def _rebind_provider_dirs_locked(self, raw_map: dict[str, dict[str, Any]]) -> bool:
        """Dynamically re-bind engine directories if resolved active paths changed."""
        rebound = False
        ag_path = raw_map["antigravity"]["activePath"]
        if isinstance(ag_path, Path) and ag_path != self.brain_dir:
            self.brain_dir = ag_path
            self._codex_monitor.set_brain_dir(ag_path)
            self._transcripts.clear()
            self._disk_entries = []
            self._recent_disk_ids = []
            self._last_dir_scan = 0.0
            self._all_loaded = False
            rebound = True

        cdx_path = raw_map["codex"]["activePath"]
        if isinstance(cdx_path, Path) and (
            cdx_path != self.codex_dir or cdx_path != self._codex_monitor.sessions_dir
        ):
            self.codex_dir = cdx_path
            self._codex_monitor.set_sessions_dir(cdx_path)
            rebound = True

        cld_path = raw_map["claude"]["activePath"]
        if isinstance(cld_path, Path) and cld_path != self.claude_dir:
            self.claude_dir = cld_path
            self._claude_monitor.set_projects_dir(cld_path)
            rebound = True

        return rebound

    def _ensure_providers_bound(
        self,
        now: float,
        force: bool = False,
    ) -> dict[str, dict[str, Any]]:
        """Probe providers (cached 10s) and re-bind active directories if needed."""
        while True:
            with self._lock:
                revision = self._source_revision
                sources = _normalize_provider_sources(self._accounts_cfg.get("providerSources"))
            raw_map = self._probe_providers_raw(now, sources, force=force)
            with self._lock:
                if revision != self._source_revision:
                    force = False
                    now = time.time()
                    continue
                self._rebind_provider_dirs_locked(raw_map)
                return raw_map

    def _build_providers_payload_locked(
        self,
        now: float,
        raw_map: dict[str, dict[str, Any]] | None = None,
        codex_snap: dict[str, Any] | None = None,
        claude_snap: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Compute effective provider visibility, tab projection, and singleProviderMode."""
        sources = _normalize_provider_sources(self._accounts_cfg.get("providerSources"))
        if raw_map is None:
            raw_map = self._probe_providers_raw(now, sources, force=False)
            self._rebind_provider_dirs_locked(raw_map)

        if claude_snap is None:
            claude_snap = self._claude_monitor.get_snapshot(now, *self._claude_cfg_locked())
        if codex_snap is None:
            codex_snap = self._codex_monitor.get_snapshot(now, *self._get_codex_cfg_copy_locked())
        ag_sharing = self._detect_ag_external_usage()
        ag_accounts = []
        for a in self._accounts_cfg.get("accounts") or []:
            plan_info = self._get_plan_info(a)
            ag_accounts.append({
                **a, "plan": plan_info["id"], "planLabel": plan_info["label"], **ag_sharing[a["id"]],
            })
        codex_accounts = []
        for a in codex_snap.get("accounts") or []:
            plan_type = str(a.get("planType") or "").strip()
            codex_accounts.append({
                **a, "plan": plan_type.lower() or "codex", "planLabel": plan_type or "Codex",
            })
        account_summaries = {
            pid: [
                {
                    "id": a["id"],
                    "name": str(a.get("name") or a["id"]),
                    "plan": a["plan"],
                    "planLabel": a["planLabel"],
                    **_sharing_fields(a),
                }
                for a in provider_accounts
            ]
            for pid, provider_accounts in (
                ("antigravity", ag_accounts),
                ("codex", codex_accounts),
                ("claude", claude_snap.get("accounts") or []),
            )
        }
        items: dict[str, dict[str, Any]] = {}
        for pid in VALID_PROVIDERS:
            r = raw_map[pid]
            src = sources[pid]
            vis_mode = src["visibility"]
            custom_path = src["customPath"]
            det_src = str(r["detectionSource"])
            bin_found = bool(r["binaryFound"])
            is_dir_ok = bool(r["isDir"])
            has_data = bool(r["hasData"])
            sessions_cnt = int(r["sessionsCount"] or 0)

            if pid == "antigravity":
                detected = bool(
                    self._api_ok
                    or has_data
                    or (det_src == "custom" and is_dir_ok)
                    or bin_found
                )
            elif pid == "codex":
                if isinstance(codex_snap, dict):
                    cdx_sum = codex_snap.get("summary") or {}
                    if "totalSessions" in cdx_sum:
                        sessions_cnt = int(cdx_sum.get("totalSessions") or 0)
                detected = bool(
                    has_data
                    or (det_src == "custom" and is_dir_ok)
                    or bin_found
                )
            else:
                cl_summary = claude_snap.get("summary") or {}
                sessions_cnt = int(cl_summary.get("totalSessions", claude_snap.get("sessionsCount", 0)))
                detected = bool(
                    sessions_cnt or has_data
                    or (det_src == "custom" and is_dir_ok)
                    or bin_found
                )

            if vis_mode == "show":
                visible = True
            elif vis_mode == "hide":
                visible = False
            else:
                visible = detected

            items[pid] = {
                "id": pid,
                "detected": detected,
                "visible": visible,
                "visibility": vis_mode,
                "activePath": str(r["activePath"]),
                "customPath": custom_path,
                "defaultPath": str(r["defaultPath"]),
                "detectionSource": det_src,
                "binaryFound": bin_found,
                "sessionsCount": sessions_cnt,
                "accounts": account_summaries[pid],
            }

            if pid == "claude":
                active = next((a for a in claude_snap.get("accounts", [])
                               if a.get("id") == claude_snap.get("activeAccountId")), {})
                quota = {k: active.get(k) for k in ("remaining5hPct", "remaining7dPct", "warnThresholdPct",
                                                     "belowThreshold", "quotaStatus", "quotaMode", "tokens5h", "tokens7d",
                                                     "weightedTokens5h", "weightedTokens7d", "costUsd5h", "costUsd7d",
                                                     "isCalibrated")}
                quota["activeAccountName"] = active.get("name", "")
                items[pid].update(sessionCount=sessions_cnt, activeCount=int(cl_summary.get("runningCount") or 0),
                                  quotaSummary=quota)

        # Safety guard: UI must never be blank if all 3 providers resolve to visible == False
        if not any(items[p]["visible"] for p in VALID_PROVIDERS):
            fallback = next((p for p in VALID_PROVIDERS if items[p]["detected"]), "antigravity")
            items[fallback]["visible"] = True

        tab_order = self._normalize_tab_order(self._accounts_cfg.get("tabOrder"))
        active_tab = self._normalize_active_tab(self._accounts_cfg.get("activeTab"))

        visible_providers = [
            p for p in tab_order if p in VALID_PROVIDERS and items[p]["visible"]
        ]
        if len(visible_providers) == 1:
            single_provider_mode = True
            primary_provider = visible_providers[0]
            visible_tabs = [primary_provider]
        else:
            single_provider_mode = False
            primary_provider = visible_providers[0] if visible_providers else "antigravity"
            visible_tabs = [
                t for t in tab_order if t == "overview" or t in visible_providers
            ]

        effective_active_tab = active_tab if active_tab in visible_tabs else visible_tabs[0]

        return {
            "visibleProviders": visible_providers,
            "visibleTabs": visible_tabs,
            "singleProviderMode": single_provider_mode,
            "primaryProvider": primary_provider,
            "effectiveActiveTab": effective_active_tab,
            "items": items,
        }

    @staticmethod
    def _account_sharing_map(providers_payload: dict[str, Any]) -> dict[str, dict[str, str]]:
        """{provider id: {account id: sharedMode}} from a providers payload."""
        return {
            pid: {a["id"]: a["sharedMode"] for a in providers_payload["items"][pid]["accounts"]}
            for pid in VALID_PROVIDERS
        }

    def get_provider_settings(self) -> dict[str, Any]:
        """GET /api/settings/providers — Return current provider discovery & source settings."""
        now = time.time()
        raw_map = self._ensure_providers_bound(now)
        with self._lock:
            sources = _normalize_provider_sources(self._accounts_cfg.get("providerSources"))
            providers_payload = self._build_providers_payload_locked(now, raw_map=raw_map)
        return {
            "ok": True,
            "providers": providers_payload,
            "providerSources": sources,
            "accountSharing": self._account_sharing_map(providers_payload),
        }

    def set_provider_settings(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/settings/providers — Validate & persist provider sources and account sharing atomically."""
        has_sharing = "accountSharing" in payload
        sharing_updates: dict[str, dict[str, str]] = {}
        if has_sharing:
            raw_sharing = payload["accountSharing"]
            if not isinstance(raw_sharing, dict):
                return {"ok": False, "error": "accountSharing must be an object"}
            for k, modes in raw_sharing.items():
                pid = str(k or "").strip().lower()
                if pid not in VALID_PROVIDERS:
                    return {"ok": False, "error": f"Invalid provider id in accountSharing: {k}"}
                if pid in sharing_updates:
                    return {"ok": False, "error": f"Duplicate sharing provider: {pid}"}
                sharing_updates[pid] = {}
                if not isinstance(modes, dict):
                    return {"ok": False, "error": f"accountSharing for {pid} must be an object"}
                for aid, mode in modes.items():
                    mode_error = _shared_mode_error(mode)
                    if mode_error:
                        return {"ok": False, "error": f"{mode_error} for {pid} account {aid}"}
                    sharing_updates.setdefault(pid, {})[aid] = mode

        updates: dict[str, dict[str, Any]] = {}
        if "providers" in payload:
            if not isinstance(payload["providers"], dict) or "provider" in payload:
                return {"ok": False, "error": "Expected a single providers object"}
            for k, v in payload["providers"].items():
                pid = str(k or "").strip().lower()
                if pid not in VALID_PROVIDERS:
                    return {"ok": False, "error": f"Invalid provider id: {k}"}
                if not isinstance(v, dict):
                    return {"ok": False, "error": f"Provider config for {pid} must be an object"}
                if pid in updates:
                    return {"ok": False, "error": f"Duplicate provider: {pid}"}
                updates[pid] = v
        elif "provider" in payload:
            pid = str(payload.get("provider") or "").strip().lower()
            if pid not in VALID_PROVIDERS:
                return {"ok": False, "error": f"Invalid provider id: {payload.get('provider')}"}
            single: dict[str, Any] = {}
            if "customPath" in payload:
                single["customPath"] = payload["customPath"]
            if "visibility" in payload:
                single["visibility"] = payload["visibility"]
            if single or not has_sharing:
                updates[pid] = single
        elif not has_sharing or payload.get("providers") is not None:
            return {"ok": False, "error": "providers object, provider field or accountSharing required"}

        if not updates and not sharing_updates:
            return {"ok": False, "error": "No provider updates provided"}

        # Validate all requested changes before acquiring lock or writing disk
        validated: dict[str, dict[str, str]] = {}
        for pid, patch in updates.items():
            clean_patch: dict[str, str] = {}
            if set(patch) - {"visibility", "customPath"}:
                return {"ok": False, "error": f"Unsupported provider setting for {pid}"}
            if "visibility" in patch:
                if not isinstance(patch["visibility"], str):
                    return {"ok": False, "error": f"visibility for {pid} must be a string"}
                vis = patch["visibility"].strip().lower()
                if vis not in VALID_PROVIDER_VISIBILITY:
                    return {
                        "ok": False,
                        "error": f"Invalid visibility '{vis}' for {pid} (expected auto|show|hide)",
                    }
                clean_patch["visibility"] = vis

            if "customPath" in patch:
                raw_cp = patch["customPath"]
                if isinstance(raw_cp, str):
                    cp = raw_cp.strip()
                else:
                    return {"ok": False, "error": f"customPath for {pid} must be a string"}

                if cp and _is_disallowed_custom_path(cp):
                    return {"ok": False, "error": f"Invalid local directory for {pid} (UNC, devices and links are not allowed)"}
                clean_patch["customPath"] = cp

            if not clean_patch:
                return {"ok": False, "error": f"No valid fields for provider {pid}"}
            validated[pid] = clean_patch

        now = time.time()
        with self._lock:
            cur_sources = _normalize_provider_sources(self._accounts_cfg.get("providerSources"))
            new_sources = {k: dict(v) for k, v in cur_sources.items()}
            sources_changed = False
            for pid, patch in validated.items():
                for fk, fv in patch.items():
                    if new_sources[pid].get(fk) != fv:
                        new_sources[pid][fk] = fv
                        sources_changed = True

            candidate_cfg = copy.deepcopy(self._accounts_cfg)
            if sources_changed:
                candidate_cfg["providerSources"] = new_sources
            sharing_changed: set[str] = set()
            for pid, modes in sharing_updates.items():
                cfg_key = {"antigravity": "accounts", "codex": "codexAccounts", "claude": "claudeAccounts"}[pid]
                new_accounts = candidate_cfg.get(cfg_key) or []
                by_id = {a["id"]: a for a in new_accounts}
                for aid, mode in modes.items():
                    if aid not in by_id:
                        return {"ok": False, "error": f"Unknown {pid} account id: {aid}"}
                    if _normalize_shared_mode(by_id[aid].get("sharedMode")) != mode:
                        by_id[aid]["sharedMode"] = mode
                        sharing_changed.add(pid)
                if pid in sharing_changed:
                    candidate_cfg[cfg_key] = new_accounts

            changed = sources_changed or bool(sharing_changed)
            if changed:
                if not self._commit_candidate(candidate_cfg, learn="antigravity" in sharing_changed):
                    return {"ok": False, "error": "Provider settings could not be saved"}
                if sources_changed:
                    self._source_revision += 1
                    self._discovery_raw_cache = None

        result = {"ok": True, "changed": changed, "providerSources": new_sources}
        try:
            result.update(self.get_provider_settings())
        except Exception as exc:
            if not changed:
                raise
            # Discovery is best-effort after the durable commit. Never invite a retry of the write.
            result["discoveryWarning"] = f"Provider refresh failed ({type(exc).__name__})"
        return result

    def get_codex_conversation_detail(self, conv_id: str) -> dict[str, Any] | None:
        now = time.time()
        with self._lock:
            _accs, active_id, switches = self._get_codex_cfg_copy_locked()
        return self._codex_monitor.get_conversation_detail(conv_id, now, active_id, switches)

    # ── OS Autostart (Windows Startup / macOS LaunchAgent / Linux XDG) ────────
    @staticmethod
    def _autostart_entry_path() -> Path | None:
        if sys.platform == "win32":
            appdata = os.environ.get("APPDATA")
            if not appdata:
                return None
            return (
                Path(appdata)
                / "Microsoft"
                / "Windows"
                / "Start Menu"
                / "Programs"
                / "Startup"
                / "Antigravity Live Monitor.lnk"
            )
        if sys.platform == "darwin":
            return Path.home() / "Library" / "LaunchAgents" / "com.antigravity.livemonitor.plist"
        if sys.platform.startswith("linux"):
            return Path.home() / ".config" / "autostart" / "antigravity-live-monitor.desktop"
        return None

    def _apply_os_autostart(self, enabled: bool) -> tuple[bool, str]:
        entry_path = self._autostart_entry_path()
        if entry_path is None:
            return False, f"Desteklenmeyen platform: {sys.platform}"
        if not enabled:
            try:
                if entry_path.exists():
                    entry_path.unlink()
                return True, ""
            except OSError as exc:
                return False, str(exc)

        server_py = str((APP_DIR / "server.py").resolve())
        launcher_pyw = (APP_DIR / "launch_app.pyw").resolve()
        port = int(getattr(self, "port", 8765) or 8765)
        try:
            entry_path.parent.mkdir(parents=True, exist_ok=True)
            if sys.platform == "win32":
                py_exe = Path(sys.executable)
                pyw = py_exe.with_name("pythonw.exe")
                if not pyw.is_file():
                    found = shutil.which("pythonw")
                    pyw = Path(found) if found else py_exe
                ico = APP_DIR / "assets" / "logo.ico"
                ico_loc = f"{ico.resolve()},0" if ico.is_file() else ",0"

                def _ps_quote(val: str) -> str:
                    return "'" + val.replace("'", "''") + "'"

                if launcher_pyw.is_file():
                    win_args = f'"{launcher_pyw}" --supervise'
                else:
                    win_args = f'"{server_py}" --port {port}'
                ps_script = (
                    "$ws = New-Object -ComObject WScript.Shell; "
                    f"$s = $ws.CreateShortcut({_ps_quote(str(entry_path))}); "
                    f"$s.TargetPath = {_ps_quote(str(pyw))}; "
                    # Login entry starts the self-healing supervisor (restarts server on crash/code change).
                    f"$s.Arguments = {_ps_quote(win_args)}; "
                    f"$s.WorkingDirectory = {_ps_quote(str(APP_DIR.resolve()))}; "
                    f"$s.IconLocation = {_ps_quote(ico_loc)}; "
                    "$s.WindowStyle = 7; "
                    "$s.Description = 'Token Monitor (Arka Plan Sunucusu)'; "
                    "$s.Save()"
                )
                creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                    capture_output=True,
                    text=True,
                    timeout=10,
                    creationflags=creation_flags,
                )
                if proc.returncode != 0:
                    return False, (proc.stderr or proc.stdout or "PowerShell shortcut error").strip()
                return True, ""

            if sys.platform == "darwin":
                plist = (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0">\n<dict>\n'
                    "  <key>Label</key><string>com.antigravity.livemonitor</string>\n"
                    "  <key>ProgramArguments</key>\n  <array>\n"
                    f"    <string>{_xml_escape(sys.executable)}</string>\n"
                    f"    <string>{_xml_escape(server_py)}</string>\n"
                    "    <string>--port</string>\n"
                    f"    <string>{port}</string>\n"
                    "  </array>\n"
                    f"  <key>WorkingDirectory</key><string>{_xml_escape(str(APP_DIR.resolve()))}</string>\n"
                    "  <key>RunAtLoad</key><true/>\n"
                    "</dict>\n</plist>\n"
                )
                entry_path.write_text(plist, encoding="utf-8")
                return True, ""

            if sys.platform.startswith("linux"):
                desktop = (
                    "[Desktop Entry]\n"
                    "Type=Application\n"
                    "Name=Token Monitor\n"
                    "Comment=Zero-Token Chat & Token Telemetry Server\n"
                    f'Exec="{sys.executable}" "{server_py}" --port {port}\n'
                    f"Path={APP_DIR.resolve()}\n"
                    "Terminal=false\n"
                    "X-GNOME-Autostart-enabled=true\n"
                )
                entry_path.write_text(desktop, encoding="utf-8")
                return True, ""

            return False, f"Desteklenmeyen platform: {sys.platform}"
        except Exception as exc:
            return False, str(exc)

    def get_autostart_status(self) -> dict[str, Any]:
        with self._lock:
            enabled = bool(self._accounts_cfg.get("autoStart", True))
        entry_path = self._autostart_entry_path()
        installed = bool(entry_path and entry_path.exists())
        return {
            "ok": True,
            "enabled": enabled,
            "installed": installed,
            "platform": sys.platform,
            "path": str(entry_path) if entry_path else "",
        }

    def set_autostart(self, enabled: bool) -> dict[str, Any]:
        flag = bool(enabled)
        ok, err = self._apply_os_autostart(flag)
        if not ok:
            st = self.get_autostart_status()
            st["ok"] = False
            st["error"] = err
            return st
        with self._lock:
            self._accounts_cfg["autoStart"] = flag
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
        return self.get_autostart_status()

    def sync_autostart_on_boot(self) -> None:
        """Ensure OS startup entry matches persisted autoStart preference (default True)."""
        with self._lock:
            enabled = bool(self._accounts_cfg.get("autoStart", True))
        entry_path = self._autostart_entry_path()
        if entry_path is None:
            return
        legacy = False
        if enabled and sys.platform == "win32" and entry_path.exists():
            try:  # migrate old entries that launched server.py directly (no supervisor)
                legacy = "launch_app.pyw".encode("utf-16-le") not in entry_path.read_bytes()
            except OSError:
                legacy = False
        if enabled and (legacy or not entry_path.exists()):
            self._apply_os_autostart(True)
        elif not enabled and entry_path.exists():
            self._apply_os_autostart(False)

    def _account_for_epoch(self, ep: float) -> str:
        switches = self._accounts_cfg.get("switches") or []
        if not switches:
            return self._accounts_cfg.get("activeAccountId", "acc-1")
        # Find latest switch <= ep
        chosen = switches[0]["accountId"]
        for sw in switches:
            if sw["at"] <= ep:
                chosen = sw["accountId"]
            else:
                break
        return chosen

    def switch_account(self, account_id: str) -> dict[str, Any]:
        with self._lock:
            valid_ids = {a["id"] for a in self._accounts_cfg["accounts"]}
            if account_id not in valid_ids:
                return {"error": "Account not found"}
            if self._accounts_cfg.get("activeAccountId") != account_id:
                candidate = copy.deepcopy(self._accounts_cfg)
                now = time.time()
                candidate["activeAccountId"] = account_id
                # A switch stamped before the clock was set back would hide this one.
                kept = [sw for sw in candidate.get("switches") or [] if sw["at"] <= now]
                candidate["switches"] = (kept + [{"accountId": account_id, "at": now}])[-MAX_SWITCH_HISTORY:]
                candidate.pop("lastSwitchFix", None)
                if not self._commit_candidate(candidate):
                    return {"ok": False, "error": "Account switch could not be saved"}
            return {"ok": True, "activeAccountId": account_id}

    # --- Correcting a switch that was recorded late, early or not at all ---

    @staticmethod
    def _switch_error(code: str, error: str, **extra: Any) -> dict[str, Any]:
        """code is stable, so the interface can show its own TR/EN text."""
        return {"ok": False, "code": code, "error": error, **extra}

    def _plan_switch_fix(self, payload: dict[str, Any], now: float) -> dict[str, Any]:
        """Validate a correction and describe its effect without changing anything. Called under the lock."""
        cfg = self._accounts_cfg
        aid = payload.get("accountId")
        if not isinstance(aid, str) or aid not in {a["id"] for a in cfg["accounts"]}:
            return self._switch_error("account", "Account not found")

        def epoch(value: Any) -> float | None:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            try:
                value = float(value)
            except OverflowError:
                return None
            return value if math.isfinite(value) else None

        start = epoch(payload.get("from"))
        end = epoch(payload.get("to")) if payload.get("to") is not None else None
        if start is None or (end is None and payload.get("to") is not None):
            return self._switch_error("time", "Invalid time")
        old = sorted(cfg.get("switches") or [], key=lambda sw: sw["at"])
        if not old:
            return self._switch_error("time", "No switch has been recorded yet")
        if start > now or (end is not None and end > now):
            return self._switch_error("future", "Time is in the future")
        if start <= old[0]["at"]:
            return self._switch_error("before-first", "Time is before the first recorded switch", first=old[0]["at"])
        if end is not None and end <= start:
            return self._switch_error("order", "End must be after start")
        if payload.get("rev") != _switch_rev(old):
            return self._switch_error("stale", "The recorded switches changed in the meantime")
        new, dropped = _assign_switch_interval(old, aid, start, end)
        if new[-1]["accountId"] not in {a["id"] for a in cfg["accounts"]}:
            return self._switch_error("account", "The account that would become active no longer exists")
        if len(new) > MAX_SWITCH_HISTORY:
            return self._switch_error("limit", "Switch history is full")
        # Every moment whose owner changes lies between two consecutive boundaries.
        edges = sorted({sw["at"] for sw in old} | {sw["at"] for sw in new})
        spans = [(t, nxt, _owner_at(old, t), _owner_at(new, t)) for t, nxt in zip(edges, edges[1:] + [math.inf])]
        spans = [span for span in spans if span[2] != span[3]]
        if not spans:
            return self._switch_error("unchanged", "Nothing would change")
        times = [turn[0] for turn in self._load_non_claude_turns()]
        moved: dict[tuple[str, str], int] = {}
        for lo, hi, was, becomes in spans:
            moved[was, becomes] = moved.get((was, becomes), 0) + bisect_left(times, hi) - bisect_left(times, lo)
        # A reset pressed together with a late switch belongs to the moment the account really changed.
        gained = [(lo, hi) for lo, hi, _, becomes in spans if becomes == aid]
        own = [o for o in cfg.get("observations") or [] if o.get("accountId") == aid]
        resets = [
            {"id": o["id"], "at": o["at"], "to": gained[0][0], "window": o.get("window"),
             "late": any(abs(o["at"] - hi) <= SWITCH_RESET_GRACE for _, hi in gained)}
            for o in own if o.get("isReset") and any(lo < o["at"] <= hi + SWITCH_RESET_GRACE for lo, hi in gained)
        ]
        # An account that was also added late counts only from then on. Nothing is recorded for it before that.
        added = []
        account = next(a for a in cfg["accounts"] if a["id"] == aid)
        for win in ("5h", "7d"):
            at = float(account.get(f"reset{win}Epoch") or 0.0)
            if (
                gained and at > gained[0][0]
                and not any(sw["accountId"] == aid and sw["at"] < at for sw in old)
                and not any(o["at"] < at or (o.get("isReset") and o.get("window") == win and o["at"] - at < 1.0) for o in own)
            ):
                added.append({"accountId": aid, "window": win, "from": at, "to": gained[0][0]})
        readings = [
            o for o in cfg.get("observations") or []
            if not o.get("isReset") and any(lo <= o["at"] < hi and o.get("accountId") in (was, becomes)
                                            for lo, hi, was, becomes in spans)
        ]
        return {
            "ok": True, "accountId": aid, "from": start, "to": end, "since": spans[0][0], "switches": new,
            "activeAccountId": new[-1]["accountId"],
            "moved": [{"fromAccountId": was, "toAccountId": becomes, "turns": n}
                      for (was, becomes), n in moved.items()],
            "movedTurns": sum(moved.values()),
            "dropped": dropped,
            "resets": resets,
            "added": added,
            "readings": [{"id": o["id"], "at": o["at"], "accountId": o["accountId"], "window": o.get("window"),
                          "remainPct": o.get("remainPct")} for o in readings],
        }

    @staticmethod
    def _shift_snap(snap: dict[str, Any], old: list[_Turn], new: list[_Turn]) -> dict[str, Any]:
        """Stored totals plus what the corrected timeline adds or removes, per model family.

        Adding the difference keeps turns that the stored reading knew but the ledger lacks.
        """
        fields = ("inputTokens", "cacheReadTokens", "outputTokens", "turns")
        before: dict[str, Any] = {}
        after: dict[str, Any] = {}
        for by_fam, turns in ((before, old), (after, new)):
            for _, fam, inp, cache, out in turns:
                _add_family_turn(by_fam, fam, inp, cache, out)
        stored = snap.get("byFamily") or {}
        by_family: dict[str, Any] = {}
        for fam in sorted({*stored, *before, *after}):
            bucket = {
                f: max(0, (stored.get(fam) or {}).get(f, 0) + (after.get(fam) or {}).get(f, 0)
                       - (before.get(fam) or {}).get(f, 0))
                for f in fields
            }
            if any(bucket.values()):
                by_family[fam] = bucket
        total = {f: sum(b[f] for b in by_family.values()) for f in fields}
        return {
            **snap, **total, "byFamily": by_family,
            "totalTokens": total["inputTokens"] + total["cacheReadTokens"] + total["outputTokens"],
            "nonCacheTokens": total["inputTokens"] + total["outputTokens"],
        }

    def _retime_switches(
        self, switches: list[dict[str, Any]], since: float, resets: dict[tuple[str, str], tuple[float, float]],
        added: dict[tuple[str, str], tuple[float, float]], saved: dict[tuple[str, str], dict[str, Any]], record: Callable[[dict[Any, Any]], dict[str, Any] | None],
    ) -> bool:
        """Replace the timeline and everything that was derived from the old one. Called under the lock.

        Readings keep the tokens they were compared with, so a corrected timeline alone would leave them
        (and the limits learned from them) wrong. resets maps a reset reading to its (old, new) time,
        added maps an account window to the (old, new) time its account was added, and saved holds readings to put back unchanged. record builds lastSwitchFix from the replaced readings.
        """
        before = copy.copy(self)
        candidate = copy.deepcopy(self._accounts_cfg)
        after = copy.copy(self)
        after._accounts_cfg = candidate
        after._grouped_turns = None
        candidate["switches"] = copy.deepcopy(switches)
        candidate["activeAccountId"] = switches[-1]["accountId"]
        accounts = {a["id"]: a for a in candidate["accounts"]}
        observations = candidate.setdefault("observations", [])
        for (aid, win), (left_at, at) in added.items():
            field = f"reset{win}Epoch"
            if aid in accounts and abs(float(accounts[aid].get(field) or 0.0) - left_at) < 1.0:
                accounts[aid][field] = at
        shifted: dict[tuple[str, str], list[float]] = {}
        for obs in observations:
            shift = resets.get((obs["id"], obs["accountId"]))
            if shift is not None:
                obs["at"] = shift[1]
                shifted.setdefault((obs["accountId"], obs["window"]), []).append(shift[0])
        for (aid, win), left in shifted.items():
            if aid in accounts:
                # The newest reset counts. It may be one that was not moved, or one without a reading.
                field = f"reset{win}Epoch"
                current = float(accounts[aid].get(field) or 0.0)
                times = [o["at"] for o in observations
                         if o.get("isReset") and o["accountId"] == aid and o.get("window") == win]
                if not any(abs(current - at) < 1.0 for at in left):
                    times.append(current)
                accounts[aid][field] = max(times)
        if resets:
            observations.sort(key=lambda o: o["at"])

        old_turns, new_turns = before._turns_by_account(), after._turns_by_account()
        old_accounts = {a["id"]: a for a in before._accounts_cfg["accounts"]}
        replaced: dict[tuple[str, str], dict[str, Any]] = {}
        for obs in observations:
            key = (obs["id"], obs["accountId"])
            aid, win = obs["accountId"], obs.get("window")
            if obs.get("isReset") or aid not in accounts or win not in ("5h", "7d"):
                continue
            if key in saved:
                replaced[key], obs["snap"] = obs.get("snap") or {}, copy.deepcopy(saved[key])
                continue
            if obs["at"] < since:
                continue
            field = f"reset{win}Epoch"
            was = before._window_turns_at(old_turns, aid, win, obs["at"], float(old_accounts[aid].get(field) or 0.0))
            now_has = after._window_turns_at(new_turns, aid, win, obs["at"], float(accounts[aid].get(field) or 0.0))
            if was != now_has:
                snap = obs.get("snap") or {}
                if not snap.get("byFamily"):
                    # Readings from before per-model tracking get their model mix from the old timeline first.
                    mix = before._reconstruct_window_by_family(
                        aid, win, obs["at"], float(old_accounts[aid].get(field) or 0.0), snap)
                    snap = {**snap, "byFamily": mix or {"unknown": {
                        f: int(snap.get(f) or 0) for f in ("inputTokens", "cacheReadTokens", "outputTokens", "turns")}}}
                replaced[key], obs["snap"] = obs.get("snap") or {}, self._shift_snap(snap, was, now_has)
        learn = bool(replaced or resets)
        if learn:
            # The regular quota code has already expired some offsets. Anchor each window to its last reading again.
            for aid, acc in accounts.items():
                for win in ("5h", "7d"):
                    reset_ep = float(acc.get(f"reset{win}Epoch") or 0.0)
                    last = max((o["at"] for o in observations if o["accountId"] == aid and o.get("window") == win
                                and not o.get("isReset") and o["at"] >= reset_ep), default=None)
                    if last is not None:
                        acc[f"offset{win}At"] = last
        fix = record(replaced)
        if fix is None:
            candidate.pop("lastSwitchFix", None)
        else:
            candidate["lastSwitchFix"] = fix
        # Learning again without a changed reading would move limits that nobody touched.
        return self._commit_candidate(candidate, learn=learn)

    def correct_switch(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        POST /api/accounts/switch/correct
        {"accountId", "from", "to"?, "rev", "confirmDrops"?, "moveResets"?: [observation id, ...]}
        Records that accountId was in use from "from" (until "to"), as if the switch had been pressed on time.
        """
        move = payload.get("moveResets") or []
        if not isinstance(move, list) or not all(isinstance(i, str) for i in move):
            return self._switch_error("resets", "moveResets must be a list of observation ids")
        with self._lock:
            now = time.time()
            plan = self._plan_switch_fix(payload, now)
            if not plan["ok"]:
                return plan
            if plan["dropped"] and payload.get("confirmDrops") is not True:
                return self._switch_error("crosses", "Other recorded switches would be removed", dropped=plan["dropped"])
            offered = {r["id"]: r for r in plan["resets"]}
            if not set(move) <= offered.keys():
                return self._switch_error("resets", "A selected reset is not part of this correction")
            aid = plan["accountId"]
            resets = {(i, aid): (offered[i]["at"], offered[i]["to"]) for i in move}
            old = copy.deepcopy(self._accounts_cfg["switches"])
            known = {a["id"] for a in self._accounts_cfg["accounts"]}
            added = {(a["accountId"], a["window"]): (a["from"], a["to"]) for a in plan["added"]}
            since = plan["since"]
            involved = {sw["accountId"] for sw in old if sw["at"] >= since} | {_owner_at(old, since), aid}

            def record(replaced: dict[Any, Any]) -> dict[str, Any]:
                return {
                    "at": now, "since": since, "baseAt": plan["switches"][-1]["at"], "turns": plan["movedTurns"],
                    "accountIds": sorted(involved & known), "switches": old,
                    "resets": [{"id": i, "accountId": acc, "from": frm, "to": to}
                               for (i, acc), (frm, to) in resets.items()],
                    "added": plan["added"],
                    "snaps": [{"id": i, "accountId": acc, "snap": snap} for (i, acc), snap in replaced.items()],
                }

            if not self._retime_switches(plan["switches"], since, resets, added, {}, record):
                return self._switch_error("save", "Correction could not be saved")
            return self._switch_result(plan["movedTurns"])

    def _switch_result(self, turns: int) -> dict[str, Any]:
        switches = self._accounts_cfg["switches"]
        return {"ok": True, "activeAccountId": self._accounts_cfg["activeAccountId"], "rev": _switch_rev(switches),
                "baseAt": switches[-1]["at"], "movedTurns": turns, "canUndo": self._switch_fix_undoable() is not None}

    def _switch_fix_undoable(self) -> dict[str, Any] | None:
        """The last correction while it is still the newest change to the timeline and its accounts exist."""
        cfg = self._accounts_cfg
        fix, switches = cfg.get("lastSwitchFix"), cfg.get("switches") or []
        if not isinstance(fix, dict) or not switches or not fix.get("switches"):
            return None
        if switches[-1]["at"] != fix.get("baseAt"):
            return None
        if not set(fix.get("accountIds") or []) <= {a["id"] for a in cfg["accounts"]}:
            return None
        return fix

    def undo_switch_fix(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/switch/undo {"rev"} — Take back the last correction, keeping everything entered since."""
        with self._lock:
            if payload.get("rev") != _switch_rev(self._accounts_cfg.get("switches") or []):
                # Another tab may have made the correction that would be taken back now.
                return self._switch_error("stale", "The recorded switches changed in the meantime")
            fix = self._switch_fix_undoable()
            if fix is None:
                return self._switch_error("no-undo", "There is no correction to undo")
            resets = {(r["id"], r["accountId"]): (r["to"], r["from"]) for r in fix["resets"]}
            added = {(a["accountId"], a["window"]): (a["to"], a["from"]) for a in fix["added"]}
            saved = {(o["id"], o["accountId"]): o["snap"] for o in fix["snaps"]}
            if not self._retime_switches(fix["switches"], fix["since"], resets, added, saved, lambda _: None):
                return self._switch_error("save", "Undo could not be saved")
            return self._switch_result(fix["turns"])

    def _switch_summary(self) -> dict[str, Any]:
        """Snapshot block for the correction control. Holds no value that changes by itself."""
        switches = self._accounts_cfg.get("switches") or []
        fix = self._switch_fix_undoable()
        return {
            "accountId": self._accounts_cfg.get("activeAccountId"),
            "at": switches[-1]["at"] if switches else None,
            "accountCount": len(self._accounts_cfg["accounts"]),
            "canUndo": fix is not None,
            "fixedTurns": fix["turns"] if fix else 0,
        }

    def switch_context(self, before: float | None = None, short: bool = False) -> dict[str, Any]:
        """GET /api/accounts/switch/context — Moments at which work resumed after a pause, newest first."""
        with self._lock:
            now = time.time()
            limit = now if before is None else min(before, now)
            switches = self._accounts_cfg.get("switches") or []
            turns = self._load_non_claude_turns()
            first = switches[0]["at"] if switches else now
            starts: list[dict[str, Any]] = []
            more = False
            i = bisect_left(turns, (limit,)) - 1
            count = 0
            owners: list[str] = []
            while i >= 0 and turns[i][0] > first:
                count += 1
                owner = self._account_for_epoch(turns[i][0])
                if not owners or owners[0] != owner:
                    owners.insert(0, owner)
                gap = turns[i][0] - turns[i - 1][0] if i else None
                if gap is None or gap >= (SWITCH_SHORT_GAP if short else SWITCH_START_GAP):
                    if len(starts) == SWITCH_START_LIMIT:
                        more = True
                        break
                    starts.append({"at": turns[i][0], "gap": gap, "turns": count, "accountIds": owners})
                    count, owners = 0, []
                i -= 1
            return {
                "ok": True, "now": now, "first": first, "rev": _switch_rev(switches),
                "baseAt": switches[-1]["at"] if switches else None,
                "activeAccountId": self._accounts_cfg.get("activeAccountId"),
                "accounts": [{"id": a["id"], "name": a.get("name") or a["id"]} for a in self._accounts_cfg["accounts"]],
                "recent": switches[-12:], "starts": starts, "more": more,
                "canUndo": self._switch_fix_undoable() is not None,
            }

    def preview_switch_fix(self, payload: dict[str, Any]) -> dict[str, Any]:
        """GET /api/accounts/switch/preview — What a correction would do. Changes nothing."""
        with self._lock:
            plan = self._plan_switch_fix(payload, time.time())
            plan.pop("switches", None)
            return plan

    def update_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        error = self._account_patch_error(payload)
        if error:
            return {"ok": False, "error": error}
        with self._lock:
            candidate = copy.deepcopy(self._accounts_cfg)
            aid = payload.get("accountId")
            acc = next((a for a in candidate["accounts"] if a["id"] == aid), None)
            if acc is None:
                return {"ok": False, "error": "Account not found"}
            learn = False
            for key in ("name", "plan", "sharedMode"):
                if key in payload:
                    value = payload[key].strip()[:40]
                    if key != "name" and acc.get(key) != value:
                        learn = True
                    acc[key] = value
            limits = {k: int(payload[k]) for k in ("limit5h", "limit7d") if k in payload}
            acc.update(limits)
            manual = (aid, limits) if limits else None
            if not self._commit_candidate(candidate, learn=learn, manual=manual):
                return {"ok": False, "error": "Account could not be saved"}
            return {"ok": True, "accountId": aid, "plan": acc.get("plan", "pro"),
                    "sharedMode": _normalize_shared_mode(acc.get("sharedMode")),
                    "limit5h": acc["limit5h"], "limit7d": acc["limit7d"]}

    def add_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/add — Create a new account profile."""
        with self._lock:
            error = self._account_patch_error(payload, adding=True)
            if error:
                return {"ok": False, "error": error}
            candidate = copy.deepcopy(self._accounts_cfg)
            accounts = candidate.setdefault("accounts", [])
            if len(accounts) >= self.MAX_ACCOUNTS:
                return {"error": f"En fazla {self.MAX_ACCOUNTS} hesap eklenebilir"}

            plan_id = str(payload.get("plan") or "pro").strip()
            if plan_id not in PLAN_BY_ID:
                return {"error": f"Invalid plan: {plan_id}"}
            plan_info = PLAN_BY_ID[plan_id]

            # Avoid reusing IDs from existing accounts, switches, or observations
            used_ids = {str(a.get("id") or "") for a in accounts}
            for sw in self._accounts_cfg.get("switches") or []:
                used_ids.add(str(sw.get("accountId") or ""))
            for ob in self._accounts_cfg.get("observations") or []:
                used_ids.add(str(ob.get("accountId") or ""))
            # Undoing a correction can bring back switches of an account that was deleted.
            for sw in (self._accounts_cfg.get("lastSwitchFix") or {}).get("switches") or []:
                used_ids.add(sw["accountId"])

            next_num = 1
            while f"acc-{next_num}" in used_ids:
                next_num += 1
            new_id = f"acc-{next_num}"

            raw_name = str(payload.get("name") or "").strip()[:40]
            if not raw_name:
                existing_names = {str(a.get("name") or "").strip().lower() for a in accounts}
                name_num = len(accounts) + 1
                while f"hesap {name_num}" in existing_names:
                    name_num += 1
                raw_name = f"Hesap {name_num}"

            limits = {k: int(payload[k]) for k in ("limit5h", "limit7d") if k in payload}
            now = time.time()
            new_acc = {
                "id": new_id,
                "name": raw_name,
                "plan": plan_id,
                "limit5h": limits.get("limit5h", self.DEFAULT_LIMIT_5H),
                "limit7d": limits.get("limit7d", self.DEFAULT_LIMIT_7D),
                "reset5hEpoch": now,
                "reset7dEpoch": now,
                "offset5h": 0,
                "offset7d": 0,
                "offset5hAt": 0.0,
                "offset7dAt": 0.0,
                "sharedMode": _normalize_shared_mode(payload.get("sharedMode")),
            }
            accounts.append(new_acc)
            if not candidate.get("activeAccountId"):
                candidate["activeAccountId"] = new_id
                candidate.setdefault("switches", []).append({"accountId": new_id, "at": now})
            if not self._commit_candidate(candidate, learn=True, manual=(new_id, limits)):
                return {"ok": False, "error": "Account could not be saved"}
            return {"ok": True, "account": dict(new_acc)}

    def delete_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/delete — Remove an account profile (min 1 must remain)."""
        acc_id = str(payload.get("accountId") or "").strip()
        if not acc_id:
            return {"error": "accountId required"}
        with self._lock:
            candidate = copy.deepcopy(self._accounts_cfg)
            accounts = candidate.get("accounts") or []
            if len(accounts) <= self.MIN_ACCOUNTS:
                return {"error": "En az 1 hesap kalmalıdır"}
            idx = next((i for i, a in enumerate(accounts) if a.get("id") == acc_id), -1)
            if idx == -1:
                return {"error": "Account not found"}

            accounts.pop(idx)
            if acc_id in ((candidate.get("lastSwitchFix") or {}).get("accountIds") or []):
                # Undo would hand turns to an account that is gone (or to a new one that reuses its id).
                candidate.pop("lastSwitchFix")
            if candidate.get("activeAccountId") == acc_id:
                new_active_id = accounts[0]["id"]
                candidate["activeAccountId"] = new_active_id
                now = time.time()
                candidate["switches"] = [sw for sw in candidate.get("switches") or [] if sw["at"] <= now]
                candidate["switches"].append({"accountId": new_active_id, "at": now})
                if len(candidate["switches"]) > MAX_SWITCH_HISTORY:
                    candidate["switches"] = candidate["switches"][-MAX_SWITCH_HISTORY:]

            if not self._commit_candidate(candidate, learn=True):
                return {"ok": False, "error": "Account deletion could not be saved"}
            return {
                "ok": True,
                "deletedAccountId": acc_id,
                "activeAccountId": candidate.get("activeAccountId"),
            }

    def reorder_accounts(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/reorder — Reorder accounts atomically while preserving all fields."""
        raw_ids = payload.get("accountIds")
        if not isinstance(raw_ids, list) or not raw_ids:
            return {
                "ok": False,
                "error": "Geçersiz istek: accountIds boş olmayan bir hesap kimliği listesi olmalıdır",
            }
        cleaned_ids: list[str] = []
        seen: set[str] = set()
        for item in raw_ids:
            if not isinstance(item, str) or not item.strip():
                return {
                    "ok": False,
                    "error": "Geçersiz hesap kimliği: tüm accountIds öğeleri boş olmayan metin olmalıdır",
                }
            if item in seen:
                return {
                    "ok": False,
                    "error": f"Tekrarlanan hesap kimliği gönderilemez: {item}",
                }
            seen.add(item)
            cleaned_ids.append(item)

        with self._lock:
            accounts = self._accounts_cfg.get("accounts") or []
            acc_by_id: dict[str, dict[str, Any]] = {
                str(a["id"]): a for a in accounts if isinstance(a, dict) and a.get("id")
            }
            unknown = [aid for aid in cleaned_ids if aid not in acc_by_id]
            if unknown:
                return {
                    "ok": False,
                    "error": f"Bilinmeyen hesap kimliği: {', '.join(unknown)}",
                }
            missing = [aid for aid in acc_by_id if aid not in seen]
            if missing:
                return {
                    "ok": False,
                    "error": f"Eksik hesap kimliği: {', '.join(missing)}",
                }
            current_order = [str(a["id"]) for a in accounts if isinstance(a, dict) and a.get("id")]
            changed = cleaned_ids != current_order
            if changed:
                reordered = [acc_by_id[aid] for aid in cleaned_ids]
                candidate_cfg = dict(self._accounts_cfg)
                candidate_cfg["accounts"] = reordered
                if not self._save_accounts_cfg(candidate_cfg):
                    return {
                        "ok": False,
                        "error": "Hesap sıralaması diske kaydedilemedi",
                    }
                self._accounts_cfg["accounts"] = reordered
                self._invalidate_caches()
            return {
                "ok": True,
                "accountIds": cleaned_ids,
                "changed": changed,
            }

    def _get_weights(self) -> tuple[float, float, float]:
        w = self._accounts_cfg.get("weights") or {}
        try:
            w_in = 1.0
            w_cache = max(0.0, min(1.0, float(w.get("cache", self.PRIOR_W_CACHE))))
            w_out = max(1.0, min(15.0, float(w.get("output", self.PRIOR_W_OUT))))
            return w_in, w_cache, w_out
        except (TypeError, ValueError):
            return self.PRIOR_W_IN, self.PRIOR_W_CACHE, self.PRIOR_W_OUT

    def _weighted_tokens(
        self, inp: float, cache: float, out: float, weights: tuple[float, float, float] | None = None
    ) -> float:
        w_in, w_cache, w_out = weights if weights is not None else self._get_weights()
        return w_in * inp + w_cache * cache + w_out * out

    def _get_model_multipliers(self) -> dict[str, float]:
        raw = self._accounts_cfg.get("modelMultipliers")
        result: dict[str, float] = {}
        if isinstance(raw, dict):
            for fam, value in raw.items():
                if not isinstance(fam, str) or not fam or isinstance(value, bool):
                    continue
                try:
                    m = float(value)
                except (TypeError, ValueError, OverflowError):
                    continue
                if math.isfinite(m):
                    result[fam] = max(0.25, min(10.0, m))
        return result

    @staticmethod
    def _valid_by_family(by_family: Any) -> dict[str, dict[str, float]]:
        """Validate a snap['byFamily'] mapping; return {} if malformed so callers can fall back."""
        if not isinstance(by_family, dict) or not by_family:
            return {}
        cleaned: dict[str, dict[str, float]] = {}
        for fam, tokens in by_family.items():
            if not isinstance(fam, str) or not fam or not isinstance(tokens, dict):
                return {}
            entry: dict[str, float] = {}
            for field in ("inputTokens", "cacheReadTokens", "outputTokens"):
                if field not in tokens:
                    return {}
                raw = tokens[field]
                if isinstance(raw, bool):
                    return {}
                try:
                    val = float(raw)
                except (TypeError, ValueError, OverflowError):
                    return {}
                if not math.isfinite(val) or val < 0.0:
                    return {}
                entry[field] = val
            cleaned[fam] = entry
        return cleaned

    def _weighted_by_family(
        self, by_family: dict[str, Any] | None,
        weights: tuple[float, float, float] | None = None,
        model_multipliers: dict[str, float] | None = None,
    ) -> float:
        w_in, w_cache, w_out = weights if weights is not None else self._get_weights()
        if model_multipliers is None:
            model_multipliers = self._get_model_multipliers()
        if not isinstance(by_family, dict):
            return 0.0
        total = 0.0
        for fam, tokens in by_family.items():
            if not isinstance(fam, str) or not fam or not isinstance(tokens, dict):
                continue
            vals: list[float] = []
            valid = True
            for field in ("inputTokens", "cacheReadTokens", "outputTokens"):
                if field not in tokens:
                    valid = False
                    break
                raw = tokens[field]
                if isinstance(raw, bool):
                    valid = False
                    break
                try:
                    v = float(raw)
                except (TypeError, ValueError, OverflowError):
                    valid = False
                    break
                if not math.isfinite(v) or v < 0.0:
                    valid = False
                    break
                vals.append(v)
            if not valid:
                continue
            total += model_multipliers.get(fam, 1.0) * (
                w_in * vals[0] + w_cache * vals[1] + w_out * vals[2]
            )
        return total

    def _weighted_snapshot(
        self, snap: dict[str, Any], weights: tuple[float, float, float],
        model_multipliers: dict[str, float],
    ) -> int:
        by_fam = self._valid_by_family(snap.get("byFamily"))
        if by_fam:
            used = self._weighted_by_family(by_fam, weights, model_multipliers)
        else:
            used = self._weighted_tokens(
                int(snap.get("inputTokens", 0)), int(snap.get("cacheReadTokens", 0)),
                int(snap.get("outputTokens", 0)), weights,
            )
        return int(round(used))

    def _get_conversation_api(
        self, conv_id: str, max_age: float = 4.0
    ) -> dict[str, Any] | None:
        now = time.time()
        cached = self._conv_cache.get(conv_id)
        if cached and (now - cached[0]) < max_age:
            return cached[1]
        if now < self._api_retry_after:
            return cached[1] if cached else None
        resp = self._call_conversation_service(
            "GetConversation", {"conversationId": conv_id}
        )
        if resp and isinstance(resp, dict) and resp.get("id"):
            self._conv_cache[conv_id] = (now, resp)
            return resp
        return cached[1] if cached else None

    def _resolve_title_by_id(
        self, conv_id: str, known_titles: dict[str, str]
    ) -> str:
        if not conv_id:
            return ""
        if conv_id in known_titles and known_titles[conv_id]:
            return known_titles[conv_id]
        # Only call API GetConversation when API is healthy (avoids cold-start timeout storms)
        api_c = self._get_conversation_api(conv_id, max_age=60.0) if self._api_ok else None
        if api_c is None:
            cached = self._conv_cache.get(conv_id)
            if cached:
                api_c = cached[1]
        if api_c:
            ann = api_c.get("annotations") or {}
            st = api_c.get("state") or {}
            t = ann.get("title") or _clean_title(st.get("summary", ""), 72)
            if t:
                known_titles[conv_id] = t
                return t
        # Fallback to parent's transcript.jsonl inferred title
        t_state = self._get_or_update_transcript(conv_id)
        if t_state and t_state.inferred_title:
            known_titles[conv_id] = t_state.inferred_title
            return t_state.inferred_title
        return conv_id[:8]

    def _detect_ag_external_usage(self) -> dict[str, dict[str, Any]]:
        """Resolve the sharing state of every Antigravity account (caller holds self._lock).

        A synced % that drops without any local tokens in between means that the account was
        used outside this device. Returns {account id: _resolve_shared_account(...)}."""
        now = time.time()
        by_key: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for o in self._accounts_cfg.get("observations") or []:
            key = (str(o.get("accountId") or ""), str(o.get("window") or ""))
            by_key.setdefault(key, []).append(o)

        def token_counts(obs: dict[str, Any]) -> list[float]:
            snap = obs.get("snap") or {}
            return [float(snap.get(k) or 0.0) for k in ("inputTokens", "cacheReadTokens", "outputTokens")]

        result: dict[str, dict[str, Any]] = {}
        history: _AccountTurns | None = None
        for acc in self._accounts_cfg.get("accounts") or []:
            aid = acc["id"]
            events: set[float] = set()
            for win, max_span, reset_field, threshold in (
                ("5h", 5 * 3600.0, "reset5hEpoch", 2.0),
                ("7d", 7 * 86400.0, "reset7dEpoch", 1.5),
            ):
                samples = _corrected_observations(by_key.get((aid, win)) or [], "remainPct", now)
                reset_ep = float(acc.get(reset_field) or 0.0)
                fallback_mult = self._get_account_multiplier(acc, win)
                for a, b in zip(samples, samples[1:]):
                    if b.get("isReset") or a.get("remainPct") is None or b.get("remainPct") is None:
                        continue
                    t_a, t_b = float(a.get("at") or 0.0), float(b.get("at") or 0.0)
                    dt = t_b - t_a
                    # Ignore rapid re-entries (<60s), which are typically manual typo corrections
                    if t_b < now - 14 * 86400 or dt < 60.0 or dt > max_span or (reset_ep > 0.0 and t_a < reset_ep < t_b):
                        continue
                    mult_a = float(a.get("planMultiplier") or fallback_mult)
                    mult_b = float(b.get("planMultiplier") or fallback_mult)
                    if abs(mult_a - mult_b) > 1e-6:
                        continue
                    if float(a["remainPct"]) - float(b["remainPct"]) < threshold - 1e-9:
                        continue
                    if any(after > before for before, after in zip(token_counts(a), token_counts(b))):
                        continue
                    # Rolled-off turns can hide new ones in the snapshots, so check the interval too
                    if history is None:
                        history = self._turns_by_account()
                    times, rows = history.get(aid, ([], []))
                    interval = rows[bisect_right(times, t_a):bisect_right(times, t_b)]
                    if sum(inp + cache + out for _, _, inp, cache, out in interval) > 0:
                        continue
                    events.add(round(t_b, 3))
            result[aid] = _resolve_shared_account(
                acc.get("sharedMode"), bool(events), len(events),
                _epoch_to_iso(max(events, default=0.0)), "zero_token_drop" if events else "",
            )
        return result

    def _analyze_observations(
        self, ag_sharing: dict[str, dict[str, Any]] | None = None
    ) -> dict[str, Any]:
        """
        Automatic weighted quota optimizer (pure Python stdlib).

        Shared accounts are left out: local tokens explain only part of their quota.

        Learn token weights, relative family costs and Pro limits for both windows.
        Direct interval turns provide only the family mix, not the snapshot delta.

        Reset-aware: never forms a delta pair crossing a reset marker (isReset=True),
        an account's reset5hEpoch/reset7dEpoch, or a remaining % increase.
        Past pairs before a reset remain intact and keep contributing to learning.
        """
        obs_list = list(self._accounts_cfg.get("observations") or [])
        obs_list.sort(key=lambda x: float(x.get("at") or 0.0))
        if ag_sharing is None:
            ag_sharing = self._detect_ag_external_usage()
        excluded_ids = {aid for aid, info in ag_sharing.items() if info["sharedAccountEffective"]}

        accounts = self._accounts_cfg.get("accounts") or []
        acc_by_id = {a["id"]: a for a in accounts}
        acc_names = {a["id"]: a["name"] for a in accounts}

        included = set(acc_by_id) - excluded_ids
        # Extract reset-aware delta pairs for both 5h and 7d windows
        pairs_by_win: dict[str, list[_QuotaPair]] = {"5h": [], "7d": []}
        singles_by_win: dict[str, list[_QuotaPair]] = {"5h": [], "7d": []}
        history: _AccountTurns | None = None
        fam_vol: dict[str, float] = {}
        pair_count: dict[str, int] = {}

        for win, max_span, reset_field in (
            ("5h", 5 * 3600.0, "reset5hEpoch"),
            ("7d", 7 * 86400.0, "reset7dEpoch"),
        ):
            win_obs = [
                o for o in obs_list
                if o.get("window") == win and o.get("accountId") in included
            ]
            by_acc: dict[str, list[dict[str, Any]]] = {}
            for o in win_obs:
                by_acc.setdefault(str(o.get("accountId") or ""), []).append(o)

            for aid, acc_obs in by_acc.items():
                acc_obj = acc_by_id.get(aid)
                reset_ep = float((acc_obj or {}).get(reset_field) or 0.0)
                fallback_mult = self._get_account_multiplier(acc_obj, win)
                for i in range(1, len(acc_obs)):
                    a, b = acc_obs[i - 1], acc_obs[i]
                    # Never end a pair on a reset marker
                    if b.get("isReset"):
                        continue
                    t_a = float(a.get("at") or 0.0)
                    t_b = float(b.get("at") or 0.0)
                    dt = t_b - t_a
                    if dt <= 0 or dt > max_span:
                        continue
                    # Never cross the account's reset boundary
                    if reset_ep > 0.0 and t_a < reset_ep < t_b:
                        continue
                    mult_a = float(a.get("planMultiplier") or fallback_mult)
                    mult_b = float(b.get("planMultiplier") or fallback_mult)
                    if abs(mult_a - mult_b) > 1e-6:
                        continue
                    mult = max(0.05, mult_b)
                    pct_a = float(a.get("remainPct", 0.0))
                    pct_b = float(b.get("remainPct", 0.0))
                    # Never form a pair when remaining % increased (reset/roll-off)
                    if pct_b > pct_a:
                        continue
                    dpct = pct_a - pct_b
                    if dpct < 1.0:
                        continue
                    sa = a.get("snap") or {}
                    sb = b.get("snap") or {}
                    in_a, ca_a, out_a = (
                        float(sa.get("inputTokens") or 0.0),
                        float(sa.get("cacheReadTokens") or 0.0),
                        float(sa.get("outputTokens") or 0.0),
                    )
                    in_b, ca_b, out_b = (
                        float(sb.get("inputTokens") or 0.0),
                        float(sb.get("cacheReadTokens") or 0.0),
                        float(sb.get("outputTokens") or 0.0),
                    )
                    if (in_b + ca_b + out_b) <= (in_a + ca_a + out_a):
                        continue
                    d_in = max(0.0, in_b - in_a)
                    d_cache = max(0.0, ca_b - ca_a)
                    d_out = max(0.0, out_b - out_a)
                    if (d_in + d_cache + d_out) <= 0.0:
                        continue
                    if history is None:
                        history = self._turns_by_account()
                    times, rows = history.get(aid, ([], []))
                    # A rolling window may lose old turns between samples.
                    # Only the direct interval (a, b] identifies the new families.
                    totals: dict[str, tuple[int, int, int]] = {}
                    for j in range(bisect_right(times, t_a), bisect_right(times, t_b)):
                        _, fam, inp, cache, out = rows[j]
                        ti, tc, to = totals.get(fam, (0, 0, 0))
                        totals[fam] = (ti + inp, tc + cache, to + out)
                    fam_deltas = {}
                    for fam, (ti, tc, to) in totals.items():
                        di, dc, do = ti / mult, tc / mult, to / mult
                        volume = di + 0.1 * dc + 5.0 * do
                        if volume > 0:
                            fam_deltas[fam] = (di, dc, do)
                            fam_vol[fam] = fam_vol.get(fam, 0.0) + volume
                            pair_count[fam] = pair_count.get(fam, 0) + 1
                    pairs_by_win[win].append(
                        _QuotaPair(d_in / mult, d_cache / mult, d_out / mult, dpct, fam_deltas)
                    )

            # Single-point fallback samples (non-reset observations with 0 <= remainPct <= 98)
            for o in win_obs:
                if o.get("isReset"):
                    continue
                rem = float(o.get("remainPct", 100.0))
                if 0.0 <= rem <= 98.0:
                    s = o.get("snap") or {}
                    inp = float(s.get("inputTokens") or 0.0)
                    cac = float(s.get("cacheReadTokens") or 0.0)
                    out = float(s.get("outputTokens") or 0.0)
                    if (inp + cac + out) > 0.0:
                        aid_o = str(o.get("accountId") or "")
                        mult_o = max(
                            0.05,
                            float(
                                o.get("planMultiplier")
                                or self._get_account_multiplier(acc_by_id.get(aid_o), win)
                            ),
                        )
                        singles_by_win[win].append(
                            _QuotaPair(inp / mult_o, cac / mult_o, out / mult_o, 100.0 - rem, {})
                        )

        p5 = pairs_by_win["5h"]
        p7 = pairs_by_win["7d"]
        total_pairs = len(p5) + len(p7)

        anchor_family = max(fam_vol, key=fam_vol.get, default="")
        tot_vol = max(sum(fam_vol.values()), 1.0)
        active_fams = [
            f for f in sorted(fam_vol, key=fam_vol.get, reverse=True)
            if total_pairs >= 6 and f != anchor_family
            and pair_count[f] >= 2 and fam_vol[f] / tot_vol >= 0.005
        ]
        prior_c, prior_o = self.PRIOR_W_CACHE, self.PRIOR_W_OUT
        lam_c, lam_o, lam_m = 0.02, 0.02, 10.0

        def pair_u(p: _QuotaPair, wc: float, wo: float, fm: dict[str, float]) -> float:
            snap_u = p.inp + wc * p.cache + wo * p.out
            if not fm:
                return snap_u
            raw = num = 0.0
            for f, (di, dc, do) in p.fam_deltas.items():
                u = di + wc * dc + wo * do
                raw += u
                num += fm.get(f, 1.0) * u
            return snap_u * (num / raw) if raw > 0.0 else snap_u

        def _fit_alpha(
            pairs: list[_QuotaPair], wc: float, wo: float, fm: dict[str, float]
        ) -> float:
            num = den = 0.0
            for p in pairs:
                u = pair_u(p, wc, wo, fm)
                num += u * p.dpct
                den += u * u
            return num / den if den > 0.0 else 0.0

        # At the least-squares slope, SSE = sum(dpct²) - sum(u * dpct)² / sum(u²).
        # Evaluate each pair only once per trial, with separate slopes per window.
        windows = [(ps, sum(p.dpct ** 2 for p in ps)) for ps in (p5, p7) if ps]

        def _loss(wc: float, wo: float, log_f: list[float]) -> float:
            err = lam_c * (wc - prior_c) ** 2 + lam_o * ((wo - prior_o) / 5.0) ** 2
            fm = {}
            if log_f:
                err += lam_m * sum(lf * lf for lf in log_f)
                fm = {f: math.exp(lf) for f, lf in zip(active_fams, log_f)}
            for pairs, sum_sq in windows:
                num = den = 0.0
                for p in pairs:
                    u = pair_u(p, wc, wo, fm)
                    num += u * p.dpct
                    den += u * u
                err += sum_sq - num * num / den if den > 0.0 else sum_sq
            return err

        best_wc, best_wo = prior_c, prior_o
        log_f = [0.0] * len(active_fams)
        if total_pairs >= 2:
            # Empty multiplier map is exactly the all-zero log multiplier grid.
            grid_c = (0.0, 0.015, 0.027, 0.034, 0.05, 0.10, 0.15, 0.25, 0.40, 0.60, 0.80, 1.0)
            grid_o = (1.0, 2.0, 3.0, 4.0, 5.0, 6.5, 8.0, 10.0, 12.5, 15.0)
            best_loss = _loss(best_wc, best_wo, [])
            for gc in grid_c:
                for go in grid_o:
                    lv = _loss(gc, go, [])
                    if lv < best_loss:
                        best_loss = lv
                        best_wc, best_wo = gc, go

            weight_bounds = [(0.0, 1.0, 0.05), (1.0, 15.0, 0.8)]
            log_bounds = [(math.log(0.25), math.log(10.0), 0.15)] * len(active_fams)
            # With no learnable families this reduces to the v1 2D refinement.
            n_alt = 4 if active_fams else 1
            for _ in range(n_alt):
                if active_fams:
                    log_f = _nelder_mead(
                        lambda x: _loss(best_wc, best_wo, x), log_f, log_bounds, 100,
                    )
                best_wc, best_wo = _nelder_mead(
                    lambda x: _loss(x[0], x[1], log_f),
                    [best_wc, best_wo], weight_bounds, 80,
                )
            if 0 < len(active_fams) <= 6:
                best_wc, best_wo, *log_f = _nelder_mead(
                    lambda x: _loss(x[0], x[1], x[2:]),
                    [best_wc, best_wo] + log_f, weight_bounds + log_bounds, 200,
                )

        best_wc = round(best_wc, 3)
        best_wo = round(best_wo, 2)
        if active_fams:
            model_multipliers = {anchor_family: 1.0} if anchor_family else {}
            model_multipliers.update(
                (f, round(math.exp(lf), 2)) for f, lf in zip(active_fams, log_f)
            )
            if anchor_family == self.DEFAULT_ANCHOR_FAMILY:
                for fam, mult in self.DEFAULT_MODEL_MULTIPLIERS.items():
                    model_multipliers.setdefault(fam, mult)
        else:
            model_multipliers = dict(self.DEFAULT_MODEL_MULTIPLIERS)
            if not anchor_family:
                anchor_family = self.DEFAULT_ANCHOR_FAMILY

        def _estimate_limit(pairs: list[_QuotaPair], singles: list[_QuotaPair]) -> int:
            alpha = _fit_alpha(pairs or singles, best_wc, best_wo, model_multipliers if pairs else {})
            return max(100_000, int(round(100.0 / alpha))) if alpha > 0.0 else 0

        limit5h = _estimate_limit(p5, singles_by_win["5h"])
        limit7d = _estimate_limit(p7, singles_by_win["7d"])

        # Compute consistency score across overdetermined windows
        redundant_errs: list[float] = []
        for pairs, lim in ((p5, limit5h), (p7, limit7d)):
            if len(pairs) >= 2 and lim > 0:
                for p in pairs:
                    dp = p.dpct
                    u = pair_u(p, best_wc, best_wo, model_multipliers)
                    pred_dp = (u / lim) * 100.0
                    redundant_errs.append(abs(pred_dp - dp) / max(dp, 1.0))

        if redundant_errs:
            mre = sum(redundant_errs) / len(redundant_errs)
            consistency_pct = round(max(0.0, min(99.9, (1.0 - mre) * 100.0)), 1)
        elif total_pairs >= 2:
            consistency_pct = 60.0
        elif total_pairs == 1:
            consistency_pct = 55.0
        elif singles_by_win["5h"] or singles_by_win["7d"]:
            consistency_pct = 35.0
        else:
            consistency_pct = 0.0

        non_reset_obs = [o for o in obs_list if not o.get("isReset")]
        obs_count = sum(o.get("accountId") in included for o in non_reset_obs)

        recent_obs = []
        for o in reversed(non_reset_obs[-30:]):
            aid = str(o.get("accountId") or "")
            recent_obs.append(
                {
                    "id": o.get("id", ""),
                    "at": o.get("at", 0.0),
                    "accountId": aid,
                    "accountName": acc_names.get(aid, aid),
                    "window": o.get("window", "5h"),
                    "remainPct": o.get("remainPct", 0.0),
                    "snap": o.get("snap", {}),
                    "excludedFromOls": aid not in included,
                }
            )

        # Compact Turkish status line
        if obs_count == 0:
            models = [f"{_short_family_label(anchor_family)} 1.0x"] if anchor_family else []
            models.extend(
                f"{_short_family_label(f)} {m:.2f}x"
                for f, m in model_multipliers.items()
                if f != anchor_family
            )
            models_str = (" | Modeller: " + " · ".join(models)) if len(models) > 1 else ""
            status_text = (
                f"Otomatik ağırlık (varsayılan): In 1.0x · Cache {best_wc:.3f}x · "
                f"Out {best_wo:.2f}x{models_str} • Gözlem bekleniyor"
            )
        else:
            w_part = f"In 1.0x · Cache {best_wc:.2f}x · Out {best_wo:.1f}x"
            lim_parts = []
            if limit5h > 0:
                lim_parts.append(f"5s ≈ {_fmt_compact_tok(limit5h)}")
            if limit7d > 0:
                lim_parts.append(f"7g ≈ {_fmt_compact_tok(limit7d)}")
            lim_str = (" | Pro 1×: " + " · ".join(lim_parts)) if lim_parts else ""
            obs_info = f"{obs_count} gözlem" + (f" · {total_pairs} çift" if total_pairs > 0 else "")
            cons_str = f" • uyum %{round(consistency_pct)}" if consistency_pct > 0 else ""
            if any(abs(model_multipliers[f] - 1.0) >= 0.02 for f in active_fams):
                models = [f"{_short_family_label(anchor_family)} 1.0x"]
                models.extend(f"{_short_family_label(f)} {model_multipliers[f]:.2f}x" for f in active_fams)
                models_str = " · ".join(models)
                status_text = f"Otomatik ağırlık ({obs_info}): {w_part} | Modeller: {models_str}{lim_str}{cons_str}"
            else:
                status_text = f"Otomatik ağırlık ({obs_info}): {w_part}{lim_str}{cons_str}"

        return {
            "quotaModel": "weighted-v2",
            "modelMultipliers": model_multipliers,
            "anchorFamily": anchor_family,
            "weights": {
                "input": 1.0,
                "cache": best_wc,
                "output": best_wo,
            },
            "limit5h": limit5h,
            "limit7d": limit7d,
            "hasLearnedLimit": limit5h > 0 or limit7d > 0,
            "totalHistoryCount": len(obs_list),
            "baseLimit5h": limit5h,
            "baseLimit7d": limit7d,
            "basePlan": "pro",
            "consistencyPct": consistency_pct,
            "observationCount": obs_count,
            "pairCount": total_pairs,
            "excludedSharedAccountIds": sorted(excluded_ids),
            "excludedSharedCount": len(excluded_ids),
            "statusText": status_text,
            "recent": recent_obs,
        }

    def _window_turns_at(
        self, grouped: _AccountTurns, aid: str, win: str, anchor_at: float, reset_ep: float,
    ) -> list[_Turn]:
        """Turns that the account's quota window contained at anchor_at."""
        times, rows = grouped.get(aid, ([], []))
        # Start with the same seven-day lookback used to find live fixed sessions.
        cutoff = anchor_at - 7 * 86400
        if reset_ep <= anchor_at:
            cutoff = max(cutoff, reset_ep)
        for obs in self._accounts_cfg.get("observations") or []:
            if obs.get("isReset") and obs.get("accountId") == aid and obs.get("window") == win:
                at = float(obs.get("at") or 0.0)
                if at <= anchor_at:
                    cutoff = max(cutoff, at)
        turns = rows[bisect_left(times, cutoff):bisect_right(times, anchor_at)]
        if self._ledger_retired:
            turns = [t for t in turns if self._ledger_retired.get(t, math.inf) > anchor_at]
        if win == "5h":
            turns = _active_5h_session(turns, anchor_at)
        return turns

    def _reconstruct_window_by_family(
        self, aid: str, win: str, anchor_at: float, reset_ep: float, snap: dict[str, Any],
    ) -> dict[str, Any]:
        """Recover a legacy snapshot's family mix without rewriting the observation."""
        turns = self._window_turns_at(self._turns_by_account(), aid, win, anchor_at, reset_ep)
        if not turns:
            return {}

        by_fam: dict[str, Any] = {}
        for _, fam, inp, cache, out in turns:
            _add_family_turn(by_fam, fam, inp, cache, out)
        # Historical logging may be incomplete. Preserve each observed component
        # independently, including components entirely missing from the ledger.
        for field in ("inputTokens", "cacheReadTokens", "outputTokens"):
            target = int(snap.get(field) or 0)
            total = sum(bucket[field] for bucket in by_fam.values())
            if total == target:
                continue
            if total > 0:
                # Assign the residual to the last contributing family so the
                # sum stays at the snapshot total even after float rounding.
                contributors = [b for b in by_fam.values() if b[field]]
                allocated = 0.0
                for bucket in contributors[:-1]:
                    bucket[field] = bucket[field] * target / total
                    allocated += bucket[field]
                contributors[-1][field] = target - allocated
            elif target:
                by_fam.setdefault("unknown", {
                    "inputTokens": 0, "cacheReadTokens": 0, "outputTokens": 0, "turns": 0,
                })[field] = target
        return by_fam

    def _reanchor_active_offsets(self) -> None:
        """
        Recompute active manual sync offsets for all accounts/windows whenever
        global weights or learned limits change, so previously synced accounts
        keep their exact anchored remainPct when no new usage occurred.
        """
        obs_list = self._accounts_cfg.get("observations") or []
        if not obs_list:
            return
        w_tuple = self._get_weights()
        model_mults = self._get_model_multipliers()
        for a in self._accounts_cfg.get("accounts") or []:
            aid = a.get("id")
            if not aid:
                continue
            for win, lim_field, off_field, off_at_field, reset_field in (
                ("5h", "limit5h", "offset5h", "offset5hAt", "reset5hEpoch"),
                ("7d", "limit7d", "offset7d", "offset7dAt", "reset7dEpoch"),
            ):
                raw_off = int(a.get(off_field) or 0)
                off_at = float(a.get(off_at_field) or 0.0)
                if raw_off == 0 and off_at <= 0.0:
                    continue
                reset_ep = float(a.get(reset_field) or 0.0)
                anchor_obs = None
                for o in reversed(obs_list):
                    if o.get("accountId") != aid or o.get("window") != win:
                        continue
                    o_at = float(o.get("at") or 0.0)
                    if o_at < reset_ep:
                        break
                    if o.get("isReset"):
                        break
                    if isinstance(o.get("snap"), dict):
                        anchor_obs = o
                        break
                if anchor_obs is None:
                    continue
                snap = anchor_obs["snap"]
                try:
                    pct = max(0.0, min(100.0, float(anchor_obs.get("remainPct", 0.0))))
                except (TypeError, ValueError):
                    continue
                by_fam = self._valid_by_family(snap.get("byFamily"))
                if not by_fam:
                    by_fam = self._reconstruct_window_by_family(
                        aid, win, float(anchor_obs.get("at") or 0.0), reset_ep, snap,
                    )
                    snap = {**snap, "byFamily": by_fam}
                logged_w = self._weighted_snapshot(snap, w_tuple, model_mults)
                limit = max(1, int(a.get(lim_field) or 1))
                desired_used = int(round(limit * ((100.0 - pct) / 100.0)))
                a[off_field] = desired_used - logged_w
                if off_at <= 0.0:
                    a[off_at_field] = float(anchor_obs.get("at") or 0.0)

    def _apply_learned_to_cfg(self, learned: dict[str, Any], manual=None) -> None:
        self._accounts_cfg["quotaModel"] = "weighted-v2"
        self._accounts_cfg["weights"] = dict(learned["weights"])
        self._accounts_cfg["modelMultipliers"] = dict(learned.get("modelMultipliers") or {})
        self._accounts_cfg["anchorFamily"] = learned.get("anchorFamily") or ""
        base_5h = int(learned.get("baseLimit5h") or learned.get("limit5h") or 0)
        base_7d = int(learned.get("baseLimit7d") or learned.get("limit7d") or 0)
        for a in self._accounts_cfg["accounts"]:
            plan_info = self._get_plan_info(a)
            mult = plan_info.get("multiplier")
            if mult is None:
                continue
            mult_f = float(mult)
            a["limit5h"] = round((base_5h if base_5h > 0 else self.DEFAULT_LIMIT_5H) * mult_f)
            a["limit7d"] = round((base_7d if base_7d > 0 else self.DEFAULT_LIMIT_7D) * mult_f)
        if manual:
            aid, limits = manual
            next(a for a in self._accounts_cfg["accounts"] if a["id"] == aid).update(limits)
        self._reanchor_active_offsets()

    def sync_quota(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        POST /api/quota/sync
        {"accountId": "acc-1", "remainPct5h": 72, "remainPct7d": 91}
        Saves observation(s), runs weighted optimizer automatically, and anchors account offset(s).
        """
        acc_id = str(payload.get("accountId") or "").strip()
        if not acc_id:
            return {"error": "accountId required"}

        parsed_vals: list[tuple[str, float]] = []
        for field, win in (("remainPct5h", "5h"), ("remainPct7d", "7d")):
            raw_v = payload.get(field)
            if raw_v is None or str(raw_v).strip() == "":
                continue
            try:
                pct = max(0.0, min(100.0, float(raw_v)))
            except (TypeError, ValueError):
                return {"error": f"valid {field} required"}
            parsed_vals.append((win, round(pct, 1)))

        if not parsed_vals:
            return {"error": "remainPct5h or remainPct7d required"}

        now = time.time()
        with self._lock:
            acc_obj = next(
                (a for a in self._accounts_cfg["accounts"] if a["id"] == acc_id), None
            )
            if not acc_obj:
                return {"error": "Account not found"}

            self._invalidate_caches()
            acc_windows = self._compute_account_windows(now)
            snaps: dict[str, dict[str, Any]] = {}
            updated_wins: list[str] = []

            for idx, (win, pct) in enumerate(parsed_vals):
                w_key = "last5h" if win == "5h" else "last7d"
                w = (acc_windows.get(acc_id) or {}).get(w_key) or {}
                snap = {
                    "inputTokens": int(w.get("inputTokens", 0)),
                    "cacheReadTokens": int(w.get("cacheReadTokens", 0)),
                    "outputTokens": int(w.get("outputTokens", 0)),
                    "totalTokens": int(w.get("totalTokens", 0)),
                    "nonCacheTokens": int(w.get("nonCacheTokens", 0)),
                    "turns": int(w.get("turns", 0)),
                    "byFamily": w.get("byFamily") or {},
                }
                snaps[win] = snap
                obs = {
                    "id": f"obs-{int(now * 1000) + idx}-{win}",
                    "at": now + idx * 0.001,
                    "accountId": acc_id,
                    "plan": self._get_plan_info(acc_obj)["id"],
                    "planMultiplier": self._get_account_multiplier(acc_obj, win),
                    "window": win,
                    "remainPct": pct,
                    "isReset": False,
                    "note": "",
                    "snap": snap,
                }
                self._accounts_cfg.setdefault("observations", []).append(obs)
                updated_wins.append(win)

            if len(self._accounts_cfg["observations"]) > MAX_OBSERVATION_HISTORY:
                self._accounts_cfg["observations"] = self._accounts_cfg["observations"][-MAX_OBSERVATION_HISTORY:]

            # Run weighted optimizer automatically
            learned = self._analyze_observations()
            self._apply_learned_to_cfg(learned)

            # Anchor account offset(s) in weighted units so displayed % matches input immediately
            w_tuple = self._get_weights()
            model_mults = self._get_model_multipliers()
            for win, pct in parsed_vals:
                lim_field = "limit5h" if win == "5h" else "limit7d"
                off_field = "offset5h" if win == "5h" else "offset7d"
                off_at_field = "offset5hAt" if win == "5h" else "offset7dAt"
                snap = snaps[win]
                logged_w = self._weighted_snapshot(snap, w_tuple, model_mults)
                limit = max(1, int(acc_obj.get(lim_field) or 1))
                desired_used = int(round(limit * ((100.0 - pct) / 100.0)))
                acc_obj[off_field] = desired_used - logged_w
                acc_obj[off_at_field] = now

            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {
                "ok": True,
                "accountId": acc_id,
                "updated": updated_wins,
                "learning": learned,
            }

    def reset_quota(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        POST /api/quota/reset
        {"accountId": "acc-1", "window": "5h" | "7d" | "both"}
        Resets window to 100% and appends a reset-marker observation so learning
        continues cleanly without discarding prior delta pairs.
        """
        acc_id = str(payload.get("accountId") or "").strip()
        win_req = str(payload.get("window") or "").strip().lower()
        if not acc_id:
            return {"error": "accountId required"}
        if win_req not in ("5h", "7d", "both"):
            return {"error": "window must be 5h, 7d, or both"}

        targets = ["5h", "7d"] if win_req == "both" else [win_req]
        now = time.time()
        with self._lock:
            acc_obj = next(
                (a for a in self._accounts_cfg["accounts"] if a["id"] == acc_id), None
            )
            if not acc_obj:
                return {"error": "Account not found"}

            zero_snap = {
                "byFamily": {},
                "inputTokens": 0,
                "cacheReadTokens": 0,
                "outputTokens": 0,
                "totalTokens": 0,
                "nonCacheTokens": 0,
                "turns": 0,
            }
            for idx, win in enumerate(targets):
                if win == "5h":
                    acc_obj["reset5hEpoch"] = now
                    acc_obj["offset5h"] = 0
                    acc_obj["offset5hAt"] = 0.0
                else:
                    acc_obj["reset7dEpoch"] = now
                    acc_obj["offset7d"] = 0
                    acc_obj["offset7dAt"] = 0.0

                obs = {
                    "id": f"obs-reset-{int(now * 1000) + idx}-{win}",
                    "at": now + idx * 0.001,
                    "accountId": acc_id,
                    "window": win,
                    "remainPct": 100.0,
                    "isReset": True,
                    "note": "Kota yenilendi",
                    "snap": dict(zero_snap),
                }
                self._accounts_cfg.setdefault("observations", []).append(obs)

            if len(self._accounts_cfg["observations"]) > MAX_OBSERVATION_HISTORY:
                self._accounts_cfg["observations"] = self._accounts_cfg["observations"][-MAX_OBSERVATION_HISTORY:]

            learned = self._analyze_observations()
            self._apply_learned_to_cfg(learned)
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {
                "ok": True,
                "accountId": acc_id,
                "reset": targets,
                "learning": learned,
            }

    def calibrate_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Legacy endpoint wrapper delegating to reset_quota / sync_quota."""
        acc_id = str(payload.get("accountId") or "").strip()
        if not acc_id:
            return {"error": "accountId required"}
        if payload.get("reset5h") and payload.get("reset7d"):
            self.reset_quota({"accountId": acc_id, "window": "both"})
        elif payload.get("reset5h"):
            self.reset_quota({"accountId": acc_id, "window": "5h"})
        elif payload.get("reset7d"):
            self.reset_quota({"accountId": acc_id, "window": "7d"})
        if payload.get("remainPct5h") is not None or payload.get("remainPct7d") is not None:
            return self.sync_quota(payload)
        return {"ok": True}

    def add_observation(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Legacy endpoint wrapper delegating to sync_quota."""
        win = str(payload.get("window") or "5h").strip()
        if win not in ("5h", "7d"):
            return {"error": "window must be 5h or 7d"}
        key = "remainPct5h" if win == "5h" else "remainPct7d"
        return self.sync_quota({"accountId": payload.get("accountId"), key: payload.get("remainPct")})

    def delete_observation(self, obs_id: str) -> dict[str, Any]:
        with self._lock:
            obs_list = self._accounts_cfg.get("observations") or []
            new_list = [o for o in obs_list if o.get("id") != obs_id]
            self._accounts_cfg["observations"] = new_list
            learned = self._analyze_observations()
            self._apply_learned_to_cfg(learned)
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {"ok": True, "learning": learned}

    def apply_learned_limits(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            learned = self._analyze_observations()
            self._apply_learned_to_cfg(learned)
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {"ok": True, "learning": learned}

    def _call_conversation_service(
        self, method: str, payload: dict[str, Any], update_health: bool = False
    ) -> dict[str, Any] | None:
        safe_ls = _normalize_ls_address(self.ls_address)
        if not safe_ls or not self.csrf_token:
            if update_health:
                self._api_ok = False
                self._api_error = "ANTIGRAVITY_LS_ADDRESS / CSRF env bulunamadı veya loopback değil (Disk modu aktif)"
            return None

        now = time.time()
        if now < self._api_retry_after:
            return None

        url = f"http://{safe_ls}/product.v1.ConversationService/{method}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": self.csrf_token,
            },
        )
        try:
            with _LOCAL_API_OPENER.open(req, timeout=1.2) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                if update_health:
                    self._api_ok = True
                    self._api_error = ""
                    self._api_retry_after = 0.0
                return json.loads(raw)
        except Exception as exc:
            if update_health:
                self._api_ok = False
                self._api_error = str(exc)
                self._api_retry_after = time.time() + 20.0
            return None

    def _list_api_conversations(
        self, limit: int = 80, include_archived: bool = False
    ) -> list[dict[str, Any]]:
        now = time.time()
        if now < self._api_retry_after:
            if self._last_api_convs and (now - self._last_api_convs[0]) < 30.0:
                self._api_ok = True
                return self._last_api_convs[1]
            return []
        resp = self._call_conversation_service(
            "ListConversations",
            {"pageSize": min(max(limit, 1), 60), "includeArchived": include_archived},
            update_health=True,
        )
        if resp and isinstance(resp.get("conversations"), list):
            convs = resp["conversations"]
            self._last_api_convs = (now, convs)
            return convs
        # On transient timeout, reuse last good API list for up to 30s instead of flickering
        if self._last_api_convs and (now - self._last_api_convs[0]) < 30.0:
            self._api_ok = True
            return self._last_api_convs[1]
        return []

    def _get_or_update_transcript(self, conv_id: str) -> TranscriptState | None:
        t_path = self.brain_dir / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
        if not t_path.exists():
            return None
        state = self._transcripts.get(conv_id)
        if state is None:
            state = TranscriptState(conv_id, t_path)
            self._transcripts[conv_id] = state
        if state.update():
            self._flush_ledger_turns(state)
        return state

    VALID_RANGES = ("24h", "7d", "all")

    @classmethod
    def _normalize_range(cls, raw: str | None) -> str:
        val = str(raw or "").strip().lower()
        return val if val in cls.VALID_RANGES else "7d"

    def _scan_disk_entries(self, now: float | None = None) -> list[tuple[float, str]]:
        """Scan brain_dir transcript.jsonl mtimes, sorted newest-first (cached for 8s)."""
        ts_now = now if now is not None else time.time()
        if self._disk_entries and (ts_now - self._last_dir_scan) < 8.0:
            return self._disk_entries
        if not self.brain_dir.exists():
            return []
        entries: list[tuple[float, str]] = []
        try:
            with os.scandir(self.brain_dir) as it:
                for entry in it:
                    if not entry.is_dir():
                        continue
                    t_path = Path(entry.path) / ".system_generated" / "logs" / "transcript.jsonl"
                    try:
                        st = t_path.stat()
                        entries.append((st.st_mtime, entry.name))
                    except OSError:
                        continue
        except OSError:
            return self._disk_entries
        entries.sort(key=lambda x: x[0], reverse=True)
        self._disk_entries = entries
        self._recent_disk_ids = [cid for _, cid in entries[:150]]
        self._last_dir_scan = ts_now
        return entries

    def _discover_recent_disk_conversations(self, limit: int = 60) -> list[str]:
        """Fast directory scan sorted by transcript.jsonl mtime (cached for 8s)."""
        entries = self._scan_disk_entries()
        return [cid for _, cid in entries[:limit]]

    def _discover_disk_conversations_by_range(
        self, range_key: str, now: float
    ) -> list[str]:
        """Return all disk conversation IDs within the selected time window (no count cap)."""
        entries = self._scan_disk_entries(now)
        if range_key == "all":
            return [cid for _, cid in entries]
        cutoff = (now - 86400.0) if range_key == "24h" else (now - 7 * 86400.0)
        ids: list[str] = []
        for mtime, cid in entries:
            if mtime < cutoff:
                break
            ids.append(cid)
        return ids

    def _preload_missing_transcripts(self, conv_ids: list[str]) -> None:
        """Parse unseen transcript.jsonl files outside self._lock so concurrent requests stay responsive."""
        with self._lock:
            missing = [cid for cid in conv_ids if cid not in self._transcripts]
        if not missing:
            return
        loaded: list[TranscriptState] = []
        for cid in missing:
            t_path = self.brain_dir / cid / ".system_generated" / "logs" / "transcript.jsonl"
            if not t_path.exists():
                continue
            st = TranscriptState(cid, t_path)
            st.update()
            loaded.append(st)
        if not loaded:
            return
        with self._lock:
            for st in loaded:
                existing = self._transcripts.get(st.conv_id)
                if existing is None:
                    self._transcripts[st.conv_id] = st
                    self._flush_ledger_turns(st)
                elif existing.update():
                    self._flush_ledger_turns(existing)

    def _last_obs_epoch(self, account_id: str, window: str) -> float:
        """Fallback timestamp for legacy offsets without offset5hAt/offset7dAt."""
        latest = 0.0
        for o in self._accounts_cfg.get("observations") or []:
            if (
                o.get("accountId") == account_id
                and o.get("window") == window
                and not o.get("isReset")
            ):
                at = float(o.get("at") or 0.0)
                if at > latest:
                    latest = at
        return latest

    def _compute_account_windows(
        self, now: float, learned: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Compute per-account 5-hour fixed-session and 7-day rolling weighted token usage."""
        FIVE_H = 5 * 3600.0
        SEVEN_D = 7 * 86400.0
        cutoff_7d = now - SEVEN_D

        accounts = self._accounts_cfg.get("accounts") or []
        acc_by_id = {a["id"]: a for a in accounts}

        # Saved limits and offsets must stay in their applied units until the next apply.
        quota_model = self._accounts_cfg.get("quotaModel")
        is_weighted_cfg = quota_model in ("weighted-v1", "weighted-v2")
        w_tuple = self._get_weights()
        if is_weighted_cfg:
            mult_map = self._get_model_multipliers() if quota_model == "weighted-v2" else {}
        else:
            lw = (learned or {}).get("weights")
            if isinstance(lw, dict):
                w_tuple = (1.0, float(lw.get("cache", w_tuple[1])), float(lw.get("output", w_tuple[2])))
            mult_map = (learned or {}).get("modelMultipliers") or {}

        def _empty() -> dict[str, Any]:
            return {
                "inputTokens": 0,
                "cacheReadTokens": 0,
                "outputTokens": 0,
                "totalTokens": 0,
                "nonCacheTokens": 0,
                "weightedTokens": 0,
                "byFamily": {},
                "turns": 0,
                "oldestEpoch": 0.0,
            }

        per_acc: dict[str, dict[str, Any]] = {
            a["id"]: {"last5h": _empty(), "last7d": _empty()} for a in accounts
        }
        turns_for_5h: dict[str, list[_Turn]] = {
            a["id"]: [] for a in accounts
        }

        for ts in self._transcripts.values():
            if ts.last_activity_epoch and ts.last_activity_epoch < cutoff_7d:
                continue
            for h in ts.history:
                if _is_claude_model(h.get("model")):
                    continue
                ep = h.get("epoch") or _iso_to_epoch(h.get("at"))
                if ep < cutoff_7d or ep > now:
                    continue
                aid = self._account_for_epoch(ep)
                acc = acc_by_id.get(aid)
                if not acc:
                    continue
                bucket = per_acc[aid]
                fam = _extract_model_family(h.get("model"))
                inp = h["input"]
                cache = h["cache"]
                out = h["output"]
                tot = inp + cache + out
                non_cache = inp + out

                reset_7d = float(acc.get("reset7dEpoch") or 0.0)
                if ep >= max(cutoff_7d, reset_7d):
                    w7 = bucket["last7d"]
                    _add_family_turn(w7["byFamily"], fam, inp, cache, out)
                    w7["inputTokens"] += inp
                    w7["cacheReadTokens"] += cache
                    w7["outputTokens"] += out
                    w7["totalTokens"] += tot
                    w7["nonCacheTokens"] += non_cache
                    w7["turns"] += 1
                    if not w7["oldestEpoch"] or ep < w7["oldestEpoch"]:
                        w7["oldestEpoch"] = ep

                reset_5h = float(acc.get("reset5hEpoch") or 0.0)
                if ep >= max(cutoff_7d, reset_5h):
                    turns_for_5h[aid].append((ep, fam, inp, cache, out))

        cfg_dirty = False
        result: dict[str, Any] = {}
        for acc in accounts:
            aid = acc["id"]
            b = per_acc[aid]
            reset_5h = float(acc.get("reset5hEpoch") or 0.0)
            reset_7d = float(acc.get("reset7dEpoch") or 0.0)

            # Fixed 5-hour session window: starts at first turn, auto-resets 5h later
            t5 = turns_for_5h[aid]
            t5.sort(key=lambda x: x[0])
            session = _active_5h_session(t5, now)
            w5 = b["last5h"]
            if session:
                session_start = session[0][0]
                session_end = session_start + FIVE_H
                w5["oldestEpoch"] = session_start
                for _, fam, inp, cache, out in session:
                    _add_family_turn(w5["byFamily"], fam, inp, cache, out)
                    w5["inputTokens"] += inp
                    w5["cacheReadTokens"] += cache
                    w5["outputTokens"] += out
                    w5["totalTokens"] += inp + cache + out
                    w5["nonCacheTokens"] += inp + out
                    w5["turns"] += 1
            else:
                session_start = 0.0
                session_end = 0.0

            # Auto-expire 5h offset once its 5h session has ended
            raw_off5 = int(acc.get("offset5h") or 0)
            off5_at = float(acc.get("offset5hAt") or 0.0)
            if raw_off5 != 0 and off5_at <= 0.0:
                off5_at = self._last_obs_epoch(aid, "5h")
            eff_off5 = 0
            if raw_off5 != 0:
                valid_5h = False
                if off5_at > 0.0 and off5_at >= reset_5h and (now - off5_at) < FIVE_H:
                    if session_start > 0.0:
                        if raw_off5 < 0:
                            valid_5h = off5_at >= session_start
                        else:
                            valid_5h = off5_at >= session_start or (
                                session_start - off5_at < FIVE_H
                            )
                    elif raw_off5 > 0:
                        valid_5h = True
                        session_end = off5_at + FIVE_H
                if valid_5h:
                    eff_off5 = raw_off5
                else:
                    acc["offset5h"] = 0
                    acc["offset5hAt"] = 0.0
                    cfg_dirty = True

            # Auto-expire 7d offset once 7 days have passed
            raw_off7 = int(acc.get("offset7d") or 0)
            off7_at = float(acc.get("offset7dAt") or 0.0)
            if raw_off7 != 0 and off7_at <= 0.0:
                off7_at = self._last_obs_epoch(aid, "7d")
            eff_off7 = 0
            if raw_off7 != 0:
                if off7_at > 0.0 and off7_at >= reset_7d and (now - off7_at) < SEVEN_D:
                    eff_off7 = raw_off7
                else:
                    acc["offset7d"] = 0
                    acc["offset7dAt"] = 0.0
                    cfg_dirty = True

            for win_key, lim_key, eff_off, span, default_lim in (
                ("last5h", "limit5h", eff_off5, FIVE_H, self.DEFAULT_LIMIT_5H),
                ("last7d", "limit7d", eff_off7, SEVEN_D, self.DEFAULT_LIMIT_7D),
            ):
                w = b[win_key]
                weighted_used = self._weighted_snapshot(w, w_tuple, mult_map)
                if is_weighted_cfg:
                    limit = max(1, int(acc.get(lim_key) or default_lim))
                    offset = eff_off
                else:
                    plan_mult = self._get_plan_info(acc).get("multiplier")
                    learned_lim = int((learned or {}).get(lim_key) or 0)
                    base_lim = learned_lim if learned_lim > 0 else default_lim
                    if plan_mult is not None:
                        limit = max(1, int(round(base_lim * float(plan_mult))))
                    else:
                        limit = max(1, int(acc.get(lim_key) or default_lim))
                    offset = 0
                effective_used = max(0, weighted_used + offset)
                remain_pct = max(0.0, min(100.0, 100.0 - (effective_used / limit) * 100.0))
                w["weightedTokens"] = weighted_used
                w["effectiveUsed"] = effective_used
                w["limit"] = limit
                w["remainPct"] = round(remain_pct, 1)
                if win_key == "last5h":
                    w["sessionStartEpoch"] = session_start
                    w["nextRollOffEpoch"] = session_end
                else:
                    w["nextRollOffEpoch"] = (w["oldestEpoch"] + span) if w["oldestEpoch"] else 0.0
            result[aid] = b

        if cfg_dirty:
            self._save_accounts_cfg(self._accounts_cfg)
        return result

    def _compute_window_usage(self, now: float) -> dict[str, Any]:
        """Compute rolling 5-hour and 7-day token usage (cached for 15s)."""
        if self._window_cache and (now - self._window_cache[0]) < 15.0:
            return self._window_cache[1]
        cutoff_5h = now - 5 * 3600
        cutoff_7d = now - 7 * 86400

        # Full 7-day directory discovery only once on startup (or every 5 minutes)
        if not self._window_cache or (now - self._window_cache[0]) >= 300.0:
            if self.brain_dir.exists():
                try:
                    with os.scandir(self.brain_dir) as it:
                        for entry in it:
                            if not entry.is_dir():
                                continue
                            t_path = Path(entry.path) / ".system_generated" / "logs" / "transcript.jsonl"
                            try:
                                st = t_path.stat()
                            except OSError:
                                continue
                            if st.st_mtime >= cutoff_7d:
                                self._get_or_update_transcript(entry.name)
                except OSError:
                    pass

        def _empty() -> dict[str, Any]:
            return {
                "inputTokens": 0,
                "cacheReadTokens": 0,
                "outputTokens": 0,
                "totalTokens": 0,
                "nonCacheTokens": 0,
                "turns": 0,
                "oldestEpoch": 0.0,
            }

        w5h = _empty()
        w7d = _empty()

        for ts in self._transcripts.values():
            if ts.last_activity_epoch and ts.last_activity_epoch < cutoff_7d:
                continue
            for h in ts.history:
                if _is_claude_model(h.get("model")):
                    continue
                ep = h.get("epoch") or _iso_to_epoch(h.get("at"))
                if ep < cutoff_7d:
                    continue
                inp = h["input"]
                cache = h["cache"]
                out = h["output"]
                tot = inp + cache + out
                non_cache = inp + out

                w7d["inputTokens"] += inp
                w7d["cacheReadTokens"] += cache
                w7d["outputTokens"] += out
                w7d["totalTokens"] += tot
                w7d["nonCacheTokens"] += non_cache
                w7d["turns"] += 1
                if not w7d["oldestEpoch"] or ep < w7d["oldestEpoch"]:
                    w7d["oldestEpoch"] = ep

                if ep >= cutoff_5h:
                    w5h["inputTokens"] += inp
                    w5h["cacheReadTokens"] += cache
                    w5h["outputTokens"] += out
                    w5h["totalTokens"] += tot
                    w5h["nonCacheTokens"] += non_cache
                    w5h["turns"] += 1
                    if not w5h["oldestEpoch"] or ep < w5h["oldestEpoch"]:
                        w5h["oldestEpoch"] = ep

        w5h["nextRollOffEpoch"] = (w5h["oldestEpoch"] + 5 * 3600) if w5h["oldestEpoch"] else 0.0
        w7d["nextRollOffEpoch"] = (w7d["oldestEpoch"] + 7 * 86400) if w7d["oldestEpoch"] else 0.0
        ag_sharing = self._detect_ag_external_usage()
        learned = self._analyze_observations(ag_sharing)
        acc_windows = self._compute_account_windows(now, learned=learned)
        active_id = self._accounts_cfg.get("activeAccountId", "acc-1")
        last_sync: dict[str, float] = {}
        for o in self._accounts_cfg.get("observations") or []:
            if not o.get("isReset"):
                aid = str(o.get("accountId") or "")
                last_sync[aid] = max(last_sync.get(aid, 0.0), float(o.get("at") or 0.0))
        accounts_list = []
        for acc in self._accounts_cfg.get("accounts") or []:
            aid = acc["id"]
            aw = acc_windows.get(aid, {})
            l5 = aw.get("last5h", {})
            l7 = aw.get("last7d", {})
            plan_info = self._get_plan_info(acc)
            accounts_list.append(
                {
                    "id": aid,
                    "name": acc["name"],
                    "isActive": aid == active_id,
                    "plan": plan_info["id"],
                    "planLabel": plan_info["label"],
                    "planShortLabel": plan_info["shortLabel"],
                    "planMultiplier": plan_info["multiplier"],
                    "limit5h": l5.get("limit", acc.get("limit5h", self.DEFAULT_LIMIT_5H)),
                    "limit7d": l7.get("limit", acc.get("limit7d", self.DEFAULT_LIMIT_7D)),
                    "last5h": l5,
                    "last7d": l7,
                    **ag_sharing[aid],
                    "lastSyncAt": _epoch_to_iso(max(
                        float(acc.get("offset5hAt") or 0.0),
                        float(acc.get("offset7dAt") or 0.0),
                        last_sync.get(aid, 0.0),
                    )),
                }
            )
        result = {
            "last5h": w5h,
            "last7d": w7d,
            "activeAccountId": active_id,
            "accounts": accounts_list,
            "learning": learned,
        }
        self._window_cache = (now, result)
        return result

    @staticmethod
    def _normalize_provider(raw: Any) -> str:
        p = str(raw or "").strip().lower()
        return p if p in ("antigravity", "codex", "claude") else "antigravity"

    @staticmethod
    def _claude_ols_to_ag_learning(ols: dict[str, Any] | None) -> dict[str, Any]:
        ols = ols or {}
        tw = ols.get("tokenWeights") or {}
        w_in = float(tw.get("input", 1.0))
        w_cr = float(tw.get("cacheRead", 0.05))
        w_cw = float(tw.get("cacheWrite", 1.25))
        w_out = float(tw.get("output", 5.0))
        pro_5h = int(ols.get("proBase5h") or 0)
        pro_7d = int(ols.get("proBase7d") or 0)
        fit_pct = float(ols.get("fitPct") or 0.0)
        obs_count = int(ols.get("observationCount") or 0)
        pair_count = int(ols.get("pairCount") or 0)
        mults = dict(ols.get("modelMultipliers") or {})
        anchor = str(ols.get("anchorFamily") or "opus")

        w_part = f"In {w_in:.1f}x · CW {w_cw:.2f}x · Cache {w_cr:.2f}x · Out {w_out:.1f}x"
        if obs_count == 0:
            status_text = f"Otomatik ağırlık (varsayılan): {w_part} • Gözlem bekleniyor"
        else:
            lim_parts = []
            if pro_5h > 0:
                lim_parts.append(f"5s ≈ {_fmt_compact_tok(pro_5h)}")
            if pro_7d > 0:
                lim_parts.append(f"7g ≈ {_fmt_compact_tok(pro_7d)}")
            lim_str = (" | Pro 1×: " + " · ".join(lim_parts)) if lim_parts else ""
            obs_info = f"{obs_count} gözlem" + (f" · {pair_count} çift" if pair_count > 0 else "")
            cons_str = f" • uyum %{round(fit_pct)}" if fit_pct > 0 else ""
            if mults:
                models_str = " · ".join(f"{k} {float(v):.2f}x" for k, v in mults.items())
                status_text = f"Otomatik ağırlık ({obs_info}): {w_part} | Modeller: {models_str}{lim_str}{cons_str}"
            else:
                status_text = f"Otomatik ağırlık ({obs_info}): {w_part}{lim_str}{cons_str}"

        recent = []
        for o in ols.get("recent") or []:
            at_val = float(o.get("at") or 0.0)
            recent.append(
                {
                    "id": str(o.get("id") or ""),
                    "accountId": str(o.get("accountId") or ""),
                    "accountName": str(o.get("accountName") or o.get("accountId") or ""),
                    "window": str(o.get("window") or "5h"),
                    "remainPct": float(o.get("remainingPct") or 0.0),
                    "at": at_val,
                    "iso": _epoch_to_iso(at_val) if at_val > 0 else "",
                    "isReset": bool(o.get("isReset")),
                    "note": str(o.get("note") or ""),
                }
            )
        return {
            "quotaModel": "weighted-v2",
            "modelMultipliers": mults,
            "anchorFamily": anchor,
            "weights": {
                "input": w_in,
                "cache": w_cr,
                "output": w_out,
                "cacheWrite": w_cw,
            },
            "limit5h": pro_5h,
            "limit7d": pro_7d,
            "hasLearnedLimit": pro_5h > 0 or pro_7d > 0,
            "totalHistoryCount": ols.get("totalHistoryCount", obs_count),
            "baseLimit5h": pro_5h,
            "baseLimit7d": pro_7d,
            "basePlan": "pro",
            "consistencyPct": fit_pct,
            "observationCount": obs_count,
            "pairCount": pair_count,
            "canApply": bool(ols.get("canApply")),
            "excludedSharedAccountIds": list(ols.get("excludedSharedAccountIds") or []),
            "excludedSharedCount": int(ols.get("excludedSharedCount") or 0),
            "statusText": status_text,
            "recent": recent,
        }

    @staticmethod
    def _project_provider_snapshot(
        base_snap: dict[str, Any],
        provider: str,
        range_key: str,
    ) -> dict[str, Any]:
        """Project Codex or Claude snapshot onto the native Antigravity top-level schema."""
        snap = dict(base_snap)
        snap["activeProvider"] = provider
        if provider == "antigravity":
            return snap

        now = float(base_snap.get("serverEpoch") or time.time())
        cutoff_epoch = (
            (now - 86400.0)
            if range_key == "24h"
            else ((now - 7 * 86400.0) if range_key == "7d" else 0.0)
        )

        def _agg_totals(nodes: list[dict[str, Any]], is_claude: bool) -> dict[str, Any]:
            if is_claude:
                inp = sum(int(x.get("inputTokens") or 0) for x in nodes)
                cache = sum(
                    int(x.get("cacheReadTokens") or 0) + int(x.get("cacheCreationTokens") or 0)
                    for x in nodes
                )
                out = sum(int(x.get("outputTokens") or 0) for x in nodes)
                tot = sum(int(x.get("totalTokens") or 0) for x in nodes)
                ctx = sum(int(x.get("contextUsed") or 0) for x in nodes)
                prompt = inp + cache
                hit = round((sum(int(x.get("cacheReadTokens") or 0) for x in nodes) / prompt) * 100.0, 1) if prompt > 0 else 0.0
            else:
                raw_in = sum(int(x.get("inputTokens") or 0) for x in nodes)
                cache = sum(int(x.get("cachedInputTokens") or 0) for x in nodes)
                inp = max(0, raw_in - cache)
                out = sum(int(x.get("outputTokens") or 0) for x in nodes)
                tot = sum(int(x.get("totalTokens") or 0) for x in nodes)
                ctx = sum(int(x.get("contextUsed") or 0) for x in nodes)
                hit = round(min(100.0, (cache / raw_in) * 100.0), 1) if raw_in > 0 else 0.0
            totals = {
                "inputTokens": inp,
                "cacheReadTokens": cache,
                "outputTokens": out,
                "totalTokens": tot,
                "contextTokens": ctx,
                "cacheHitPct": hit,
            }
            if not is_claude:
                # Part of totalTokens without an input/output split, so the KPI parts add up
                totals["ephemeralTokens"] = sum(
                    int(x.get("totalTokens") or 0)
                    for x in nodes
                    if x.get("sourceType") == "ag_task_log"
                    and not x.get("inputTokens")
                    and not x.get("outputTokens")
                )
            return totals

        if provider == "claude":
            cld = base_snap.get("claude") or {}
            plans = [
                {
                    "id": p["id"],
                    "label": p["label"],
                    "shortLabel": p["shortLabel"],
                    "multiplier": float(p["multiplier"]) if p.get("multiplier") is not None else None,
                }
                for p in CLAUDE_PLAN_TIERS
            ]
            accounts_out = []
            for a in cld.get("accounts") or []:
                plan_id = str(a.get("plan") or "pro")
                pinfo = _CLAUDE_PLANS.get(plan_id, _CLAUDE_PLANS["pro"])
                lim5 = int(a.get("effectiveLimit5h") or a.get("limit5h") or pinfo["defaultLimit5h"])
                lim7 = int(a.get("effectiveLimit7d") or a.get("limit7d") or pinfo["defaultLimit7d"])
                rem5 = float(a.get("remaining5hPct") if a.get("remaining5hPct") is not None else 100.0)
                rem7 = float(a.get("remaining7dPct") if a.get("remaining7dPct") is not None else 100.0)
                eff5 = int(a.get("weightedTokens5h") or 0)
                eff7 = int(a.get("weightedTokens7d") or 0)
                if a.get("quotaSource5h") in ("calibrated", "exact") and lim5 > 0:
                    eff5 = int(round(lim5 * (100.0 - rem5) / 100.0))
                if a.get("quotaSource7d") in ("calibrated", "exact") and lim7 > 0:
                    eff7 = int(round(lim7 * (100.0 - rem7) / 100.0))
                accounts_out.append(
                    {
                        "id": a["id"],
                        "name": a.get("name") or a["id"],
                        "isActive": bool(a.get("isActive") or a.get("active")),
                        "plan": plan_id,
                        "planLabel": pinfo["label"],
                        "planShortLabel": pinfo["shortLabel"],
                        "planMultiplier": float(pinfo["multiplier"]) if pinfo.get("multiplier") is not None else None,
                        "limit5h": int(a.get("limit5h") or lim5),
                        "limit7d": int(a.get("limit7d") or lim7),
                        "last5h": {
                            "effectiveUsed": eff5,
                            "limit": lim5,
                            "remainPct": round(rem5, 1),
                            "turns": int(a.get("turns5h") or 0),
                            "nextRollOffEpoch": float(a.get("resets5hAt") or 0),
                        },
                        "last7d": {
                            "effectiveUsed": eff7,
                            "limit": lim7,
                            "remainPct": round(rem7, 1),
                            "turns": int(a.get("turns7d") or 0),
                            "nextRollOffEpoch": float(a.get("resets7dAt") or 0),
                        },
                        **_sharing_fields(a),
                        "lastSyncAt": str(a.get("lastSyncAt") or ""),
                        "quotaSource5h": str(a.get("quotaSource5h") or ""),
                        "quotaSource7d": str(a.get("quotaSource7d") or ""),
                    }
                )

            def _map_claude_metrics(src: dict[str, Any], is_cum: bool = False) -> dict[str, Any]:
                ctx_used = int(src.get("contextUsed") or 0)
                ctx_lim = int(src.get("contextWindow") or _infer_context_window(src.get("model") or "claude-opus-5-6"))
                est_instr = min(int(src.get("estInstructionsTokens") or 0), ctx_used)
                est_conv = max(0, ctx_used - est_instr)
                inp = int(src.get("inputTokens") or 0)
                cache = int(src.get("cacheReadTokens") or 0) + int(src.get("cacheCreationTokens") or 0)
                out = int(src.get("outputTokens") or 0)
                turns_n = int(src.get("turns") if is_cum else (src.get("turnCount") or src.get("turns") or 0))
                return {
                    "model": str(src.get("model") or ""),
                    "currentContextTokens": ctx_used,
                    "contextWindowLimit": ctx_lim,
                    "estInstructionsTokens": est_instr,
                    "estConversationTokens": est_conv,
                    "totalTokens": int(src.get("totalTokens") or 0),
                    "totalInputTokens": inp,
                    "totalCacheReadTokens": cache,
                    "totalOutputTokens": out,
                    "cacheHitPct": float(src.get("cacheHitPct") or 0.0),
                    "lastTools": list(src.get("lastTools") or []),
                    "turnCount": turns_n,
                    "plannerTurns": turns_n,
                    "stepCount": turns_n,
                    "sparkline": list(src.get("sparkline") or ([ctx_used] if ctx_used > 0 else [])),
                }

            mapped_convs: list[dict[str, Any]] = []
            flat_filtered: list[dict[str, Any]] = []
            total_children = 0
            for c in cld.get("conversations") or []:
                subs = list(c.get("subagents") or [])
                active_kids = sum(1 for s in subs if s.get("isRunning"))
                eff_ep = float(c.get("effectiveUpdatedEpoch") or c.get("updatedEpoch") or 0.0)
                is_live = bool(c.get("isRunning")) or active_kids > 0
                if cutoff_epoch > 0.0 and not is_live and eff_ep < cutoff_epoch:
                    continue
                flat_filtered.append(c)
                flat_filtered.extend(subs)
                total_children += len(subs)
                children_mapped = []
                for s in subs:
                    s_run = "RUN_STATE_RUNNING" if s.get("isRunning") else "RUN_STATE_IDLE"
                    children_mapped.append(
                        {
                            "id": s["id"],
                            "title": s.get("title") or s["id"],
                            "runState": s_run,
                            "isChild": True,
                            "childKind": "subagent",
                            "childLabel": str(s.get("agentId") or s.get("title") or ""),
                            "parentId": c["id"],
                            "parentTitle": c.get("title") or c["id"],
                            "hasChildren": False,
                            "childrenCount": 0,
                            "subagentCount": 0,
                            "swarmCount": 0,
                            "activeChildrenCount": 0,
                            "updateEpoch": float(s.get("updatedEpoch") or 0.0),
                            "effectiveUpdateEpoch": float(s.get("updatedEpoch") or 0.0),
                            "updateTime": str(s.get("updatedAt") or ""),
                            "createTime": str(s.get("startedAt") or ""),
                            "summary": "",
                            "crossRun": s.get("crossRun"),
                            "crossLink": s.get("crossLink"),
                            "metrics": _map_claude_metrics(s),
                        }
                    )
                parent_metrics = _map_claude_metrics(c)
                cum_raw = dict(c.get("cumulative") or c)
                cum_raw.setdefault("model", c.get("model") or "")
                cum_raw.setdefault("estInstructionsTokens", c.get("estInstructionsTokens") or 0)
                cum_raw.setdefault("lastTools", c.get("lastTools") or [])
                cum_raw.setdefault("sparkline", c.get("sparkline") or [])
                cum_metrics = _map_claude_metrics(cum_raw, is_cum=True)
                mapped_convs.append(
                    {
                        "id": c["id"],
                        "title": c.get("title") or c["id"],
                        "runState": "RUN_STATE_RUNNING" if c.get("isRunning") else "RUN_STATE_IDLE",
                        "isChild": False,
                        "childKind": "",
                        "childLabel": "",
                        "parentId": "",
                        "parentTitle": "",
                        "hasChildren": len(children_mapped) > 0,
                        "childrenCount": len(children_mapped),
                        "subagentCount": len(children_mapped),
                        "swarmCount": 0,
                        "activeChildrenCount": active_kids,
                        "updateEpoch": float(c.get("updatedEpoch") or 0.0),
                        "effectiveUpdateEpoch": eff_ep,
                        "updateTime": str(c.get("updatedAt") or ""),
                        "createTime": str(c.get("startedAt") or ""),
                        "summary": "",
                        "crossRun": c.get("crossRun"),
                        "crossLink": c.get("crossLink"),
                        "metrics": parent_metrics,
                        "cumulativeMetrics": cum_metrics,
                        "children": children_mapped,
                    }
                )

            running_nodes = [x for x in flat_filtered if x.get("isRunning")]
            snap["plans"] = plans
            snap["summary"] = {
                "totalTracked": len(mapped_convs),
                "totalChildren": total_children,
                "runningCount": len(running_nodes),
                "cancellingCount": 0,
                "idleCount": len(flat_filtered) - len(running_nodes),
                "activeTotals": _agg_totals(running_nodes, is_claude=True),
                "allTotals": _agg_totals(flat_filtered, is_claude=True),
            }
            snap["windowUsage"] = {
                "activeAccountId": cld.get("activeAccountId") or (accounts_out[0]["id"] if accounts_out else "claude-1"),
                "accounts": accounts_out,
                "learning": MonitorEngine._claude_ols_to_ag_learning(cld.get("olsEstimate")),
            }
            snap["conversations"] = mapped_convs
            return snap

        # provider == "codex"
        cdx = base_snap.get("codex") or {}
        seen_plan_ids: dict[str, dict[str, Any]] = {}
        accounts_out = []
        for a in cdx.get("accounts") or []:
            raw_plan = str(a.get("planType") or "").strip()
            pid = raw_plan.lower() if raw_plan else "codex"
            label = raw_plan if raw_plan else "Codex"
            if pid not in seen_plan_ids:
                seen_plan_ids[pid] = {
                    "id": pid,
                    "label": label,
                    "shortLabel": label,
                    "multiplier": 1.0,
                }
            accounts_out.append(
                {
                    "id": a["id"],
                    "name": a.get("name") or a["id"],
                    "isActive": bool(a.get("isActive") or a.get("active")),
                    "plan": pid,
                    "planLabel": label,
                    "planShortLabel": label,
                    "planMultiplier": 1.0,
                    "hasTelemetry": bool(a.get("hasTelemetry")),
                    **{k: a.get(k) for k in ("hasPrimaryTelemetry", "hasSecondaryTelemetry",
                                            "primaryUpdatedAt", "secondaryUpdatedAt")},
                    "lastUpdatedAt": str(a.get("lastUpdatedAt") or ""),
                    "snapshotAgeSeconds": a.get("snapshotAgeSeconds"),
                    "quotaSource": str(a.get("quotaSource") or ""),
                    "used5hPct": a.get("used5hPct"),
                    "used7dPct": a.get("used7dPct"),
                    "reset5hExpired": bool(a.get("reset5hExpired")),
                    "reset7dExpired": bool(a.get("reset7dExpired")),
                    "limitId": str(a.get("limitId") or ""),
                    "rateLimitReachedType": str(a.get("rateLimitReachedType") or ""),
                    **_sharing_fields(a),
                    "limit5h": 0,
                    "limit7d": 0,
                    "last5h": {
                        "effectiveUsed": int(a.get("tokens5h") or 0),
                        "limit": 0,
                        "remainPct": a.get("remaining5hPct"),
                        "turns": int(a.get("turns5h") or 0),
                        "nextRollOffEpoch": float(a.get("resets5hAt") or 0),
                    },
                    "last7d": {
                        "effectiveUsed": int(a.get("tokens7d") or 0),
                        "limit": 0,
                        "remainPct": a.get("remaining7dPct"),
                        "turns": int(a.get("turns7d") or 0),
                        "nextRollOffEpoch": float(a.get("resets7dAt") or 0),
                    },
                }
            )
        plans = list(seen_plan_ids.values()) or [
            {"id": "codex", "label": "Codex", "shortLabel": "Codex", "multiplier": 1.0}
        ]

        def _map_codex_metrics(src: dict[str, Any], is_cum: bool = False) -> dict[str, Any]:
            ctx_used = int(src.get("contextUsed") or 0)
            ctx_lim = int(src.get("contextWindow") or _infer_context_window(src.get("model") or "gpt-5"))
            est_instr = min(int(src.get("estInstructionsTokens") or 0), ctx_used)
            est_conv = max(0, ctx_used - est_instr)
            raw_in = int(src.get("inputTokens") or 0)
            cache = int(src.get("cachedInputTokens") or 0)
            inp = max(0, raw_in - cache)
            out = int(src.get("outputTokens") or 0)
            turns_n = int(src.get("turns") if is_cum else (src.get("turnCount") or src.get("turns") or 0))
            return {
                "model": str(src.get("model") or ""),
                "currentContextTokens": ctx_used,
                "contextWindowLimit": ctx_lim,
                "estInstructionsTokens": est_instr,
                "estConversationTokens": est_conv,
                "totalTokens": int(src.get("totalTokens") or 0),
                "totalInputTokens": inp,
                "totalCacheReadTokens": cache,
                "totalOutputTokens": out,
                "cacheHitPct": float(src.get("cacheHitPct") or 0.0),
                "lastTools": list(src.get("lastTools") or []),
                "turnCount": turns_n,
                "plannerTurns": turns_n,
                "stepCount": turns_n,
                "sparkline": list(src.get("sparkline") or ([ctx_used] if ctx_used > 0 else [])),
            }

        mapped_convs = []
        flat_filtered = []
        total_children = 0
        for c in cdx.get("conversations") or []:
            subs = list(c.get("subagents") or [])
            active_kids = sum(1 for s in subs if s.get("isRunning"))
            eff_ep = float(c.get("effectiveUpdatedEpoch") or c.get("updatedEpoch") or 0.0)
            is_live = bool(c.get("isRunning")) or active_kids > 0
            if cutoff_epoch > 0.0 and not is_live and eff_ep < cutoff_epoch:
                continue
            flat_filtered.append(c)
            flat_filtered.extend(subs)
            total_children += len(subs)
            children_mapped = []
            for s in subs:
                children_mapped.append(
                    {
                        "id": s["id"],
                        "title": s.get("title") or s["id"],
                        "runState": "RUN_STATE_RUNNING" if s.get("isRunning") else "RUN_STATE_IDLE",
                        "isChild": True,
                        "childKind": "subagent",
                        "childLabel": str(s.get("agentNickname") or s.get("agentRole") or s.get("title") or ""),
                        "parentId": c["id"],
                        "parentTitle": c.get("title") or c["id"],
                        "hasChildren": False,
                        "childrenCount": 0,
                        "subagentCount": 0,
                        "swarmCount": 0,
                        "activeChildrenCount": 0,
                        "updateEpoch": float(s.get("updatedEpoch") or 0.0),
                        "effectiveUpdateEpoch": float(s.get("updatedEpoch") or 0.0),
                        "updateTime": str(s.get("updatedAt") or ""),
                        "createTime": str(s.get("startedAt") or ""),
                        "summary": "",
                        "crossRun": s.get("crossRun"),
                        "crossLink": s.get("crossLink"),
                        "metrics": _map_codex_metrics(s),
                    }
                )
            parent_metrics = _map_codex_metrics(c)
            cum_raw = dict(c.get("cumulative") or c)
            cum_raw.setdefault("model", c.get("model") or "")
            cum_raw.setdefault("estInstructionsTokens", c.get("estInstructionsTokens") or 0)
            cum_raw.setdefault("lastTools", c.get("lastTools") or [])
            cum_raw.setdefault("sparkline", c.get("sparkline") or [])
            cum_metrics = _map_codex_metrics(cum_raw, is_cum=True)
            mapped_convs.append(
                {
                    "id": c["id"],
                    "title": c.get("title") or c["id"],
                    "runState": "RUN_STATE_RUNNING" if c.get("isRunning") else "RUN_STATE_IDLE",
                    "isChild": False,
                    "childKind": "",
                    "childLabel": "",
                    "parentId": "",
                    "parentTitle": "",
                    "hasChildren": len(children_mapped) > 0,
                    "childrenCount": len(children_mapped),
                    "subagentCount": len(children_mapped),
                    "swarmCount": 0,
                    "activeChildrenCount": active_kids,
                    "updateEpoch": float(c.get("updatedEpoch") or 0.0),
                    "effectiveUpdateEpoch": eff_ep,
                    "updateTime": str(c.get("updatedAt") or ""),
                    "createTime": str(c.get("startedAt") or ""),
                    "summary": "",
                    "crossRun": c.get("crossRun"),
                    "crossLink": c.get("crossLink"),
                    "metrics": parent_metrics,
                    "cumulativeMetrics": cum_metrics,
                    "children": children_mapped,
                }
            )

        running_nodes = [x for x in flat_filtered if x.get("isRunning")]
        snap["plans"] = plans
        snap["summary"] = {
            "totalTracked": len(mapped_convs),
            "totalChildren": total_children,
            "runningCount": len(running_nodes),
            "cancellingCount": 0,
            "idleCount": len(flat_filtered) - len(running_nodes),
            "activeTotals": _agg_totals(running_nodes, is_claude=False),
            "allTotals": _agg_totals(flat_filtered, is_claude=False),
        }
        snap["windowUsage"] = {
            "activeAccountId": cdx.get("activeAccountId") or (accounts_out[0]["id"] if accounts_out else "codex-1"),
            "accounts": accounts_out,
            "learning": None,
        }
        snap["conversations"] = mapped_convs
        return snap

    def get_snapshot(
        self,
        limit: int = 60,
        include_archived: bool = False,
        range_key: str = "7d",
        provider: str = "antigravity",
    ) -> dict[str, Any]:
        provider = self._normalize_provider(provider)
        range_key = self._normalize_range(range_key)
        cache_key = (range_key, limit, include_archived)
        cache_ttl = 2.0 if range_key == "all" else 1.0
        now = time.time()
        cached_snap = self._snapshot_cache.get(cache_key)
        if cached_snap and (now - cached_snap[0]) < cache_ttl:
            return self._project_provider_snapshot(cached_snap[1], provider, range_key)
        with self._snapshot_build_locks.setdefault(cache_key, threading.Lock()):
            now = time.time()
            cached_snap = self._snapshot_cache.get(cache_key)
            if cached_snap and (now - cached_snap[0]) < cache_ttl:
                return self._project_provider_snapshot(cached_snap[1], provider, range_key)
            return self._build_snapshot(now, limit, include_archived, range_key, provider, cache_key, cache_ttl)

    def _build_snapshot(
        self,
        now: float,
        limit: int,
        include_archived: bool,
        range_key: str,
        provider: str,
        cache_key: tuple[str, int, bool],
        cache_ttl: float,
    ) -> dict[str, Any]:
        raw_providers = self._ensure_providers_bound(now)

        api_convs = self._list_api_conversations(
            limit=limit, include_archived=include_archived
        )

        # Lazy-load unseen disk transcripts for the requested window outside self._lock
        disk_ids_for_range = self._discover_disk_conversations_by_range(range_key, now)
        self._preload_missing_transcripts(disk_ids_for_range)
        if range_key == "all":
            self._all_loaded = True

        rev_before_codex = self.get_state_rev()
        with self._lock:
            codex_accs, codex_active, codex_sw = self._get_codex_cfg_copy_locked()
            claude_cfg = self._claude_cfg_locked()
        codex_snap = self._codex_monitor.get_snapshot(now, codex_accs, codex_active, codex_sw)
        claude_snap = self._claude_monitor.get_snapshot(now, *claude_cfg)

        with self._lock:
            now = time.time()
            cached_snap = self._snapshot_cache.get(cache_key)
            if cached_snap and (now - cached_snap[0]) < cache_ttl:
                return self._project_provider_snapshot(cached_snap[1], provider, range_key)
            if self.get_state_rev() != rev_before_codex:
                codex_accs, codex_active, codex_sw = self._get_codex_cfg_copy_locked()
                codex_snap = self._codex_monitor.get_snapshot(now, codex_accs, codex_active, codex_sw)
                claude_snap = self._claude_monitor.get_snapshot(now, *self._claude_cfg_locked())
            cutoff_epoch = (
                (now - 86400.0)
                if range_key == "24h"
                else ((now - 7 * 86400.0) if range_key == "7d" else 0.0)
            )
            items: list[dict[str, Any]] = []
            seen_ids: set[str] = set()
            known_titles: dict[str, str] = {}

            if api_convs:
                for c in api_convs:
                    cid = c.get("id", "")
                    if not cid:
                        continue
                    seen_ids.add(cid)
                    t_state = self._get_or_update_transcript(cid)
                    metrics = t_state.to_metrics() if t_state else None

                    ann = c.get("annotations") or {}
                    meta = c.get("metadata") or {}
                    st = c.get("state") or {}

                    title = (
                        ann.get("title")
                        or _clean_title(st.get("summary", ""), 72)
                        or (metrics["inferredTitle"] if metrics else "")
                        or cid[:8]
                    )
                    known_titles[cid] = title
                    run_state = st.get("runState", "RUN_STATE_IDLE")
                    update_time = st.get("updateTime") or (
                        metrics["lastActivityAt"] if metrics else meta.get("createTime", "")
                    )
                    update_epoch = max(
                        _iso_to_epoch(update_time),
                        metrics["lastActivityEpoch"] if metrics else 0.0,
                    )

                    root_id = meta.get("rootConversationId") or meta.get("parentConversationId") or ""
                    api_is_child = bool(root_id and root_id != cid)
                    api_child_kind = ""
                    api_parent_id = root_id if api_is_child else ""
                    api_parent_title = ""
                    api_child_label = (metrics.get("childLabel", "") if metrics else "")
                    if not api_is_child and t_state and t_state.user_messages == 0 and (t_state.parent_id_hint or t_state.detected_kind):
                        api_is_child = True
                        api_parent_id = t_state.parent_id_hint
                        api_child_kind = t_state.detected_kind or "subagent"
                    if api_is_child:
                        if not api_child_kind:
                            api_child_kind = (metrics.get("detectedKind", "") if metrics else "") or "subagent"
                        if api_parent_id:
                            api_parent_title = self._resolve_title_by_id(api_parent_id, known_titles)

                    items.append(
                        {
                            "id": cid,
                            "title": (api_child_label or title) if api_is_child else title,
                            "summary": api_parent_title if api_is_child else _clean_title(st.get("summary", ""), 160),
                            "runState": run_state,
                            "stateSource": "api",
                            "isChild": api_is_child,
                            "childKind": api_child_kind,
                            "childLabel": api_child_label if api_is_child else "",
                            "parentId": api_parent_id,
                            "parentTitle": api_parent_title,
                            "pinned": bool(ann.get("pinned", False)),
                            "starred": bool(ann.get("starred", False)),
                            "archived": bool(ann.get("archived", False)),
                            "tags": list(set((ann.get("tags") or []) + (meta.get("tags") or []))),
                            "projectId": meta.get("projectId", ""),
                            "createTime": meta.get("createTime", ""),
                            "updateTime": update_time,
                            "updateEpoch": update_epoch,
                            "metrics": metrics,
                        }
                    )

            # Ensure disk transcripts in the selected time window are up-to-date before building links
            for rcid in disk_ids_for_range:
                self._get_or_update_transcript(rcid)

            # Build disk-based parent map from all loaded transcripts (works even in offline Disk Mode!)
            # Pass 1 (authoritative): explicit parent_id_hint on child transcripts (no user_messages)
            disk_parent_map: dict[str, str] = {}
            for tid, ts_obj in self._transcripts.items():
                if ts_obj.user_messages == 0 and ts_obj.parent_id_hint and ts_obj.parent_id_hint != tid:
                    disk_parent_map[tid] = ts_obj.parent_id_hint
            # Pass 2 (fallback): UUIDs referenced by parent chats (only if target is not a user chat)
            for tid, ts_obj in self._transcripts.items():
                if ts_obj.user_messages > 0 and ts_obj.spawned_child_ids:
                    for child_u in ts_obj.spawned_child_ids:
                        if child_u == tid or child_u in disk_parent_map:
                            continue
                        child_ts = self._transcripts.get(child_u)
                        if child_ts is not None and child_ts.user_messages > 0:
                            continue
                        disk_parent_map[child_u] = tid

            def _find_root_on_disk(cid_lookup: str) -> str:
                cur = cid_lookup
                visited: set[str] = {cur}
                while cur in disk_parent_map:
                    nxt = disk_parent_map[cur]
                    if nxt in visited:
                        break
                    visited.add(nxt)
                    cur = nxt
                return cur if cur != cid_lookup else ""

            # Include all disk transcripts within the requested time window not already returned by API
            for cid in disk_ids_for_range:
                if cid in seen_ids:
                    continue
                t_state = self._get_or_update_transcript(cid)
                if not t_state:
                    continue
                seen_ids.add(cid)
                metrics = t_state.to_metrics()
                age = now - metrics["lastActivityEpoch"] if metrics["lastActivityEpoch"] else 999999

                # Update disk_parent_map with newly loaded transcript hints
                if t_state.user_messages == 0 and t_state.parent_id_hint and t_state.parent_id_hint != cid:
                    disk_parent_map[cid] = t_state.parent_id_hint
                if t_state.user_messages > 0 and t_state.spawned_child_ids:
                    for child_u in t_state.spawned_child_ids:
                        if child_u == cid or child_u in disk_parent_map:
                            continue
                        child_ts = self._transcripts.get(child_u)
                        if child_ts is not None and child_ts.user_messages > 0:
                            continue
                        disk_parent_map[child_u] = cid

                # Query GetConversation only for recently active items (<2h) to avoid API storms on 7d/all
                if self._api_ok and age < 7200.0:
                    api_child = self._get_conversation_api(
                        cid, max_age=10.0 if age < 180 else 300.0
                    )
                else:
                    cached_entry = self._conv_cache.get(cid)
                    api_child = cached_entry[1] if cached_entry else None

                is_child = False
                parent_id = ""
                parent_title = ""
                child_kind = metrics.get("detectedKind", "")
                child_label = metrics.get("childLabel", "")
                state_source = "disk"

                if api_child:
                    c_meta = api_child.get("metadata") or {}
                    c_st = api_child.get("state") or {}
                    c_ann = api_child.get("annotations") or {}
                    root_id = c_meta.get("rootConversationId") or c_meta.get("parentConversationId") or ""
                    if root_id and root_id != cid:
                        is_child = True
                        parent_id = root_id
                        parent_title = self._resolve_title_by_id(root_id, known_titles)
                        if not child_kind:
                            child_kind = "subagent"
                    elif t_state.user_messages == 0:
                        disk_root = _find_root_on_disk(cid)
                        if disk_root:
                            is_child = True
                            parent_id = disk_root
                            parent_title = self._resolve_title_by_id(disk_root, known_titles)
                            if not child_kind:
                                child_kind = "subagent"
                        elif child_kind:
                            is_child = True
                    run_state = c_st.get("runState") or "RUN_STATE_IDLE"
                    state_source = "api"
                    update_time = c_st.get("updateTime") or metrics["lastActivityAt"]
                    update_epoch = max(
                        _iso_to_epoch(update_time),
                        metrics["lastActivityEpoch"] or 0.0,
                    )
                    own_title = (
                        c_ann.get("title")
                        or _clean_title(c_st.get("summary", ""), 72)
                        or metrics["inferredTitle"]
                    )
                else:
                    if t_state.user_messages == 0:
                        disk_root = _find_root_on_disk(cid)
                        if disk_root:
                            is_child = True
                            parent_id = disk_root
                            parent_title = self._resolve_title_by_id(disk_root, known_titles)
                            if not child_kind:
                                child_kind = "subagent"
                        elif child_kind and not metrics["inferredTitle"]:
                            is_child = True
                    # Smart thinking/tool activity detection for Disk Mode:
                    # A turn is finished when last step is PLANNER_RESPONSE with NO tool_calls,
                    # or when a swarm worker called swarm_wait (sleeping on the board).
                    step_type = metrics["lastStepType"]
                    last_tools = metrics.get("lastTools") or []
                    is_swarm_waiting = (
                        step_type == "GENERIC"
                        and metrics.get("lastStepStatus", "") in ("DONE", "")
                        and "swarm_wait" in last_tools
                    )
                    if is_swarm_waiting:
                        is_running = False
                    else:
                        in_progress_step = (
                            step_type in ("USER_INPUT", "GENERIC", "SYSTEM_MESSAGE")
                            or (step_type == "PLANNER_RESPONSE" and metrics.get("lastPlannerHadTools"))
                            or metrics["lastStepStatus"] not in ("DONE", "")
                        )
                        is_running = (in_progress_step and age < 600.0) or (age < 12.0)
                    run_state = "RUN_STATE_RUNNING" if is_running else "RUN_STATE_IDLE"
                    update_time = metrics["lastActivityAt"]
                    update_epoch = metrics["lastActivityEpoch"]
                    own_title = metrics["inferredTitle"]

                # Final fallback: check persistent known_parents cache and disk_root
                if is_child and parent_id and parent_title:
                    self._known_parents[cid] = (parent_id, parent_title)
                elif is_child and not parent_title:
                    if cid in self._known_parents:
                        parent_id, parent_title = self._known_parents[cid]
                    else:
                        disk_root = _find_root_on_disk(cid)
                        if disk_root:
                            parent_id = disk_root
                            parent_title = self._resolve_title_by_id(disk_root, known_titles)
                            if parent_title:
                                self._known_parents[cid] = (parent_id, parent_title)

                if is_child:
                    display_title = (
                        child_label
                        or own_title
                        or ("Swarm İşçisi" if child_kind == "swarm" else "Alt Ajan")
                    )
                else:
                    display_title = own_title or cid[:8]

                items.append(
                    {
                        "id": cid,
                        "title": display_title,
                        "summary": parent_title if is_child else own_title,
                        "runState": run_state,
                        "stateSource": state_source,
                        "isChild": is_child,
                        "childKind": child_kind if is_child else "",
                        "childLabel": child_label if is_child else "",
                        "parentId": parent_id,
                        "parentTitle": parent_title,
                        "pinned": False,
                        "starred": False,
                        "archived": False,
                        "tags": [],
                        "projectId": "",
                        "createTime": metrics["firstSeenAt"],
                        "updateTime": update_time,
                        "updateEpoch": update_epoch,
                        "metrics": metrics,
                    }
                )

            # Group children under their root main chats
            priority = {
                "RUN_STATE_RUNNING": 0,
                "RUN_STATE_CANCELLING": 1,
                "RUN_STATE_IDLE": 2,
            }

            item_by_id: dict[str, dict[str, Any]] = {x["id"]: x for x in items}
            direct_parent_lookup: dict[str, str] = dict(disk_parent_map)
            for x in items:
                if x.get("isChild") and x.get("parentId"):
                    direct_parent_lookup[x["id"]] = x["parentId"]

            def _resolve_root_parent(cid_lookup: str) -> str:
                cur = cid_lookup
                visited: set[str] = {cur}
                while cur in direct_parent_lookup:
                    nxt = direct_parent_lookup[cur]
                    if not nxt or nxt in visited:
                        break
                    visited.add(nxt)
                    cur = nxt
                return cur if cur != cid_lookup else ""

            def _load_missing_parent(pid: str) -> dict[str, Any] | None:
                p_ts = self._get_or_update_transcript(pid)
                p_api = self._get_conversation_api(pid, max_age=300.0) if self._api_ok else None
                if p_api is None:
                    cached_p = self._conv_cache.get(pid)
                    p_api = cached_p[1] if cached_p else None
                if not p_ts and not p_api:
                    return None
                p_metrics = p_ts.to_metrics() if p_ts else None
                p_ann = (p_api or {}).get("annotations") or {}
                p_meta = (p_api or {}).get("metadata") or {}
                p_st = (p_api or {}).get("state") or {}
                p_title = (
                    p_ann.get("title")
                    or _clean_title(p_st.get("summary", ""), 72)
                    or (p_metrics["inferredTitle"] if p_metrics else "")
                    or known_titles.get(pid, "")
                    or pid[:8]
                )
                known_titles[pid] = p_title
                if p_api:
                    p_run_state = p_st.get("runState") or "RUN_STATE_IDLE"
                    p_src = "api"
                    p_upd = p_st.get("updateTime") or (p_metrics["lastActivityAt"] if p_metrics else "")
                    p_upd_ep = max(
                        _iso_to_epoch(p_upd),
                        p_metrics["lastActivityEpoch"] if p_metrics else 0.0,
                    )
                else:
                    p_age = now - p_metrics["lastActivityEpoch"] if (p_metrics and p_metrics["lastActivityEpoch"]) else 999999
                    p_step = p_metrics["lastStepType"] if p_metrics else ""
                    p_tools = (p_metrics.get("lastTools") or []) if p_metrics else []
                    p_swarm_wait = bool(
                        p_metrics
                        and p_step == "GENERIC"
                        and p_metrics.get("lastStepStatus", "") in ("DONE", "")
                        and "swarm_wait" in p_tools
                    )
                    if p_swarm_wait:
                        p_run_state = "RUN_STATE_IDLE"
                    else:
                        p_in_prog = bool(
                            p_metrics
                            and (
                                p_step in ("USER_INPUT", "GENERIC", "SYSTEM_MESSAGE")
                                or (p_step == "PLANNER_RESPONSE" and p_metrics.get("lastPlannerHadTools"))
                                or p_metrics["lastStepStatus"] not in ("DONE", "")
                            )
                        )
                        p_run_state = "RUN_STATE_RUNNING" if ((p_in_prog and p_age < 600.0) or p_age < 12.0) else "RUN_STATE_IDLE"
                    p_src = "disk"
                    p_upd = p_metrics["lastActivityAt"] if p_metrics else ""
                    p_upd_ep = p_metrics["lastActivityEpoch"] if p_metrics else 0.0
                return {
                    "id": pid,
                    "title": p_title,
                    "summary": _clean_title(p_st.get("summary", ""), 160) or (p_metrics["inferredTitle"] if p_metrics else ""),
                    "runState": p_run_state,
                    "stateSource": p_src,
                    "isChild": False,
                    "childKind": "",
                    "childLabel": "",
                    "parentId": "",
                    "parentTitle": "",
                    "pinned": bool(p_ann.get("pinned", False)),
                    "starred": bool(p_ann.get("starred", False)),
                    "archived": bool(p_ann.get("archived", False)),
                    "tags": list(set((p_ann.get("tags") or []) + (p_meta.get("tags") or []))),
                    "projectId": p_meta.get("projectId", ""),
                    "createTime": p_meta.get("createTime", "") or (p_metrics["firstSeenAt"] if p_metrics else ""),
                    "updateTime": p_upd,
                    "updateEpoch": p_upd_ep,
                    "metrics": p_metrics,
                }

            parents_by_id: dict[str, dict[str, Any]] = {}
            children_by_parent: dict[str, list[dict[str, Any]]] = {}
            unlinked_children: list[dict[str, Any]] = []

            for x in items:
                if not x.get("isChild"):
                    parents_by_id[x["id"]] = x

            for x in items:
                if not x.get("isChild"):
                    continue
                root_pid = _resolve_root_parent(x["id"]) or x.get("parentId", "")
                if root_pid and root_pid != x["id"]:
                    if root_pid not in parents_by_id:
                        existing_obj = item_by_id.get(root_pid)
                        if existing_obj and not existing_obj.get("isChild"):
                            parents_by_id[root_pid] = existing_obj
                        else:
                            loaded_parent = _load_missing_parent(root_pid)
                            if loaded_parent:
                                parents_by_id[root_pid] = loaded_parent
                                item_by_id[root_pid] = loaded_parent
                    if root_pid in parents_by_id:
                        x["parentId"] = root_pid
                        x["parentTitle"] = parents_by_id[root_pid]["title"]
                        children_by_parent.setdefault(root_pid, []).append(x)
                        continue
                unlinked_children.append(x)

            def _build_cumulative_sparkline(member_ids: list[str]) -> list[int]:
                events: list[tuple[float, str, int]] = []
                for mid in member_ids:
                    ts_m = self._transcripts.get(mid)
                    if not ts_m or not ts_m.history:
                        continue
                    for h in ts_m.history:
                        ep = float(h.get("epoch") or _iso_to_epoch(h.get("at")) or 0.0)
                        events.append((ep, mid, int(h.get("context") or 0)))
                if not events:
                    return []
                events.sort(key=lambda e: e[0])
                latest_ctx: dict[str, int] = {}
                series: list[int] = []
                for _, mid, ctx_val in events:
                    latest_ctx[mid] = ctx_val
                    series.append(sum(latest_ctx.values()))
                if len(series) <= 24:
                    return series
                # Downsample evenly to 24 points keeping start and latest
                n = len(series)
                return [series[round(i * (n - 1) / 23)] for i in range(24)]

            def _build_cumulative_metrics(parent: dict[str, Any], kids: list[dict[str, Any]]) -> dict[str, Any] | None:
                members = [parent] + kids
                valid_metrics = [m["metrics"] for m in members if m.get("metrics")]
                if not valid_metrics:
                    return None
                if not kids:
                    return parent.get("metrics")

                cum_in = sum(m["totalInputTokens"] for m in valid_metrics)
                cum_cache = sum(m["totalCacheReadTokens"] for m in valid_metrics)
                cum_out = sum(m["totalOutputTokens"] for m in valid_metrics)
                cum_ctx = sum(m["currentContextTokens"] for m in valid_metrics)
                cum_ctx_limit = sum(
                    int(m.get("contextWindowLimit") or 512_000) for m in valid_metrics
                )
                cum_est_instr = sum(
                    int(m.get("estInstructionsTokens") or 0) for m in valid_metrics
                )
                cum_est_conv = sum(
                    int(m.get("estConversationTokens") or 0) for m in valid_metrics
                )
                cum_turns = sum(m["plannerTurns"] for m in valid_metrics)
                cum_steps = sum(m["stepCount"] for m in valid_metrics)
                prompt = cum_in + cum_cache
                hit = round((cum_cache / prompt) * 100.0, 1) if prompt > 0 else 0.0

                models: list[str] = []
                for mem in members:
                    mod = (mem.get("metrics") or {}).get("model") or ""
                    if mod and mod not in models:
                        models.append(mod)

                # Prefer currently running member with latest activity, else latest overall
                best_mem = max(
                    members,
                    key=lambda mem: (
                        1 if mem.get("runState") == "RUN_STATE_RUNNING" else 0,
                        (mem.get("metrics") or {}).get("lastActivityEpoch") or mem.get("updateEpoch") or 0.0,
                    ),
                )
                best_m = best_mem.get("metrics") or {}

                latest_act_mem = max(
                    members,
                    key=lambda mem: (mem.get("metrics") or {}).get("lastActivityEpoch") or mem.get("updateEpoch") or 0.0,
                )
                latest_m = latest_act_mem.get("metrics") or {}

                spark = _build_cumulative_sparkline([mem["id"] for mem in members])
                pm = parent.get("metrics") or {}
                return {
                    "model": (pm.get("model") or "") or (models[0] if models else ""),
                    "models": models,
                    "totalInputTokens": cum_in,
                    "totalCacheReadTokens": cum_cache,
                    "totalOutputTokens": cum_out,
                    "totalTokens": cum_in + cum_cache + cum_out,
                    "currentContextTokens": cum_ctx,
                    "contextWindowLimit": cum_ctx_limit,
                    "estInstructionsTokens": cum_est_instr,
                    "estConversationTokens": cum_est_conv,
                    "cacheHitPct": hit,
                    "plannerTurns": cum_turns,
                    "stepCount": cum_steps,
                    "lastTools": best_m.get("lastTools") or [],
                    "lastStepType": best_m.get("lastStepType") or "",
                    "lastStepStatus": best_m.get("lastStepStatus") or "",
                    "lastPlannerHadTools": bool(best_m.get("lastPlannerHadTools")),
                    "lastActivityAt": latest_m.get("lastActivityAt") or latest_act_mem.get("updateTime") or "",
                    "lastActivityEpoch": latest_m.get("lastActivityEpoch") or latest_act_mem.get("updateEpoch") or 0.0,
                    "sparkline": spark or pm.get("sparkline") or [],
                }

            raw_top_items: list[dict[str, Any]] = list(parents_by_id.values()) + unlinked_children
            top_items: list[dict[str, Any]] = []
            all_flat: list[dict[str, Any]] = []
            total_children_count = 0

            for x in raw_top_items:
                kids = children_by_parent.get(x["id"], [])
                root_ts = self._transcripts.get(x["id"])
                if root_ts and (root_ts.killed_swarm_workers or root_ts.killed_child_ids):
                    for ch in kids:
                        if (
                            ch["id"] in root_ts.killed_child_ids
                            or (
                                ch.get("childKind") == "swarm"
                                and ch.get("childLabel") in root_ts.killed_swarm_workers
                            )
                        ):
                            ch["isKilled"] = True
                            ch["runState"] = "RUN_STATE_IDLE"
                kids.sort(key=lambda ch: (priority.get(ch["runState"], 3), -ch["updateEpoch"]))
                swarm_count = sum(1 for ch in kids if ch.get("childKind") == "swarm")
                subagent_count = len(kids) - swarm_count
                active_kids = sum(1 for ch in kids if ch["runState"] == "RUN_STATE_RUNNING")
                eff_epoch = max(
                    [x.get("updateEpoch") or 0.0] + [ch.get("updateEpoch") or 0.0 for ch in kids]
                )
                is_live = (
                    x["runState"] in ("RUN_STATE_RUNNING", "RUN_STATE_CANCELLING")
                    or active_kids > 0
                )
                if cutoff_epoch > 0.0 and not is_live and eff_epoch < cutoff_epoch:
                    continue

                x["children"] = kids
                x["childrenCount"] = len(kids)
                x["hasChildren"] = len(kids) > 0
                x["swarmCount"] = swarm_count
                x["subagentCount"] = subagent_count
                x["activeChildrenCount"] = active_kids
                x["cumulativeMetrics"] = _build_cumulative_metrics(x, kids)
                x["effectiveUpdateEpoch"] = eff_epoch
                total_children_count += len(kids)
                top_items.append(x)
                all_flat.append(x)
                all_flat.extend(kids)

            top_items.sort(
                key=lambda x: (
                    0
                    if (x["runState"] == "RUN_STATE_RUNNING" or x["activeChildrenCount"] > 0)
                    else (1 if x["runState"] == "RUN_STATE_CANCELLING" else 2),
                    -x["effectiveUpdateEpoch"],
                )
            )

            window_usage = self._compute_window_usage(now)

            # Aggregate KPIs across all_flat (no double-counting)
            running_items = [x for x in all_flat if x["runState"] == "RUN_STATE_RUNNING"]
            cancelling_items = [
                x for x in all_flat if x["runState"] == "RUN_STATE_CANCELLING"
            ]

            def _sum_metrics(subset: list[dict[str, Any]]) -> dict[str, Any]:
                inp = sum((x["metrics"]["totalInputTokens"] if x["metrics"] else 0) for x in subset)
                cache = sum((x["metrics"]["totalCacheReadTokens"] if x["metrics"] else 0) for x in subset)
                out = sum((x["metrics"]["totalOutputTokens"] if x["metrics"] else 0) for x in subset)
                ctx = sum((x["metrics"]["currentContextTokens"] if x["metrics"] else 0) for x in subset)
                prompt = inp + cache
                hit = round((cache / prompt) * 100.0, 1) if prompt > 0 else 0.0
                return {
                    "inputTokens": inp,
                    "cacheReadTokens": cache,
                    "outputTokens": out,
                    "totalTokens": inp + cache + out,
                    "contextTokens": ctx,
                    "cacheHitPct": hit,
                }

            providers_payload = self._build_providers_payload_locked(
                now,
                raw_map=raw_providers,
                codex_snap=codex_snap,
                claude_snap=claude_snap,
            )
            visible_providers_set = set(providers_payload.get("visibleProviders") or [])
            cross_runs, cross_summary = self._build_cross_runs(
                top_items if "antigravity" in visible_providers_set else [],
                codex_snap if "codex" in visible_providers_set else {},
                claude_snap if "claude" in visible_providers_set else {},
            )

            snap = {
                "appTitle": "Token Monitor",
                "serverTime": datetime.now(timezone.utc).isoformat(),
                "serverEpoch": now,
                "mode": "hybrid" if self._api_ok else "disk",
                "apiConnected": self._api_ok,
                "apiError": "" if self._api_ok else self._api_error,
                "zeroTokenVerified": True,
                "range": range_key,
                "allLoaded": self._all_loaded,
                "uiTheme": _normalize_theme_id(self._accounts_cfg.get("uiTheme")) or DEFAULT_UI_THEME,
                "uiLang": _normalize_lang(self._accounts_cfg.get("uiLang")) or DEFAULT_UI_LANG,
                "uiTabs": self._get_ui_tabs_locked(),
                "accountSwitch": self._switch_summary(),
                "providers": providers_payload,
                "autoStart": bool(self._accounts_cfg.get("autoStart", True)),
                "themes": UI_THEMES,
                "plans": PLAN_TIERS,
                "summary": {
                    "totalTracked": len(top_items),
                    "totalChildren": total_children_count,
                    "runningCount": len(running_items),
                    "cancellingCount": len(cancelling_items),
                    "idleCount": len(all_flat) - len(running_items) - len(cancelling_items),
                    "activeTotals": _sum_metrics(running_items),
                    "allTotals": _sum_metrics(all_flat),
                },
                "windowUsage": window_usage,
                "conversations": top_items,
                "codex": codex_snap,
                "claude": claude_snap,
                "crossRuns": cross_runs,
                "crossSummary": cross_summary,
                "providerMeta": get_provider_meta(),
            }
            self._snapshot_cache[cache_key] = (time.time(), snap)
            return self._project_provider_snapshot(snap, provider, range_key)

    def _build_cross_runs(
        self,
        top_items: list[dict[str, Any]],
        codex_snap: dict[str, Any] | None,
        claude_snap: dict[str, Any] | None = None,
        *,
        extra_providers: dict[str, Any] | None = None,
        specs: Any = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        """Feed every provider's sessions to build_cross_runs.

        extra_providers maps a provider ID to its conversations, either as a list or as
        {"conversations": [...], "accounts": [...], "activeAccountId": "..."}.
        """
        blocks: dict[str, dict[str, Any]] = {
            "antigravity": {
                "conversations": top_items,
                "accounts": self._accounts_cfg.get("accounts"),
                "activeAccountId": self._accounts_cfg.get("activeAccountId") or "acc-1",
            },
            "codex": codex_snap or {},
            "claude": claude_snap or {},
        }
        for pid, block in (extra_providers or {}).items():
            blocks[pid] = block if isinstance(block, dict) else {"conversations": list(block or [])}
        recorded = {
            pid: monitor.outbound_signals() if blocks[pid].get("conversations") else {}
            for pid, monitor in (("codex", self._codex_monitor), ("claude", self._claude_monitor))
        }
        names = {
            pid: {str(a.get("id") or ""): str(a.get("name") or a.get("id") or "")
                  for a in block.get("accounts") or []}
            for pid, block in blocks.items()
        }

        def signals(provider: str, member_id: str) -> Any:
            if provider == "antigravity":
                state = self._transcripts.get(member_id)
                return (state.outbound_ids, state.outbound_invocations) if state else None
            return recorded.get(provider, {}).get(member_id.lower())

        def account_for(provider: str, conv: dict[str, Any]) -> tuple[str, str]:
            aid = str(conv.get("accountId") or blocks[provider].get("activeAccountId") or f"{provider}-1")
            updated = _cross_updated(conv)
            if provider == "antigravity" and updated > 0.0:
                aid = self._account_for_epoch(updated)
            return aid, names[provider].get(aid, aid)

        return build_cross_runs(
            {pid: block.get("conversations") or [] for pid, block in blocks.items()},
            specs=specs,
            signals=signals,
            account_for=account_for,
        )

    @staticmethod
    def _project_codex_detail_to_ag(detail: dict[str, Any]) -> dict[str, Any]:
        turns = detail.get("turns") or []
        ctx_used = int(detail.get("contextUsed") or 0)
        ctx_lim = int(detail.get("contextWindow") or _infer_context_window(detail.get("model") or "gpt-5"))
        first_base = 0
        history = []
        for idx, t in enumerate(turns, 1):
            t_in_raw = int(t.get("inputTokens") or 0)
            t_cached = min(int(t.get("cachedInputTokens") or 0), t_in_raw) if t_in_raw > 0 else int(t.get("cachedInputTokens") or 0)
            t_new_in = max(0, t_in_raw - t_cached)
            t_out = int(t.get("outputTokens") or 0)
            t_ctx = int(t.get("contextUsed") or t.get("totalTokens") or 0)
            if first_base == 0 and t_in_raw > 0:
                first_base = t_in_raw
            history.append(
                {
                    "step": int(t.get("index") or t.get("turn") or idx),
                    "at": str(t.get("timestamp") or ""),
                    "epoch": float(t.get("epoch") or 0.0),
                    "model": str(t.get("model") or detail.get("model") or ""),
                    "input": t_new_in,
                    "cache": t_cached,
                    "output": t_out,
                    "context": t_ctx,
                    "tools": list(t.get("tools") or []),
                }
            )
        est_instr = min(first_base, ctx_used)
        raw_in = int(detail.get("inputTokens") or 0)
        tot_cache = int(detail.get("cachedInputTokens") or 0)
        tot_in = max(0, raw_in - tot_cache)
        tot_out = int(detail.get("outputTokens") or 0)
        last_h = history[-1] if history else {}
        return {
            "id": detail["id"],
            "title": detail.get("title") or detail["id"],
            "runState": "RUN_STATE_RUNNING" if detail.get("isRunning") else "RUN_STATE_IDLE",
            "provider": "codex",
            "metrics": {
                "model": str(detail.get("model") or ""),
                "currentContextTokens": ctx_used,
                "contextWindowLimit": ctx_lim,
                "estInstructionsTokens": est_instr,
                "estConversationTokens": max(0, ctx_used - est_instr),
                "totalTokens": int(detail.get("totalTokens") or 0),
                "totalInputTokens": tot_in,
                "totalCacheReadTokens": tot_cache,
                "totalOutputTokens": tot_out,
                "cacheHitPct": float(detail.get("cacheHitPct") or 0.0),
                "plannerTurns": len(history),
                "stepCount": len(history),
                "lastTools": list(last_h.get("tools") or []),
                "lastTurn": {
                    "input": int(last_h.get("input") or 0),
                    "cache": int(last_h.get("cache") or 0),
                    "output": int(last_h.get("output") or 0),
                },
            },
            "history": history,
            "contextBreakdown": detail.get("contextBreakdown"),
        }

    @staticmethod
    def _project_claude_detail_to_ag(detail: dict[str, Any]) -> dict[str, Any]:
        turns = detail.get("turns") or []
        ctx_used = int(detail.get("contextUsed") or 0)
        ctx_lim = int(detail.get("contextWindow") or _infer_context_window(detail.get("model") or "claude-opus-5-6"))
        first_base = 0
        history = []
        for idx, t in enumerate(turns, 1):
            t_in = int(t.get("inputTokens") or 0)
            t_cache = int(t.get("cacheReadTokens") or 0) + int(t.get("cacheCreationTokens") or 0)
            t_out = int(t.get("outputTokens") or 0)
            t_ctx = int(t.get("contextUsed") or t.get("totalTokens") or 0)
            if first_base == 0 and (t_in + t_cache) > 0:
                first_base = t_in + t_cache
            history.append(
                {
                    "step": int(t.get("turn") or idx),
                    "at": str(t.get("timestamp") or ""),
                    "epoch": float(t.get("epoch") or 0.0),
                    "model": str(t.get("model") or detail.get("model") or ""),
                    "input": t_in,
                    "cache": t_cache,
                    "output": t_out,
                    "context": t_ctx,
                    "tools": list(t.get("tools") or []),
                }
            )
        est_instr = min(first_base, ctx_used)
        tot_in = int(detail.get("inputTokens") or 0)
        tot_cache = int(detail.get("cacheReadTokens") or 0) + int(detail.get("cacheCreationTokens") or 0)
        tot_out = int(detail.get("outputTokens") or 0)
        last_h = history[-1] if history else {}
        return {
            "id": detail["id"],
            "title": detail.get("title") or detail["id"],
            "runState": "RUN_STATE_RUNNING" if detail.get("isRunning") else "RUN_STATE_IDLE",
            "provider": "claude",
            "metrics": {
                "model": str(detail.get("model") or ""),
                "currentContextTokens": ctx_used,
                "contextWindowLimit": ctx_lim,
                "estInstructionsTokens": est_instr,
                "estConversationTokens": max(0, ctx_used - est_instr),
                "totalTokens": int(detail.get("totalTokens") or 0),
                "totalInputTokens": tot_in,
                "totalCacheReadTokens": tot_cache,
                "totalOutputTokens": tot_out,
                "cacheHitPct": float(detail.get("cacheHitPct") or 0.0),
                "plannerTurns": len(history),
                "stepCount": len(history),
                "lastTools": list(last_h.get("tools") or []),
                "lastTurn": {
                    "input": int(last_h.get("input") or 0),
                    "cache": int(last_h.get("cache") or 0),
                    "output": int(last_h.get("output") or 0),
                },
            },
            "history": history,
            "contextBreakdown": detail.get("contextBreakdown"),
        }

    def get_conversation_detail(self, conv_id: str, provider: str = "antigravity") -> dict[str, Any] | None:
        prov = self._normalize_provider(provider)

        def _try_ag() -> dict[str, Any] | None:
            if not re.fullmatch(r"[a-zA-Z0-9_-]{4,80}", conv_id):
                return None
            with self._lock:
                t_state = self._get_or_update_transcript(conv_id)
                if not t_state:
                    return None
                return {
                    "id": conv_id,
                    "provider": "antigravity",
                    "metrics": t_state.to_metrics(),
                    "history": t_state.history,
                }

        def _try_codex() -> dict[str, Any] | None:
            det = self.get_codex_conversation_detail(conv_id)
            return self._project_codex_detail_to_ag(det) if det else None

        def _try_claude() -> dict[str, Any] | None:
            det = self.get_claude_conversation_detail(conv_id)
            return self._project_claude_detail_to_ag(det) if det else None

        lookup_order = {
            "antigravity": (_try_ag, _try_codex, _try_claude),
            "codex": (_try_codex, _try_ag, _try_claude),
            "claude": (_try_claude, _try_ag, _try_codex),
        }[prov]
        for fn in lookup_order:
            res = fn()
            if res is not None:
                return res
        return None


def _cross_fingerprint(snap):
    """Only stable, user-visible cross-run fields belong in the SSE signature."""
    fields = ("id", "status", "updatedAt", "antigravityTokens", "codexTokens", "codexCount",
              "claudeTokens", "claudeCount", "claudeSharePct", "codexSharePct", "callerProvider",
              "calleeProviders", "providersInvolved", "providerTokens")
    edge_fields = ("callerProvider", "callerId", "calleeProvider", "calleeId", "confidence",
                   "callerMemberId", "callerRole", "matchSignal", "deltaSeconds")
    return snap.get("providerMeta"), [
        (tuple(run.get(k) for k in fields),
         [tuple(edge.get(k) for k in edge_fields) for edge in run.get("edges") or []])
        for run in snap.get("crossRuns") or []
    ]


def make_handler(engine: MonitorEngine):
    index_path = APP_DIR / "index.html"
    favicon_path = APP_DIR / "favicon.svg"
    assets_dir = (APP_DIR / "assets").resolve()
    themes_dir = (APP_DIR / "themes").resolve()
    provider_skins_dir = (themes_dir / "provider-skins").resolve()
    drafts_dir = (APP_DIR / "drafts").resolve()
    drafts_v2_dir = (APP_DIR / "drafts-v2").resolve()

    class MonitorHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            # Keep terminal quiet unless needed
            return

        def _send_json(
            self,
            obj: Any,
            status: int = 200,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for hk, hv in extra_headers.items():
                    self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(body)

        def _serve_static_in_dir(
            self,
            base_dir: Path,
            rel_name: str,
            allowed_exts: tuple[str, ...],
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            if (
                not rel_name
                or "/" in rel_name
                or "\\" in rel_name
                or ".." in rel_name
                or "\x00" in rel_name
            ):
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            ext = Path(rel_name).suffix.lower()
            if ext not in allowed_exts:
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            try:
                candidate = (base_dir / rel_name).resolve()
                if (
                    candidate.parent != base_dir
                    or candidate.suffix.lower() not in allowed_exts
                    or not candidate.is_file()
                ):
                    self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                    return
                content = candidate.read_bytes()
            except OSError:
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return

            ctype_map = {
                ".js": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".html": "text/html; charset=utf-8",
                ".svg": "image/svg+xml; charset=utf-8",
                ".png": "image/png",
                ".ico": "image/x-icon",
                ".json": "application/json; charset=utf-8",
            }
            ctype = ctype_map.get(ext, "application/octet-stream")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for hk, hv in extra_headers.items():
                    self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(content)

        def _inject_theme_head(self, raw_html: str) -> str:
            brand_head_links = (
                '<link rel="icon" type="image/svg+xml" href="/favicon.svg?v=3" />\n'
                '  <link rel="icon" type="image/png" sizes="192x192" href="/assets/logo-192.png?v=3" />\n'
                '  <link rel="shortcut icon" href="/favicon.ico?v=3" />\n'
                '  <link rel="manifest" href="/manifest.json?v=3" />'
            )
            icon_re = re.compile(
                r'<link\b[^>]*\brel=["\'](?:shortcut\s+)?icon["\'][^>]*>',
                re.IGNORECASE,
            )
            if icon_re.search(raw_html):
                raw_html = icon_re.sub(brand_head_links, raw_html, count=1)
            elif "</head>" in raw_html:
                raw_html = raw_html.replace("</head>", f"  {brand_head_links}\n</head>", 1)
            # Loaded before the body so English users never see the Turkish source text.
            if not re.search(r'<script\b[^>]*\bi18n\.js', raw_html):
                i18n_tag = f'<script src="/themes/i18n.js" data-ui-lang="{engine.get_ui_lang()}"></script>'
                if "</head>" in raw_html:
                    raw_html = raw_html.replace("</head>", f"  {i18n_tag}\n</head>", 1)
                else:
                    raw_html = i18n_tag + "\n" + raw_html
            bridge_tag = '<script src="/themes/provider-bridge.js"></script>'
            if 'src="/themes/provider-bridge.js"' not in raw_html and 'src="/provider-bridge.js"' not in raw_html:
                if "</head>" in raw_html:
                    raw_html = raw_html.replace("</head>", f"  {bridge_tag}\n</head>", 1)
                else:
                    raw_html = bridge_tag + "\n" + raw_html
            live_tag = '<script src="/__live.js" defer></script>'
            if 'src="/__live.js"' not in raw_html:
                if "</head>" in raw_html:
                    raw_html = raw_html.replace("</head>", f"  {live_tag}\n</head>", 1)
                else:
                    raw_html += live_tag
            return raw_html

        def _serve_theme_html_in_dir(
            self,
            base_dir: Path,
            rel_name: str,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
            if (
                not rel_name
                or "/" in rel_name
                or "\\" in rel_name
                or ".." in rel_name
                or "\x00" in rel_name
                or Path(rel_name).suffix.lower() != ".html"
            ):
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            try:
                candidate = (base_dir / rel_name).resolve()
                if candidate.parent != base_dir or not candidate.is_file():
                    self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                    return
                raw_html = candidate.read_text(encoding="utf-8")
            except OSError:
                self.send_error(HTTPStatus.NOT_FOUND, "File not found")
                return
            html = self._inject_theme_head(raw_html).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for hk, hv in extra_headers.items():
                    self.send_header(hk, hv)
            self.end_headers()
            self.wfile.write(html)

        def _resolve_request_provider(
            self, qs: dict[str, list[str]], payload: dict[str, Any] | None = None
        ) -> str:
            raw = (qs.get("provider") or [""])[0]
            if not raw:
                raw = self.headers.get("X-TM-Provider") or ""
            if not raw and isinstance(payload, dict):
                raw = payload.get("provider") or ""
            return engine._normalize_provider(raw)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path == "/api/health":
                self._send_json({
                    "ok": True,
                    "pid": os.getpid(),
                    "port": getattr(engine, "port", None),
                    "code": SERVER_CODE_FINGERPRINT,
                    "codeOnDisk": _code_fingerprint(),
                    "assets": _asset_fingerprint(),
                    "bootEpoch": SERVER_BOOT_EPOCH,
                })
                return

            if path == "/__live.js":
                body = LIVE_RELOAD_JS.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            if path in ("/", "/index.html"):
                chosen_theme: str | None = None
                if "theme" in qs:
                    q_val = (qs.get("theme") or [""])[0]
                    chosen_theme = _normalize_theme_id(q_val)
                    if not chosen_theme:
                        self.send_error(HTTPStatus.NOT_FOUND, "Theme not found")
                        return
                else:
                    cookie_val = _parse_cookie_value(self.headers.get("Cookie"), "ag_theme")
                    chosen_theme = _normalize_theme_id(cookie_val) or engine.get_ui_theme()

                theme_file = themes_dir / f"{chosen_theme}.html"
                try:
                    if theme_file.is_file():
                        raw_html = theme_file.read_text(encoding="utf-8")
                    else:
                        raw_html = index_path.read_text(encoding="utf-8")
                except OSError:
                    self.send_error(HTTPStatus.NOT_FOUND, "index.html not found")
                    return
                html = self._inject_theme_head(raw_html).encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-UI-Theme", chosen_theme)
                self.end_headers()
                self.wfile.write(html)
                return

            if path in ("/provider-bridge.js", "/themes/provider-bridge.js"):
                self._serve_static_in_dir(themes_dir, "provider-bridge.js", (".js",))
                return

            if path in ("/theme-switcher.js", "/themes/theme-switcher.js"):
                self._serve_static_in_dir(themes_dir, "theme-switcher.js", (".js",))
                return

            if path in ("/account-dnd.js", "/themes/account-dnd.js"):
                self._serve_static_in_dir(themes_dir, "account-dnd.js", (".js",))
                return

            if path in ("/i18n.js", "/themes/i18n.js"):
                self._serve_static_in_dir(themes_dir, "i18n.js", (".js",))
                return

            if path in ("/param-tooltips.js", "/themes/param-tooltips.js"):
                self._serve_static_in_dir(themes_dir, "param-tooltips.js", (".js",))
                return

            if path in ("/provider-tabs.js", "/themes/provider-tabs.js"):
                self._serve_static_in_dir(themes_dir, "provider-tabs.js", (".js",))
                return

            if path in ("/themes", "/themes/"):
                active_id = engine.get_ui_theme()
                self._serve_theme_html_in_dir(
                    themes_dir,
                    f"{active_id}.html",
                    extra_headers={"X-UI-Theme": active_id},
                )
                return

            if path.startswith("/themes/provider-skins/") or path.startswith("/provider-skins/"):
                prefix = "/themes/provider-skins/" if path.startswith("/themes/provider-skins/") else "/provider-skins/"
                rel_name = path[len(prefix):]
                self._serve_static_in_dir(provider_skins_dir, rel_name, (".css", ".js"))
                return

            if path.startswith("/themes/"):
                rel_name = path[len("/themes/"):]
                if rel_name.lower().endswith(".html"):
                    self._serve_theme_html_in_dir(themes_dir, rel_name)
                else:
                    self._serve_static_in_dir(themes_dir, rel_name, (".html", ".js"))
                return

            if path in ("/drafts", "/drafts/"):
                self._serve_static_in_dir(drafts_dir, "index.html", (".html",))
                return

            if path.startswith("/drafts/"):
                rel_name = path[len("/drafts/"):]
                self._serve_static_in_dir(drafts_dir, rel_name, (".html",))
                return

            if path in ("/drafts-v2", "/drafts-v2/"):
                self._serve_static_in_dir(drafts_v2_dir, "index.html", (".html",))
                return

            if path.startswith("/drafts-v2/"):
                rel_name = path[len("/drafts-v2/"):]
                self._serve_static_in_dir(drafts_v2_dir, rel_name, (".html",))
                return

            if path == "/api/ui/themes":
                self._send_json(
                    {
                        "uiTheme": engine.get_ui_theme(),
                        "uiLang": engine.get_ui_lang(),
                        "autoStart": engine.get_autostart_status().get("enabled", True),
                        "themes": UI_THEMES,
                    }
                )
                return

            if path == "/api/ui/lang":
                lang = engine.get_ui_lang()
                self._send_json(
                    {
                        "ok": True,
                        "lang": lang,
                        "uiLang": lang,
                        "supported": list(SUPPORTED_UI_LANGS),
                    }
                )
                return

            if path == "/api/ui/tabs":
                self._send_json(engine.get_ui_tabs())
                return

            if path == "/api/settings/autostart":
                self._send_json(engine.get_autostart_status())
                return

            if path == "/api/settings/providers":
                self._send_json(engine.get_provider_settings())
                return

            if path.startswith("/assets/"):
                rel_name = path[len("/assets/"):]
                self._serve_static_in_dir(
                    assets_dir,
                    rel_name,
                    (".svg", ".png", ".ico"),
                    extra_headers={"Cache-Control": "public, max-age=86400"},
                )
                return

            if path == "/manifest.json":
                icons: list[dict[str, Any]] = []
                if (assets_dir / "logo-192.png").is_file():
                    icons.append({"src": "/assets/logo-192.png?v=3", "sizes": "192x192", "type": "image/png"})
                if (assets_dir / "logo-512.png").is_file():
                    icons.append({"src": "/assets/logo-512.png?v=3", "sizes": "512x512", "type": "image/png"})
                icons.append({"src": "/favicon.svg?v=3", "sizes": "any", "type": "image/svg+xml"})
                self._send_json(
                    {
                        "name": "Token Monitor",
                        "short_name": "Token Monitor",
                        "description": "Zero-Token Multi-Provider AI Chat, Context & Quota Monitor",
                        "start_url": "/",
                        "display": "standalone",
                        "background_color": "#141416",
                        "theme_color": "#141416",
                        "icons": icons,
                    }
                )
                return

            if path == "/favicon.ico":
                ico_path = assets_dir / "logo.ico"
                if ico_path.is_file():
                    try:
                        ico_bytes = ico_path.read_bytes()
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", "image/x-icon")
                        self.send_header("Content-Length", str(len(ico_bytes)))
                        self.send_header("Cache-Control", "public, max-age=86400")
                        self.end_headers()
                        self.wfile.write(ico_bytes)
                        return
                    except OSError:
                        pass
                path = "/favicon.svg"

            if path == "/favicon.svg":
                try:
                    svg = favicon_path.read_bytes()
                except OSError:
                    self.send_error(HTTPStatus.NOT_FOUND, "favicon.svg not found")
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                self.send_header("Content-Length", str(len(svg)))
                self.send_header("Cache-Control", "public, max-age=86400")
                self.end_headers()
                self.wfile.write(svg)
                return

            if path == "/api/snapshot":
                limit = int((qs.get("limit") or ["60"])[0])
                include_archived = (qs.get("include_archived") or ["0"])[0] == "1"
                range_key = engine._normalize_range((qs.get("range") or ["7d"])[0])
                provider = self._resolve_request_provider(qs)
                snap = engine.get_snapshot(
                    limit=limit,
                    include_archived=include_archived,
                    range_key=range_key,
                    provider=provider,
                )
                self._send_json(snap)
                return

            if path in ("/api/accounts/switch/context", "/api/accounts/switch/preview"):
                if self._resolve_request_provider(qs) != "antigravity":
                    self._send_json({"ok": False, "code": "provider", "error": "Only Antigravity switches can be corrected"}, status=400)
                    return

                def number(name: str) -> float | None:
                    raw = (qs.get(name) or [""])[0]
                    try:
                        return float(raw) if raw else None
                    except ValueError:
                        return math.nan

                if path.endswith("/context"):
                    before = number("before")
                    if before is not None and not math.isfinite(before):
                        self._send_json({"ok": False, "code": "time", "error": "Invalid time"}, status=400)
                        return
                    res = engine.switch_context(before, short=(qs.get("short") or [""])[0] == "1")
                else:
                    res = engine.preview_switch_fix({
                        "accountId": (qs.get("accountId") or [""])[0],
                        "from": number("from"), "to": number("to"), "rev": (qs.get("rev") or [""])[0],
                    })
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path.startswith("/api/conversation/"):
                conv_id = unquote(path.split("/api/conversation/", 1)[1].strip("/"))
                provider = self._resolve_request_provider(qs)
                detail = engine.get_conversation_detail(conv_id, provider=provider)
                if detail is None:
                    self._send_json({"error": "Conversation transcript not found"}, status=404)
                else:
                    self._send_json(detail)
                return

            if path.startswith("/api/claude/conversation/"):
                conv_id = unquote(path.split("/api/claude/conversation/", 1)[1].strip("/"))
                detail = engine.get_claude_conversation_detail(conv_id)
                if detail is None:
                    self._send_json({"error": "Claude conversation not found"}, status=404)
                else:
                    self._send_json(detail)
                return

            if path.startswith("/api/codex/conversation/"):
                conv_id = path.split("/api/codex/conversation/", 1)[1].strip("/")
                detail = engine.get_codex_conversation_detail(conv_id)
                if detail is None:
                    self._send_json({"error": "Codex conversation not found"}, status=404)
                else:
                    self._send_json(detail)
                return

            if path == "/api/events":
                limit = int((qs.get("limit") or ["60"])[0])
                include_archived = (qs.get("include_archived") or ["0"])[0] == "1"
                range_key = engine._normalize_range((qs.get("range") or ["7d"])[0])
                provider = self._resolve_request_provider(qs)
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("X-Accel-Buffering", "no")
                self.end_headers()

                last_sig = ""
                last_ping = time.time()
                try:
                    while True:
                        cur_rev = engine.get_state_rev()
                        snap = engine.get_snapshot(
                            limit=limit,
                            include_archived=include_archived,
                            range_key=range_key,
                            provider=provider,
                        )
                        # Build a cheap fingerprint excluding serverTime/serverEpoch
                        wu = snap.get("windowUsage") or {}
                        lr = wu.get("learning") or {}
                        cdx = snap.get("codex") or {}
                        cld = snap.get("claude") or {}
                        prv = snap.get("providers") or {}
                        prv_items = prv.get("items") or {}
                        sig_payload = {
                            "activeProvider": snap.get("activeProvider"),
                            "mode": snap["mode"],
                            "range": snap.get("range"),
                            "uiTheme": snap.get("uiTheme"),
                            "uiLang": snap.get("uiLang"),
                            "uiTabs": snap.get("uiTabs"),
                            "accountSwitch": snap.get("accountSwitch"),
                            "providers": {
                                "visibleProviders": prv.get("visibleProviders"),
                                "visibleTabs": prv.get("visibleTabs"),
                                "singleProviderMode": prv.get("singleProviderMode"),
                                "primaryProvider": prv.get("primaryProvider"),
                                "effectiveActiveTab": prv.get("effectiveActiveTab"),
                                "items": {
                                    pid: (
                                        (prv_items.get(pid) or {}).get("detected"),
                                        (prv_items.get(pid) or {}).get("visible"),
                                        (prv_items.get(pid) or {}).get("visibility"),
                                        (prv_items.get(pid) or {}).get("activePath"),
                                        (prv_items.get(pid) or {}).get("customPath"),
                                        (prv_items.get(pid) or {}).get("detectionSource"),
                                        (prv_items.get(pid) or {}).get("binaryFound"),
                                        (prv_items.get(pid) or {}).get("sessionsCount"),
                                        (prv_items.get(pid) or {}).get("accounts"),
                                    )
                                    for pid in VALID_PROVIDERS
                                },
                            },
                            "summary": snap["summary"],
                            "acc": [
                                (
                                    a["id"],
                                    a["name"],
                                    a["isActive"],
                                    a.get("plan"),
                                    a.get("limit5h"),
                                    a.get("limit7d"),
                                    a["last5h"].get("remainPct"),
                                    a["last7d"].get("remainPct"),
                                    a.get("sharedMode"),
                                    a.get("sharedAccountEffective"),
                                    a.get("sharedAccountSource"),
                                    a.get("externalUsageDetected"),
                                    a.get("externalJumpCount"),
                                    a.get("externalReason"),
                                )
                                for a in (wu.get("accounts") or [])
                            ],
                            "learn": (
                                lr.get("quotaModel"),
                                sorted((lr.get("modelMultipliers") or {}).items()),
                                lr.get("observationCount"),
                                lr.get("pairCount"),
                                lr.get("limit5h"),
                                lr.get("limit7d"),
                                lr.get("statusText"),
                            ),
                            "convs": [
                                (
                                    c["id"],
                                    c["runState"],
                                    c.get("effectiveUpdateEpoch", c["updateEpoch"]),
                                    c.get("childrenCount", 0),
                                    c.get("activeChildrenCount", 0),
                                    c["cumulativeMetrics"]["totalTokens"] if c.get("cumulativeMetrics") else (c["metrics"]["totalTokens"] if c["metrics"] else 0),
                                    c["cumulativeMetrics"]["stepCount"] if c.get("cumulativeMetrics") else (c["metrics"]["stepCount"] if c["metrics"] else 0),
                                    [
                                        (
                                            ch["id"],
                                            ch["runState"],
                                            ch["metrics"]["totalTokens"] if ch.get("metrics") else 0,
                                            ch["metrics"]["stepCount"] if ch.get("metrics") else 0,
                                        )
                                        for ch in (c.get("children") or [])
                                    ],
                                )
                                for c in snap["conversations"]
                            ],
                            "codex": {
                                "available": cdx.get("available"),
                                "activeAccountId": cdx.get("activeAccountId"),
                                "summary": cdx.get("summary"),
                                "accounts": [
                                    _codex_account_fingerprint(ca) for ca in (cdx.get("accounts") or [])
                                ],
                                "convs": [
                                    (
                                        cc.get("id"),
                                        cc.get("status"),
                                        cc.get("effectiveUpdatedEpoch", cc.get("updatedEpoch")),
                                        (cc.get("cumulative") or {}).get("totalTokens", cc.get("totalTokens")),
                                        (cc.get("cumulative") or {}).get("turns", cc.get("turns")),
                                        len(cc.get("subagents") or []),
                                        [
                                            (
                                                sc.get("id"),
                                                sc.get("status"),
                                                sc.get("totalTokens"),
                                                sc.get("turns"),
                                            )
                                            for sc in (cc.get("subagents") or [])
                                        ],
                                    )
                                    for cc in (cdx.get("conversations") or [])
                                ],
                            },
                            "claude": {
                                **{k: cld.get(k) for k in ("available", "projectsDir", "sessionsCount", "status",
                                    "activeAccountId", "warnThresholdPct", "belowThreshold", "quotaStatus",
                                    "quotaMode", "summary", "models", "localProfile", "olsEstimate")},
                                "accounts": [(a["id"], a) for a in cld.get("accounts", [])],
                                "convs": [(c["id"], c["status"], c.get("effectiveUpdatedEpoch"), c["cumulative"],
                                           c.get("title"), c.get("model"), c.get("effort"), c.get("costUsd"),
                                           c.get("weightedTokens"), c.get("peakContextUsed"), c.get("promptCount"),
                                           c.get("gitBranch"), c.get("advisorModel"), c.get("accountUuid"),
                                           c.get("sidechainTurns"), c.get("sidechainTokens"),
                                           c.get("lastTaskEvent"), c.get("crossLink"),
                                           [(s["id"], s["status"], s["updatedEpoch"], s["totalTokens"], s["turns"],
                                             s.get("model"), s.get("effort"), s.get("title"), s.get("agentId"),
                                             s.get("costUsd"), s.get("lastTaskEvent"), s.get("weightedTokens"),
                                             s.get("peakContextUsed"), s.get("promptCount"))
                                            for s in c.get("subagents", [])])
                                          for c in cld.get("conversations", [])],
                            },
                            "crossSummary": snap.get("crossSummary"),
                            "crossRuns": _cross_fingerprint(snap),
                        }
                        sig = json.dumps(sig_payload, separators=(",", ":"))
                        now = time.time()
                        if sig != last_sig:
                            last_sig = sig
                            last_ping = now
                            payload = json.dumps(snap, ensure_ascii=False)
                            msg = f"event: snapshot\ndata: {payload}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                        elif now - last_ping >= 10.0:
                            last_ping = now
                            ping = f"event: ping\ndata: {{\"t\": {now:.3f}}}\n\n".encode("utf-8")
                            self.wfile.write(ping)
                            self.wfile.flush()
                        engine.wait_for_state_change(cur_rev, timeout=1.5)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

        def _check_post_security(self) -> tuple[bool, str]:
            """Localhost CSRF / cross-origin guard for state-mutating POST requests."""
            sec_site = str(self.headers.get("Sec-Fetch-Site") or "").strip().lower()
            if sec_site == "cross-site":
                return False, "Cross-site POST requests are forbidden"

            host_hdr = str(self.headers.get("Host") or "").strip().lower()
            if host_hdr:
                if host_hdr.startswith("["):
                    host_only = host_hdr.split("]", 1)[0] + "]"
                else:
                    host_only = host_hdr.split(":", 1)[0]
                if host_only not in ("127.0.0.1", "localhost", "[::1]", "::1"):
                    return False, "Non-local Host header rejected"

            origin_hdr = str(self.headers.get("Origin") or "").strip()
            ctype = str(self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if origin_hdr:
                if origin_hdr.lower() == "null":
                    if sec_site and sec_site not in ("none", "same-origin"):
                        return False, "Untrusted null Origin rejected"
                else:
                    try:
                        op = urlparse(origin_hdr)
                    except Exception:
                        return False, "Malformed Origin header"
                    o_host = (op.hostname or "").lower()
                    if op.scheme not in ("http", "https") or o_host not in ("127.0.0.1", "localhost", "::1"):
                        return False, "Cross-origin POST rejected"
                    srv_port = getattr(engine, "port", None) or getattr(self.server, "server_port", None)
                    origin_port = op.port if op.port is not None else (443 if op.scheme == "https" else 80)
                    if srv_port and origin_port != srv_port:
                        return False, "Origin port mismatch rejected"
                if ctype != "application/json":
                    return False, "Browser Origin POST requires Content-Type: application/json"

            if ctype and ctype in (
                "text/plain",
                "application/x-www-form-urlencoded",
                "multipart/form-data",
            ):
                return False, "Browser simple-request Content-Type rejected; use application/json"
            if ctype and ctype != "application/json":
                return False, f"Unsupported Content-Type '{ctype}'; expected application/json"
            return True, ""

        def do_POST(self) -> None:
            ok_sec, sec_err = self._check_post_security()
            if not ok_sec:
                self._send_json({"ok": False, "error": sec_err}, status=403)
                return
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            try:
                lengths = self.headers.get_all("Content-Length", ["0"])
                if len(lengths) != 1 or not re.fullmatch(r"[0-9]+", lengths[0].strip()):
                    self.close_connection = True
                    self._send_json({"error": "Invalid Content-Length"}, status=400)
                    return
                digits = lengths[0].strip().lstrip("0") or "0"
                if len(digits) > 7 or int(digits) > 1_048_576:
                    self.close_connection = True
                    self._send_json({"error": "Payload Too Large"}, status=413)
                    return
                length = int(digits)
                raw = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                self._send_json({"error": "Invalid JSON"}, status=400)
                return
            if not isinstance(payload, dict):
                self._send_json({"error": "JSON object required"}, status=400)
                return

            provider = self._resolve_request_provider(qs, payload)

            def _with_claude_learning(res_obj: dict[str, Any]) -> dict[str, Any]:
                if isinstance(res_obj, dict) and "olsEstimate" in res_obj and "learning" not in res_obj:
                    return {**res_obj, "learning": engine._claude_ols_to_ag_learning(res_obj.get("olsEstimate"))}
                return res_obj

            if path == "/api/quota/sync":
                if provider == "claude":
                    res = _with_claude_learning(engine.calibrate_claude_quota(payload))
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex uses exact telemetry and does not support manual quota calibration"}
                else:
                    res = engine.sync_quota(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/quota/reset":
                if provider == "claude":
                    res = _with_claude_learning(engine.reset_claude_quota(payload))
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex uses exact telemetry and does not support manual quota reset"}
                else:
                    res = engine.reset_quota(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/switch":
                if provider == "claude":
                    res = engine.activate_claude_account(payload)
                elif provider == "codex":
                    res = engine.switch_codex_account(payload)
                else:
                    res = engine.switch_account(str(payload.get("accountId", "")))
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path in ("/api/accounts/switch/correct", "/api/accounts/switch/undo"):
                if provider != "antigravity":
                    res = {"ok": False, "code": "provider", "error": "Only Antigravity switches can be corrected"}
                elif path.endswith("/undo"):
                    res = engine.undo_switch_fix(payload)
                else:
                    res = engine.correct_switch(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/update":
                if provider == "claude":
                    res = engine.update_claude_limits(payload)
                elif provider == "codex":
                    res = engine.update_codex_account(payload)
                else:
                    res = engine.update_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/add":
                if provider == "claude":
                    res = engine.add_claude_account(payload)
                elif provider == "codex":
                    res = engine.add_codex_account(payload)
                else:
                    res = engine.add_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/delete":
                if provider == "claude":
                    res = engine.delete_claude_account(payload)
                elif provider == "codex":
                    res = engine.delete_codex_account(payload)
                else:
                    res = engine.delete_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/reorder":
                if provider == "claude":
                    res = engine.reorder_claude_accounts(payload)
                elif provider == "codex":
                    res = engine.reorder_codex_accounts(payload)
                else:
                    res = engine.reorder_accounts(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/calibrate":
                if provider == "claude":
                    res = _with_claude_learning(engine.calibrate_claude_quota(payload))
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex uses exact telemetry and does not support manual calibration"}
                else:
                    res = engine.calibrate_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/apply-learned":
                if provider == "claude":
                    res = _with_claude_learning(engine.apply_claude_learned_limits(payload))
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex uses exact telemetry and has no learned limits"}
                else:
                    res = engine.apply_learned_limits(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/observations/add":
                if provider == "claude":
                    res = _with_claude_learning(engine.observe_claude_quota(payload))
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex does not accept manual observations"}
                else:
                    res = engine.add_observation(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/observations/delete":
                if provider == "claude":
                    res = _with_claude_learning(
                        engine.observe_claude_quota({"action": "delete", "id": str(payload.get("id") or "")})
                    )
                elif provider == "codex":
                    res = {"ok": False, "error": "Codex has no manual observations"}
                else:
                    res = engine.delete_observation(str(payload.get("id", "")))
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/ui/theme":
                res = engine.set_ui_theme(payload)
                if res.get("ok"):
                    cookie_hdr = (
                        f"ag_theme={res['uiTheme']}; Path=/; Max-Age=31536000; SameSite=Lax"
                    )
                    self._send_json(res, status=200, extra_headers={"Set-Cookie": cookie_hdr})
                else:
                    self._send_json(res, status=400)
                return

            if path == "/api/ui/lang":
                res = engine.set_ui_lang(payload)
                if res.get("ok"):
                    cookie_hdr = (
                        f"ag_lang={res['uiLang']}; Path=/; Max-Age=31536000; SameSite=Lax"
                    )
                    self._send_json(res, status=200, extra_headers={"Set-Cookie": cookie_hdr})
                else:
                    self._send_json(res, status=400)
                return

            if path == "/api/ui/tabs":
                res = engine.set_ui_tabs(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path.startswith("/api/claude/"):
                routes = {
                    "accounts/add": engine.add_claude_account,
                    "accounts/rename": engine.rename_claude_account,
                    "accounts/update": engine.rename_claude_account,
                    "accounts/delete": engine.delete_claude_account,
                    "accounts/activate": engine.activate_claude_account,
                    "accounts/switch": engine.activate_claude_account,
                    "accounts/reorder": engine.reorder_claude_accounts,
                    "accounts/limits": engine.update_claude_limits,
                    "accounts/observe": engine.observe_claude_quota,
                    "observations": engine.observe_claude_quota,
                    "observations/delete": engine.observe_claude_quota,
                    "calibrate": engine.calibrate_claude_quota,
                    "reset-quota": engine.reset_claude_quota,
                    "apply-learned": engine.apply_claude_learned_limits,
                }
                action = routes.get(path[len("/api/claude/"):])
                if action:
                    if path == "/api/claude/observations/delete":
                        payload["action"] = "delete"
                    res = action(payload)
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

            if path == "/api/codex/accounts/switch":
                res = engine.switch_codex_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path == "/api/codex/accounts/add":
                res = engine.add_codex_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path == "/api/codex/accounts/update":
                res = engine.update_codex_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path == "/api/codex/accounts/delete":
                res = engine.delete_codex_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path == "/api/codex/accounts/reorder":
                res = engine.reorder_codex_accounts(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            if path == "/api/settings/autostart":
                if "enabled" not in payload:
                    self._send_json({"ok": False, "error": "enabled boolean required"}, status=400)
                    return
                res = engine.set_autostart(bool(payload.get("enabled")))
                self._send_json(res, status=200 if res.get("ok") else 500)
                return

            if path == "/api/settings/providers":
                res = engine.set_provider_settings(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    return MonitorHandler


def main() -> None:
    if sys.stdout is None or sys.stderr is None:
        # pythonw without redirection: keep crash traces instead of discarding them.
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            _log_fh = open(LOG_DIR / "server.log", "a", encoding="utf-8", buffering=1)
        except OSError:
            _log_fh = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = _log_fh
        if sys.stderr is None:
            sys.stderr = _log_fh
    for _stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(_stream, "reconfigure"):
                _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    parser = argparse.ArgumentParser(description="Token Monitor — Zero-Token Multi-Provider Live Monitor")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8765")),
        help="Bind port (default: 8765)",
    )
    parser.add_argument(
        "--brain-dir",
        default=None,
        help="Path to Antigravity brain directory",
    )
    parser.add_argument(
        "--codex-dir",
        default=None,
        help="Path to Codex sessions directory",
    )
    parser.add_argument(
        "--claude-dir",
        default=None,
        help="Path to Claude projects directory",
    )
    parser.add_argument(
        "--accounts-file",
        default=str(ACCOUNTS_FILE),
        help="Path to persistent accounts.json configuration file",
    )
    parser.add_argument(
        "--turns-file",
        default=str(TURNS_HISTORY_FILE),
        help="Path to persistent turns_history.jsonl file",
    )
    parser.add_argument(
        "--backfill-turns",
        action="store_true",
        help="Backfill all historical numeric turn metrics into turns_history.jsonl and exit",
    )
    parser.add_argument(
        "--autostart",
        choices=("on", "off"),
        default=None,
        help="Enable or disable OS login autostart and exit",
    )
    parser.add_argument(
        "--no-autostart-sync",
        action="store_true",
        help="Skip syncing OS login autostart entry on server boot",
    )
    args = parser.parse_args()

    cli_brain_explicit = args.brain_dir is not None
    cli_codex_explicit = args.codex_dir is not None
    cli_claude_explicit = args.claude_dir is not None
    engine = MonitorEngine(
        Path(args.brain_dir) if cli_brain_explicit else DEFAULT_BRAIN_DIR,
        accounts_file=Path(args.accounts_file),
        turns_history_file=Path(args.turns_file),
        codex_dir=Path(args.codex_dir) if cli_codex_explicit else DEFAULT_CODEX_DIR,
        claude_dir=Path(args.claude_dir) if cli_claude_explicit else DEFAULT_CLAUDE_DIR,
        cli_brain_explicit=cli_brain_explicit,
        cli_codex_explicit=cli_codex_explicit,
        cli_claude_explicit=cli_claude_explicit,
    )
    engine.port = args.port
    if args.autostart is not None:
        res = engine.set_autostart(args.autostart == "on")
        print(json.dumps(res, ensure_ascii=False, indent=2), flush=True)
        return
    if args.backfill_turns:
        stats = engine.backfill_turns_history()
        print(json.dumps(stats, ensure_ascii=False, indent=2), flush=True)
        return
    if (
        not args.no_autostart_sync
        and Path(args.accounts_file).resolve() == ACCOUNTS_FILE.resolve()
    ):
        engine.sync_autostart_on_boot()
    engine.start_warmup()

    class _MonitorHTTPServer(ThreadingHTTPServer):
        daemon_threads = True
        # One page load opens more connections at once than the default backlog of 5 can hold.
        request_queue_size = 64
        # On Windows SO_REUSEADDR lets a 2nd server silently bind the same port, so a stale
        # instance keeps answering. Use exclusive binding there instead.
        allow_reuse_address = sys.platform != "win32"

        def server_bind(self) -> None:
            if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()

        def handle_error(self, request: Any, client_address: Any) -> None:
            exc = sys.exc_info()[1]
            if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
                return
            super().handle_error(request, client_address)

    try:
        server = _MonitorHTTPServer((args.host, args.port), make_handler(engine))
    except OSError as exc:
        print(f"[Token Monitor] Port {args.port} kullanımda / bind hatası: {exc}", file=sys.stderr, flush=True)
        sys.exit(3)
    mode = (
        f"API + Disk ({engine.ls_address})"
        if (engine.ls_address and engine.csrf_token)
        else "Disk Modu (Bağımsız)"
    )
    print(f"[Token Monitor] http://{args.host}:{args.port} | Mod: {mode} | 0 Token", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Token Monitor] Kapatılıyor...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
