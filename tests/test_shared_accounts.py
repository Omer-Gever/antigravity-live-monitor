"""Comprehensive Bundle 2A tests for per-account sharedMode, detection, OLS isolation, Settings API & UI.

All tests run strictly inside temporary directories and never read or modify live accounts.json.
"""

from __future__ import annotations

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import server  # noqa: E402


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _make_claude_turn(
    epoch: float,
    model: str = "claude-opus-5-6",
    inp: int = 0,
    cw: int = 0,
    cr: int = 0,
    out: int = 0,
) -> dict:
    turn = {
        "turn": 1,
        "messageId": f"msg-{int(epoch * 1000)}",
        "epoch": epoch,
        "timestamp": _iso(epoch),
        "model": model,
        "effort": "medium",
        "inputTokens": inp,
        "cacheCreationTokens": cw,
        "cacheCreation5mTokens": cw,
        "cacheCreation1hTokens": 0,
        "cacheReadTokens": cr,
        "outputTokens": out,
        "thinkingTokens": 0,
        "speed": "standard",
        "webSearchRequests": 0,
        "tools": [],
    }
    server._claude_token_fields(turn)
    server._claude_price_turn(turn, server._CLAUDE_DEFAULT_COSTS)
    return turn


def _codex_event(epoch: float, primary_used: float, secondary_used: float, resets_5h: int, resets_7d: int, tot: int) -> str:
    return json.dumps(
        {
            "type": "event_msg",
            "timestamp": _iso(epoch),
            "payload": {
                "type": "token_count",
                "info": {
                    "total_token_usage": {
                        "input_tokens": tot,
                        "cached_input_tokens": 0,
                        "output_tokens": 0,
                        "reasoning_output_tokens": 0,
                        "total_tokens": tot,
                    },
                    "last_token_usage": {
                        "input_tokens": 100,
                        "cached_input_tokens": 0,
                        "output_tokens": 50,
                        "reasoning_output_tokens": 0,
                        "total_tokens": 150,
                    },
                    "model_context_window": 258400,
                },
                "rate_limits": {
                    "limit_id": "codex",
                    "plan_type": "team",
                    "primary": {"used_percent": primary_used, "resets_at": resets_5h},
                    "secondary": {"used_percent": secondary_used, "resets_at": resets_7d},
                },
            },
        }
    )


def _write_codex_gap_jump(codex_dir: Path, now: float) -> None:
    session_file = codex_dir / "2026" / "12" / "23" / "rollout-shared-test.jsonl"
    session_file.parent.mkdir(parents=True, exist_ok=True)
    resets_5h = int(now + 7200)
    resets_7d = int(now + 5 * 86400)
    t1 = now - 3600.0
    t2 = now - 600.0
    lines = [
        json.dumps(
            {
                "type": "session_meta",
                "timestamp": _iso(t1 - 10),
                "payload": {"id": "d1000000-0000-4000-8000-000000000001", "cwd": "/work/app"},
            }
        ),
        _codex_event(t1, 10.0, 5.0, resets_5h, resets_7d, 5000),
        _codex_event(t2, 32.0, 12.0, resets_5h, resets_7d, 5150),
    ]
    session_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


class CodexSharedModeTests(unittest.TestCase):
    def test_codex_three_state_override_and_fingerprint(self) -> None:
        now = 1_798_050_000.0
        with tempfile.TemporaryDirectory() as tmp:
            codex_dir = Path(tmp) / "codex"
            _write_codex_gap_jump(codex_dir, now)
            mon = server.CodexMonitor(codex_dir, Path(tmp) / "brain")

            # 1. auto + detected jump -> effective True, source auto_detected, reason gap_jump
            snap_auto = mon.get_snapshot(
                now,
                [{"id": "codex-1", "name": "Codex 1", "sharedMode": "auto"}],
                "codex-1",
                [{"at": now - 7200, "accountId": "codex-1"}],
            )
            acc_auto = snap_auto["accounts"][0]
            self.assertEqual(acc_auto["sharedMode"], "auto")
            self.assertTrue(acc_auto["sharedAccountEffective"])
            self.assertEqual(acc_auto["sharedAccountSource"], "auto_detected")
            self.assertTrue(acc_auto["externalUsageDetected"])
            self.assertGreaterEqual(acc_auto["externalJumpCount"], 1)
            self.assertEqual(acc_auto["externalReason"], "gap_jump")
            self.assertTrue(acc_auto["lastExternalJumpAt"])

            # 2. single override -> effective False, source user, RAW detection preserved!
            snap_single = mon.get_snapshot(
                now,
                [{"id": "codex-1", "name": "Codex 1", "sharedMode": "single"}],
                "codex-1",
                [{"at": now - 7200, "accountId": "codex-1"}],
            )
            acc_single = snap_single["accounts"][0]
            self.assertEqual(acc_single["sharedMode"], "single")
            self.assertFalse(acc_single["sharedAccountEffective"])
            self.assertEqual(acc_single["sharedAccountSource"], "user")
            self.assertTrue(acc_single["externalUsageDetected"])
            self.assertEqual(acc_single["externalJumpCount"], acc_auto["externalJumpCount"])
            self.assertEqual(acc_single["lastExternalJumpAt"], acc_auto["lastExternalJumpAt"])
            self.assertEqual(acc_single["externalReason"], "gap_jump")

            # 3. shared override on account with NO jumps -> effective True, source user, raw False
            mon_clean = server.CodexMonitor(Path(tmp) / "codex_empty")
            snap_shared = mon_clean.get_snapshot(
                now,
                [{"id": "codex-1", "name": "Codex 1", "sharedMode": "shared"}],
                "codex-1",
                [{"at": now - 7200, "accountId": "codex-1"}],
            )
            acc_shared = snap_shared["accounts"][0]
            self.assertEqual(acc_shared["sharedMode"], "shared")
            self.assertTrue(acc_shared["sharedAccountEffective"])
            self.assertEqual(acc_shared["sharedAccountSource"], "user")
            self.assertFalse(acc_shared["externalUsageDetected"])
            self.assertEqual(acc_shared["externalJumpCount"], 0)
            self.assertEqual(acc_shared["externalReason"], "")

            # 4. SSE fingerprint changes whenever sharing fields change
            fp_auto = server._codex_account_fingerprint(acc_auto)
            fp_single = server._codex_account_fingerprint(acc_single)
            self.assertNotEqual(fp_auto, fp_single)

            # 5. Projected Codex snapshot preserves all 7 sharing fields
            proj = server.MonitorEngine._project_provider_snapshot(
                {"serverEpoch": now, "codex": snap_single, "conversations": []},
                "codex",
                "7d",
            )
            proj_acc = proj["windowUsage"]["accounts"][0]
            for field in (
                "sharedMode",
                "sharedAccountEffective",
                "sharedAccountSource",
                "externalUsageDetected",
                "externalJumpCount",
                "lastExternalJumpAt",
                "externalReason",
            ):
                self.assertEqual(proj_acc[field], acc_single[field], f"Mismatch on {field}")


class ClaudeSharedAccountTests(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.enterContext(mock.patch.object(Path, "home", return_value=Path(home.name)))

    def _write_429_session(
        self,
        projects_dir: Path,
        session_id: str,
        ep_429: float,
        resets_at: int,
        rate_limit_type: str = "five_hour",
        api_error: str = "usage_limit_reached",
        api_status: int = 429,
        ql_status: str = "rejected",
        turns: list[tuple[float, int, int]] | None = None,
    ) -> Path:
        f = projects_dir / "sample-proj" / f"{session_id}.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        lines: list[str] = [
            json.dumps(
                {
                    "type": "user",
                    "sessionId": session_id,
                    "timestamp": _iso(ep_429 - 600),
                    "cwd": "/workspace/sample",
                    "message": {"role": "user", "content": "Run check"},
                }
            )
        ]
        for idx, (t_ep, inp, out) in enumerate(turns or []):
            lines.append(
                json.dumps(
                    {
                        "type": "assistant",
                        "sessionId": session_id,
                        "timestamp": _iso(t_ep),
                        "requestId": f"req-{session_id}-{idx}",
                        "message": {
                            "id": f"msg-{session_id}-{idx}",
                            "model": "claude-opus-5-6",
                            "stop_reason": "end_turn",
                            "content": [{"type": "text", "text": "ok"}],
                            "usage": {
                                "input_tokens": inp,
                                "cache_creation_input_tokens": 0,
                                "cache_read_input_tokens": 0,
                                "output_tokens": out,
                            },
                        },
                    }
                )
            )
        lines.append(
            json.dumps(
                {
                    "type": "assistant",
                    "sessionId": session_id,
                    "timestamp": _iso(ep_429),
                    "error": "rate_limit",
                    "apiError": api_error,
                    "apiErrorStatus": api_status,
                    "apiErrorType": "rate_limit_error",
                    "quotaLimits": {
                        "status": ql_status,
                        "resetsAt": resets_at,
                        "unifiedRateLimitFallbackAvailable": False,
                        "rateLimitType": rate_limit_type,
                        "overageStatus": "rejected",
                        "isUsingOverage": False,
                    },
                }
            )
        )
        f.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return f

    def test_quota_limits_429_parsing_and_clean_expiry(self) -> None:
        now = 1_798_050_000.0
        resets_5h = int(now + 3600)
        resets_7d = int(now + 3 * 86400)
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "projects"
            self._write_429_session(pdir, "sess-5h", now - 120, resets_5h, rate_limit_type="five_hour")
            self._write_429_session(pdir, "sess-7d", now - 60, resets_7d, rate_limit_type="weekly")
            # Non-rejected record must be ignored
            self._write_429_session(
                pdir, "sess-ok", now - 30, int(now + 9999), rate_limit_type="five_hour", ql_status="allowed"
            )

            mon = server.ClaudeMonitor(pdir)
            accs = [server._claude_account({"id": "claude-1", "name": "Claude 1", "plan": "team"})]
            sw = [{"accountId": "claude-1", "at": now - 7200}]

            # Active 429 anchor -> exact 0% remaining with exact resetsAt
            snap_active = mon.get_snapshot(now, accs, "claude-1", sw, [])
            a = snap_active["accounts"][0]
            self.assertEqual(a["remaining5hPct"], 0.0)
            self.assertEqual(a["quotaSource5h"], "exact")
            self.assertEqual(a["resets5hAt"], resets_5h)
            self.assertFalse(a["reset5hExpired"])
            self.assertEqual(a["remaining7dPct"], 0.0)
            self.assertEqual(a["quotaSource7d"], "exact")
            self.assertEqual(a["resets7dAt"], resets_7d)
            # Uncalibrated default-limit account MUST NOT fire early_429
            self.assertFalse(a["externalUsageDetected"])
            self.assertEqual(a["externalReason"], "")

            # After resets_5h expires (now_after >= resets_5h), 5h expires cleanly even if an older obs existed before reset
            pre_reset_obs = [
                {
                    "id": "obs-old",
                    "accountId": "claude-1",
                    "plan": "team",
                    "planMultiplier": 3.0,
                    "window": "5h",
                    "remainingPct": 25.0,
                    "resetsAt": 0,
                    "isReset": False,
                    "at": now - 1800,
                }
            ]
            snap_after = mon.get_snapshot(float(resets_5h + 60), accs, "claude-1", sw, pre_reset_obs)
            a_after = snap_after["accounts"][0]
            self.assertNotEqual(a_after["quotaSource5h"], "exact")
            self.assertEqual(a_after["quotaSource5h"], "uncalibrated")
            self.assertGreater(a_after["remaining5hPct"], 95.0)
            self.assertTrue(a_after["reset5hExpired"])

    def test_claude_early_429_calibrated_vs_uncalibrated_and_below_20(self) -> None:
        now = 1_798_050_000.0
        ep_429 = now - 120.0
        resets_5h = int(now + 3600)
        with tempfile.TemporaryDirectory() as tmp:
            pdir = Path(tmp) / "projects"
            self._write_429_session(
                pdir, "sess-early", ep_429, resets_5h, rate_limit_type="five_hour",
                turns=[(now - 300.0, 50_000, 10_000)],
            )
            mon = server.ClaudeMonitor(pdir)
            accs = [server._claude_account({"id": "claude-1", "name": "Claude 1", "plan": "pro", "limit5h": 6_250_000})]
            sw = [{"accountId": "claude-1", "at": now - 7200}]

            # 1. Uncalibrated -> must NOT fire early_429
            snap_uncal = mon.get_snapshot(now, accs, "claude-1", sw, [])
            self.assertFalse(snap_uncal["accounts"][0]["externalUsageDetected"])

            # 2. Calibrated at 15% before 429 (local remaining < 20%) -> must NOT fire early_429
            obs_low = [
                {
                    "id": "obs-low",
                    "accountId": "claude-1",
                    "plan": "pro",
                    "planMultiplier": 1.0,
                    "window": "5h",
                    "remainingPct": 15.0,
                    "resetsAt": 0,
                    "isReset": False,
                    "at": now - 900.0,
                }
            ]
            snap_low = mon.get_snapshot(now, accs, "claude-1", sw, obs_low)
            self.assertFalse(snap_low["accounts"][0]["externalUsageDetected"])

            # 3. Calibrated at 65% before 429 (local remaining >= 20%) -> MUST fire early_429!
            obs_high = [
                {
                    "id": "obs-high",
                    "accountId": "claude-1",
                    "plan": "pro",
                    "planMultiplier": 1.0,
                    "window": "5h",
                    "remainingPct": 65.0,
                    "resetsAt": 0,
                    "isReset": False,
                    "at": now - 900.0,
                }
            ]
            snap_high = mon.get_snapshot(now, accs, "claude-1", sw, obs_high)
            a_high = snap_high["accounts"][0]
            self.assertTrue(a_high["externalUsageDetected"])
            self.assertEqual(a_high["externalReason"], "early_429")
            self.assertTrue(a_high["sharedAccountEffective"])
            self.assertEqual(a_high["sharedAccountSource"], "auto_detected")

    def test_claude_zero_token_drop_and_ols_learned_limit_exclusion_reinclusion(self) -> None:
        now = 1_798_050_000.0
        acc_personal = server._claude_account({"id": "claude-1", "name": "Personal", "plan": "pro"})
        acc_shared = server._claude_account({"id": "claude-2", "name": "Shared", "plan": "pro", "sharedMode": "auto"})

        # Personal account: clean turn of 1M weighted tokens drops 20% -> true limit = 5M
        t_personal = _make_claude_turn(now - 1500, inp=200_000, out=40_000)
        wt_p = t_personal["weightedTokens"]
        expected_personal_base = round(wt_p / 0.20)

        # Shared account: 2 pairs — one zero-token drop (triggers auto-detect!) + one poisoned pair (tiny tokens, huge 50% drop)
        t_shared_tiny = _make_claude_turn(now - 2400, inp=10_000, out=2_000)
        obs = [
            # Personal pair
            {"id": "p1", "accountId": "claude-1", "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainingPct": 90.0, "resetsAt": 0, "isReset": False, "at": now - 2000},
            {"id": "p2", "accountId": "claude-1", "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainingPct": 70.0, "resetsAt": 0, "isReset": False, "at": now - 1000},
            # Shared poisoned pair + zero-token drop (>= 60s apart, >= 2% drop, 0 local tokens)
            {"id": "s1", "accountId": "claude-2", "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainingPct": 90.0, "resetsAt": 0, "isReset": False, "at": now - 3000},
            {"id": "s2", "accountId": "claude-2", "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainingPct": 40.0, "resetsAt": 0, "isReset": False, "at": now - 2000},
            {"id": "s3", "accountId": "claude-2", "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainingPct": 30.0, "resetsAt": 0, "isReset": False, "at": now - 1000},
        ]
        turns_by_acc = {"claude-1": [t_personal], "claude-2": [t_shared_tiny]}

        # Check zero_token_drop detection on claude-2
        cnt, last_ep, reason = server.ClaudeMonitor._detect_external_usage(
            acc_shared, now, turns_by_acc["claude-2"], [o for o in obs if o["accountId"] == "claude-2"], []
        )
        self.assertEqual(cnt, 1)
        self.assertEqual(reason, "zero_token_drop")
        self.assertAlmostEqual(last_ep, now - 1000, places=1)

        # Shared account excluded from per-account _learned_limit AND global _ols_estimate
        sh_info = server._resolve_shared_account("auto", True, cnt, _iso(last_ep), reason)
        q_shared = server.ClaudeMonitor._quota(acc_shared, now, turns_by_acc["claude-2"], {}, obs, "claude-1", sh_info)
        self.assertIsNone(q_shared["learnedLimit5h"])
        self.assertEqual(q_shared["quotaSource5h"], "calibrated")  # manual % anchor still works!
        self.assertEqual(q_shared["remaining5hPct"], 30.0)

        ols_excl = server.ClaudeMonitor._ols_estimate(
            [acc_personal, acc_shared], turns_by_acc, obs, now, excluded_account_ids={"claude-2"}
        )
        self.assertEqual(ols_excl["excludedSharedAccountIds"], ["claude-2"])
        self.assertEqual(ols_excl["excludedSharedCount"], 1)
        self.assertEqual(ols_excl["pairCount5h"], 1)
        self.assertAlmostEqual(ols_excl["proBase5h"], expected_personal_base, delta=50_000)

        # Override to "single" -> re-included in _learned_limit and _ols_estimate!
        single_info = server._resolve_shared_account("single", True, cnt, _iso(last_ep), reason)
        self.assertFalse(single_info["sharedAccountEffective"])
        self.assertTrue(single_info["externalUsageDetected"])  # raw preserved!
        q_reinc = server.ClaudeMonitor._quota(acc_shared, now, turns_by_acc["claude-2"], {}, obs, "claude-1", single_info)
        self.assertIsNotNone(q_reinc["learnedLimit5h"])

        ols_reinc = server.ClaudeMonitor._ols_estimate(
            [acc_personal, acc_shared], turns_by_acc, obs, now, excluded_account_ids=set()
        )
        self.assertEqual(ols_reinc["excludedSharedCount"], 0)
        self.assertEqual(ols_reinc["pairCount5h"], 2)
        self.assertNotEqual(ols_reinc["proBase5h"], ols_excl["proBase5h"])


class AntigravitySharedAndHttpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.brain_dir = self.root / "brain"
        self.codex_dir = self.root / "codex"
        self.claude_dir = self.root / "claude"
        for d in (self.brain_dir, self.codex_dir, self.claude_dir):
            d.mkdir(parents=True, exist_ok=True)
        self.accounts_file = self.root / "accounts.json"
        self.turns_file = self.root / "turns_history.jsonl"
        self.now = time.time()

        # Seed a legacy accounts.json (NO sharedMode fields!) with 5 AG accounts to test backward compat + 5-acc isolation
        legacy_cfg = {
            "activeAccountId": "acc-1",
            "uiTheme": "02-linear-graphite",
            "uiLang": "tr",
            "autoStart": False,
            "quotaModel": "weighted-v2",
            "modelMultipliers": {},
            "anchorFamily": "",
            "weights": {"input": 1.0, "cache": 0.05, "output": 5.0},
            "accounts": [
                {
                    "id": f"acc-{i}",
                    "name": f"Account {i}",
                    "plan": "pro",
                    "limit5h": 10_000_000,
                    "limit7d": 50_000_000,
                    "reset5hEpoch": self.now - 14400,
                    "reset7dEpoch": self.now - 86400,
                    "offset5h": 0,
                    "offset7d": 0,
                    "offset5hAt": 0.0,
                    "offset7dAt": 0.0,
                }
                for i in range(1, 6)
            ],
            "switches": [{"accountId": "acc-1", "at": self.now - 14400}],
            "observations": [],
            "codexAccounts": [{"id": "codex-1", "name": "Codex 1"}],
            "codexActiveAccountId": "codex-1",
            "codexSwitches": [{"at": self.now - 7200, "accountId": "codex-1"}],
            "claudeAccounts": [{"id": "claude-1", "name": "Claude 1", "plan": "pro"}],
            "claudeActiveAccountId": "claude-1",
            "claudeSwitches": [{"at": self.now - 7200, "accountId": "claude-1"}],
            "claudeObservations": [],
        }
        self.accounts_file.write_text(json.dumps(legacy_cfg, indent=2), encoding="utf-8")
        self.engine = server.MonitorEngine(
            brain_dir=self.brain_dir,
            accounts_file=self.accounts_file,
            turns_history_file=self.turns_file,
            codex_dir=self.codex_dir,
            claude_dir=self.claude_dir,
            cli_brain_explicit=True,
            cli_codex_explicit=True,
            cli_claude_explicit=True,
        )
        handler = server.make_handler(self.engine)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            headers={"Content-Type": "application/json"} if data is not None else {},
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_five_account_ag_ols_isolation_zero_token_drop_and_reinclusion(self) -> None:
        # Backward compat: omitted sharedMode normalized to "auto" on all 5 AG accounts
        with self.engine._lock:
            for a in self.engine._accounts_cfg["accounts"]:
                self.assertEqual(a.get("sharedMode"), "auto")

            # Add clean personal observations on acc-1..acc-4: 2M input tokens -> 20% drop => limit5h == 10M
            obs = []
            for idx in range(1, 5):
                aid = f"acc-{idx}"
                obs.append({
                    "id": f"p-{idx}-a", "at": self.now - 3600, "accountId": aid,
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 100.0, "isReset": False,
                    "snap": {"inputTokens": 0, "cacheReadTokens": 0, "outputTokens": 0},
                })
                obs.append({
                    "id": f"p-{idx}-b", "at": self.now - 1800, "accountId": aid,
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 80.0, "isReset": False,
                    "snap": {"inputTokens": 2_000_000, "cacheReadTokens": 0, "outputTokens": 0},
                })
            # Add severely poisoned observations + a zero-token drop on acc-5 (shared account):
            # 1) 100% -> 30% for only 200k input tokens (would imply ~285k limit instead of 10M!)
            # 2) 30% -> 20% with 0 local token delta after 10 minutes (triggers zero_token_drop!)
            obs.extend([
                {
                    "id": "s-5-a", "at": self.now - 3600, "accountId": "acc-5",
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 100.0, "isReset": False,
                    "snap": {"inputTokens": 0, "cacheReadTokens": 0, "outputTokens": 0},
                },
                {
                    "id": "s-5-b", "at": self.now - 2400, "accountId": "acc-5",
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 30.0, "isReset": False,
                    "snap": {"inputTokens": 200_000, "cacheReadTokens": 0, "outputTokens": 0},
                },
                {
                    "id": "s-5-c", "at": self.now - 1800, "accountId": "acc-5",
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 20.0, "isReset": False,
                    "snap": {"inputTokens": 200_000, "cacheReadTokens": 0, "outputTokens": 0},
                },
            ])
            self.engine._accounts_cfg["observations"] = obs
            self.engine._save_accounts_cfg(self.engine._accounts_cfg)
            self.engine._invalidate_caches()

        # Verify acc-5 auto-detected as zero_token_drop and excluded from OLS; personal accounts stay ~10M!
        st, snap = self._req("GET", "/api/snapshot?limit=10&range=7d")
        self.assertEqual(st, 200)
        wu = snap["windowUsage"]
        by_id = {a["id"]: a for a in wu["accounts"]}
        self.assertTrue(by_id["acc-5"]["externalUsageDetected"])
        self.assertEqual(by_id["acc-5"]["externalReason"], "zero_token_drop")
        self.assertTrue(by_id["acc-5"]["sharedAccountEffective"])
        self.assertEqual(by_id["acc-5"]["sharedAccountSource"], "auto_detected")
        for pid in ("acc-1", "acc-2", "acc-3", "acc-4"):
            self.assertFalse(by_id[pid]["sharedAccountEffective"])
            self.assertFalse(by_id[pid]["externalUsageDetected"])

        learned = wu["learning"]
        self.assertEqual(learned["excludedSharedAccountIds"], ["acc-5"])
        self.assertEqual(learned["excludedSharedCount"], 1)
        self.assertEqual(learned["pairCount"], 4)
        self.assertAlmostEqual(learned["limit5h"], 10_000_000, delta=50_000)

        # Manual sync_quota on shared acc-5 MUST still anchor its offset5h AND MUST NOT poison personal limits!
        st_sync, res_sync = self._req("POST", "/api/quota/sync", {"accountId": "acc-5", "remainPct5h": 15.0})
        self.assertEqual(st_sync, 200)
        self.assertTrue(res_sync["ok"])
        self.assertAlmostEqual(res_sync["learning"]["limit5h"], 10_000_000, delta=50_000)
        _, snap_after_sync = self._req("GET", "/api/snapshot?limit=10&range=7d")
        by_id_sync = {a["id"]: a for a in snap_after_sync["windowUsage"]["accounts"]}
        self.assertAlmostEqual(by_id_sync["acc-5"]["last5h"]["remainPct"], 15.0, places=1)
        self.assertAlmostEqual(by_id_sync["acc-1"]["limit5h"], 10_000_000, delta=50_000)

        # Override acc-5 to "single" via Settings API -> re-included in OLS (raw detection preserved!)
        st_set, res_set = self._req("POST", "/api/settings/providers", {"accountSharing": {"antigravity": {"acc-5": "single"}}})
        self.assertEqual(st_set, 200)
        self.assertTrue(res_set["ok"])
        self.assertTrue(res_set["changed"])
        _, snap_reinc = self._req("GET", "/api/snapshot?limit=10&range=7d")
        a5_reinc = next(a for a in snap_reinc["windowUsage"]["accounts"] if a["id"] == "acc-5")
        self.assertEqual(a5_reinc["sharedMode"], "single")
        self.assertFalse(a5_reinc["sharedAccountEffective"])
        self.assertTrue(a5_reinc["externalUsageDetected"])  # raw never erased
        self.assertEqual(snap_reinc["windowUsage"]["learning"]["excludedSharedCount"], 0)
        self.assertEqual(snap_reinc["windowUsage"]["learning"]["pairCount"], 5)

        # Switch acc-5 back to "shared" -> personal accounts immediately recover ~10M limit!
        st_back, res_back = self._req("POST", "/api/settings/providers", {"accountSharing": {"antigravity": {"acc-5": "shared"}}})
        self.assertEqual(st_back, 200)
        self.assertTrue(res_back["ok"])
        _, snap_back = self._req("GET", "/api/snapshot?limit=10&range=7d")
        self.assertAlmostEqual(snap_back["windowUsage"]["learning"]["limit5h"], 10_000_000, delta=50_000)
        a1_back = next(a for a in snap_back["windowUsage"]["accounts"] if a["id"] == "acc-1")
        self.assertAlmostEqual(a1_back["limit5h"], 10_000_000, delta=50_000)

    def test_single_point_fallback_excludes_shared_ag_account(self) -> None:
        with self.engine._lock:
            self.engine._accounts_cfg["accounts"][4]["sharedMode"] = "shared"
            # Only single-point observations (1 per account): personal acc-1 says 2M -> 80% (10M limit);
            # shared acc-5 says 100k -> 50% (200k limit — must be ignored!)
            self.engine._accounts_cfg["observations"] = [
                {
                    "id": "sp-1", "at": self.now - 1000, "accountId": "acc-1",
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 80.0, "isReset": False,
                    "snap": {"inputTokens": 2_000_000, "cacheReadTokens": 0, "outputTokens": 0},
                },
                {
                    "id": "sp-5", "at": self.now - 1000, "accountId": "acc-5",
                    "plan": "pro", "planMultiplier": 1.0, "window": "5h", "remainPct": 50.0, "isReset": False,
                    "snap": {"inputTokens": 100_000, "cacheReadTokens": 0, "outputTokens": 0},
                },
            ]
            learned = self.engine._analyze_observations()
        self.assertEqual(learned["excludedSharedAccountIds"], ["acc-5"])
        self.assertAlmostEqual(learned["limit5h"], 10_000_000, delta=50_000)

    def test_settings_providers_get_post_validation_and_persistence(self) -> None:
        st_get, data_get = self._req("GET", "/api/settings/providers")
        self.assertEqual(st_get, 200)
        self.assertTrue(data_get["ok"])
        self.assertIn("accountSharing", data_get)
        self.assertEqual(len(data_get["providers"]["items"]["antigravity"]["accounts"]), 5)
        self.assertEqual(data_get["accountSharing"]["codex"]["codex-1"], "auto")
        self.assertEqual(data_get["accountSharing"]["claude"]["claude-1"], "auto")

        # Validation failures must return 400 and leave disk untouched
        for bad_payload in (
            {"accountSharing": "not-an-object"},
            {"accountSharing": {"unknown": {"acc-1": "shared"}}},
            {"accountSharing": {"antigravity": "not-an-object"}},
            {"accountSharing": {"antigravity": {"acc-1": "invalid-mode"}}},
            {"accountSharing": {"antigravity": {"acc-999": "shared"}}},
            {"accountSharing": {"codex": {"codex-999": "shared"}}},
            {"accountSharing": {"claude": {"claude-999": "single"}}},
        ):
            st_bad, res_bad = self._req("POST", "/api/settings/providers", bad_payload)
            self.assertEqual(st_bad, 400, f"Expected 400 for {bad_payload}")
            self.assertFalse(res_bad["ok"])

        # Valid multi-provider sharing + visibility update persists atomically across reload
        st_ok, res_ok = self._req(
            "POST",
            "/api/settings/providers",
            {
                "providers": {"codex": {"visibility": "show"}},
                "accountSharing": {
                    "antigravity": {"acc-3": "shared"},
                    "codex": {"codex-1": "single"},
                    "claude": {"claude-1": "shared"},
                },
            },
        )
        self.assertEqual(st_ok, 200)
        self.assertTrue(res_ok["ok"])
        self.assertTrue(res_ok["changed"])
        self.assertEqual(res_ok["accountSharing"]["antigravity"]["acc-3"], "shared")
        self.assertEqual(res_ok["accountSharing"]["codex"]["codex-1"], "single")
        self.assertEqual(res_ok["accountSharing"]["claude"]["claude-1"], "shared")

        # Reload fresh MonitorEngine from same accounts.json and verify full persistence
        reloaded = server.MonitorEngine(
            brain_dir=self.brain_dir,
            accounts_file=self.accounts_file,
            turns_history_file=self.turns_file,
            codex_dir=self.codex_dir,
            claude_dir=self.claude_dir,
            cli_brain_explicit=True,
            cli_codex_explicit=True,
            cli_claude_explicit=True,
        )
        reloaded_settings = reloaded.get_provider_settings()
        self.assertEqual(reloaded_settings["accountSharing"]["antigravity"]["acc-3"], "shared")
        self.assertEqual(reloaded_settings["accountSharing"]["codex"]["codex-1"], "single")
        self.assertEqual(reloaded_settings["accountSharing"]["claude"]["claude-1"], "shared")

    def test_sse_stream_pushes_on_ag_shared_mode_change(self) -> None:
        # Read first SSE snapshot event, change acc-2 sharedMode via API, confirm a second SSE event arrives immediately
        events: list[dict] = []
        stop = threading.Event()

        def reader() -> None:
            try:
                with urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/api/events?limit=5&range=7d", timeout=6
                ) as resp:
                    for raw in resp:
                        line = raw.decode("utf-8", errors="replace").strip()
                        if line.startswith("data: "):
                            events.append(json.loads(line[6:]))
                            if len(events) >= 2 or stop.is_set():
                                break
            except Exception:
                pass

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        deadline = time.time() + 3.0
        while not events and time.time() < deadline:
            time.sleep(0.05)
        self.assertGreaterEqual(len(events), 1)
        a2_before = next(a for a in events[0]["windowUsage"]["accounts"] if a["id"] == "acc-2")
        self.assertEqual(a2_before["sharedMode"], "auto")

        st, _ = self._req("POST", "/api/settings/providers", {"accountSharing": {"antigravity": {"acc-2": "shared"}}})
        self.assertEqual(st, 200)
        deadline = time.time() + 4.0
        while len(events) < 2 and time.time() < deadline:
            time.sleep(0.05)
        stop.set()
        t.join(timeout=2)
        self.assertGreaterEqual(len(events), 2, "SSE must push a new snapshot when sharedMode changes")
        a2_after = next(a for a in events[1]["windowUsage"]["accounts"] if a["id"] == "acc-2")
        self.assertEqual(a2_after["sharedMode"], "shared")
        self.assertTrue(a2_after["sharedAccountEffective"])

    def test_switch_correction_over_http_reaches_the_stream(self) -> None:
        st, _ = self._req("POST", "/api/accounts/switch", {"accountId": "acc-2"})
        self.assertEqual(st, 200)
        st, ctx = self._req("GET", "/api/accounts/switch/context?provider=antigravity")
        self.assertEqual((st, ctx["activeAccountId"], len(ctx["accounts"])), (200, "acc-2", 5))
        events: list[dict] = []
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/events?limit=5&range=7d", timeout=8) as resp:
            def next_event() -> dict:
                for raw in resp:
                    if raw.startswith(b"data: "):
                        return json.loads(raw[6:])
                self.fail("stream ended")
            events.append(next_event())
            # No turn moves, so only the time of the switch differs.
            body = {"accountId": "acc-2", "from": ctx["baseAt"] - 60, "rev": ctx["rev"]}
            q = f"accountId=acc-2&from={body['from']!r}&rev={body['rev']}"
            st, preview = self._req("GET", f"/api/accounts/switch/preview?provider=antigravity&{q}")
            self.assertEqual((st, preview["movedTurns"]), (200, 0))
            for other in ("codex", "claude"):
                for method, path in (("POST", "correct"), ("POST", "undo"), ("GET", "context"), ("GET", "preview")):
                    st, res = self._req(method, f"/api/accounts/switch/{path}?provider={other}", body if method == "POST" else None)
                    self.assertEqual((st, res["code"]), (400, "provider"))
            st, res = self._req("POST", "/api/accounts/switch/correct?provider=antigravity", body)
            self.assertEqual((st, res["ok"]), (200, True))
            fixed = res
            events.append(next_event())
        self.assertEqual(events[1]["accountSwitch"]["at"], body["from"])
        self.assertTrue(events[1]["accountSwitch"]["canUndo"])
        st, res = self._req("POST", "/api/accounts/switch/undo?provider=antigravity", {"rev": ctx["rev"]})
        self.assertEqual((st, res["code"]), (400, "stale"))
        st, res = self._req("POST", "/api/accounts/switch/undo?provider=antigravity", {"rev": fixed["rev"]})
        self.assertEqual((st, res["rev"], res["baseAt"]), (200, ctx["rev"], ctx["baseAt"]))
        for q in ("before=x", "before=nan"):
            self.assertEqual(self._req("GET", f"/api/accounts/switch/context?provider=antigravity&{q}")[0], 400)
        st, res = self._req("GET", "/api/accounts/switch/preview?provider=antigravity&accountId=acc-2&from=x&rev=1")
        self.assertEqual((st, res["code"]), (400, "time"))


NODE_UI_HARNESS = r"""
const fs = require("fs"), vm = require("vm");

// Minimal DOM supporting Text nodes, TreeWalker, classes, dataset, querySelectorAll for bridge verification
class NodeBase {
  constructor(nodeType) { this.nodeType = nodeType; this.parentNode = null; this.parentElement = null; }
  get previousSibling() {
    if (!this.parentNode) return null;
    const kids = this.parentNode.childNodes;
    const i = kids.indexOf(this);
    return i > 0 ? kids[i - 1] : null;
  }
  remove() {
    if (!this.parentNode) return;
    this.parentNode.childNodes = this.parentNode.childNodes.filter(c => c !== this);
    this.parentNode.children = this.parentNode.children.filter(c => c !== this);
    this.parentNode = this.parentElement = null;
  }
}
class TextNode extends NodeBase {
  constructor(v) { super(3); this.nodeValue = String(v); }
  get textContent() { return this.nodeValue; }
}
class El extends NodeBase {
  constructor(tag = "div") {
    super(1);
    this.tagName = tag.toUpperCase();
    this.dataset = {}; this.childNodes = []; this.children = [];
    this.className = ""; this.id = ""; this.title = ""; this.value = "";
    this.attrs = {};
    this.classList = {
      add: (...cs) => { const s = new Set(this.className.split(/\s+/).filter(Boolean)); cs.forEach(c => s.add(c)); this.className = [...s].join(" "); },
      remove: (...cs) => { const s = new Set(this.className.split(/\s+/).filter(Boolean)); cs.forEach(c => s.delete(c)); this.className = [...s].join(" "); },
      contains: c => this.className.split(/\s+/).includes(c)
    };
  }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  get textContent() { return this.childNodes.map(c => c.textContent).join(""); }
  set textContent(v) { this.childNodes = []; this.children = []; if (v !== "") this.appendChild(new TextNode(v)); }
  appendChild(c) {
    c.parentNode = this; c.parentElement = this;
    this.childNodes.push(c);
    if (c.nodeType === 1) this.children.push(c);
    return c;
  }
  insertBefore(c, ref) {
    c.parentNode = this; c.parentElement = this;
    const i = this.childNodes.indexOf(ref);
    if (i === -1) this.childNodes.push(c);
    else this.childNodes.splice(i, 0, c);
    if (c.nodeType === 1) this.children = this.childNodes.filter(x => x.nodeType === 1);
    return c;
  }
  after(c) {
    if (!this.parentNode) return;
    const idx = this.parentNode.childNodes.indexOf(this);
    const next = this.parentNode.childNodes[idx + 1] || null;
    this.parentNode.insertBefore(c, next);
  }
  matches(sel) {
    for (const part of sel.split(",").map(s => s.trim())) {
      if (part.startsWith(".") && this.classList.contains(part.slice(1))) return true;
      if (part.startsWith("#") && this.id === part.slice(1)) return true;
      if (part === "[data-account-id]" && this.dataset.accountId != null) return true;
      if (part.toUpperCase() === this.tagName) return true;
    }
    return false;
  }
  closest(sel) {
    let cur = this;
    while (cur) { if (cur.nodeType === 1 && cur.matches(sel)) return cur; cur = cur.parentElement; }
    return null;
  }
  querySelectorAll(sel) {
    const out = [];
    const walk = n => { for (const c of n.children) { if (c.matches(sel)) out.push(c); walk(c); } };
    walk(this);
    return out;
  }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}

const body = new El("body"), head = new El("head");
const cardShared = new El("div"); cardShared.dataset.accountId = "acc-shared";
const pct5 = new El("span"); pct5.textContent = "74.5% kalan"; cardShared.appendChild(pct5);
const pct7 = new El("span"); pct7.textContent = "68.2% kalan"; cardShared.appendChild(pct7);
body.appendChild(cardShared);

const calBox = new El("div");
const syncSel = new El("select"); syncSel.id = "syncAccSelect"; syncSel.value = "acc-shared";
const modelStatus = new El("div"); modelStatus.id = "modelStatusText"; modelStatus.textContent = "Otomatik ağırlık";
calBox.appendChild(syncSel); calBox.appendChild(modelStatus);
body.appendChild(calBox);

const document = {
  readyState: "complete",
  documentElement: { dataset: { tmTheme: "14" }, lang: "tr" },
  head, body,
  addEventListener() {},
  createElement: tag => new El(tag),
  createTextNode: txt => new TextNode(txt),
  getElementById: id => [head, body].flatMap(r => [r, ...r.querySelectorAll("#" + id)]).find(e => e.id === id) || null,
  querySelector: sel => body.querySelector(sel),
  querySelectorAll: sel => body.querySelectorAll(sel),
  createTreeWalker(root, what) {
    const list = [];
    const walk = n => {
      for (const c of n.childNodes) {
        if (what === 4 && c.nodeType === 3) list.push(c);
        if (c.nodeType === 1) walk(c);
      }
    };
    walk(root);
    let idx = -1;
    return { nextNode: () => (++idx < list.length ? list[idx] : null) };
  }
};

const streams = [];
class FakeES {
  constructor(url) { this.url = url; this.handlers = []; streams.push(this); }
  addEventListener(type, fn) { this.handlers.push([type, fn]); }
  removeEventListener() {}
  close() {}
  send(snap) { for (const [t, fn] of this.handlers) if (t === "snapshot") fn({ data: JSON.stringify(snap) }); }
}
class FakeEvt { constructor(type, init) { this.type = type; Object.assign(this, init); } }
const sandbox = {
  document, URL, queueMicrotask, setTimeout, setInterval: () => 0,
  NodeFilter: { SHOW_TEXT: 4 },
  EventSource: FakeES, MessageEvent: FakeEvt, CustomEvent: FakeEvt,
  MutationObserver: class { observe() {} },
  location: { origin: "http://127.0.0.1" },
  localStorage: { getItem: () => null },
  fetch: async () => ({ ok: true, text: async () => "{}" }),
  addEventListener() {}, dispatchEvent() {}, scrollTo() {}
};
sandbox.window = sandbox;
vm.createContext(sandbox);
vm.runInContext(fs.readFileSync(process.env.TM_BRIDGE_PATH, "utf8"), sandbox);

const b = sandbox.__TM_BRIDGE;
const ago = s => new Date(Date.now() - s * 1000).toISOString();
const flush = async () => { for (let i = 0; i < 4; i++) await new Promise(r => setImmediate(r)); };

(async () => {
  const out = {};
  // 1. codexFreshness 4-case matrix
  out.codexAutoClean = b.codexFreshness({ sharedMode: "auto", sharedAccountEffective: false, externalUsageDetected: false, lastUpdatedAt: ago(1200) }, { lang: "en" });
  out.codexAutoExt30m = b.codexFreshness({ sharedMode: "auto", sharedAccountEffective: true, externalUsageDetected: true, externalJumpCount: 2, lastUpdatedAt: ago(2400) }, { lang: "en" });
  out.codexForcedNoTs = b.codexFreshness({ sharedMode: "shared", sharedAccountEffective: true, externalUsageDetected: false, lastUpdatedAt: "" }, { lang: "tr" });
  out.codexForcedFresh = b.codexFreshness({ sharedMode: "shared", sharedAccountEffective: true, externalUsageDetected: false, externalJumpCount: 0, lastUpdatedAt: ago(120) }, { lang: "en" });
  out.codexForcedStaleJump = b.codexFreshness({ sharedMode: "shared", sharedAccountEffective: true, externalUsageDetected: true, externalJumpCount: 3, lastUpdatedAt: ago(2400) }, { lang: "en" });
  out.codexSingleSuppress = b.codexFreshness({ sharedMode: "single", sharedAccountEffective: false, externalUsageDetected: true, externalJumpCount: 3, lastUpdatedAt: ago(2400) }, { lang: "en" });

  // 2. sharedAccountLine for AG & Claude
  out.agSharedLine = b.sharedAccountLine({ sharedMode: "auto", sharedAccountEffective: true, externalUsageDetected: true, externalReason: "zero_token_drop", externalJumpCount: 1, lastSyncAt: ago(1200) }, "antigravity", { lang: "tr" });
  out.agNonSharedLine = b.sharedAccountLine({ sharedMode: "single", sharedAccountEffective: false, externalUsageDetected: true }, "antigravity", { lang: "tr" });

  // 3. Native DOM upper bound <= decoration + idempotency + removal + calibration bar note
  const es = new sandbox.EventSource("/api/events?range=7d");
  es.addEventListener("snapshot", () => {});
  streams[0].send({
    activeProvider: "antigravity", serverEpoch: Date.now() / 1000, conversations: [],
    providers: { items: {}, visibleProviders: ["antigravity", "codex", "claude"] },
    windowUsage: {
      accounts: [{ id: "acc-shared", name: "Shared", sharedMode: "shared", sharedAccountEffective: true, lastSyncAt: ago(600) }],
      learning: { excludedSharedCount: 1 }
    }
  });
  await flush();
  // Call polish twice to verify idempotency (never "≤ ≤ 74.5%")
  b.polishCodexDom();
  b.polishCodexDom();
  out.nativeSharedPct5 = pct5.textContent;
  out.nativeSharedPct7 = pct7.textContent;
  out.nativeSharedLine = cardShared.querySelector(".tm-native-freshness")?.textContent || "";
  out.calNote = calBox.querySelector(".tm-shared-cal-note")?.textContent || "";

  // Toggle back to single -> <= and freshness and cal note removed cleanly
  streams[0].send({
    activeProvider: "antigravity", serverEpoch: Date.now() / 1000, conversations: [],
    providers: { items: {}, visibleProviders: ["antigravity", "codex", "claude"] },
    windowUsage: {
      accounts: [{ id: "acc-shared", name: "Shared", sharedMode: "single", sharedAccountEffective: false, externalUsageDetected: true }],
      learning: { excludedSharedCount: 0 }
    }
  });
  await flush();
  out.nativeSinglePct5 = pct5.textContent;
  out.nativeSingleLine = cardShared.querySelector(".tm-native-freshness")?.textContent || "";
  out.calNoteAfter = calBox.querySelector(".tm-shared-cal-note")?.textContent || "";

  // Claude exact 0% stays plain 0.0%, while 7d 62.5% gets <=
  cardShared.dataset.accountId = "claude-1";
  pct5.textContent = "0.0% kalan";
  pct7.textContent = "62.5% kalan";
  b.setProvider("claude");
  streams.at(-1).send({
    activeProvider: "claude", serverEpoch: Date.now() / 1000, conversations: [],
    providers: { items: {}, visibleProviders: ["antigravity", "codex", "claude"] },
    windowUsage: {
      accounts: [{
        id: "claude-1", name: "Claude 1", sharedMode: "shared", sharedAccountEffective: true,
        quotaSource5h: "exact", quotaSource7d: "calibrated",
        last5h: { remainPct: 0.0 }, last7d: { remainPct: 62.5 }
      }],
      learning: { excludedSharedCount: 1 }
    }
  });
  await flush();
  out.claudeExactZero = pct5.textContent;
  out.claudeUpper7d = pct7.textContent;

  // Check provider-tabs.js contains Settings modal sharing & E-Ink monochrome rules
  const tabsSrc = fs.readFileSync(process.env.TM_TABS_PATH, "utf8");
  out.tabsHasSharingSection = tabsSrc.includes("tm-source-sharing") && tabsSrc.includes("accountSharing");
  out.tabsHasSuppressed = tabsSrc.includes("bastırıldı") && tabsSrc.includes("suppressed");
  out.tabsHasCollapsible = tabsSrc.includes("data-toggle-sharing");
  out.tabsHasUpperBound = tabsSrc.includes('data-tm-upper-bound="true"') && tabsSrc.includes("≤ ");
  out.tabsHasEinkMono = tabsSrc.includes("[data-skin=ink]") && tabsSrc.includes(".tm-ols-shared-note");
  out.tabsModalBodyFlexNoShrink = tabsSrc.includes(".tm-modal-body {display:flex;flex-direction:column") && tabsSrc.includes(".tm-modal-body > * {flex:none}");

  console.log(JSON.stringify(out));
})();
"""


class FrontendSharedUiTests(unittest.TestCase):
    def test_bridge_codex_override_upper_bound_and_tabs_settings_modal(self) -> None:
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed")
        env = {
            **os.environ,
            "TM_BRIDGE_PATH": str(PROJECT_DIR / "themes" / "provider-bridge.js"),
            "TM_TABS_PATH": str(PROJECT_DIR / "themes" / "provider-tabs.js"),
        }
        proc = subprocess.run(
            [node, "-e", NODE_UI_HARNESS],
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, f"Node harness failed: {proc.stderr}")
        out = json.loads(proc.stdout)

        # Codex 4-state freshness checks
        self.assertEqual(out["codexAutoClean"]["state"], "stale")
        self.assertFalse(out["codexAutoClean"]["external"])
        self.assertNotIn("External", out["codexAutoClean"]["text"])

        self.assertEqual(out["codexAutoExt30m"]["state"], "external")
        self.assertTrue(out["codexAutoExt30m"]["external"])
        self.assertIn("External device activity", out["codexAutoExt30m"]["text"])
        self.assertIn("2 jumps", out["codexAutoExt30m"]["title"])

        self.assertEqual(out["codexForcedNoTs"]["state"], "shared")
        self.assertTrue(out["codexForcedNoTs"]["showOnCard"])
        self.assertIn("Paylaşımlı hesap", out["codexForcedNoTs"]["text"])

        self.assertEqual(out["codexForcedFresh"]["state"], "shared")
        self.assertTrue(out["codexForcedFresh"]["showOnCard"])
        self.assertIn("Shared account", out["codexForcedFresh"]["text"])

        self.assertEqual(out["codexForcedStaleJump"]["state"], "external")
        self.assertIn("3 jumps", out["codexForcedStaleJump"]["title"])

        # single override MUST suppress external warning completely
        self.assertEqual(out["codexSingleSuppress"]["state"], "stale")
        self.assertFalse(out["codexSingleSuppress"]["external"])
        self.assertNotIn("External", out["codexSingleSuppress"]["text"])
        self.assertNotIn("Shared", out["codexSingleSuppress"]["text"])

        # AG sharedAccountLine
        self.assertIsNotNone(out["agSharedLine"])
        self.assertIn("Paylaşımlı · Üst sınır", out["agSharedLine"]["text"])
        self.assertIn("OLS", out["agSharedLine"]["title"])
        self.assertIsNone(out["agNonSharedLine"])

        # Native upper-bound <= decoration, idempotency, calibration note & clean undo
        self.assertEqual(out["nativeSharedPct5"], "≤ 74.5% kalan")
        self.assertEqual(out["nativeSharedPct7"], "≤ 68.2% kalan")
        self.assertIn("Paylaşımlı · Üst sınır", out["nativeSharedLine"])
        self.assertIn("OLS", out["calNote"])

        self.assertEqual(out["nativeSinglePct5"], "74.5% kalan")
        self.assertEqual(out["nativeSingleLine"], "")
        self.assertEqual(out["calNoteAfter"], "")

        # Claude exact 0% stays plain while 7d gets <=
        self.assertEqual(out["claudeExactZero"], "0.0% kalan")
        self.assertEqual(out["claudeUpper7d"], "≤ 62.5% kalan")

        # Settings modal & provider-tabs checks
        self.assertTrue(out["tabsHasSharingSection"])
        self.assertTrue(out["tabsHasSuppressed"])
        self.assertTrue(out["tabsHasCollapsible"])
        self.assertTrue(out["tabsHasUpperBound"])
        self.assertTrue(out["tabsHasEinkMono"])
        self.assertTrue(out["tabsModalBodyFlexNoShrink"])


class SharedAuditTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.now = int(time.time())
        self.acc = server._claude_account({"id": "a", "limit5h": 1_000_000})
        self.projects = self.root / "projects"
        self.projects.mkdir()

    def obs(self, age, pct, **extra):
        return {"accountId": "a", "window": "5h", "remainingPct": pct, "at": self.now - age,
                "planMultiplier": 1, **extra}

    def test_expired_429_only_charges_post_reset_usage(self):
        turns = [_make_claude_turn(self.now - 200, inp=800_000), _make_claude_turn(self.now - 50, inp=10_000)]
        for plan in ("custom", "pro"):
            rates = {"5h": (self.now - 300, 100, self.now - 100)}
            q = server.ClaudeMonitor._quota({**self.acc, "plan": plan}, self.now, turns, rates, [], "a")
            self.assertEqual(q["used5hPct"], round(turns[-1]["weightedTokens"] / 10000, 1))
            self.assertTrue(q["reset5hExpired"])

    def test_future_429_cannot_displace_valid_reading_and_invalid_resets_rejected(self):
        write = ClaudeSharedAccountTests._write_429_session
        write(self, self.projects, "valid", self.now - 100, self.now + 500)
        write(self, self.projects, "future", self.now + 31, self.now + 800)
        for i, bad in enumerate((0, -42, "invalid", None)):
            write(self, self.projects, f"bad-{i}", self.now - 10, bad)
        mon = server.ClaudeMonitor(self.projects)
        snap = mon.get_snapshot(self.now, [self.acc], "a", [], [])
        self.assertEqual(snap["accounts"][0]["resets5hAt"], self.now + 500)
        self.assertEqual(server._claude_reset({}), 0)
        for bad in (0, -1, None, "", False):
            self.assertIsNone(server._claude_reset({"resetsAt": bad}))

    def test_manual_observation_and_reset_precedence_resetless_cutoff(self):
        for reset in (0, self.now + 900):
            rates = {"5h": (self.now - 250, 100, reset)}
            for row in (self.obs(60, 70), self.obs(60, 100, isReset=True)):
                q = server.ClaudeMonitor._quota(self.acc, self.now, [], rates, [row], "a")
                self.assertEqual(q["remaining5hPct"], row["remainingPct"])
        q = server.ClaudeMonitor._quota(self.acc, self.now, [], {"5h": (self.now - 250, 100, 0)},
                                       [self.obs(300, 20, resetsAt=self.now - 100)], "a")
        self.assertEqual(q["remaining5hPct"], 100)

    def test_early_rejections_deduplicated_unpriced_or_substantial_work_suppressed(self):
        events = [(self.now - i, "5h", self.now + 500) for i in (50, 40, 30)]
        for burn, expected in ((0, 0), (50_000, 1), (50_001, 0)):
            turns = [{"epoch": self.now - 100, "totalTokens": 60_000, "weightedTokens": burn}]
            count, _, _ = server.ClaudeMonitor._detect_external_usage(
                self.acc, self.now, turns, [self.obs(200, 90)], events)
            self.assertEqual(count, expected)

    def test_detection_age_typos_reset_boundaries_and_included_count(self):
        reset = [(self.now - 400, "5h", self.now - 200)]
        rows = [self.obs(300, 90), self.obs(100, 20)]
        for samples, events in (([self.obs(16 * 86400, 90), self.obs(16 * 86400 - 120, 20)], []),
                                ([self.obs(300, 90), self.obs(-31, 10)], []),
                                ([*rows, self.obs(65, 90)], []), (rows, reset)):
            self.assertEqual(server.ClaudeMonitor._detect_external_usage(self.acc, self.now, [], samples, events)[0], 0)
        turns = {"a": [_make_claude_turn(self.now - 150, inp=200_000)]}
        fit = server.ClaudeMonitor._ols_estimate([self.acc], turns, rows, self.now, events_429_by_acc={"a": reset})
        self.assertEqual(fit["pairCount"], 0)
        self.assertFalse(fit["hasLearnedLimit"])
        self.assertEqual(fit["observationCount"], 2)
        fit = server.ClaudeMonitor._ols_estimate([self.acc], turns, rows, self.now, excluded_account_ids={"a"})
        self.assertEqual(fit["observationCount"], 0)
        self.assertEqual(fit["totalHistoryCount"], 2)
        fit = server.ClaudeMonitor._ols_estimate([self.acc], turns, rows, self.now)
        self.assertTrue(fit["hasLearnedLimit"])

    def test_learned_limit_cannot_bridge_rebounds_plan_changes_or_resets(self):
        for barrier in (self.obs(200, 95), self.obs(200, 100, isReset=True), self.obs(200, 90, planMultiplier=5)):
            rows = [self.obs(300, 90), barrier, self.obs(100, 30)]
            self.assertIsNone(server.ClaudeMonitor._learned_limit(
                rows, [{"epoch": self.now - 240, "weightedTokens": 100_000}]))
        rows = [self.obs(300, 90), self.obs(100, 30, planMultiplier=5)]
        self.assertIsNone(server.ClaudeMonitor._learned_limit(rows, [_make_claude_turn(self.now - 150, inp=100_000)]))


class AtomicBackendTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.enterContext(mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": "", "ANTIGRAVITY_CSRF_TOKEN": ""}))
        self.now = int(time.time())
        self.file = self.root / "accounts.json"
        self.engine = server.MonitorEngine(brain_dir=self.root / "brain", codex_dir=self.root / "sessions",
            claude_dir=self.root / "projects", accounts_file=self.file, turns_history_file=self.root / "turns.jsonl",
            cli_brain_explicit=True, cli_codex_explicit=True, cli_claude_explicit=True)

    def row(self, age, pct, tokens=0, aid="acc-1"):
        return {"at": self.now - age, "accountId": aid, "window": "5h", "remainPct": pct,
                "snap": {"inputTokens": tokens}}

    def test_ag_drop_age_future_and_corrections(self):
        cfg = self.engine._accounts_cfg
        cfg["accounts"][0]["reset5hEpoch"] = 0
        for rows, detected in (([self.row(300, 90), self.row(100, 20)], True),
                               ([self.row(300, 90), self.row(100, 20), self.row(60, 90)], False),
                               ([self.row(300, 90), self.row(-40, 20)], False),
                               ([self.row(1_400_000, 90), self.row(1_399_000, 20)], False)):
            cfg["observations"] = rows
            self.assertEqual(self.engine._detect_ag_external_usage()["acc-1"]["externalUsageDetected"], detected)

    def test_deleted_account_and_exclusions_disappear_from_both_learning_paths(self):
        e = self.engine
        cfg = e._accounts_cfg
        cfg["accounts"][1]["plan"] = "ultra-5x"
        cfg["accounts"][2].update(plan="custom", limit5h=456789, limit7d=654321)
        cfg["accounts"][3]["sharedMode"] = "shared"
        cfg["observations"] = [self.row(500, 100), self.row(200, 50, 1_000_000),
                               self.row(50, 10, 200_000, "acc-4"), {**self.row(5, 100, 0, "acc-2"), "isReset": True}]
        learned = e._analyze_observations()
        self.assertTrue(learned["hasLearnedLimit"])
        self.assertEqual(learned["observationCount"], 2)
        e._apply_learned_to_cfg(learned)
        self.assertEqual(cfg["accounts"][1]["limit5h"], 10_000_000)
        self.assertTrue(e.delete_account({"accountId": "acc-1"})["ok"])
        fit = e._analyze_observations()
        self.assertEqual((fit["pairCount"], fit["observationCount"], fit["totalHistoryCount"]), (0, 0, 4))
        self.assertFalse(fit["hasLearnedLimit"])
        scaled, custom = e._accounts_cfg["accounts"][:2]
        self.assertEqual((scaled["limit5h"], scaled["limit7d"]), (5 * e.DEFAULT_LIMIT_5H, 5 * e.DEFAULT_LIMIT_7D))
        self.assertEqual((custom["limit5h"], custom["limit7d"]), (456789, 654321))

    def test_invalid_and_mixed_settings_never_save(self):
        e = self.engine
        sharing = {"codex": {"codex-1": "shared"}}
        bad = [(e.add_account, {"sharedMode": None}), (e.add_codex_account, {"sharedMode": "bogus"}),
               (e.update_account, {"accountId": "missing", "name": "Test"}),
               (e.update_codex_account, {"accountId": "unknown", "name": "Test"}),
               (e.update_codex_account, {"accountId": "codex-1", "sharedMode": None}),
               (e.update_account, {"accountId": "acc-1", "name": "Test", "plan": "bad"}),
               (e.add_account, {"limit7d": 0}),
               (e.set_provider_settings, {"providers": None, "accountSharing": sharing}),
               (e.set_provider_settings, {"providers": {"codex": {"visibility": "hide"},
                                                         " Codex ": {"visibility": "show"}}}),
               (e.set_provider_settings, {"accountSharing": {**sharing, "CODEX": {"codex-1": "single"}}}),
               (e.set_provider_settings, {"provider": "codex", "customPath": r"\??\C:\device"}),
               (e.set_provider_settings, {"provider": "codex", "visibility": None, "accountSharing": sharing})]
        for value in (0, -1, True, None, "bad", 1.25, float("inf")):
            bad.append((e.update_account, {"accountId": "acc-1", "name": "Test", "limit5h": value}))
        before = json.dumps(e._accounts_cfg)
        with mock.patch.object(e, "_save_accounts_cfg") as save:
            for action, payload in bad:
                with self.subTest(action=action.__name__, payload=payload):
                    self.assertFalse(action(payload).get("ok"))
                    self.assertEqual(json.dumps(e._accounts_cfg), before)
            save.assert_not_called()

    def test_save_failure_leaves_live_state_and_files_unchanged(self):
        e = self.engine
        before = json.dumps(e._accounts_cfg)
        disk = self.file.read_bytes()
        original = e._accounts_cfg

        def fail(candidate):
            self.assertIs(e._accounts_cfg, original)
            self.assertIsNot(candidate["observations"], original["observations"])
            self.assertIsNot(candidate["accounts"][0], original["accounts"][0])
            return False

        with mock.patch.object(e, "_save_accounts_cfg", side_effect=fail):
            for action, payload in ((e.update_account, {"accountId": "acc-1", "limit5h": 450_000, "sharedMode": "shared"}),
                                    (e.add_account, {}), (e.delete_account, {"accountId": "acc-1"}),
                                    (e.add_codex_account, {"name": "New"}),
                                    (e.update_codex_account, {"accountId": "codex-1", "sharedMode": "shared"}),
                                    (e.switch_account, "acc-2"),
                                    (e.set_provider_settings, {"accountSharing": {"antigravity": {"acc-1": "shared"}}})):
                with self.subTest(action=action.__name__):
                    self.assertFalse(action(payload).get("ok"))
                    self.assertEqual(json.dumps(e._accounts_cfg), before)
                    self.assertEqual(self.file.read_bytes(), disk)

    def test_manual_limits_are_applied_before_single_reanchor(self):
        e = self.engine
        cfg = e._accounts_cfg
        cfg["accounts"][0].update(offset5hAt=self.now - 60, reset5hEpoch=0)
        cfg["observations"] = [self.row(60, 75, 100_000)]
        original = server.MonitorEngine._reanchor_active_offsets
        with mock.patch.object(server.MonitorEngine, "_reanchor_active_offsets", autospec=True, side_effect=original) as anchor:
            res = e.update_account({"accountId": "acc-1", "sharedMode": "shared",
                                    "limit5h": 2_000_000, "limit7d": 9_000_000})
            self.assertTrue(res["ok"])
            anchor.assert_called_once()
        acc = json.loads(self.file.read_text(encoding="utf-8"))["accounts"][0]
        self.assertEqual((acc["limit5h"], acc["limit7d"], acc["offset5h"]), (2_000_000, 9_000_000, 400_000))

    def test_discovery_failure_after_commit_returns_warning(self):
        with mock.patch.object(self.engine, "_probe_providers_raw", side_effect=OSError("unavailable")):
            result = self.engine.set_provider_settings({"provider": "claude", "visibility": "hide"})
        self.assertTrue(result["ok"])
        self.assertIn("discoveryWarning", result)
        self.assertEqual(json.loads(self.file.read_text(encoding="utf-8"))["providerSources"]["claude"]["visibility"], "hide")

    def test_late_discovery_cannot_restore_old_directory(self):
        e = self.engine
        target = self.root / "alternative"
        target.mkdir()
        original = e._probe_providers_raw
        stale = original(self.now, server._default_provider_sources(), force=True)
        first = True

        def race(now, sources, force=False):
            nonlocal first
            if first:
                first = False
                self.assertTrue(e.set_provider_settings({"provider": "codex", "customPath": str(target)})["ok"])
                return stale
            return original(now, sources, force)

        with mock.patch.object(e, "_probe_providers_raw", side_effect=race):
            raw = e._ensure_providers_bound(self.now, force=True)
        self.assertEqual(e.codex_dir, target)
        self.assertEqual(raw["codex"]["activePath"], target)
        other = original(self.now + 1, server._default_provider_sources())
        self.assertNotEqual(other["codex"]["activePath"], target)
        self.assertEqual(e._ensure_providers_bound(self.now + 2)["codex"]["activePath"], target)

    def test_legacy_ag_defaults_upgrade_only_when_uncalibrated(self):
        legacy_path = self.root / "legacy_accounts.json"
        legacy_cfg = {
            "activeAccountId": "acc-1",
            "weights": {"input": 1.0, "cache": 0.027, "output": 1.0},
            "modelMultipliers": {},
            "anchorFamily": "",
            "observations": [],
            "accounts": [
                {"id": "acc-1", "name": "Pro", "plan": "pro", "limit5h": 10_100_000, "limit7d": 29_500_000},
                {"id": "acc-2", "name": "Ultra", "plan": "ultra-5x", "limit5h": 50_500_000, "limit7d": 147_500_000},
                {"id": "acc-3", "name": "Custom", "plan": "custom", "limit5h": 10_100_000, "limit7d": 29_500_000},
            ],
            "switches": [{"accountId": "acc-1", "at": self.now}],
        }
        legacy_path.write_text(json.dumps(legacy_cfg), encoding="utf-8")
        eng = server.MonitorEngine(
            self.root / "brain_legacy", accounts_file=legacy_path,
            turns_history_file=self.root / "turns_legacy.jsonl",
            codex_dir=self.root / "codex_legacy", claude_dir=self.root / "claude_legacy",
        )
        cfg = eng._accounts_cfg
        self.assertEqual(cfg["weights"], {"input": 1.0, "cache": eng.PRIOR_W_CACHE, "output": eng.PRIOR_W_OUT})
        self.assertEqual(cfg["anchorFamily"], eng.DEFAULT_ANCHOR_FAMILY)
        self.assertEqual(cfg["modelMultipliers"], eng.DEFAULT_MODEL_MULTIPLIERS)
        by_id = {a["id"]: a for a in cfg["accounts"]}
        self.assertEqual((by_id["acc-1"]["limit5h"], by_id["acc-1"]["limit7d"]), (eng.DEFAULT_LIMIT_5H, eng.DEFAULT_LIMIT_7D))
        self.assertEqual((by_id["acc-2"]["limit5h"], by_id["acc-2"]["limit7d"]), (5 * eng.DEFAULT_LIMIT_5H, 5 * eng.DEFAULT_LIMIT_7D))
        self.assertEqual((by_id["acc-3"]["limit5h"], by_id["acc-3"]["limit7d"]), (10_100_000, 29_500_000))

        # With observations present, existing calibrated values must remain untouched
        obs_path = self.root / "calibrated_accounts.json"
        obs_cfg = dict(legacy_cfg, observations=[{"id": "obs-1", "at": self.now, "accountId": "acc-1", "window": "5h", "remainPct": 80.0, "snap": {}}])
        obs_path.write_text(json.dumps(obs_cfg), encoding="utf-8")
        eng_obs = server.MonitorEngine(
            self.root / "brain_obs", accounts_file=obs_path,
            turns_history_file=self.root / "turns_obs.jsonl",
            codex_dir=self.root / "codex_obs", claude_dir=self.root / "claude_obs",
        )
        self.assertEqual(eng_obs._accounts_cfg["weights"], {"input": 1.0, "cache": 0.027, "output": 1.0})
        self.assertEqual(eng_obs._accounts_cfg["accounts"][0]["limit5h"], 10_100_000)


class SwitchCorrectionTests(unittest.TestCase):
    """A switch that was recorded late, early or not at all, compared with one pressed on time."""

    T0 = 1_760_000_000.0

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.enterContext(mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": "", "ANTIGRAVITY_CSRF_TOKEN": ""}))
        self.clock = [self.T0]
        clock = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("__")})
        clock.time = lambda: self.clock[0]
        self.enterContext(mock.patch.object(server, "time", clock))
        self.count = 0

    def make(self, accounts=("acc-1", "acc-2", "acc-3"), plans=None):
        self.count += 1
        root = self.root / f"run-{self.count}"
        root.mkdir()
        cfg = {
            "activeAccountId": accounts[0],
            "weights": {"input": 1.0, "cache": 0.05, "output": 5.0},
            "modelMultipliers": {}, "anchorFamily": "", "quotaModel": "weighted-v2",
            "accounts": [{"id": a, "name": a, "plan": (plans or {}).get(a, "pro"), "sharedMode": "single",
                          "limit5h": 4_000_000, "limit7d": 20_000_000, "offset5h": 0, "offset7d": 0,
                          "offset5hAt": 0.0, "offset7dAt": 0.0, "reset5hEpoch": 0.0, "reset7dEpoch": 0.0}
                         for a in accounts],
            "switches": [{"accountId": accounts[0], "at": self.T0 - 30 * 86400}], "observations": [],
        }
        (root / "accounts.json").write_text(json.dumps(cfg), encoding="utf-8")
        return self.open(root)

    def open(self, root):
        return server.MonitorEngine(
            brain_dir=root / "brain", codex_dir=root / "codex", claude_dir=root / "claude",
            accounts_file=root / "accounts.json", turns_history_file=root / "turns.jsonl",
            cli_brain_explicit=True, cli_codex_explicit=True, cli_claude_explicit=True)

    def play(self, e, events):
        """events: (minute, action, argument). Turns arrive every two minutes in one long chat."""
        end = max(m for m, _, _ in events)
        steps = sorted([(m, 0, "turn", None) for m in range(0, int(end) + 1, 2)] +
                       [(m, 1, what, arg) for m, what, arg in events], key=lambda s: s[:2])
        for minute, _, what, arg in steps:
            self.clock[0] = self.T0 + minute * 60
            if what == "turn":
                ts, number = self.clock[0] - 1, minute // 2 + 1
                used = {"model": "gemini-3-pro", "cache": 90_000}
                with e.turns_history_file.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"ts": ts, "conv": "chat", "turn": number, "step": minute, "acc": "", **used,
                                        "in": 4000 + minute, "out": 900}) + "\n")
                # The quota view reads the transcript, which keeps only the latest 500 turns.
                chat = e._transcripts.setdefault("chat", types.SimpleNamespace(
                    conv_id="chat", history=[], planner_turns=0, last_activity_epoch=0, pending_ledger_turns=[]))
                chat.history = (chat.history + [{**used, "epoch": ts, "at": "", "turn": number, "input": 4000 + minute,
                                                 "output": 900}])[-500:]
                chat.planner_turns, chat.last_activity_epoch = number, ts
                e._invalidate_caches()
            elif what == "switch":
                self.assertTrue(e.switch_account(arg)["ok"])
            elif what == "add":
                self.assertEqual(e.add_account({"name": arg})["account"]["id"], arg)
            elif what == "read":
                acc, five, week = arg
                self.assertTrue(e.sync_quota({"accountId": acc, "remainPct5h": five, "remainPct7d": week}).get("ok"))
            elif what == "reset":
                self.assertTrue(e.reset_quota({"accountId": arg, "window": "both"}).get("ok"))
            elif what == "fix":
                res = self.fix(e, **arg)
                self.assertTrue(res["ok"], res)
            elif what == "undo":
                res = self.undo(e)
                self.assertTrue(res["ok"], res)
        return e

    def at(self, minute):
        return self.T0 + minute * 60 - 30

    def rev(self, e):
        return e.switch_context()["rev"]

    def undo(self, e):
        return e.undo_switch_fix({"rev": self.rev(e)})

    def fix(self, e, acc, start, end=None, resets=True, **extra):
        p = {"accountId": acc, "from": self.at(start), "rev": self.rev(e), **extra}
        if end is not None:
            p["to"] = self.at(end)
        if resets:
            p["moveResets"] = [r["id"] for r in e.preview_switch_fix(p).get("resets", []) if r["late"]]
        return e.correct_switch(p)

    def percents(self, e):
        view = e._compute_account_windows(self.clock[0])
        return {a: (w["last5h"]["remainPct"], w["last7d"]["remainPct"]) for a, w in view.items()}

    def limits(self, e):
        return {a["id"]: (a["limit5h"], a["limit7d"]) for a in e._accounts_cfg["accounts"]}

    def assertSameQuota(self, got, want):
        a, b = self.percents(got), self.percents(want)
        for acc in b:
            for x, y in zip(a[acc], b[acc]):
                self.assertAlmostEqual(x, y, delta=0.15, msg=f"{acc}: {a} != {b}")

    def timeline(self, e):
        return [(sw["accountId"], round((sw["at"] - self.T0) / 60, 2)) for sw in e._accounts_cfg["switches"][1:]]

    def test_late_switch_equals_one_pressed_on_time(self):
        # Percentages entered before, between and after the real change, on both accounts.
        readings = [(40, "read", ("acc-1", 90, 95)), (170, "read", ("acc-2", 80, 93)), (260, "read", ("acc-2", 66, 90))]
        on_time = self.play(self.make(), readings + [(99.5, "switch", "acc-2")])
        late = self.play(self.make(), readings + [(200, "switch", "acc-2")])
        self.assertGreater(max(abs(x - y) for a, b in zip(self.percents(late).values(), self.percents(on_time).values())
                               for x, y in zip(a, b)), 1)
        self.assertTrue(self.fix(late, "acc-2", 100)["ok"])
        self.assertSameQuota(late, on_time)
        for acc, pair in self.limits(on_time).items():
            for got, want in zip(self.limits(late)[acc], pair):
                self.assertAlmostEqual(got / want, 1, delta=0.002)
        self.assertEqual(self.timeline(late), [("acc-2", 99.5)])

    def test_reset_pressed_with_the_late_switch_moves_too(self):
        after = [(230, "read", ("acc-2", 70, 92)), (300, "read", ("acc-2", 52, 88))]
        on_time = self.play(self.make(), after + [(99.5, "switch", "acc-2"), (99.51, "reset", "acc-2")])
        late = self.play(self.make(), after + [(200, "switch", "acc-2"), (200.2, "reset", "acc-2")])
        kept = self.play(self.make(), after + [(200, "switch", "acc-2"), (200.2, "reset", "acc-2")])
        self.assertTrue(self.fix(late, "acc-2", 100)["ok"])
        self.assertTrue(self.fix(kept, "acc-2", 100, resets=False)["ok"])
        self.assertSameQuota(late, on_time)
        for acc, pair in self.limits(on_time).items():
            for got, want in zip(self.limits(late)[acc], pair):
                self.assertAlmostEqual(got / want, 1, delta=0.002)
        self.assertNotEqual(self.limits(kept), self.limits(late))
        times = [o["at"] for o in late._accounts_cfg["observations"]]
        self.assertEqual(times, sorted(times))

    def test_undo_restores_the_late_state_and_keeps_new_readings(self):
        base = [(40, "read", ("acc-1", 90, 95)), (170, "read", ("acc-2", 80, 93)), (200, "switch", "acc-2"),
                (200.2, "reset", "acc-2")]
        later = [(240, "read", ("acc-1", 71, 90)), (241, "read", ("acc-2", 77, 91)), (300, "poll", None)]
        plain = self.play(self.make(), base + later)
        undone = self.play(self.make(), base + later + [(210, "fix", {"acc": "acc-2", "start": 100}), (290, "undo", None)])
        self.assertSameQuota(undone, plain)
        self.assertEqual(self.limits(undone), self.limits(plain))
        self.assertEqual(undone._accounts_cfg["switches"], plain._accounts_cfg["switches"])
        self.assertEqual(undone._accounts_cfg["observations"], plain._accounts_cfg["observations"])
        self.assertNotIn("lastSwitchFix", undone._accounts_cfg)
        self.assertEqual(self.undo(undone)["code"], "no-undo")

    def test_undo_survives_a_restart_and_ends_with_a_new_switch(self):
        e = self.play(self.make(), [(200, "switch", "acc-2")])
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        e = self.open(e.accounts_file.parent)
        self.assertTrue(e._switch_summary()["canUndo"])
        self.assertEqual(e._switch_summary()["fixedTurns"], 51)
        self.assertTrue(e.switch_account("acc-3")["ok"])
        self.assertFalse(e._switch_summary()["canUndo"])
        self.assertEqual(self.undo(e)["code"], "no-undo")

    def test_undo_is_refused_after_a_related_account_was_deleted(self):
        for gone, allowed in (("acc-1", False), ("acc-3", True)):
            with self.subTest(gone=gone):
                e = self.play(self.make(), [(200, "switch", "acc-2")])
                self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
                self.assertTrue(e.delete_account({"accountId": gone})["ok"])
                self.assertEqual(self.undo(e)["ok"], allowed)

    def test_switch_pressed_too_early_moves_later(self):
        e = self.play(self.make(), [(60, "switch", "acc-2"), (200, "poll", None)])
        self.assertTrue(self.fix(e, "acc-2", 120)["ok"])
        self.assertEqual(self.timeline(e), [("acc-2", 119.5)])

    def test_older_interval_keeps_later_switches(self):
        e = self.play(self.make(), [(100, "switch", "acc-2"), (200, "switch", "acc-3"), (300, "poll", None)])
        p = {"accountId": "acc-2", "from": self.at(60), "to": self.at(100), "rev": self.rev(e)}
        res = e.preview_switch_fix(p)
        self.assertEqual(([m["turns"] for m in res["moved"]], res["dropped"]), ([20], []))
        self.assertTrue(e.correct_switch(p)["ok"])
        self.assertEqual(e._accounts_cfg["activeAccountId"], "acc-3")
        self.assertEqual([a for a, _ in self.timeline(e)], ["acc-2", "acc-1", "acc-2", "acc-3"])

    def test_forgotten_account_in_the_middle(self):
        readings = [(150, "read", ("acc-3", 80, 95)), (260, "read", ("acc-2", 70, 92))]
        on_time = self.play(self.make(), readings + [(99.5, "switch", "acc-3"), (159.5, "switch", "acc-2")])
        late = self.play(self.make(), readings + [(220, "switch", "acc-2")])
        self.assertTrue(self.fix(late, "acc-2", 160)["ok"])
        self.assertTrue(self.fix(late, "acc-3", 100, 160)["ok"])
        self.assertEqual(self.timeline(late), self.timeline(on_time))
        self.assertSameQuota(late, on_time)
        self.assertEqual(late._accounts_cfg["activeAccountId"], "acc-2")

    def test_removing_other_switches_needs_confirmation(self):
        e = self.play(self.make(), [(100, "switch", "acc-2"), (200, "switch", "acc-3"), (300, "poll", None)])
        before = copy.deepcopy(e._accounts_cfg)
        res = self.fix(e, "acc-3", 60)
        self.assertEqual((res["code"], [d["accountId"] for d in res["dropped"]]), ("crosses", ["acc-2"]))
        self.assertEqual(e._accounts_cfg, before)
        self.assertTrue(self.fix(e, "acc-3", 60, confirmDrops=True)["ok"])
        self.assertEqual(self.timeline(e), [("acc-3", 59.5)])

    def test_turns_beyond_the_transcript_history_are_moved(self):
        # The live quota view keeps the latest 500 turns of a chat, the ledger keeps all of them.
        e = self.play(self.make(), [(1400, "switch", "acc-2")])
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(e._switch_summary()["fixedTurns"], 651)
        self.assertEqual(len(e._turns_by_account()["acc-2"][0]), 651)

    def test_invalid_corrections_change_nothing(self):
        e = self.play(self.make(), [(200, "switch", "acc-2"), (210, "poll", None)])
        base = e._accounts_cfg["switches"][-1]["at"]
        good = {"accountId": "acc-2", "from": self.at(100), "rev": self.rev(e)}
        before, disk = copy.deepcopy(e._accounts_cfg), e.accounts_file.read_bytes()
        cases = [("account", {"accountId": "nope"}), ("account", {"accountId": None}), ("account", {"accountId": ["acc-2"]}),
                 ("time", {"from": None}), ("time", {"from": True}), ("time", {"from": float("nan")}),
                 ("time", {"from": float("inf")}), ("time", {"from": "100"}), ("time", {"from": 10 ** 400}),
                 ("time", {"to": float("nan")}), ("time", {"to": False}),
                 ("future", {"from": self.clock[0] + 5}), ("future", {"to": self.clock[0] + 5}),
                 ("before-first", {"from": self.T0 - 31 * 86400}), ("order", {"to": self.at(90)}),
                 ("stale", {"rev": "x"}), ("stale", {"rev": None}), ("unchanged", {"from": base}),
                 ("resets", {"moveResets": ["obs-1"]}), ("resets", {"moveResets": "obs-1"}), ("resets", {"moveResets": [1]})]
        for code, change in cases:
            with self.subTest(change=change):
                self.assertEqual(e.correct_switch({**good, **change})["code"], code)
                self.assertEqual(e._accounts_cfg, before)
        self.assertEqual(e.accounts_file.read_bytes(), disk)
        self.assertTrue(e.correct_switch(good)["ok"])

    def test_failed_save_changes_neither_memory_nor_disk(self):
        e = self.play(self.make(), [(170, "read", ("acc-2", 80, 93)), (200, "switch", "acc-2"), (200.2, "reset", "acc-2")])
        for action in (lambda: self.fix(e, "acc-2", 100), lambda: self.undo(e)):
            before, percents, disk = copy.deepcopy(e._accounts_cfg), self.percents(e), e.accounts_file.read_bytes()
            with mock.patch.object(e, "_save_accounts_cfg", return_value=False):
                self.assertEqual(action()["code"], "save")
            self.assertEqual(e._accounts_cfg, before)
            self.assertEqual(self.percents(e), percents)
            self.assertEqual(e.accounts_file.read_bytes(), disk)
            self.assertTrue(action()["ok"])

    def test_preview_and_context_change_nothing(self):
        e = self.play(self.make(), [(100, "read", ("acc-1", 80, 93)), (200, "switch", "acc-2"), (200.2, "reset", "acc-2")])
        before, disk = copy.deepcopy(e._accounts_cfg), e.accounts_file.read_bytes()
        p = {"accountId": "acc-2", "from": self.at(90), "rev": self.rev(e)}
        res = e.preview_switch_fix(p)
        self.assertEqual((res["movedTurns"], len(res["readings"]), len(res["resets"])), (56, 2, 2))
        self.assertTrue(all(r["late"] for r in res["resets"]))
        ctx = e.switch_context(short=True)
        self.assertEqual((ctx["baseAt"], ctx["activeAccountId"], len(ctx["starts"]), ctx["more"]),
                         (self.T0 + 200 * 60, "acc-2", server.SWITCH_START_LIMIT, True))
        older = e.switch_context(ctx["starts"][-1]["at"], short=True)
        self.assertLess(older["starts"][0]["at"], ctx["starts"][-1]["at"])
        self.assertEqual(e._accounts_cfg, before)
        self.assertEqual(e.accounts_file.read_bytes(), disk)

    def resets(self, e, acc):
        a = next(a for a in e._accounts_cfg["accounts"] if a["id"] == acc)
        times = [o["at"] for o in e._accounts_cfg["observations"]]
        self.assertEqual(times, sorted(times))
        return [round((a[f"reset{win}Epoch"] - self.T0) / 60, 1) for win in ("5h", "7d")]

    def test_undo_puts_back_each_of_several_moved_resets(self):
        events = [(200, "switch", "acc-2"), (200.2, "reset", "acc-2"), (201, "reset", "acc-2"), (400, "poll", None)]
        plain, e = self.play(self.make(), events), self.play(self.make(), events)
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [99.5, 99.5])
        self.assertTrue(self.undo(e)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [201, 201])
        self.assertEqual(self.percents(e), self.percents(plain))

    def test_reset_moves_no_further_than_the_corrected_period(self):
        # acc-2 was pressed by mistake, so the correction joins two periods of acc-1.
        e = self.play(self.make(), [(100, "reset", "acc-1"), (200, "switch", "acc-2"), (300, "switch", "acc-1"),
                                    (300.2, "reset", "acc-1"), (400, "poll", None)])
        self.assertTrue(self.fix(e, "acc-1", 190, confirmDrops=True)["ok"])
        self.assertEqual(self.timeline(e), [])
        self.assertEqual(self.resets(e, "acc-1"), [200, 200])

    def test_reset_moves_across_several_replaced_accounts(self):
        e = self.play(self.make(), [(150, "switch", "acc-3"), (200, "switch", "acc-2"), (200.2, "reset", "acc-2"), (210, "poll", None)])
        self.assertTrue(self.fix(e, "acc-2", 100, confirmDrops=True)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [99.5, 99.5])

    def test_newer_reset_without_a_reading_still_counts(self):
        e = self.play(self.make(), [(200, "switch", "acc-2"), (200.2, "reset", "acc-2"), (250, "poll", None)])
        for win in ("5h", "7d"):
            e._accounts_cfg["accounts"][1][f"reset{win}Epoch"] = self.T0 + 240 * 60
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [240, 240])

    def test_reading_counts_again_after_its_window_had_expired(self):
        # The late timeline ends the 5 hours of acc-1 early, which drops what its reading said.
        readings = [(262.3, "read", ("acc-1", 72, 93)), (344.3, "read", ("acc-2", 70, 73))]
        on_time = self.play(self.make(), readings + [(147.5, "switch", "acc-2"), (350, "poll", None)])
        late = self.play(self.make(), readings + [(200, "switch", "acc-2"), (350, "poll", None)])
        self.assertEqual(self.percents(late)["acc-1"][0], 100)
        self.assertTrue(self.fix(late, "acc-2", 148)["ok"])
        self.assertLess(self.percents(on_time)["acc-1"][0], 99)
        self.assertSameQuota(late, on_time)

    def test_newest_reset_still_counts_when_an_older_one_stays(self):
        e = self.play(self.make(), [(150, "reset", "acc-2"), (300, "switch", "acc-2"), (300.2, "reset", "acc-2"), (400, "poll", None)])
        p = {"accountId": "acc-2", "from": self.at(100), "rev": self.rev(e)}
        self.assertEqual([r["late"] for r in e.preview_switch_fix(p)["resets"]], [False, False, True, True])
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [150, 150])

    def test_account_that_was_also_added_late_gets_the_turns(self):
        rest = [(230, "read", ("acc-4", 70, 90)), (260, "poll", None)]
        on_time = self.play(self.make(), [(99, "add", "acc-4"), (99.5, "switch", "acc-4"), *rest])
        late = self.play(self.make(), [(190, "add", "acc-4"), (200, "switch", "acc-4"), *rest])
        plain = self.percents(late)
        self.assertEqual(self.resets(late, "acc-4"), [190, 190])
        self.assertTrue(self.fix(late, "acc-4", 100)["ok"])
        self.assertEqual(self.resets(late, "acc-4"), [99.5, 99.5])
        self.assertSameQuota(late, on_time)
        self.assertTrue(self.undo(late)["ok"])
        self.assertEqual(self.resets(late, "acc-4"), [190, 190])
        self.assertEqual(self.percents(late), plain)

    def test_chat_longer_than_the_live_memory(self):
        rest = [(1330, "read", ("acc-2", 70, 80)), (1360, "poll", None)]
        on_time = self.play(self.make(), [(99.5, "switch", "acc-2"), *rest])
        late = self.play(self.make(), [(1300, "switch", "acc-2"), *rest])
        self.assertTrue(self.fix(late, "acc-2", 100)["ok"])
        self.assertSameQuota(late, on_time)

    def test_reset_whose_reading_was_deleted_does_not_move(self):
        e = self.play(self.make(), [(40, "read", ("acc-2", 80, 90)), (200, "switch", "acc-2"), (150, "reset", "acc-2")])
        for o in [o for o in e._accounts_cfg["observations"] if o.get("isReset")]:
            e.delete_observation(o["id"])
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(self.resets(e, "acc-2"), [150, 150])

    def test_readings_from_before_model_tracking(self):
        reading = [(170, "read", ("acc-2", 80, 93))]
        on_time = self.play(self.make(), reading + [(99.5, "switch", "acc-2"), (230, "poll", None)])
        late = self.play(self.make(), reading + [(200, "switch", "acc-2"), (230, "poll", None)])
        for o in late._accounts_cfg["observations"]:
            o["snap"].pop("byFamily")
        self.assertTrue(self.fix(late, "acc-2", 100)["ok"])
        self.assertSameQuota(late, on_time)

    def test_tokens_that_only_a_reading_knows_are_kept(self):
        for by_family in (None, {"gone": {"inputTokens": 3_000_000, "cacheReadTokens": 1_000_000, "outputTokens": 50_000, "turns": 9}}):
            with self.subTest(by_family=by_family):
                e = self.play(self.make(), [(90, "read", ("acc-2", 80, 93)), (200, "switch", "acc-2"), (210, "poll", None)])
                for o in e._accounts_cfg["observations"]:
                    o["snap"] = {"inputTokens": 3_000_000, "cacheReadTokens": 1_000_000, "outputTokens": 50_000, "turns": 9}
                    if by_family:
                        o["snap"]["byFamily"] = copy.deepcopy(by_family)
                self.assertTrue(self.fix(e, "acc-2", 50)["ok"])
                moved = range(50, 91, 2)
                for o in e._accounts_cfg["observations"]:
                    self.assertEqual((o["snap"]["inputTokens"], o["snap"]["cacheReadTokens"], o["snap"]["turns"]),
                                     (3_000_000 + sum(4000 + m for m in moved), 1_000_000 + 90_000 * len(moved), 9 + len(moved)))

    def test_limits_stay_when_no_reading_changes(self):
        e = self.play(self.make(), [(40, "read", ("acc-1", 60, 90)), (200, "switch", "acc-2"), (210, "poll", None)])
        e._accounts_cfg["accounts"][0]["limit5h"] = 5_555_555
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        self.assertEqual(self.limits(e)["acc-1"][0], 5_555_555)

    def test_damaged_undo_record_only_costs_the_undo(self):
        e = self.play(self.make(), [(200, "switch", "acc-2"), (200.2, "reset", "acc-2")])
        self.assertTrue(self.fix(e, "acc-2", 100)["ok"])
        good = json.loads(e.accounts_file.read_text(encoding="utf-8"))
        self.assertTrue(server._valid_switch_fix(good["lastSwitchFix"]))
        for change in ("x", None, {"turns": None}, {"accountIds": 5}, {"resets": None}, {"added": [{}]}, {"switches": [{"at": 1}]}, {"snaps": [1]}):
            with self.subTest(change=change):
                fix = {**good["lastSwitchFix"], **change} if isinstance(change, dict) else change
                e.accounts_file.write_text(json.dumps({**good, "lastSwitchFix": fix}), encoding="utf-8")
                other = self.open(e.accounts_file.parent)
                self.assertFalse(other._switch_summary()["canUndo"])
                self.assertEqual(self.undo(other)["code"], "no-undo")
                self.assertTrue(other.delete_account({"accountId": "acc-3"})["ok"])

    def test_new_account_does_not_inherit_a_deleted_one_through_undo(self):
        e = self.play(self.make(), [(100, "switch", "acc-3"), (200, "poll", None)])
        self.assertTrue(e.delete_account({"accountId": "acc-3"})["ok"])
        self.assertTrue(self.fix(e, "acc-1", 90, confirmDrops=True)["ok"])
        self.assertEqual(e.add_account({"name": "new"})["account"]["id"], "acc-4")

    def test_a_row_lists_the_accounts_of_its_turns(self):
        e = self.play(self.make(), [(100, "switch", "acc-2"), (200, "poll", None)])
        self.assertEqual([s["accountIds"] for s in e.switch_context()["starts"]], [["acc-1", "acc-2"]])

    def test_short_pauses_are_listed_only_on_request(self):
        e = self.make()
        turns = [(self.T0 + s, 1, 0, 0, 0, "m") for s in (10, 20, 200, 1000, 1010)]
        self.clock[0] = self.T0 + 2000
        with mock.patch.object(e, "_load_non_claude_turns", return_value=turns):
            for short, want in ((False, [(1000, 2), (10, 3)]), (True, [(1000, 2), (200, 1), (10, 2)])):
                starts = [(s["at"] - self.T0, s["turns"]) for s in e.switch_context(short=short)["starts"]]
                self.assertEqual(starts, want)

    def test_switches_out_of_time_order_are_sorted_when_loaded(self):
        e = self.play(self.make(), [(100, "switch", "acc-2"), (200, "switch", "acc-3"), (210, "poll", None)])
        cfg = json.loads(e.accounts_file.read_text(encoding="utf-8"))
        cfg["switches"].reverse()
        e.accounts_file.write_text(json.dumps(cfg), encoding="utf-8")
        e = self.open(e.accounts_file.parent)
        ctx = e.switch_context()
        self.assertEqual([s["accountId"] for s in ctx["recent"]], ["acc-1", "acc-2", "acc-3"])
        self.assertTrue(e.preview_switch_fix({"accountId": "acc-3", "from": self.at(150), "rev": ctx["rev"]})["ok"])

    def test_switch_from_the_future_does_not_hide_a_new_one(self):
        e = self.make()
        e._accounts_cfg["switches"].append({"accountId": "acc-2", "at": self.T0 + 7200})
        e._accounts_cfg["activeAccountId"] = "acc-2"
        self.assertTrue(e.switch_account("acc-3")["ok"])
        self.assertEqual([sw["accountId"] for sw in e._accounts_cfg["switches"]], ["acc-1", "acc-3"])
        self.assertEqual(e._account_for_epoch(self.T0 + 9000), "acc-3")


if __name__ == "__main__":
    unittest.main()
