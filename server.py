#!/usr/bin/env python3
"""
Antigravity Live Monitor — Zero-Token Chat & Token Tracker Backend.

Reads:
  1. Local Antigravity ConversationService (HTTP+JSON) when ANTIGRAVITY_LS_ADDRESS
     and ANTIGRAVITY_CSRF_TOKEN are present.
  2. Local transcript.jsonl files under ~/.gemini/antigravity/brain/<id>/
     using incremental byte-offset tailing (zero re-parsing of unchanged files).

Consumes 0 LLM tokens. Uses only Python 3 standard library.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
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
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape as _xml_escape

APP_DIR = Path(__file__).resolve().parent
DEFAULT_BRAIN_DIR = Path.home() / ".gemini" / "antigravity" / "brain"
ACCOUNTS_FILE = APP_DIR / "accounts.json"
TURNS_HISTORY_FILE = APP_DIR / "turns_history.jsonl"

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
MAX_OBSERVATION_HISTORY = 5000

USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.DOTALL)
UUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
SENDER_UUID_RE = re.compile(
    r"sender=([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"
)
SWARM_ROLE_RE = re.compile(r"for @([a-zA-Z0-9_-]+)\)")
SYS_CONTENT_RE = re.compile(r"content=(.*?)(?:</SYSTEM_MESSAGE>|$)", re.DOTALL)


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
        s = ts.rstrip("Z")
        if "." in s:
            head, frac = s.split(".", 1)
            frac = (frac[:6]).ljust(6, "0")
            s = f"{head}.{frac}"
        dt = datetime.fromisoformat(s).replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except Exception:
        return 0.0


class TranscriptState:
    """Incrementally maintained telemetry for a single conversation's transcript.jsonl."""

    __slots__ = (
        "conv_id",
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
        "killed_swarm_workers",
        "killed_child_ids",
        "history",
        "pending_ledger_turns",
    )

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
        self.killed_swarm_workers: set[str] = set()
        self.killed_child_ids: set[str] = set()
        self.history: list[dict[str, Any]] = []
        self.pending_ledger_turns: list[dict[str, Any]] = []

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
        self.killed_swarm_workers = set()
        self.killed_child_ids = set()
        self.history = []
        self.pending_ledger_turns = []

    def update(self) -> bool:
        """Read only newly appended lines from transcript.jsonl. Returns True if changed."""
        try:
            st = self.path.stat()
        except OSError:
            return False

        if st.st_size == self.size and st.st_mtime_ns == self.mtime_ns:
            return False

        if st.st_size < self.offset:
            self.reset()

        changed = False
        try:
            with self.path.open("rb") as f:
                f.seek(self.offset)
                raw = f.read()
        except OSError:
            return False

        if not raw:
            self.size = st.st_size
            self.mtime_ns = st.st_mtime_ns
            return False

        # Only consume complete newline-terminated lines so partial writes aren't corrupted
        last_nl = raw.rfind(b"\n")
        if last_nl == -1:
            return False

        chunk = raw[: last_nl + 1]
        self.offset += len(chunk)
        self.size = st.st_size
        self.mtime_ns = st.st_mtime_ns

        for line_bytes in chunk.splitlines():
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
            # Fast pre-filter: skip heavy json.loads on large GENERIC tool-output lines
            need_sys = not (self.detected_kind and self.parent_id_hint and self.child_label)
            if (
                b'"PLANNER_RESPONSE"' not in line_bytes
                and b'"USER_INPUT"' not in line_bytes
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

                tool_calls = rec.get("tool_calls") or []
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
                    if tname == "swarm":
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
                # Keep last 500 turns in memory per conversation for accurate 5h/7d windows
                if len(self.history) > 500:
                    self.history = self.history[-500:]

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


def _normalize_ls_address(raw: str) -> str:
    addr = (raw or "").strip()
    if addr.lower().startswith("localhost:"):
        return "127.0.0.1:" + addr.split(":", 1)[1]
    if addr.lower() == "localhost":
        return "127.0.0.1"
    return addr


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
    PRIOR_W_CACHE = 0.027
    PRIOR_W_OUT = 1.0
    DEFAULT_LIMIT_5H = 10_100_000
    DEFAULT_LIMIT_7D = 29_500_000
    MIN_ACCOUNTS = 1
    MAX_ACCOUNTS = 16

    def __init__(
        self,
        brain_dir: Path,
        accounts_file: Path = ACCOUNTS_FILE,
        turns_history_file: Path = TURNS_HISTORY_FILE,
    ) -> None:
        self.brain_dir = brain_dir
        self.accounts_file = accounts_file
        self.turns_history_file = turns_history_file
        self.port = 8765
        self.ls_address = _normalize_ls_address(
            os.environ.get("ANTIGRAVITY_LS_ADDRESS", "")
        )
        self.csrf_token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
        self._lock = threading.Lock()
        self._transcripts: dict[str, TranscriptState] = {}
        self._conv_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._last_api_convs: tuple[float, list[dict[str, Any]]] | None = None
        self._known_parents: dict[str, tuple[str, str]] = {}
        self._window_cache: tuple[float, dict[str, Any]] | None = None
        self._snapshot_cache: dict[tuple[str, int, bool], tuple[float, dict[str, Any]]] = {}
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
        self._ledger_lock = threading.Lock()
        self._ledger_key: tuple[int, int] | None = None
        self._ledger_turns: list[_Turn] = []
        self._ledger_seen: set[tuple[str, int]] = set()
        self._grouped_turns: tuple[Any, list[_Turn], _AccountTurns] | None = None
        self._ledger_max_turn: dict[str, int] = self._load_ledger_index()

    def _load_ledger_index(self) -> dict[str, int]:
        """Build the append index and quota cache together in a single ledger scan."""
        index: dict[str, int] = {}
        turns: list[_Turn] = []
        seen: set[tuple[str, int]] = set()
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
                        if not _is_claude_model(model):
                            ts = float(rec["ts"])
                            if not math.isfinite(ts):
                                continue
                            turns.append((
                                ts, _extract_model_family(model), int(rec.get("in") or 0),
                                int(rec.get("cache") or 0), int(rec.get("out") or 0),
                            ))
                        seen.add((cid, trn))
                    except (KeyError, TypeError, ValueError, OverflowError):
                        continue
        except OSError:
            self._ledger_key = None
            self._ledger_turns = []
            self._ledger_seen = set()
        else:
            turns.sort(key=lambda t: t[0])
            self._ledger_key = (stat.st_mtime_ns, stat.st_size)
            self._ledger_turns = turns
            self._ledger_seen = seen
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
        for turn in turns:
            aid = self._account_for_epoch(turn[0])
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
        """Preload 7-day transcripts and recent disk conversations in background."""
        try:
            now = time.time()
            self._discover_recent_disk_conversations(limit=60)
            with self._lock:
                self._compute_window_usage(now)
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
            "modelMultipliers": {},
            "anchorFamily": "",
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
                }
                for i in range(1, 5)
            ],
            "switches": [{"accountId": "acc-1", "at": now}],
            "observations": [],
        }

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

    def _load_accounts_cfg(self) -> dict[str, Any]:
        if self.accounts_file.exists():
            try:
                data = json.loads(self.accounts_file.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("accounts"):
                    for acc in data["accounts"]:
                        if isinstance(acc, dict) and acc.get("plan") not in PLAN_BY_ID:
                            acc["plan"] = "pro"
                    valid_ids = {
                        a["id"] for a in data["accounts"] if isinstance(a, dict) and a.get("id")
                    }
                    if valid_ids and data.get("activeAccountId") not in valid_ids:
                        data["activeAccountId"] = data["accounts"][0]["id"]
                    data["uiTheme"] = _normalize_theme_id(data.get("uiTheme")) or DEFAULT_UI_THEME
                    data["uiLang"] = _normalize_lang(data.get("uiLang")) or DEFAULT_UI_LANG
                    if not isinstance(data.get("autoStart"), bool):
                        data["autoStart"] = True
                    return data
            except Exception:
                pass
        cfg = self._default_accounts_cfg()
        self._save_accounts_cfg(cfg)
        return cfg

    def _save_accounts_cfg(self, cfg: dict[str, Any]) -> bool:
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

                ps_script = (
                    "$ws = New-Object -ComObject WScript.Shell; "
                    f"$s = $ws.CreateShortcut({_ps_quote(str(entry_path))}); "
                    f"$s.TargetPath = {_ps_quote(str(pyw))}; "
                    f"$s.Arguments = {_ps_quote(f'\"{server_py}\" --port {port}')}; "
                    f"$s.WorkingDirectory = {_ps_quote(str(APP_DIR.resolve()))}; "
                    f"$s.IconLocation = {_ps_quote(ico_loc)}; "
                    "$s.WindowStyle = 7; "
                    "$s.Description = 'Antigravity Live Monitor (Arka Plan Sunucusu)'; "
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
                    "Name=Antigravity Live Monitor\n"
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
        if enabled and not entry_path.exists():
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
                self._accounts_cfg["activeAccountId"] = account_id
                self._accounts_cfg.setdefault("switches", []).append(
                    {"accountId": account_id, "at": time.time()}
                )
                # Keep last MAX_SWITCH_HISTORY switches
                if len(self._accounts_cfg["switches"]) > MAX_SWITCH_HISTORY:
                    self._accounts_cfg["switches"] = self._accounts_cfg["switches"][-MAX_SWITCH_HISTORY:]
                self._save_accounts_cfg(self._accounts_cfg)
                self._invalidate_caches()
            return {"ok": True, "activeAccountId": account_id}

    def update_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            acc_id = payload.get("accountId")
            updated_acc: dict[str, Any] | None = None
            if acc_id:
                for acc in self._accounts_cfg["accounts"]:
                    if acc["id"] == acc_id:
                        updated_acc = acc
                        if "name" in payload and str(payload["name"]).strip():
                            acc["name"] = str(payload["name"]).strip()[:40]
                        if "plan" in payload and payload["plan"] is not None:
                            new_plan = str(payload["plan"]).strip()
                            if new_plan not in PLAN_BY_ID:
                                return {"error": f"Invalid plan: {new_plan}"}
                            old_plan = str(acc.get("plan") or "pro")
                            old_plan_info = PLAN_BY_ID.get(old_plan, PLAN_BY_ID["pro"])
                            new_plan_info = PLAN_BY_ID[new_plan]
                            learned = (
                                self._analyze_observations()
                                if (new_plan != "custom" and new_plan != old_plan)
                                else None
                            )
                            acc["plan"] = new_plan
                            if learned is not None:
                                new_mult = float(new_plan_info["multiplier"])
                                old_mult = old_plan_info.get("multiplier")
                                for lim_key, learn_key, def_lim in (
                                    ("limit5h", "limit5h", self.DEFAULT_LIMIT_5H),
                                    ("limit7d", "limit7d", self.DEFAULT_LIMIT_7D),
                                ):
                                    learned_base = int(learned.get(learn_key) or 0)
                                    if learned_base > 0:
                                        base_lim = float(learned_base)
                                    elif old_mult is not None and float(old_mult) > 0 and acc.get(lim_key):
                                        base_lim = float(acc[lim_key]) / float(old_mult)
                                    else:
                                        base_lim = float(def_lim)
                                    acc[lim_key] = max(100_000, int(round(base_lim * new_mult)))
                        if "limit5h" in payload and payload["limit5h"] is not None and not isinstance(payload["limit5h"], bool):
                            try:
                                v5 = int(payload["limit5h"])
                                if v5 > 0:
                                    acc["limit5h"] = v5
                            except (TypeError, ValueError):
                                pass
                        if "limit7d" in payload and payload["limit7d"] is not None and not isinstance(payload["limit7d"], bool):
                            try:
                                v7 = int(payload["limit7d"])
                                if v7 > 0:
                                    acc["limit7d"] = v7
                            except (TypeError, ValueError):
                                pass
                        break
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            res: dict[str, Any] = {"ok": True}
            if updated_acc is not None:
                res["accountId"] = updated_acc["id"]
                res["plan"] = updated_acc.get("plan", "pro")
                res["limit5h"] = updated_acc.get("limit5h", self.DEFAULT_LIMIT_5H)
                res["limit7d"] = updated_acc.get("limit7d", self.DEFAULT_LIMIT_7D)
            return res

    def add_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/add — Create a new account profile."""
        with self._lock:
            accounts = self._accounts_cfg.setdefault("accounts", [])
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

            learned = self._analyze_observations() if plan_id != "custom" else {}
            mult = plan_info.get("multiplier")
            mult_f = float(mult) if mult is not None else 1.0

            def _resolve_limit(field: str, default_lim: int) -> int:
                raw_lim = payload.get(field)
                if raw_lim is not None and not isinstance(raw_lim, bool):
                    try:
                        v = int(raw_lim)
                        if v > 0:
                            return v
                    except (TypeError, ValueError):
                        pass
                if plan_id != "custom":
                    learned_base = int(learned.get(field) or 0)
                    base_lim = float(learned_base) if learned_base > 0 else float(default_lim)
                    return max(100_000, int(round(base_lim * mult_f)))
                return default_lim

            now = time.time()
            new_acc = {
                "id": new_id,
                "name": raw_name,
                "plan": plan_id,
                "limit5h": _resolve_limit("limit5h", self.DEFAULT_LIMIT_5H),
                "limit7d": _resolve_limit("limit7d", self.DEFAULT_LIMIT_7D),
                "reset5hEpoch": now,
                "reset7dEpoch": now,
                "offset5h": 0,
                "offset7d": 0,
                "offset5hAt": 0.0,
                "offset7dAt": 0.0,
            }
            accounts.append(new_acc)
            if not self._accounts_cfg.get("activeAccountId"):
                self._accounts_cfg["activeAccountId"] = new_id
                self._accounts_cfg.setdefault("switches", []).append(
                    {"accountId": new_id, "at": now}
                )
            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {"ok": True, "account": new_acc}

    def delete_account(self, payload: dict[str, Any]) -> dict[str, Any]:
        """POST /api/accounts/delete — Remove an account profile (min 1 must remain)."""
        acc_id = str(payload.get("accountId") or "").strip()
        if not acc_id:
            return {"error": "accountId required"}
        with self._lock:
            accounts = self._accounts_cfg.get("accounts") or []
            if len(accounts) <= self.MIN_ACCOUNTS:
                return {"error": "En az 1 hesap kalmalıdır"}
            idx = next((i for i, a in enumerate(accounts) if a.get("id") == acc_id), -1)
            if idx == -1:
                return {"error": "Account not found"}

            accounts.pop(idx)
            if self._accounts_cfg.get("activeAccountId") == acc_id:
                new_active_id = accounts[0]["id"]
                self._accounts_cfg["activeAccountId"] = new_active_id
                self._accounts_cfg.setdefault("switches", []).append(
                    {"accountId": new_active_id, "at": time.time()}
                )
                if len(self._accounts_cfg["switches"]) > MAX_SWITCH_HISTORY:
                    self._accounts_cfg["switches"] = self._accounts_cfg["switches"][-MAX_SWITCH_HISTORY:]

            self._save_accounts_cfg(self._accounts_cfg)
            self._invalidate_caches()
            return {
                "ok": True,
                "deletedAccountId": acc_id,
                "activeAccountId": self._accounts_cfg.get("activeAccountId"),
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

    def _analyze_observations(self) -> dict[str, Any]:
        """
        Automatic weighted quota optimizer (pure Python stdlib).

        Learn token weights, relative family costs and Pro limits for both windows.
        Direct interval turns provide only the family mix, not the snapshot delta.

        Reset-aware: never forms a delta pair crossing a reset marker (isReset=True),
        an account's reset5hEpoch/reset7dEpoch, or a remaining % increase.
        Past pairs before a reset remain intact and keep contributing to learning.
        """
        obs_list = list(self._accounts_cfg.get("observations") or [])
        obs_list.sort(key=lambda x: float(x.get("at") or 0.0))

        accounts = self._accounts_cfg.get("accounts") or []
        acc_by_id = {a["id"]: a for a in accounts}
        acc_names = {a["id"]: a["name"] for a in accounts}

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
            win_obs = [o for o in obs_list if o.get("window") == win]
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
            grid_c = (0.0, 0.015, 0.027, 0.05, 0.10, 0.15, 0.25, 0.40, 0.60, 0.80, 1.0)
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
        model_multipliers = {anchor_family: 1.0} if anchor_family else {}
        model_multipliers.update(
            (f, round(math.exp(lf), 2)) for f, lf in zip(active_fams, log_f)
        )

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
        obs_count = len(non_reset_obs)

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
                }
            )

        # Compact Turkish status line
        if obs_count == 0:
            status_text = (
                f"Otomatik ağırlık (varsayılan): In 1.0x · Cache {best_wc:.2f}x · "
                f"Out {best_wo:.1f}x • Gözlem bekleniyor"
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
            "baseLimit5h": limit5h,
            "baseLimit7d": limit7d,
            "basePlan": "pro",
            "consistencyPct": consistency_pct,
            "observationCount": obs_count,
            "pairCount": total_pairs,
            "statusText": status_text,
            "recent": recent_obs,
        }

    def _reconstruct_window_by_family(
        self, aid: str, win: str, anchor_at: float, reset_ep: float, snap: dict[str, Any],
    ) -> dict[str, Any]:
        """Recover a legacy snapshot's family mix without rewriting the observation."""
        times, rows = self._turns_by_account().get(aid, ([], []))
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
        if win == "5h":
            turns = _active_5h_session(turns, anchor_at)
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

    def _apply_learned_to_cfg(self, learned: dict[str, Any]) -> None:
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
            if base_5h > 0:
                a["limit5h"] = max(100_000, int(round(base_5h * mult_f)))
            if base_7d > 0:
                a["limit7d"] = max(100_000, int(round(base_7d * mult_f)))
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
        if not self.ls_address or not self.csrf_token:
            if update_health:
                self._api_ok = False
                self._api_error = "ANTIGRAVITY_LS_ADDRESS / CSRF env bulunamadı (Disk modu aktif)"
            return None

        now = time.time()
        if now < self._api_retry_after:
            return None

        url = f"http://{self.ls_address}/product.v1.ConversationService/{method}"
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
            with urllib.request.urlopen(req, timeout=1.2) as resp:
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
        learned = self._analyze_observations()
        acc_windows = self._compute_account_windows(now, learned=learned)
        active_id = self._accounts_cfg.get("activeAccountId", "acc-1")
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

    def get_snapshot(
        self,
        limit: int = 60,
        include_archived: bool = False,
        range_key: str = "7d",
    ) -> dict[str, Any]:
        range_key = self._normalize_range(range_key)
        cache_key = (range_key, limit, include_archived)
        cache_ttl = 2.0 if range_key == "all" else 1.0
        now = time.time()
        cached_snap = self._snapshot_cache.get(cache_key)
        if cached_snap and (now - cached_snap[0]) < cache_ttl:
            return cached_snap[1]

        api_convs = self._list_api_conversations(
            limit=limit, include_archived=include_archived
        )

        # Lazy-load unseen disk transcripts for the requested window outside self._lock
        disk_ids_for_range = self._discover_disk_conversations_by_range(range_key, now)
        self._preload_missing_transcripts(disk_ids_for_range)
        if range_key == "all":
            self._all_loaded = True

        with self._lock:
            now = time.time()
            cached_snap = self._snapshot_cache.get(cache_key)
            if cached_snap and (now - cached_snap[0]) < cache_ttl:
                return cached_snap[1]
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

            snap = {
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
            }
            self._snapshot_cache[cache_key] = (time.time(), snap)
            return snap

    def get_conversation_detail(self, conv_id: str) -> dict[str, Any] | None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{4,80}", conv_id):
            return None
        with self._lock:
            t_state = self._get_or_update_transcript(conv_id)
            if not t_state:
                return None
            return {
                "id": conv_id,
                "metrics": t_state.to_metrics(),
                "history": t_state.history,
            }


def make_handler(engine: MonitorEngine):
    index_path = APP_DIR / "index.html"
    favicon_path = APP_DIR / "favicon.svg"
    assets_dir = (APP_DIR / "assets").resolve()
    themes_dir = (APP_DIR / "themes").resolve()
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

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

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
                        html = theme_file.read_bytes()
                    else:
                        html = index_path.read_bytes()
                except OSError:
                    self.send_error(HTTPStatus.NOT_FOUND, "index.html not found")
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-UI-Theme", chosen_theme)
                self.end_headers()
                self.wfile.write(html)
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

            if path in ("/themes", "/themes/"):
                active_id = engine.get_ui_theme()
                self._serve_static_in_dir(
                    themes_dir,
                    f"{active_id}.html",
                    (".html",),
                    extra_headers={"X-UI-Theme": active_id},
                )
                return

            if path.startswith("/themes/"):
                rel_name = path[len("/themes/"):]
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

            if path == "/api/settings/autostart":
                self._send_json(engine.get_autostart_status())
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
                    icons.append({"src": "/assets/logo-192.png", "sizes": "192x192", "type": "image/png"})
                if (assets_dir / "logo-512.png").is_file():
                    icons.append({"src": "/assets/logo-512.png", "sizes": "512x512", "type": "image/png"})
                icons.append({"src": "/favicon.svg", "sizes": "any", "type": "image/svg+xml"})
                self._send_json(
                    {
                        "name": "Antigravity Live Monitor",
                        "short_name": "AG Monitor",
                        "description": "Zero-Token Antigravity Chat, Context & Quota Monitor",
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
                snap = engine.get_snapshot(
                    limit=limit,
                    include_archived=include_archived,
                    range_key=range_key,
                )
                self._send_json(snap)
                return

            if path.startswith("/api/conversation/"):
                conv_id = path.split("/api/conversation/", 1)[1].strip("/")
                detail = engine.get_conversation_detail(conv_id)
                if detail is None:
                    self._send_json({"error": "Conversation transcript not found"}, status=404)
                else:
                    self._send_json(detail)
                return

            if path == "/api/events":
                limit = int((qs.get("limit") or ["60"])[0])
                include_archived = (qs.get("include_archived") or ["0"])[0] == "1"
                range_key = engine._normalize_range((qs.get("range") or ["7d"])[0])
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
                        )
                        # Build a cheap fingerprint excluding serverTime/serverEpoch
                        wu = snap.get("windowUsage") or {}
                        lr = wu.get("learning") or {}
                        sig_payload = {
                            "mode": snap["mode"],
                            "range": snap.get("range"),
                            "uiTheme": snap.get("uiTheme"),
                            "uiLang": snap.get("uiLang"),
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

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length) if length > 0 else b"{}"
                payload = json.loads(raw.decode("utf-8", errors="replace"))
            except Exception:
                self._send_json({"error": "Invalid JSON"}, status=400)
                return
            if not isinstance(payload, dict):
                self._send_json({"error": "JSON object required"}, status=400)
                return

            if path == "/api/quota/sync":
                res = engine.sync_quota(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/quota/reset":
                res = engine.reset_quota(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/switch":
                res = engine.switch_account(str(payload.get("accountId", "")))
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/update":
                res = engine.update_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/add":
                res = engine.add_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/delete":
                res = engine.delete_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/reorder":
                res = engine.reorder_accounts(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/calibrate":
                res = engine.calibrate_account(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/accounts/apply-learned":
                res = engine.apply_learned_limits(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/observations/add":
                res = engine.add_observation(payload)
                self._send_json(res, status=200 if res.get("ok") else 400)
                return
            if path == "/api/observations/delete":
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

            if path == "/api/settings/autostart":
                if "enabled" not in payload:
                    self._send_json({"ok": False, "error": "enabled boolean required"}, status=400)
                    return
                res = engine.set_autostart(bool(payload.get("enabled")))
                self._send_json(res, status=200 if res.get("ok") else 500)
                return

            self.send_error(HTTPStatus.NOT_FOUND, "Not found")

    return MonitorHandler


def main() -> None:
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")

    parser = argparse.ArgumentParser(description="Antigravity Zero-Token Live Monitor")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "8765")),
        help="Bind port (default: 8765)",
    )
    parser.add_argument(
        "--brain-dir",
        default=str(DEFAULT_BRAIN_DIR),
        help="Path to Antigravity brain directory",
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

    engine = MonitorEngine(
        Path(args.brain_dir),
        accounts_file=Path(args.accounts_file),
        turns_history_file=Path(args.turns_file),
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
    server = ThreadingHTTPServer((args.host, args.port), make_handler(engine))
    server.daemon_threads = True
    mode = (
        f"API + Disk ({engine.ls_address})"
        if (engine.ls_address and engine.csrf_token)
        else "Disk Modu (Bağımsız)"
    )
    print(f"[Antigravity Monitor] http://{args.host}:{args.port} | Mod: {mode} | 0 Token", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Antigravity Monitor] Kapatılıyor...", flush=True)
        server.server_close()


if __name__ == "__main__":
    main()
