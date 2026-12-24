"""Regression tests for Codex quota accuracy, freshness and external-usage detection.

Everything runs inside temporary directories. Live transcripts and accounts.json are never touched.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import server  # noqa: E402

SESSION_A = "d0000000-0000-4000-8000-00000000000a"
SESSION_B = "d0000000-0000-4000-8000-00000000000b"
EPHEMERAL_ID = "d0000000-0000-4000-8000-00000000000e"
AG_ID = "a0000000-0000-4000-8000-000000000001"
ACCOUNTS = [{"id": "codex-1", "name": "Codex 1"}]
AGE_2H_28M = 2 * 3600 + 28 * 60

PROJECTED_FIELDS = (
    "lastUpdatedAt", "snapshotAgeSeconds", "quotaSource", "reset5hExpired", "reset7dExpired",
    "used5hPct", "used7dPct", "limitId", "rateLimitReachedType",
    "externalUsageDetected", "externalJumpCount", "lastExternalJumpAt",
)

# Runs provider-bridge.js against a minimal page with one heading and one account card.
BRIDGE_HARNESS = r"""
const fs = require("fs"), vm = require("vm");
const flush = async () => { for (let i = 0; i < 5; i++) await new Promise(r => setImmediate(r)); };

let delivered = "claude"; // the provider whose snapshot was last handed to the page
const headingWrites = [];
class El {
  constructor() {
    this.dataset = {}; this.children = []; this.childNodes = [];
    this.className = ""; this.id = ""; this.text = ""; this.title = ""; this.parent = null;
  }
  get textContent() { return this.text; }
  set textContent(value) {
    this.text = value;
    if (this === heading) headingWrites.push([delivered, value]);
  }
  setAttribute() {}
  appendChild(el) { el.parent = this; this.children.push(el); return el; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter(c => c !== this); }
  closest() { return null; }
  freshness() { return this.children.filter(c => c.className.includes("tm-native-freshness")); }
  querySelector(sel) { return sel === ".tm-native-freshness" ? this.freshness()[0] || null : null; }
}
const heading = new El(), card = new El(), head = new El();
heading.text = "Claude Hesapları";
card.dataset.accountId = "claude-1";

const document = {
  readyState: "complete", documentElement: { dataset: {}, lang: "tr" }, head, body: new El(),
  addEventListener() {}, createElement: () => new El(), querySelector: () => null,
  getElementById: id => head.children.find(c => c.id === id) || null,
  querySelectorAll: sel => sel === "[data-tm-accounts-title]" ? [heading]
    : sel === "[data-account-id]" ? [card]
    : sel === ".tm-native-freshness" ? card.freshness() : []
};
const streams = [], requests = [];
class FakeEventSource {
  constructor(url) { this.url = url; this.readyState = 1; this.handlers = []; streams.push(this); }
  addEventListener(type, fn) { this.handlers.push([type, fn]); }
  removeEventListener() {}
  close() { this.readyState = 2; }
  send(snap) {
    for (const [type, fn] of this.handlers) if (type === "snapshot") fn({ data: JSON.stringify(snap) });
  }
}
class FakeEvent { constructor(type, init) { this.type = type; Object.assign(this, init); } }
const sandbox = {
  document, URL, queueMicrotask, setTimeout, setInterval: () => 0,
  EventSource: FakeEventSource, MessageEvent: FakeEvent, CustomEvent: FakeEvent,
  MutationObserver: class { observe() {} },
  location: { origin: "http://127.0.0.1" },
  localStorage: { getItem: key => key === "tm_active_tab" ? "claude" : null },
  fetch: url => new Promise(resolve => requests.push({ url, resolve })),
  addEventListener() {}, dispatchEvent() {}, scrollTo() {}
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.env.TM_BRIDGE_PATH, "utf8"), sandbox);

const bridge = sandbox.__TM_BRIDGE, root = document.documentElement.dataset;
const ago = seconds => new Date(Date.now() - seconds * 1000).toISOString();
const snapshot = (provider, account) => ({
  activeProvider: provider, serverEpoch: Date.now() / 1000, conversations: [],
  providers: { items: {}, visibleProviders: ["antigravity", "codex", "claude"] },
  windowUsage: { accounts: [account] }
});
let painted = null;
function paint(snap) {
  painted = snap.activeProvider;
  card.children = [];
  card.dataset.accountId = snap.windowUsage.accounts[0].id;
}
const state = () => ({
  heading: heading.text, painted, rendered: bridge.getRenderedProvider(),
  switching: root.tmProviderSwitching ?? null, lines: card.freshness().map(line => line.text)
});
async function answer(snap) {
  delivered = snap.activeProvider;
  requests.at(-1).resolve({ ok: true, text: async () => JSON.stringify(snap) });
  await flush();
  return state();
}
function freshness(seconds, externalUsageDetected, lang) {
  const { state, text, title } = bridge.codexFreshness({ lastUpdatedAt: ago(seconds), externalUsageDetected }, { lang });
  return { state, text, title };
}

(async () => {
  const out = {};
  const page = new sandbox.EventSource("/api/events?range=7d");
  page.addEventListener("snapshot", ev => paint(JSON.parse(ev.data)));
  streams[0].send(snapshot("claude", { id: "claude-1" }));
  await flush();
  out.claude = state();

  // Overview is drawn by provider-tabs.js, so the native page keeps the Claude cards underneath.
  root.tmActiveTab = "overview";
  bridge.refreshHeadings();
  await flush();
  out.overview = state();

  root.tmActiveTab = "codex";
  bridge.setProvider("codex");
  bridge.refreshHeadings();
  bridge.polishCodexDom();
  streams[0].send(snapshot("claude", { id: "claude-1" }));
  streams.at(-1).send(snapshot("claude", { id: "claude-1" }));
  await flush();
  out.pending = state();
  out.requestUrl = requests.at(-1).url;
  out.codex = await answer(snapshot("codex", { id: "codex-1", lastUpdatedAt: ago(8880), externalUsageDetected: false }));

  bridge.setProvider("antigravity");
  await flush();
  out.leaving = state();
  out.antigravity = await answer(snapshot("antigravity", { id: "acc-1" }));

  out.headingWrites = headingWrites;
  out.freshness = {
    recent: freshness(600, true, "tr"), recentExternal: freshness(1200, true, "tr"),
    stale: freshness(8880, false, "tr"), staleEn: freshness(8880, false, "en"),
    external: freshness(8880, true, "tr"), externalEn: freshness(8880, true, "en")
  };
  console.log(JSON.stringify(out));
})();
"""


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _limits(used5: float | None, used7: float | None, reset5: float = 0, reset7: float = 0, *,
            limit_id: str = "codex", reached: str | None = None, plan: str = "plus") -> dict:
    """Raw rate_limits block. A None percentage makes that window null."""
    def window(used: float | None, minutes: int, resets: float) -> dict | None:
        return None if used is None else {
            "used_percent": used, "window_minutes": minutes, "resets_at": int(resets)}

    return {"limit_id": limit_id, "plan_type": plan, "rate_limit_reached_type": reached,
            "primary": window(used5, 300, reset5), "secondary": window(used7, 10080, reset7)}


def _token_count(epoch: float, limits: dict | None, info: dict | None = None) -> dict:
    return {"type": "event_msg", "timestamp": _iso(epoch),
            "payload": {"type": "token_count", "info": info, "rate_limits": limits}}


class CodexQuotaCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.now = time.time()
        self.reset5 = self.now + 3600.0
        self.reset7 = self.now + 3 * 86400.0
        self.new_home()

    def new_home(self) -> None:
        """Start from empty session and task folders."""
        home = Path(tempfile.mkdtemp(dir=self.root))
        self.sessions = home / "sessions"
        self.brain = home / "brain"
        self.sessions.mkdir()
        self.brain.mkdir()

    def write_session(self, sid: str, events: list[tuple[float, dict | None, int | None]]) -> Path:
        """events: (epoch, raw limits, tokens of the turn). Tokens None writes info=null."""
        start = events[0][0] - 5.0
        records = [{"type": "session_meta", "timestamp": _iso(start),
                    "payload": {"id": sid, "timestamp": _iso(start), "cwd": "/workspace/sample", "source": "cli"}}]
        total = 0
        for epoch, limits, tokens in events:
            info = None
            if tokens is not None:
                total += tokens
                info = {"model_context_window": 200_000,
                        "total_token_usage": self.usage(total), "last_token_usage": self.usage(tokens)}
            records.append(_token_count(epoch, limits, info))
        path = self.sessions / f"rollout-{sid}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        os.utime(path, (events[-1][0], events[-1][0]))
        return path

    @staticmethod
    def usage(total: int) -> dict:
        output = total // 6
        return {"input_tokens": total - output, "cached_input_tokens": total // 3, "output_tokens": output,
                "reasoning_output_tokens": 0, "total_tokens": total}

    def write_ephemeral(self, finished_at: float, tokens: int | None = 5000, sid: str = EPHEMERAL_ID) -> None:
        path = self.brain / AG_ID / ".system_generated" / "tasks" / "task-1.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        footer = f"tokens used\n{tokens:,}\n" if (tokens is not None and tokens > 0) else ""
        path.write_bytes((
            "OpenAI Codex v0.1.0\n--------\nworkdir: /workspace/sample\nmodel: gpt-5-codex\n"
            f"session id: {sid}\n--------\nuser\nInspect the build output\n\n"
            f"{footer}").encode("utf-8"))
        os.utime(path, (finished_at, finished_at))

    def monitor(self) -> server.CodexMonitor:
        return server.CodexMonitor(sessions_dir=self.sessions, brain_dir=self.brain)

    def snapshot(self, monitor: server.CodexMonitor | None = None, now: float | None = None) -> dict:
        return (monitor or self.monitor()).get_snapshot(now or self.now, ACCOUNTS, "codex-1", [])

    def account(self, monitor: server.CodexMonitor | None = None, now: float | None = None) -> dict:
        return self.snapshot(monitor, now)["accounts"][0]

    def limits(self, used5: float | None, used7: float | None, **kwargs) -> dict:
        """Limits inside the current reset windows of this test."""
        return _limits(used5, used7, self.reset5, self.reset7, **kwargs)

    def merge(self, *observations: tuple[float, dict]) -> tuple[float, str, dict]:
        entry = None
        for epoch, raw in observations:
            entry = server._merge_codex_rate_limits(
                entry, epoch, _iso(epoch), server._normalize_codex_rate_limits(raw))
        return entry

    def run_bridge(self) -> dict:
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed")
        proc = subprocess.run(
            [node, "-"], input=BRIDGE_HARNESS, capture_output=True, encoding="utf-8", timeout=60,
            env={**os.environ, "TM_BRIDGE_PATH": str(PROJECT_DIR / "themes" / "provider-bridge.js")})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)


class QuotaWindowTests(CodexQuotaCase):
    def test_expired_resets_at_returns_100_pct_and_expired_flag(self) -> None:
        past, future = self.now - 60.0, self.now + 1800.0
        for name, reset5, reset7 in (("5h", past, future), ("7d", future, past), ("both", past, past)):
            with self.subTest(expired=name):
                self.new_home()
                self.write_session(SESSION_A, [(self.now - 7200, _limits(80, 30, reset5, reset7), 1200)])
                acc = self.account()
                expired5, expired7 = reset5 == past, reset7 == past
                self.assertEqual(
                    (acc["reset5hExpired"], acc["used5hPct"], acc["remaining5hPct"]),
                    (expired5, 0.0 if expired5 else 80.0, 100.0 if expired5 else 20.0))
                self.assertEqual(
                    (acc["reset7dExpired"], acc["used7dPct"], acc["remaining7dPct"]),
                    (expired7, 0.0 if expired7 else 30.0, 100.0 if expired7 else 70.0))

    def test_null_window_premium_event_preserves_codex_windows_and_records_reached_type(self) -> None:
        reached = "workspace_member_credits_depleted"
        codex = (self.now - 600, self.limits(42, 17))
        premium = _limits(None, None, limit_id="premium", reached=reached, plan="")
        for name, premium_at in (("after", self.now - 60), ("before", self.now - 900)):
            with self.subTest(premium=name):
                self.new_home()
                events = sorted([(*codex, 1200), (premium_at, premium, None)], key=lambda e: e[0])
                self.write_session(SESSION_A, events)
                acc = self.account()
                self.assertEqual((acc["used5hPct"], acc["used7dPct"]), (42.0, 17.0))
                self.assertEqual((acc["limitId"], acc["planType"]), ("codex", "plus"))
                self.assertEqual(acc["rateLimitReachedType"], reached)
                # The percentages are as old as the event that reported them
                self.assertEqual(acc["lastUpdatedAt"], _iso(codex[0]))

    def test_distinct_non_null_limit_ids_do_not_overwrite_primary_codex_bucket(self) -> None:
        early, late = self.now - 600, self.now - 300
        codex, other = self.limits(40, 20), self.limits(95, 90, limit_id="codex_bengalfox")
        for name, first, second in (("codex first", codex, other), ("codex last", other, codex)):
            with self.subTest(order=name):
                _, _, merged = self.merge((early, first), (late, second))
                self.assertEqual(merged["limitId"], "codex")
                self.assertEqual(merged["primary"]["usedPercent"], 40.0)
                self.assertEqual(merged["secondary"]["usedPercent"], 20.0)

                self.new_home()
                self.write_session(SESSION_A, [(early, first, 1200), (late, second, 1200)])
                acc = self.account()
                self.assertEqual((acc["limitId"], acc["used5hPct"], acc["used7dPct"]), ("codex", 40.0, 20.0))

        # An event without an id is the same bucket as "codex"
        _, _, merged = self.merge((early, codex), (late, self.limits(41, 21, limit_id="")))
        self.assertEqual((merged["limitId"], merged["primary"]["usedPercent"]), ("codex", 41.0))

    def test_parallel_out_of_order_events_keep_max_used_within_same_window(self) -> None:
        self.write_session(SESSION_A, [(self.now - 600, self.limits(30, 12), 1200)])
        self.write_session(SESSION_B, [(self.now - 590, self.limits(26, 11), 1200)])
        acc = self.account()
        self.assertEqual((acc["used5hPct"], acc["used7dPct"]), (30.0, 12.0))
        self.assertEqual(acc["lastUpdatedAt"], _iso(self.now - 590))

        # A later reset is a new window, where lower usage is genuine
        renewed = _limits(3, 12, self.reset5 + 5 * 3600, self.reset7)
        _, _, merged = self.merge((self.now - 600, self.limits(30, 12)), (self.now - 60, renewed))
        self.assertEqual(merged["primary"]["usedPercent"], 3.0)

    def test_prefilter_never_skips_token_count_or_rate_limits_with_whitespace(self) -> None:
        at = self.now - 600
        body = {"type": "token_count", "info": None}
        quoted = json.dumps(_token_count(at, self.limits(99, 99)))
        lines = [
            json.dumps(_token_count(at, self.limits(10, 1)), separators=(" ,  ", "  :\t")),
            json.dumps({"timestamp": _iso(at + 1), "type": "event", "msg": {**body, "rate_limits": self.limits(11, 1)}}),
            json.dumps({"timestamp": _iso(at + 2), **body, "rate_limits": self.limits(12, 1)}),
            json.dumps({"timestamp": _iso(at + 3), "type": "event_msg",
                        "payload": {"type": "quota_update", "rate_limits": self.limits(13, 1)}}),
            # A tool output that merely quotes such a record is not an observation
            json.dumps({"timestamp": _iso(at + 4), "type": "response_item",
                        "payload": {"type": "function_call_output", "output": quoted}}),
        ]
        raw = ("\n".join(lines) + "\n").encode("utf-8")

        plain = self.sessions / f"rollout-{SESSION_A}.jsonl"
        plain.write_bytes(raw)
        compressed = self.sessions / f"rollout-{SESSION_B}.jsonl.zst"
        compressed.write_bytes(b"compressed")
        # The decompressor is replaced, so the .zst path is covered without the zstd binary
        unzstd = mock.Mock(return_value=SimpleNamespace(returncode=0, stdout=raw))
        with mock.patch.object(server.shutil, "which", return_value="zstd"), \
                mock.patch.object(server.subprocess, "run", unzstd):
            for path in (plain, compressed):
                with self.subTest(file=path.suffix):
                    state = server.CodexTranscriptState(path)
                    self.assertTrue(state.update())
                    used = [limits["primary"]["usedPercent"] for _, _, limits, _ in state.rate_limit_events]
                    self.assertEqual(used, [10.0, 11.0, 12.0, 13.0])
                    self.assertEqual(state.last_rate_limits["primary"]["usedPercent"], 13.0)
        unzstd.assert_called_once()


class FreshnessTests(CodexQuotaCase):
    def test_projected_codex_snapshot_preserves_last_updated_at_and_staleness_fields(self) -> None:
        self.reset5 = self.now - 60
        self.write_session(SESSION_A, [
            (self.now - 9000, self.limits(10, 5), 1200),
            (self.now - 5400, self.limits(30, 9, reached="primary"), 1200)])
        accounts_file = self.root / "accounts.json"
        accounts_file.write_text(json.dumps({
            "activeAccountId": "acc-1", "accounts": [{"id": "acc-1", "name": "AG 1", "plan": "pro"}],
            "switches": [], "observations": [],
            "codexAccounts": ACCOUNTS, "codexActiveAccountId": "codex-1", "codexSwitches": [],
        }), encoding="utf-8")
        claude = self.root / "claude"
        claude.mkdir()
        with mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": "", "ANTIGRAVITY_CSRF_TOKEN": ""}):
            engine = server.MonitorEngine(
                brain_dir=self.brain, accounts_file=accounts_file, turns_history_file=self.root / "turns.jsonl",
                codex_dir=self.sessions, claude_dir=claude,
                cli_brain_explicit=True, cli_codex_explicit=True, cli_claude_explicit=True)
            snap = engine.get_snapshot(range_key="all", provider="codex")

        source, projected = snap["codex"]["accounts"][0], snap["windowUsage"]["accounts"][0]
        self.assertEqual({k: projected[k] for k in PROJECTED_FIELDS}, {k: source[k] for k in PROJECTED_FIELDS})
        self.assertEqual(projected["lastUpdatedAt"], _iso(self.now - 5400))
        self.assertEqual((projected["quotaSource"], projected["limitId"]), ("local_jsonl", "codex"))
        self.assertEqual((projected["reset5hExpired"], projected["reset7dExpired"]), (True, False))
        self.assertEqual((projected["used5hPct"], projected["used7dPct"]), (0.0, 9.0))
        self.assertEqual(projected["rateLimitReachedType"], "primary")
        self.assertTrue(projected["externalUsageDetected"])

    def test_stale_snapshot_flag_triggers_after_threshold(self) -> None:
        self.assertIsNone(self.account()["snapshotAgeSeconds"])
        self.write_session(SESSION_A, [(self.now - AGE_2H_28M, self.limits(20, 5), 1200)])
        acc = self.account()
        self.assertEqual(acc["snapshotAgeSeconds"], AGE_2H_28M)
        self.assertEqual((acc["quotaSource"], acc["hasTelemetry"]), ("local_jsonl", True))
        self.assertFalse(acc["externalUsageDetected"])

        shown = self.run_bridge()["freshness"]
        self.assertEqual({name: info["state"] for name, info in shown.items()}, {
            "recent": "fresh", "recentExternal": "stale", "stale": "stale", "staleEn": "stale",
            "external": "external", "externalEn": "external"})
        self.assertNotIn("(", shown["recent"]["text"])
        self.assertRegex(shown["stale"]["text"], r"^Son kayıt: .*\d\d:\d\d \(2s 28dk önce\)$")
        self.assertRegex(shown["staleEn"]["text"], r"^Last seen: .*\d\d:\d\d \(2h 28m ago\)$")
        self.assertTrue(shown["external"]["text"].endswith("(2s 28dk önce) · Diğer cihaz etkinliği algılandı"))
        self.assertTrue(shown["externalEn"]["text"].endswith("(2h 28m ago) · External device activity detected"))
        for name in ("recent", "recentExternal", "stale", "staleEn"):
            wording = (shown[name]["text"] + shown[name]["title"]).lower()
            for hint in ("cihaz", "device", "hesap", "account"):
                self.assertNotIn(hint, wording, name)

    def test_provider_bridge_no_stale_claude_heading_flash(self) -> None:
        out = self.run_bridge()
        for step in ("claude", "overview"):
            self.assertEqual((out[step]["heading"], out[step]["switching"]), ("Claude Hesapları", None), step)

        # The Claude cards are still on screen, so the heading must keep saying Claude
        self.assertIn("provider=codex", out["requestUrl"])
        self.assertEqual(out["pending"], {
            "heading": "Claude Hesapları", "painted": "claude", "rendered": "claude", "switching": "true", "lines": []})

        codex = out["codex"]
        self.assertEqual((codex["heading"], codex["painted"], codex["rendered"], codex["switching"]),
                         ("Codex Hesapları", "codex", "codex", None))
        self.assertEqual(len(codex["lines"]), 1)
        self.assertIn("(2s 28dk önce)", codex["lines"][0])

        self.assertEqual(out["leaving"]["heading"], "Codex Hesapları")
        self.assertEqual((out["antigravity"]["heading"], out["antigravity"]["lines"]), ("Antigravity Hesapları", []))
        # Every heading ever written matches the snapshot delivered at that moment
        self.assertEqual(out["headingWrites"], [
            ["codex", "Codex Hesapları"], ["antigravity", "Antigravity Hesapları"]])

    def test_sse_fingerprint_changes_when_last_updated_at_changes(self) -> None:
        path = self.write_session(SESSION_A, [(self.now - 600, self.limits(20, 5), 1200)])
        monitor = self.monitor()
        first, later = self.account(monitor), self.account(monitor, self.now + 60)
        self.assertEqual(later["snapshotAgeSeconds"], first["snapshotAgeSeconds"] + 60)
        self.assertEqual(server._codex_account_fingerprint(later), server._codex_account_fingerprint(first))

        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(_token_count(self.now + 30, self.limits(20, 5))) + "\n")
        updated = self.account(monitor, self.now + 60)
        self.assertEqual(updated["used5hPct"], first["used5hPct"])
        self.assertEqual(updated["lastUpdatedAt"], _iso(self.now + 30))
        self.assertNotEqual(server._codex_account_fingerprint(updated), server._codex_account_fingerprint(first))


class TokenTotalTests(CodexQuotaCase):
    def test_window7d_tokens_matches_breakdown_or_tracks_ephemeral_separately(self) -> None:
        self.write_session(SESSION_A, [(self.now - 600, self.limits(20, 5), 1200)])
        summary = self.snapshot()["summary"]
        self.assertEqual((summary["window7dTokens"], summary["window7dBreakdownTokens"]), (1200, 1200))
        self.assertEqual((summary["window7dEphemeralTokens"], summary["ephemeralTokens"]), (0, 0))

        self.write_ephemeral(self.now - 300, tokens=5000)
        snap = self.snapshot()
        summary = snap["summary"]
        self.assertEqual((summary["window7dTokens"], summary["window7dEphemeralTokens"]), (6200, 5000))
        self.assertEqual(summary["ephemeralTokens"], 5000)
        self.assertEqual(summary["window7dBreakdownTokens"],
                         summary["window7dInputTokens"] + summary["window7dOutputTokens"])
        self.assertEqual(summary["window7dKind"], "rolling_7d")
        self.assertEqual(summary["resetWindow7dTokens"], snap["accounts"][0]["tokens7d"])

        projected = server.MonitorEngine._project_provider_snapshot(
            {"serverEpoch": self.now, "codex": snap}, "codex", "all")
        totals = projected["summary"]["allTotals"]
        self.assertEqual(totals["ephemeralTokens"], 5000)
        self.assertEqual(totals["totalTokens"], sum(
            totals[k] for k in ("inputTokens", "cacheReadTokens", "outputTokens", "ephemeralTokens")))


class ExternalUsageTests(CodexQuotaCase):
    def setUp(self) -> None:
        super().setUp()
        self.t0 = self.now - 7200.0

    def detect(
        self,
        *sessions: list[tuple],
        ephemeral_at: float | None = None,
        ephemeral_tokens: int | None = 5000,
    ) -> tuple[bool, int, str]:
        """sessions: lists of (seconds after t0, raw limits, turn tokens)."""
        self.new_home()
        for sid, events in zip((SESSION_A, SESSION_B), sessions):
            self.write_session(sid, [(self.t0 + offset, limits, tokens) for offset, limits, tokens in events])
        if ephemeral_at is not None:
            self.write_ephemeral(self.t0 + ephemeral_at, tokens=ephemeral_tokens)
        acc = self.account()
        return acc["externalUsageDetected"], acc["externalJumpCount"], acc["lastExternalJumpAt"]

    def test_single_machine_usage_does_not_flag_external_usage(self) -> None:
        lim = self.limits
        cases = {
            "sequential turns": ([[(i * 300, lim(10 + i, 5 + i * 0.2), 1200) for i in range(12)]], None, None),
            "one quick costly turn": ([[(0, lim(10, 5), 1200), (90, lim(18, 8), 90_000)]], None, None),
            "a parallel worker used it": (
                [[(0, lim(10, 5), 1200), (1800, lim(25, 9), 1200)], [(900, None, 400_000)]], None, None),
            "late headers with lower usage": (
                [[(0, lim(30, 9), 1200), (400, lim(31, 9.3), None)], [(200, lim(22, 6), None)]], None, None),
            "an opaque ephemeral task in the gap": (
                [[(0, lim(10, 5), 1200), (1800, lim(25, 9), 1200)]], 1500, None),
            "a large known-size ephemeral task in the gap": (
                [[(0, lim(10, 5), 1200), (1800, lim(25, 9), 1200)]], 1500, 400_000),
        }
        for name, (sessions, ephemeral_at, ephemeral_tokens) in cases.items():
            with self.subTest(name):
                self.assertEqual(
                    self.detect(*sessions, ephemeral_at=ephemeral_at, ephemeral_tokens=ephemeral_tokens),
                    (False, 0, ""),
                )

    def test_unexplained_gap_jump_flags_external_usage_detected(self) -> None:
        lim = self.limits
        flagged = {
            "5h window": (3600, lim(14, 5.5), 1200),
            "7d window": (3600, lim(11, 7), 1200),
            "both windows count once": (3600, lim(40, 12), 1200),
            "before the next turn finishes": (60, lim(20, 5.5), None),
        }
        for name, event in flagged.items():
            with self.subTest(name):
                detected, count, last_at = self.detect([(0, lim(10, 5), 1200), event])
                self.assertEqual((detected, count), (True, 1))
                self.assertAlmostEqual(server._iso_to_epoch(last_at), self.t0 + event[0], delta=0.01)

        ignored = {
            "below both thresholds": lim(13.9, 6.9),
            "a new reset window": _limits(30, 5, self.reset5 + 5 * 3600, self.reset7),
            "another quota bucket": lim(60, 40, limit_id="codex_bengalfox"),
        }
        for name, limits in ignored.items():
            with self.subTest(name):
                self.assertEqual(self.detect([(0, lim(10, 5), 1200), (3600, limits, 1200)]), (False, 0, ""))

        # A small known-size ephemeral task in the gap must NOT mask a much larger external jump
        with self.subTest("small known-size ephemeral task does not mask external jump"):
            detected, count, _ = self.detect(
                [(0, lim(10, 5), 1200), (1800, lim(25, 9), 1200)],
                ephemeral_at=1500,
                ephemeral_tokens=50_000,
            )
            self.assertEqual((detected, count), (True, 1))

        # A task/scratch log belonging to an already-persisted session must not mask an earlier external jump
        with self.subTest("persisted session task log does not mask external jump"):
            self.new_home()
            self.write_session(SESSION_A, [(self.t0, lim(10, 5), 1200)])
            self.write_session(SESSION_B, [(self.t0 + 3600, lim(25, 8), 1200)])
            self.write_ephemeral(self.t0 + 3660, tokens=1200, sid=SESSION_B)
            acc = self.account()
            self.assertEqual((acc["externalUsageDetected"], acc["externalJumpCount"]), (True, 1))

    def test_before_turn_at_start_does_not_mask_external_jump(self) -> None:
        lim = self.limits
        # A large turn AT ep == start was already accounted for in high[0] and must not mask a later jump
        detected, count, last_at = self.detect([(0, lim(10, 5), 500_000), (1800, lim(15, 6), 20_000)])
        self.assertEqual((detected, count), (True, 1))
        self.assertAlmostEqual(server._iso_to_epoch(last_at), self.t0 + 1800, delta=0.01)

        # Direct boundary check: start is excluded; start+1, end-1, and end are included
        t = self.t0
        samples = [
            (t, server._normalize_codex_rate_limits(lim(10, 5)), 0),
            (t + 1800, server._normalize_codex_rate_limits(lim(15, 6)), 0),
        ]
        self.assertEqual(
            server.CodexMonitor._detect_external_usage(samples, [(t, 500_000)], []),
            (1, t + 1800),
        )
        for ep in (t + 1, t + 1799, t + 1800):
            with self.subTest(included_ep=ep - t):
                self.assertEqual(
                    server.CodexMonitor._detect_external_usage(samples, [(ep, 200_000)], []),
                    (0, 0.0),
                )

    def test_calibrated_7d_rate_catches_external_jump_while_preserving_expensive_local_turn(self) -> None:
        lim = self.limits
        # Realistic 7d rate (~700k tok/%): +11% 7d external jump followed by a 150k-token local turn IS caught
        t = self.t0
        obs_ext = [
            (t, server._normalize_codex_rate_limits(lim(20, 40)), 25_000),
            (t + 7200, server._normalize_codex_rate_limits(lim(22, 51)), 150_000),
        ]
        cnt, last_ep = server.CodexMonitor._detect_external_usage(
            obs_ext,
            [(t, 25_000), (t + 7200, 150_000)],
            [],
            tokens_per_pct={"primary": 180_000.0, "secondary": 700_000.0},
        )
        self.assertEqual((cnt, last_ep), (1, t + 7200))

        # Full snapshot integration at ~700k tok/% 7d (28M local tokens across prior turns, then +11% gap + 150k turn)
        self.new_home()
        prior_events = [
            (self.t0 - 86400 + i * 300, lim(10, 40), 2_800_000) for i in range(10)
        ]
        self.write_session(SESSION_A, prior_events)
        self.write_session(SESSION_B, [(self.t0 + 3600, lim(12, 51), 150_000)])
        acc_ext = self.account()
        self.assertTrue(acc_ext["externalUsageDetected"])
        self.assertEqual(acc_ext["externalJumpCount"], 1)

        # F-06 invariant: a genuine expensive local turn (200k tokens causing +5% 5h jump) is NOT falsely flagged
        obs_local = [
            (t, server._normalize_codex_rate_limits(lim(69, 86)), 80_000),
            (t + 200, server._normalize_codex_rate_limits(lim(74, 87)), 200_000),
        ]
        self.assertEqual(
            server.CodexMonitor._detect_external_usage(
                obs_local,
                [(t, 80_000), (t + 200, 200_000)],
                [],
                tokens_per_pct={"primary": 180_000.0, "secondary": 700_000.0},
            ),
            (0, 0.0),
        )
        detected_local, count_local, _ = self.detect([(0, lim(69, 86), 80_000), (200, lim(74, 87), 200_000)])
        self.assertEqual((detected_local, count_local), (False, 0))


class CodexAuditTests(CodexQuotaCase):
    def test_malformed_records_lifecycle_and_unknown_wrappers(self):
        limits = self.limits(30, 15)
        limits["primary"]["window_minutes"] = "invalid"
        limits["secondary"]["used_percent"] = 10**400
        normalized = server._normalize_codex_rate_limits(limits)
        self.assertEqual(normalized["primary"]["windowMinutes"], 300)
        self.assertIsNone(normalized["secondary"]["usedPercent"])
        events = [_token_count(self.now - 3, None, {"total_token_usage": {"input_tokens": bad}})
                  for bad in ("x", [], {"x": 1}, float("inf"))]
        events += [_token_count(self.now - 2, None, {"total_token_usage": self.usage(500)}),
                   {"type": "event_msg", "timestamp": _iso(self.now - 1),
                    "payload": {"type": "task_complete", "rate_limits": limits}},
                   {"type": "unknown", "timestamp": _iso(self.now),
                    "payload": {"type": "random", "rate_limits": self.limits(95, 95)}}]
        path = self.sessions / "records.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in events), encoding="utf-8")
        state = server.CodexTranscriptState(path)
        state.update()
        self.assertEqual(state.last_task_event, "task_complete")
        self.assertEqual(state.total_tokens, 500)
        self.assertEqual(state.last_rate_limits["primary"]["usedPercent"], 30)

    def test_same_size_and_replaced_file_are_reparsed(self):
        path = self.write_session(SESSION_A, [(self.now - 2, self.limits(81, 22), 100)])
        state = server.CodexTranscriptState(path)
        state.update()
        initial = path.read_bytes()
        path.write_bytes(initial.replace(b"81", b"72"))
        os.utime(path, (self.now, self.now))
        self.assertTrue(state.update())
        self.assertEqual(state.last_rate_limits["primary"]["usedPercent"], 72)
        replacement = self.sessions / "replacement"
        replacement.write_bytes(initial.replace(b"81", b"63"))
        os.utime(replacement, ns=(state.mtime_ns, state.mtime_ns))
        os.replace(replacement, path)
        self.assertTrue(state.update())
        self.assertEqual(state.last_rate_limits["primary"]["usedPercent"], 63)
        self.assertEqual(state.turn_count, 1)
        self.assertFalse(state.update())

    def test_more_than_500_turns_and_null_buckets_keep_primary_and_totals(self):
        events = [(self.now - 900, self.limits(23, 12), 600)]
        events.extend((self.now - 800 + i, self.limits(None, None, limit_id="premium"), 600) for i in range(650))
        self.write_session(SESSION_A, events)
        mon = self.monitor()
        snap = self.snapshot(mon)
        account = snap["accounts"][0]
        self.assertEqual((account["used5hPct"], account["used7dPct"]), (23, 12))
        self.assertEqual(account["tokens5h"], 651 * 600)
        self.assertEqual(account["tokens7d"], 651 * 600)
        self.assertEqual(snap["summary"]["window7dTokens"], 651 * 600)
        state = mon._unique_states_locked()[0]
        self.assertEqual(len(state.turns), 500)
        self.assertEqual(len(state.rate_limit_events), 500)
        self.assertEqual(set(state.rate_buckets), {"codex", "premium"})

    def test_null_and_partial_windows_keep_their_own_freshness(self):
        self.write_session(SESSION_A, [(self.now - 20, self.limits(None, None, limit_id="premium"), None)])
        account = self.account()
        self.assertFalse(account["hasTelemetry"])
        self.assertIsNone(account["snapshotAgeSeconds"])
        self.assertIsNone(account["remaining5hPct"])
        self.assertIsNone(account["remaining7dPct"])
        self.write_session(SESSION_B, [(self.now - 50, self.limits(30, None), None)])
        account = self.account()
        self.assertTrue(account["hasPrimaryTelemetry"])
        self.assertFalse(account["hasSecondaryTelemetry"])
        self.assertIsNone(account["remaining7dPct"])
        self.assertIsNone(account["secondaryUpdatedAt"])
        self.write_session(SESSION_B, [(self.now - 50, self.limits(30, None), None),
                                       (self.now - 2, self.limits(None, 13), None)])
        account = self.account()
        self.assertEqual(account["primaryUpdatedAt"], _iso(self.now - 50))
        self.assertEqual(account["secondaryUpdatedAt"], _iso(self.now - 2))
        self.assertNotEqual(server._codex_account_fingerprint(account),
                            server._codex_account_fingerprint({**account, "primaryUpdatedAt": None}))

    def test_reached_and_resetless_readings_do_not_leak_across_cycles(self):
        old = self.limits(90, 5, reached="quota")
        for shift, expected, reached in ((120, 90, "quota"), (121, 10, "")):
            new = _limits(10, 5, self.reset5 + shift, self.reset7)
            _, _, merged = self.merge((self.now - 40, old), (self.now - 20, new))
            self.assertEqual(merged["primary"]["usedPercent"], expected)
            self.assertEqual(merged["rateLimitReachedType"], reached)
        _, _, merged = self.merge((self.now - 40, _limits(90, 10)), (self.now - 20, _limits(20, 3)))
        self.assertEqual(merged["primary"]["usedPercent"], 20)

    def test_long_turn_duplicate_delta_and_inclusive_activity(self):
        t = self.now - 2000
        path = self.write_session(SESSION_A, [(t, self.limits(5, 1), 600),
                                              (t + 900, self.limits(15, 3), 260_000)])
        self.assertFalse(self.account()["externalUsageDetected"])
        last = json.loads(path.read_text(encoding="utf-8").splitlines()[-1])
        last["timestamp"] = _iso(self.now - 1)
        last["payload"]["rate_limits"] = self.limits(40, 20)
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(last) + "\n")
        state = server.CodexTranscriptState(path)
        state.update()
        self.assertEqual(state.rate_limit_events[-1][-1], 0)
        self.assertEqual(state.turn_count, 2)
        samples = [(t, server._normalize_codex_rate_limits(self.limits(5, 1)), 0),
                   (t + 900, server._normalize_codex_rate_limits(self.limits(15, 3)), 0)]
        # Activity at start (t) belongs to the before-observation and does not mask a later jump; (start, end] does.
        self.assertEqual(server.CodexMonitor._detect_external_usage(samples, [t], []), (1, t + 900))
        for endpoint in (t + 1, t + 900):
            self.assertEqual(server.CodexMonitor._detect_external_usage(samples, [endpoint], []), (0, 0))
        self.assertEqual(server.CodexMonitor._detect_external_usage(samples, [], [(-1, t)])[0], 0)

    def test_old_cutoffs_future_skew_and_switches_within_one_hour(self):
        t = int(self.now) - 600
        expired = _limits(60, 40, self.now - 20 * 86400, self.now - 20 * 86400)
        self.write_session(SESSION_A, [(self.now - 9 * 86400, expired, 120),
                                       (t, expired, 600), (t + 1, expired, 900),
                                       (self.now + 31, self.limits(100, 100), 80_000)])
        account = self.account()
        self.assertTrue(account["reset7dExpired"])
        self.assertEqual(account["tokens7d"], 1500)
        self.assertEqual(self.snapshot()["summary"]["window7dTokens"], 1500)
        snap = self.monitor().get_snapshot(self.now, [{"id": "a"}, {"id": "b"}], "b",
                                           [{"at": t - 10, "accountId": "a"}, {"at": t + 1, "accountId": "b"}])
        self.assertEqual([a["tokens5h"] for a in snap["accounts"]], [600, 900])

    def test_ephemeral_malformed_and_unsafe_items_are_isolated(self):
        self.write_ephemeral(self.now - 5, 4200)
        path = next(self.brain.rglob("task-1.log"))
        bad = path.with_name("broken.log")
        bad.write_bytes(path.read_bytes().replace(b"4,200", b",,,").replace(EPHEMERAL_ID.encode(), SESSION_B.encode()))
        mon = self.monitor()
        items = mon._scan_ephemeral_tasks_locked(self.now, force=True)
        self.assertEqual(sum(row["total_tokens"] for row in items), 4200)
        self.assertFalse(any(row["has_finished_tokens"] for row in items if row["session_id"] == SESSION_B))
        original = os.lstat

        def inspect(component):
            if Path(component) == path.parent.parent:
                return SimpleNamespace(st_mode=server.stat.S_IFDIR, st_file_attributes=0x400)
            return original(component)

        with mock.patch("os.lstat", side_effect=inspect):
            self.assertEqual(mon._scan_ephemeral_tasks_locked(self.now, force=True), [])

        # The scan checks each level once, so a link at any of them has to hide what is below it.
        for link in (path.parent.parent.parent, path.parent, path):
            def reparse(component, link=link):
                st = original(component)
                if Path(component) == link:
                    return SimpleNamespace(st_mode=st.st_mode, st_file_attributes=0x400, st_mtime=st.st_mtime, st_size=st.st_size)
                return st
            with self.subTest(link=link.name), mock.patch("os.lstat", side_effect=reparse):
                items = mon._scan_ephemeral_tasks_locked(self.now, force=True)
                self.assertNotIn(4200, [row["total_tokens"] for row in items])


if __name__ == "__main__":
    unittest.main()
