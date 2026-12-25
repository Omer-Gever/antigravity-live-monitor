"""Unit and HTTP integration tests for Claude Plan-Normalize OLS and Codex/Claude telemetry parity.

All tests run strictly inside temporary directories and never read or modify live accounts.json.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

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
    costs: dict | None = None,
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
    server._claude_price_turn(turn, costs or server._CLAUDE_DEFAULT_COSTS)
    return turn


def _write_claude_jsonl(path: Path, session_id: str, turns: list[dict], running: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for idx, t in enumerate(turns):
        ts = _iso(t["epoch"])
        if idx == 0:
            lines.append(
                json.dumps(
                    {
                        "type": "user",
                        "sessionId": session_id,
                        "timestamp": ts,
                        "cwd": "/workspace/sample-project",
                        "gitBranch": "main",
                        "message": {"role": "user", "content": "Inspect benchmark telemetry"},
                    }
                )
            )
        content = [{"type": "text", "text": f"Turn {idx + 1} response"}]
        for tool_name in t.get("tools", []):
            content.append({"type": "tool_use", "name": tool_name, "input": {}})
        lines.append(
            json.dumps(
                {
                    "type": "assistant",
                    "sessionId": session_id,
                    "timestamp": ts,
                    "requestId": f"req-{session_id}-{idx}",
                    "perTurnEffort": t.get("effort", "high"),
                    "message": {
                        "id": f"msg-{session_id}-{idx}",
                        "model": t.get("model", "claude-opus-5-6"),
                        "stop_reason": None if (running and idx == len(turns) - 1) else "end_turn",
                        "content": content,
                        "usage": {
                            "input_tokens": t.get("inp", 0),
                            "cache_creation_input_tokens": t.get("cw", 0),
                            "cache_read_input_tokens": t.get("cr", 0),
                            "output_tokens": t.get("out", 0),
                        },
                    },
                }
            )
        )
    if running:
        lines.append(
            json.dumps(
                {
                    "type": "api-request",
                    "sessionId": session_id,
                    "timestamp": _iso(turns[-1]["epoch"] + 1.0),
                    "params": {"model": turns[-1].get("model", "claude-opus-5-6")},
                }
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if turns:
        ep = float(turns[-1]["epoch"])
        os.utime(path, (ep, ep))


def _write_codex_jsonl(path: Path, session_id: str, turns: list[dict], running: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        json.dumps(
            {
                "type": "session_meta",
                "timestamp": _iso(turns[0]["epoch"] - 5.0),
                "payload": {
                    "id": session_id,
                    "timestamp": _iso(turns[0]["epoch"] - 5.0),
                    "cwd": "/workspace/codex-project",
                    "originator": "codex-cli",
                    "cli_version": "0.1.0",
                    "source": "cli",
                },
            }
        ),
        json.dumps(
            {
                "type": "turn_context",
                "timestamp": _iso(turns[0]["epoch"] - 4.0),
                "payload": {"model": turns[0].get("model", "gpt-5-codex"), "effort": "high"},
            }
        ),
        json.dumps(
            {
                "type": "event_msg",
                "timestamp": _iso(turns[0]["epoch"] - 3.0),
                "payload": {"type": "user_message", "message": "Run parity checks"},
            }
        ),
    ]
    cum_in = cum_cached = cum_out = cum_reas = cum_tot = 0
    for idx, t in enumerate(turns):
        ts = _iso(t["epoch"])
        for tool_name in t.get("tools", []):
            lines.append(
                json.dumps(
                    {
                        "type": "response_item",
                        "timestamp": ts,
                        "payload": {"type": "function_call", "name": tool_name},
                    }
                )
            )
        t_in = int(t.get("inp", 0))
        t_cached = int(t.get("cached", 0))
        t_out = int(t.get("out", 0))
        t_reas = int(t.get("reas", 0))
        t_tot = t_in + t_out
        cum_in += t_in
        cum_cached += t_cached
        cum_out += t_out
        cum_reas += t_reas
        cum_tot += t_tot
        lines.append(
            json.dumps(
                {
                    "type": "event_msg",
                    "timestamp": ts,
                    "payload": {
                        "type": "token_count",
                        "info": {
                            "model_context_window": int(t.get("ctx_win", 200_000)),
                            "total_token_usage": {
                                "input_tokens": cum_in,
                                "cached_input_tokens": cum_cached,
                                "output_tokens": cum_out,
                                "reasoning_output_tokens": cum_reas,
                                "total_tokens": cum_tot,
                            },
                            "last_token_usage": {
                                "input_tokens": t_in,
                                "cached_input_tokens": t_cached,
                                "output_tokens": t_out,
                                "reasoning_output_tokens": t_reas,
                                "total_tokens": t_tot,
                            },
                        },
                    },
                }
            )
        )
    lines.append(
        json.dumps(
            {
                "type": "event_msg",
                "timestamp": _iso(turns[-1]["epoch"] + 1.0),
                "payload": {"type": "task_started" if running else "task_complete"},
            }
        )
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if turns:
        ep = float(turns[-1]["epoch"])
        os.utime(path, (ep, ep))


class TestClaudeOlsEstimator(unittest.TestCase):
    def setUp(self) -> None:
        self.now = 1_800_000_000.0
        self.pro = server._claude_account({"id": "c-pro", "name": "Pro", "plan": "pro"})
        self.team = server._claude_account({"id": "c-team", "name": "Team", "plan": "team"})
        self.max5 = server._claude_account({"id": "c-max5", "name": "Max5", "plan": "max-5x"})

    def test_zero_and_one_observations_are_insufficient(self) -> None:
        res0 = server.ClaudeMonitor._ols_estimate([self.pro], {"c-pro": []}, [], self.now)
        self.assertEqual(res0["status"], "insufficient")
        self.assertFalse(res0["canApply"])
        self.assertEqual(res0["observationCount"], 0)
        self.assertEqual(res0["pairCount"], 0)
        self.assertEqual(res0["proBase5h"], 0)
        self.assertEqual(res0["proBase7d"], 0)
        self.assertEqual(res0["fitPct"], 0.0)
        self.assertGreater(res0["tokenWeights"]["cacheWrite"], 0.0)
        self.assertGreater(res0["tokenWeights"]["output"], 0.0)
        self.assertGreater(res0["modelMultipliers"]["opus"], 0.0)
        self.assertGreater(res0["modelMultipliers"]["sonnet"], 0.0)

        turns = {"c-pro": [_make_claude_turn(self.now - 300, inp=500_000)]}
        obs1 = [{"id": "o1", "accountId": "c-pro", "window": "5h", "remainingPct": 90.0, "at": self.now - 100}]
        res1 = server.ClaudeMonitor._ols_estimate([self.pro], turns, obs1, self.now)
        self.assertEqual(res1["status"], "insufficient")
        self.assertFalse(res1["canApply"])
        self.assertEqual(res1["observationCount"], 1)
        self.assertEqual(res1["pairCount"], 0)

    def test_two_observations_single_pair_exact_base(self) -> None:
        # Pro 1x: true 5h base = 8,000,000 weighted tokens.
        # 2,000,000 opus input tokens (= 2M weighted) drops 25% (100 -> 75).
        turns = {"c-pro": [_make_claude_turn(self.now - 500, model="claude-opus-5-6", inp=2_000_000)]}
        obs = [
            {"id": "o1", "accountId": "c-pro", "window": "5h", "remainingPct": 100.0, "at": self.now - 600},
            {"id": "o2", "accountId": "c-pro", "window": "5h", "remainingPct": 75.0, "at": self.now - 400},
        ]
        res = server.ClaudeMonitor._ols_estimate([self.pro], turns, obs, self.now)
        self.assertEqual(res["status"], "learned")
        self.assertTrue(res["canApply"])
        self.assertEqual(res["observationCount"], 2)
        self.assertEqual(res["pairCount"], 1)
        self.assertAlmostEqual(res["proBase5h"], 8_000_000, delta=10_000)
        self.assertEqual(res["proBase7d"], 0)
        self.assertEqual(res["fitPct"], 55.0)

    def test_five_plus_observations_multi_plan_normalization(self) -> None:
        # True Pro 1x base: 5h = 10,000,000 weighted tokens; 7d = 60,000,000 weighted tokens.
        # Team (3x) has 30M 5h base; Max-5x (5x) has 50M 5h base.
        t0 = self.now - 10_000
        pro_turns = [
            _make_claude_turn(t0 + 100, model="claude-opus-5-6", inp=1_000_000, cw=400_000, cr=2_000_000, out=100_000),
            # u = 1.0M + 1.25*0.4M + 0.05*2M + 5*0.1M = 2.1M => 21% of 10M
            _make_claude_turn(t0 + 300, model="claude-opus-5-6", inp=1_500_000, cw=0, cr=0, out=100_000),
            # u = 2.0M => 20% of 10M
        ]
        team_turns = [
            _make_claude_turn(t0 + 150, model="claude-opus-5-6", inp=3_000_000, cw=0, cr=0, out=600_000),
            # u = 6.0M on Team 3x => 2.0M Pro-eq => 20% of 30M
            _make_claude_turn(t0 + 350, model="claude-opus-5-6", inp=4_500_000, cw=1_200_000, cr=0, out=300_000),
            # u = 4.5 + 1.5 + 1.5 = 7.5M on Team 3x => 2.5M Pro-eq => 25% of 30M
        ]
        max5_turns = [
            _make_claude_turn(t0 + 250, model="claude-opus-5-6", inp=10_000_000, cw=0, cr=0, out=0),
            # u = 10M on Max-5x => 2.0M Pro-eq => 20% of 50M
            _make_claude_turn(t0 + 450, model="claude-opus-5-6", inp=5_000_000, cw=0, cr=0, out=500_000),
            # u = 7.5M on Max-5x => 1.5M Pro-eq => 15% of 50M
        ]
        obs = [
            {"id": "p1", "accountId": "c-pro", "window": "5h", "remainingPct": 100.0, "at": t0 + 50},
            {"id": "p2", "accountId": "c-pro", "window": "5h", "remainingPct": 79.0, "at": t0 + 200},
            {"id": "p3", "accountId": "c-pro", "window": "5h", "remainingPct": 59.0, "at": t0 + 400},
            {"id": "t1", "accountId": "c-team", "window": "5h", "remainingPct": 95.0, "at": t0 + 100},
            {"id": "t2", "accountId": "c-team", "window": "5h", "remainingPct": 75.0, "at": t0 + 250},
            {"id": "t3", "accountId": "c-team", "window": "5h", "remainingPct": 50.0, "at": t0 + 450},
            {"id": "m1", "accountId": "c-max5", "window": "5h", "remainingPct": 90.0, "at": t0 + 200},
            {"id": "m2", "accountId": "c-max5", "window": "5h", "remainingPct": 70.0, "at": t0 + 350},
            {"id": "m3", "accountId": "c-max5", "window": "5h", "remainingPct": 55.0, "at": t0 + 550},
            # Also a 7d pair on Pro: 4.1M / 60M = 6.833% drop
            {"id": "w1", "accountId": "c-pro", "window": "7d", "remainingPct": 90.0, "at": t0 + 50},
            {"id": "w2", "accountId": "c-pro", "window": "7d", "remainingPct": 83.17, "at": t0 + 400},
        ]
        res = server.ClaudeMonitor._ols_estimate(
            [self.pro, self.team, self.max5],
            {"c-pro": pro_turns, "c-team": team_turns, "c-max5": max5_turns},
            obs,
            self.now,
        )
        self.assertEqual(res["status"], "learned")
        self.assertTrue(res["canApply"])
        self.assertEqual(res["pairCount5h"], 6)
        self.assertEqual(res["pairCount7d"], 1)
        self.assertEqual(res["pairCount"], 7)
        self.assertAlmostEqual(res["proBase5h"], 10_000_000, delta=300_000)
        self.assertAlmostEqual(res["proBase7d"], 60_000_000, delta=2_000_000)
        self.assertGreaterEqual(res["fitPct"], 98.0)

    def test_multi_model_and_custom_cost_cache_priors(self) -> None:
        # Multi-model observations across opus, sonnet, haiku
        t0 = self.now - 8_000
        turns = {
            "c-pro": [
                _make_claude_turn(t0 + 100, model="claude-opus-5-6", inp=2_000_000),      # 1.0 * 2M = 2M => 20%
                _make_claude_turn(t0 + 300, model="claude-sonnet-5-6", inp=4_000_000),    # 0.5 * 4M = 2M => 20%
                _make_claude_turn(t0 + 500, model="claude-haiku-4-5-20251001", inp=4_000_000),  # 0.25 * 4M = 1M => 10%
                _make_claude_turn(t0 + 700, model="claude-sonnet-5-6", inp=2_000_000, out=200_000),  # 0.5 * 3M = 1.5M => 15%
                _make_claude_turn(t0 + 900, model="claude-opus-5-6", inp=1_000_000, out=100_000),    # 1.0 * 1.5M = 1.5M => 15%
            ]
        }
        obs = [
            {"id": "o0", "accountId": "c-pro", "window": "5h", "remainingPct": 100.0, "at": t0 + 50},
            {"id": "o1", "accountId": "c-pro", "window": "5h", "remainingPct": 80.0, "at": t0 + 200},
            {"id": "o2", "accountId": "c-pro", "window": "5h", "remainingPct": 60.0, "at": t0 + 400},
            {"id": "o3", "accountId": "c-pro", "window": "5h", "remainingPct": 50.0, "at": t0 + 600},
            {"id": "o4", "accountId": "c-pro", "window": "5h", "remainingPct": 35.0, "at": t0 + 800},
            {"id": "o5", "accountId": "c-pro", "window": "5h", "remainingPct": 20.0, "at": t0 + 1000},
        ]
        res = server.ClaudeMonitor._ols_estimate([self.pro], turns, obs, self.now)
        self.assertEqual(res["status"], "learned")
        self.assertEqual(res["pairCount"], 5)
        self.assertGreaterEqual(res["fitPct"], 95.0)
        mm = res["modelMultipliers"]
        self.assertIn("opus", mm)
        self.assertIn("sonnet", mm)
        self.assertIn("haiku", mm)
        self.assertGreater(mm["opus"], mm["sonnet"])
        self.assertGreater(mm["sonnet"], mm["haiku"])
        for val in mm.values():
            self.assertGreater(val, 0.0)
        for val in res["tokenWeights"].values():
            self.assertGreaterEqual(val, 0.0)

        # Custom cost cache override when pairs are scarce (0 pairs)
        custom_costs = {k: dict(v) for k, v in server._CLAUDE_DEFAULT_COSTS.items()}
        custom_costs["claude-opus-5-6"] = {
            "inputTokens": 6.0,
            "outputTokens": 30.0,
            "promptCacheWriteTokens": 9.0,
            "promptCacheWrite1hTokens": 12.0,
            "promptCacheReadTokens": 0.6,
            "webSearchRequests": 0.01,
        }
        scarce = server.ClaudeMonitor._ols_estimate([self.pro], {"c-pro": [turns["c-pro"][0]]}, [], self.now, custom_costs)
        self.assertAlmostEqual(scarce["modelMultipliers"]["opus"], 1.5, places=2)
        self.assertAlmostEqual(scarce["tokenWeights"]["cacheWrite"], 1.5, places=2)
        self.assertAlmostEqual(scarce["tokenWeights"]["cacheRead"], 0.1, places=2)

    def test_reset_and_expired_reset_handling(self) -> None:
        t0 = self.now - 10_000
        turns = {
            "c-pro": [
                _make_claude_turn(t0 + 100, inp=1_000_000),  # before reset: 1M => 10%
                _make_claude_turn(t0 + 300, inp=9_000_000),  # across isReset (must NOT corrupt OLS)
                _make_claude_turn(t0 + 600, inp=2_000_000),  # after isReset: 2M => 20%
                _make_claude_turn(t0 + 1200, inp=9_000_000),  # across expired resetsAt (must NOT pair)
            ]
        }
        obs = [
            {"id": "o1", "accountId": "c-pro", "window": "5h", "remainingPct": 90.0, "at": t0 + 50},
            {"id": "o2", "accountId": "c-pro", "window": "5h", "remainingPct": 80.0, "at": t0 + 200},
            {"id": "r1", "accountId": "c-pro", "window": "5h", "remainingPct": 100.0, "isReset": True, "at": t0 + 500},
            {"id": "o3", "accountId": "c-pro", "window": "5h", "remainingPct": 80.0, "resetsAt": int(t0 + 1000), "at": t0 + 700},
            # o4 occurs AFTER o3.resetsAt (t0 + 1000), so o3->o4 MUST NOT form a pair!
            {"id": "o4", "accountId": "c-pro", "window": "5h", "remainingPct": 70.0, "at": t0 + 1500},
        ]
        res = server.ClaudeMonitor._ols_estimate([self.pro], turns, obs, self.now)
        self.assertEqual(res["status"], "learned")
        # Valid pairs: (o1->o2) and (r1->o3). Invalid: (o2->r1), (o3->o4).
        self.assertEqual(res["pairCount"], 2)
        self.assertAlmostEqual(res["proBase5h"], 10_000_000, delta=50_000)
        self.assertGreaterEqual(res["fitPct"], 99.0)


class TestHttpEndpointsAndParity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.brain_dir = self.root / "brain"
        self.codex_dir = self.root / "codex_sessions"
        self.claude_dir = self.root / "claude_projects"
        self.accounts_file = self.root / "accounts.json"
        self.turns_file = self.root / "turns_history.jsonl"
        self.brain_dir.mkdir(parents=True, exist_ok=True)
        self.codex_dir.mkdir(parents=True, exist_ok=True)
        self.claude_dir.mkdir(parents=True, exist_ok=True)

        now = time.time()
        self.now = now

        # Populate Claude transcripts: 1 running, 1 idle recent, 1 old (>8 days)
        _write_claude_jsonl(
            self.claude_dir / "proj-a" / "claude-run-1.jsonl",
            "claude-run-1",
            [
                {"epoch": now - 600, "model": "claude-opus-5-6", "inp": 1_000_000, "cw": 200_000, "cr": 500_000, "out": 50_000, "tools": ["Read"]},
                {"epoch": now - 40, "model": "claude-opus-5-6", "inp": 500_000, "cw": 100_000, "cr": 1_200_000, "out": 80_000, "tools": ["Edit", "Bash"]},
            ],
            running=True,
        )
        _write_claude_jsonl(
            self.claude_dir / "proj-a" / "claude-idle-1.jsonl",
            "claude-idle-1",
            [
                {"epoch": now - 3600, "model": "claude-sonnet-5-6", "inp": 400_000, "cw": 0, "cr": 100_000, "out": 20_000},
            ],
            running=False,
        )
        _write_claude_jsonl(
            self.claude_dir / "proj-a" / "claude-old-1.jsonl",
            "claude-old-1",
            [
                {"epoch": now - 9 * 86400, "model": "claude-opus-5-6", "inp": 3_000_000, "cw": 0, "cr": 0, "out": 100_000},
            ],
            running=False,
        )

        # Populate Codex transcripts: 1 running, 1 idle recent, 1 old (>8 days)
        _write_codex_jsonl(
            self.codex_dir / "2026" / "12" / "rollout-codex-run-1.jsonl",
            "codex-run-1",
            [
                {"epoch": now - 500, "inp": 40_000, "cached": 10_000, "out": 5_000, "ctx_win": 200_000, "tools": ["shell_command"]},
                {"epoch": now - 30, "inp": 80_000, "cached": 60_000, "out": 10_000, "ctx_win": 200_000, "tools": ["apply_patch"]},
            ],
            running=True,
        )
        _write_codex_jsonl(
            self.codex_dir / "2026" / "12" / "rollout-codex-idle-1.jsonl",
            "codex-idle-1",
            [
                {"epoch": now - 7200, "inp": 25_000, "cached": 5_000, "out": 3_000, "ctx_win": 200_000},
            ],
            running=False,
        )
        _write_codex_jsonl(
            self.codex_dir / "2026" / "12" / "rollout-codex-old-1.jsonl",
            "codex-old-1",
            [
                {"epoch": now - 9 * 86400, "inp": 900_000, "cached": 100_000, "out": 50_000, "ctx_win": 200_000},
            ],
            running=False,
        )

        # Seed isolated temp accounts.json with Pro, Team, Max-5x, and Custom Claude accounts
        seed_cfg = {
            "activeAccountId": "acc-1",
            "accounts": [{"id": "acc-1", "name": "AG 1", "plan": "pro", "limit5h": 10_000_000, "limit7d": 30_000_000}],
            "switches": [{"accountId": "acc-1", "at": now - 10_000}],
            "observations": [],
            "codexAccounts": [{"id": "codex-1", "name": "Codex 1"}],
            "codexActiveAccountId": "codex-1",
            "codexSwitches": [{"accountId": "codex-1", "at": now - 10_000}],
            "claudeAccounts": [
                {"id": "claude-1", "name": "Claude Pro", "plan": "pro", "limit5h": 6_250_000, "limit7d": 43_750_000},
                {"id": "claude-2", "name": "Claude Team", "plan": "team", "limit5h": 18_750_000, "limit7d": 131_250_000},
                {"id": "claude-3", "name": "Claude Max5", "plan": "max-5x", "limit5h": 31_250_000, "limit7d": 218_750_000},
                {"id": "claude-4", "name": "Claude Custom", "plan": "custom", "limit5h": 9_999_999, "limit7d": 88_888_888},
            ],
            "claudeActiveAccountId": "claude-1",
            "claudeSwitches": [{"accountId": "claude-1", "at": now - 10 * 86400}],
            "claudeObservations": [],
        }
        self.accounts_file.write_text(json.dumps(seed_cfg, indent=2), encoding="utf-8")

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
        handler_cls = server.make_handler(self.engine)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        self.port = self.httpd.server_address[1]
        self.engine.port = self.port
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def _get_json(self, path: str) -> tuple[int, dict]:
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def _get_text(self, path: str) -> tuple[int, str]:
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode("utf-8")

    def _post_json(self, path: str, body: dict, headers: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(body).encode("utf-8")
        req_headers = {"Content-Type": "application/json"}
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method="POST",
            headers=req_headers,
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_pages_load_the_saved_language_before_the_body(self) -> None:
        for lang in ("en", "tr"):
            self.assertEqual(self._post_json("/api/ui/lang", {"lang": lang})[0], 200)
            for path in ("/", "/themes/02-linear-graphite.html"):
                status, html = self._get_text(path)
                self.assertEqual(status, 200)
                tag = f'<script src="/themes/i18n.js" data-ui-lang="{lang}"></script>'
                self.assertEqual(html.count(tag), 1)
                self.assertLess(html.index(tag), html.index("<body"))

    def test_kpi_summaries_and_context_breakdowns(self) -> None:
        status, snap = self._get_json("/api/snapshot")
        self.assertEqual(status, 200)

        # Codex summary KPI enrichment
        cdx_sum = snap["codex"]["summary"]
        self.assertEqual(cdx_sum["runningCount"], 1)
        self.assertEqual(cdx_sum["activeContextTokens"], 90_000)  # last turn: 80k + 10k
        self.assertEqual(cdx_sum["activeTotalTokens"], 135_000)   # 45k + 90k
        # 7d excludes codex-old-1 (9 days ago)
        self.assertEqual(cdx_sum["window7dTokens"], 135_000 + 28_000)
        self.assertEqual(cdx_sum["window7dInputTokens"], 40_000 + 80_000 + 25_000)
        self.assertEqual(cdx_sum["window7dCacheReadTokens"], 10_000 + 60_000 + 5_000)
        self.assertEqual(cdx_sum["window7dCacheWriteTokens"], 0)
        self.assertEqual(cdx_sum["window7dOutputTokens"], 5_000 + 10_000 + 3_000)

        # Claude summary KPI enrichment + olsEstimate presence
        cld = snap["claude"]
        self.assertIn("olsEstimate", cld)
        self.assertEqual(cld["olsEstimate"]["status"], "insufficient")
        self.assertFalse(cld["olsEstimate"]["canApply"])
        cld_sum = cld["summary"]
        self.assertEqual(cld_sum["runningCount"], 1)
        # Running turn 2: 500k + 100k + 1200k + 80k = 1,880,000
        self.assertEqual(cld_sum["activeContextTokens"], 1_880_000)
        # Running session total: turn1 (1,750,000) + turn2 (1,880,000) = 3,630,000
        self.assertEqual(cld_sum["activeTotalTokens"], 3_630_000)
        # 7d excludes claude-old-1 (9 days ago): running (3,630,000) + idle (520,000) = 4,150,000
        self.assertEqual(cld_sum["window7dTokens"], 4_150_000)
        self.assertEqual(cld_sum["window7dInputTokens"], 1_900_000)
        self.assertEqual(cld_sum["window7dCacheWriteTokens"], 300_000)
        self.assertEqual(cld_sum["window7dCacheReadTokens"], 1_800_000)
        self.assertEqual(cld_sum["window7dOutputTokens"], 150_000)

        # Codex conversation detail contextBreakdown + peakContextUsed + turnCount + tools
        st_c, cdx_det = self._get_json("/api/codex/conversation/codex-run-1")
        self.assertEqual(st_c, 200)
        self.assertEqual(cdx_det["turnCount"], 2)
        self.assertEqual(cdx_det["peakContextUsed"], 90_000)
        self.assertEqual(
            cdx_det["contextBreakdown"],
            {
                "contextUsed": 90_000,
                "contextWindow": 200_000,
                "cachedTokens": 60_000,
                "newInputTokens": 20_000,
                "freeTokens": 110_000,
            },
        )
        self.assertEqual(cdx_det["turns"][0]["tools"], ["shell_command"])
        self.assertEqual(cdx_det["turns"][1]["tools"], ["apply_patch"])
        self.assertIn("contextWindow", cdx_det["turns"][1])

        # Claude conversation detail contextBreakdown + peakContextUsed + turnCount + tools
        st_l, cld_det = self._get_json("/api/claude/conversation/claude-run-1")
        self.assertEqual(st_l, 200)
        self.assertEqual(cld_det["turnCount"], 2)
        self.assertEqual(cld_det["peakContextUsed"], 1_880_000)
        cb = cld_det["contextBreakdown"]
        self.assertEqual(set(cb.keys()), {"contextUsed", "contextWindow", "cacheReadTokens", "cacheWriteTokens", "newInputTokens", "freeTokens"})
        self.assertEqual(cb["contextUsed"], 1_880_000)
        self.assertEqual(cb["cacheReadTokens"], 1_200_000)
        self.assertEqual(cb["cacheWriteTokens"], 100_000)
        self.assertEqual(cb["newInputTokens"], 500_000)
        self.assertEqual(cb["freeTokens"], max(0, cb["contextWindow"] - 1_880_000))
        self.assertEqual(cld_det["turns"][1]["tools"], ["Edit", "Bash"])

    def test_claude_calibrate_reset_and_apply_learned_routes(self) -> None:
        # 1. Apply-learned must fail before any observations
        st_fail, res_fail = self._post_json("/api/claude/apply-learned", {})
        self.assertEqual(st_fail, 400)
        self.assertFalse(res_fail["ok"])

        # 2. Reset-quota creates clean 100% reset observation
        st_rst, res_rst = self._post_json(
            "/api/claude/reset-quota",
            {"accountId": "claude-1", "window": "5h"},
        )
        self.assertEqual(st_rst, 200)
        self.assertTrue(res_rst["ok"])
        self.assertEqual(res_rst["reset"], ["5h"])
        self.assertTrue(res_rst["observations"][0]["isReset"])
        self.assertEqual(res_rst["observations"][0]["remainingPct"], 100.0)

        # Backdate the reset observation before our recent claude-run-1 turn so calibrate forms a clean pair
        with self.engine._lock:
            self.engine._accounts_cfg["claudeObservations"][-1]["at"] = self.now - 1000.0
            self.engine._save_accounts_cfg(self.engine._accounts_cfg)
            self.engine._invalidate_caches()

        # 3. Calibrate atomically records 5h + 7d in one call
        st_cal, res_cal = self._post_json(
            "/api/claude/calibrate",
            {
                "accountId": "claude-1",
                "remaining5hPct": 75.0,
                "remaining7dPct": 92.0,
                "resetIn5hMin": 180,
                "resetIn7dMin": 5000,
                "note": "atomic sync",
            },
        )
        self.assertEqual(st_cal, 200)
        self.assertTrue(res_cal["ok"])
        self.assertEqual(res_cal["updated"], ["5h", "7d"])
        self.assertEqual(len(res_cal["observations"]), 2)
        ols = res_cal["olsEstimate"]
        self.assertEqual(ols["status"], "learned")
        self.assertTrue(ols["canApply"])
        self.assertGreater(ols["proBase5h"], 0)

        # 4. Also verify legacy /api/claude/observations remains intact
        st_obs, res_obs = self._post_json(
            "/api/claude/observations",
            {"accountId": "claude-1", "window": "7d", "remainingPct": 90.0},
        )
        self.assertEqual(st_obs, 200)
        self.assertTrue(res_obs["ok"])
        self.assertIn("observation", res_obs)

        # 5. Apply-learned scales proBase5h across Pro (1x), Team (3x), Max-5x (5x) and preserves Custom
        st_app, res_app = self._post_json("/api/claude/apply-learned", {})
        self.assertEqual(st_app, 200)
        self.assertTrue(res_app["ok"])
        applied_by_id = {row["accountId"]: row for row in res_app["applied"]}
        self.assertEqual(set(applied_by_id.keys()), {"claude-1", "claude-2", "claude-3"})
        base5 = res_app["proBase5h"]
        self.assertEqual(applied_by_id["claude-1"]["limit5h"], base5)
        self.assertEqual(applied_by_id["claude-2"]["limit5h"], base5 * 3)
        self.assertEqual(applied_by_id["claude-3"]["limit5h"], base5 * 5)

        # Verify persisted accounts.json kept custom account untouched
        persisted = json.loads(self.accounts_file.read_text(encoding="utf-8"))
        by_id = {a["id"]: a for a in persisted["claudeAccounts"]}
        self.assertEqual(by_id["claude-1"]["limit5h"], base5)
        self.assertEqual(by_id["claude-2"]["limit5h"], base5 * 3)
        self.assertEqual(by_id["claude-3"]["limit5h"], base5 * 5)
        self.assertEqual(by_id["claude-4"]["limit5h"], 9_999_999)
        self.assertEqual(by_id["claude-4"]["limit7d"], 88_888_888)

        # Applying specifically to a custom account must fail cleanly
        st_cust, res_cust = self._post_json("/api/claude/apply-learned", {"accountId": "claude-4"})
        self.assertEqual(st_cust, 400)
        self.assertFalse(res_cust["ok"])

    def test_provider_bridge_injection_and_serving(self) -> None:
        st_js, js_body = self._get_text("/themes/provider-bridge.js")
        self.assertEqual(st_js, 200)
        self.assertIn("__TM_BRIDGE", js_body)

        st_js2, _ = self._get_text("/provider-bridge.js")
        self.assertEqual(st_js2, 200)

        for url in ("/?theme=01-swiss-editorial", "/themes/13-bauhaus-atelier.html"):
            st_h, html = self._get_text(url)
            self.assertEqual(st_h, 200)
            tag = '<script src="/themes/provider-bridge.js"></script>'
            self.assertIn(tag, html)
            self.assertLess(html.index(tag), html.index("</head>"))

    def test_projected_snapshots_and_conversation_details(self) -> None:
        # 1. Claude projected snapshot (7d excludes 9-day-old session; all includes it)
        st_c7, snap_c7 = self._get_json("/api/snapshot?range=7d&provider=claude")
        self.assertEqual(st_c7, 200)
        self.assertEqual(snap_c7["activeProvider"], "claude")
        self.assertIn("codex", snap_c7)
        self.assertIn("claude", snap_c7)
        self.assertIn("providers", snap_c7)
        self.assertEqual(len(snap_c7["plans"]), len(server.CLAUDE_PLAN_TIERS))
        self.assertEqual(snap_c7["summary"]["totalTracked"], 2)
        self.assertEqual(snap_c7["summary"]["runningCount"], 1)
        self.assertEqual(snap_c7["summary"]["activeTotals"]["contextTokens"], 1_880_000)
        self.assertEqual(snap_c7["windowUsage"]["activeAccountId"], "claude-1")
        self.assertEqual(len(snap_c7["windowUsage"]["accounts"]), 4)
        self.assertIsNotNone(snap_c7["windowUsage"]["learning"])
        self.assertIn("statusText", snap_c7["windowUsage"]["learning"])
        self.assertEqual(snap_c7["conversations"][0]["runState"], "RUN_STATE_RUNNING")
        self.assertIn("metrics", snap_c7["conversations"][0])
        self.assertIn("cumulativeMetrics", snap_c7["conversations"][0])

        st_call, snap_call = self._get_json("/api/snapshot?range=all&provider=claude")
        self.assertEqual(st_call, 200)
        self.assertEqual(snap_call["summary"]["totalTracked"], 3)

        # 2. Codex projected snapshot
        st_x7, snap_x7 = self._get_json("/api/snapshot?range=7d&provider=codex")
        self.assertEqual(st_x7, 200)
        self.assertEqual(snap_x7["activeProvider"], "codex")
        self.assertIn("codex", snap_x7)
        self.assertIn("claude", snap_x7)
        self.assertEqual(snap_x7["summary"]["totalTracked"], 2)
        self.assertEqual(snap_x7["summary"]["runningCount"], 1)
        self.assertEqual(snap_x7["summary"]["activeTotals"]["contextTokens"], 90_000)
        self.assertIsNone(snap_x7["windowUsage"]["learning"])
        x_acc = snap_x7["windowUsage"]["accounts"][0]
        self.assertEqual(x_acc["limit5h"], 0)
        self.assertEqual(x_acc["last5h"]["limit"], 0)
        self.assertEqual(snap_x7["conversations"][0]["runState"], "RUN_STATE_RUNNING")

        st_xall, snap_xall = self._get_json("/api/snapshot?range=all&provider=codex")
        self.assertEqual(st_xall, 200)
        self.assertEqual(snap_xall["summary"]["totalTracked"], 3)

        # 3. Projected /api/conversation/<id>?provider=... + auto-fallback
        st_dc, det_c = self._get_json("/api/conversation/claude-run-1?provider=claude")
        self.assertEqual(st_dc, 200)
        self.assertEqual(det_c["id"], "claude-run-1")
        self.assertEqual(det_c["runState"], "RUN_STATE_RUNNING")
        self.assertEqual(det_c["metrics"]["currentContextTokens"], 1_880_000)
        self.assertGreater(det_c["metrics"]["estInstructionsTokens"], 0)
        self.assertEqual(len(det_c["history"]), 2)
        self.assertEqual(det_c["history"][1]["tools"], ["Edit", "Bash"])
        self.assertIn("contextBreakdown", det_c)

        st_dx, det_x = self._get_json("/api/conversation/codex-run-1?provider=codex")
        self.assertEqual(st_dx, 200)
        self.assertEqual(det_x["id"], "codex-run-1")
        self.assertEqual(det_x["runState"], "RUN_STATE_RUNNING")
        self.assertEqual(det_x["metrics"]["currentContextTokens"], 90_000)
        self.assertEqual(det_x["metrics"]["estInstructionsTokens"], 40_000)
        self.assertEqual(len(det_x["history"]), 2)
        self.assertEqual(det_x["history"][1]["tools"], ["apply_patch"])
        self.assertIn("contextBreakdown", det_x)

        # Auto-fallback across ALL provider permutations (AG/Codex/Claude) prevents 404s on tab switches
        st_fb_x, fb_x = self._get_json("/api/conversation/codex-run-1")
        self.assertEqual(st_fb_x, 200)
        self.assertEqual(fb_x["provider"], "codex")
        st_fb_c, fb_c = self._get_json("/api/conversation/claude-run-1")
        self.assertEqual(st_fb_c, 200)
        self.assertEqual(fb_c["provider"], "claude")
        st_fb_xc, fb_xc = self._get_json("/api/conversation/codex-run-1?provider=claude")
        self.assertEqual(st_fb_xc, 200)
        self.assertEqual(fb_xc["provider"], "codex")
        st_fb_cx, fb_cx = self._get_json("/api/conversation/claude-run-1?provider=codex")
        self.assertEqual(st_fb_cx, 200)
        self.assertEqual(fb_cx["provider"], "claude")

    def test_multiplexed_post_routes_for_claude_and_codex(self) -> None:
        # Claude multiplexed routes via query param and X-TM-Provider header
        st, r_add = self._post_json("/api/accounts/add?provider=claude", {"name": "Claude Temp", "plan": "pro"})
        self.assertEqual(st, 200)
        self.assertTrue(r_add["ok"])
        new_cid = r_add["accountId"]

        st, r_upd = self._post_json(
            "/api/accounts/update",
            {"accountId": new_cid, "name": "Claude Renamed", "plan": "team"},
            headers={"X-TM-Provider": "claude"},
        )
        self.assertEqual(st, 200)
        self.assertEqual(r_upd["account"]["name"], "Claude Renamed")
        self.assertEqual(r_upd["account"]["plan"], "team")

        st, r_sw = self._post_json("/api/accounts/switch?provider=claude", {"accountId": new_cid})
        self.assertEqual(st, 200)
        self.assertEqual(r_sw["activeAccountId"], new_cid)

        st, r_re = self._post_json(
            "/api/accounts/reorder?provider=claude",
            {"accountIds": [new_cid, "claude-1", "claude-2", "claude-3", "claude-4"]},
        )
        self.assertEqual(st, 200)
        self.assertTrue(r_re["changed"])

        # Reset + sync + apply-learned + delete observation on claude-1
        st, r_rst = self._post_json("/api/quota/reset?provider=claude", {"accountId": "claude-1", "window": "5h"})
        self.assertEqual(st, 200)
        self.assertIn("learning", r_rst)
        with self.engine._lock:
            self.engine._accounts_cfg["claudeObservations"][-1]["at"] = self.now - 1000.0
            self.engine._save_accounts_cfg(self.engine._accounts_cfg)
            self.engine._invalidate_caches()

        st, r_sync = self._post_json(
            "/api/quota/sync?provider=claude",
            {"accountId": "claude-1", "remainPct5h": 70.0, "remainPct7d": 91.0},
        )
        self.assertEqual(st, 200)
        self.assertIn("learning", r_sync)
        self.assertGreater(r_sync["learning"]["limit5h"], 0)
        obs_id = r_sync["observations"][0]["id"]

        st, r_app = self._post_json("/api/accounts/apply-learned?provider=claude", {})
        self.assertEqual(st, 200)
        self.assertIn("learning", r_app)

        st, r_del_obs = self._post_json("/api/observations/delete?provider=claude", {"id": obs_id})
        self.assertEqual(st, 200)
        self.assertEqual(r_del_obs["deletedId"], obs_id)

        st, r_del = self._post_json("/api/accounts/delete?provider=claude", {"accountId": new_cid})
        self.assertEqual(st, 200)
        self.assertEqual(r_del["deletedId"], new_cid)

        # Codex multiplexed account routes (add, update, switch, reorder, delete)
        st, x_add = self._post_json("/api/accounts/add?provider=codex", {"name": "Codex 2"})
        self.assertEqual(st, 200)
        new_xid = x_add["account"]["id"]

        st, x_upd = self._post_json(
            "/api/accounts/update",
            {"accountId": new_xid, "name": "Codex Two"},
            headers={"X-TM-Provider": "codex"},
        )
        self.assertEqual(st, 200)
        self.assertEqual(x_upd["name"], "Codex Two")

        st, x_sw = self._post_json("/api/accounts/switch?provider=codex", {"accountId": new_xid})
        self.assertEqual(st, 200)
        self.assertEqual(x_sw["activeAccountId"], new_xid)

        st, x_re = self._post_json("/api/accounts/reorder?provider=codex", {"accountIds": [new_xid, "codex-1"]})
        self.assertEqual(st, 200)
        self.assertTrue(x_re["changed"])

        st, x_del = self._post_json("/api/accounts/delete?provider=codex", {"accountId": new_xid})
        self.assertEqual(st, 200)
        self.assertEqual(x_del["deletedAccountId"], new_xid)

        # Verify Antigravity accounts were NOT mutated by Claude/Codex multiplexed routes
        persisted = json.loads(self.accounts_file.read_text(encoding="utf-8"))
        self.assertEqual([a["id"] for a in persisted["accounts"]], ["acc-1"])
        self.assertEqual(persisted["activeAccountId"], "acc-1")


if __name__ == "__main__":
    unittest.main()
