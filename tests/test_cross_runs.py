"""Tests for the provider-agnostic cross-run engine.

Everything runs inside temporary directories. Live transcripts and accounts.json are never touched.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

PROJECT_DIR = Path(__file__).resolve().parent.parent
if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

import server  # noqa: E402

AG_ID = "a0000000-0000-4000-8000-000000000001"
CLAUDE_ID = "c0000000-0000-4000-8000-000000000001"
CLAUDE_ID_2 = "c0000000-0000-4000-8000-000000000002"
CODEX_ID = "d0000000-0000-4000-8000-000000000001"
CODEX_ID_2 = "d0000000-0000-4000-8000-000000000002"
CUSTOM_ID = "e0000000-0000-4000-8000-000000000001"

CODEX_BANNER = "OpenAI Codex v0.1.0\n--------\nmodel: gpt-5-codex\nsession id: {}\n--------\n"


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, tz=timezone.utc).isoformat().replace("+00:00", "Z")


def _msys(path: Path) -> str:
    """C:\\work\\repo -> /c/work/repo, the spelling Git Bash uses. POSIX paths stay as they are."""
    text = str(path).replace("\\", "/")
    return f"/{text[0].lower()}{text[2:]}" if text[1:2] == ":" else text


def _write_lines(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


class CrossRunCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(mock.patch.object(Path, "home", return_value=self.root))
        self.brain = self.root / "brain"
        self.codex = self.root / "codex_sessions"
        self.claude = self.root / "claude_projects"
        self.repo = self.root / "work" / "repo"
        self.other = self.root / "work" / "other"
        for folder in (self.brain, self.codex, self.claude, self.repo, self.other):
            folder.mkdir(parents=True)
        self.t0 = time.time() - 3600.0
        env = mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": "", "ANTIGRAVITY_CSRF_TOKEN": ""})
        env.start()
        self.addCleanup(env.stop)

    # ── Transcript writers ──
    def write_claude(self, sid: str, steps: list[tuple], *, cwd: Path | None = None,
                     prompt: str = "Coordinate the release work", replay: bool = False) -> Path:
        """steps: (offset, command, output) for a Bash call, or (offset, text) for prose."""
        common = {"sessionId": sid, "cwd": str(cwd or self.repo), "gitBranch": "main"}
        records = [{**common, "type": "user", "timestamp": _iso(self.t0),
                    "message": {"role": "user", "content": prompt}}]
        for i, (offset, body, *output) in enumerate(steps):
            call = f"toolu_{sid[-4:]}_{i}"
            block = ({"type": "tool_use", "id": call, "name": "Bash", "input": {"command": body}}
                     if output else {"type": "text", "text": body})
            reply = {
                **common, "type": "assistant", "timestamp": _iso(self.t0 + offset), "requestId": f"req-{sid}-{i}",
                "message": {"id": f"msg-{sid}-{i}", "model": "claude-opus-5-6", "stop_reason": "end_turn",
                            "content": [block],
                            "usage": {"input_tokens": 100, "cache_creation_input_tokens": 0,
                                      "cache_read_input_tokens": 50, "output_tokens": 20}}}
            records.extend([reply, dict(reply)] if replay else [reply])
            if output:
                records.append({
                    **common, "type": "user", "timestamp": _iso(self.t0 + offset + 1),
                    "message": {"role": "user", "content": [
                        {"type": "tool_result", "tool_use_id": call,
                         "content": [{"type": "text", "text": output[0]}]}]}})
        path = self.claude / "sample-project" / f"{sid}.jsonl"
        _write_lines(path, records)
        return path

    def write_codex(self, sid: str, offset: float, *, cwd: Path | None = None,
                    prompt: str = "Inspect the build output", calls: tuple = ()) -> None:
        start = self.t0 + offset
        records = [
            {"type": "session_meta", "timestamp": _iso(start),
             "payload": {"id": sid, "timestamp": _iso(start), "cwd": str(cwd or self.repo),
                         "originator": "codex_exec", "cli_version": "0.1.0", "source": "exec"}},
            {"type": "turn_context", "timestamp": _iso(start), "payload": {"model": "gpt-5-codex", "effort": "high"}},
            {"type": "event_msg", "timestamp": _iso(start), "payload": {"type": "user_message", "message": prompt}},
        ]
        for i, (command, output) in enumerate(calls):
            records += [
                {"type": "response_item", "timestamp": _iso(start + 2 + i),
                 "payload": {"type": "function_call", "name": "shell", "call_id": f"call_{i}",
                             "arguments": json.dumps({"command": ["bash", "-lc", command]})}},
                {"type": "response_item", "timestamp": _iso(start + 3 + i),
                 "payload": {"type": "function_call_output", "call_id": f"call_{i}", "output": output}},
            ]
        usage = {"input_tokens": 1000, "cached_input_tokens": 400, "output_tokens": 200,
                 "reasoning_output_tokens": 0, "total_tokens": 1200}
        records += [
            {"type": "event_msg", "timestamp": _iso(start + 20),
             "payload": {"type": "token_count", "info": {
                 "model_context_window": 200000, "total_token_usage": usage, "last_token_usage": usage}}},
            {"type": "event_msg", "timestamp": _iso(start + 21), "payload": {"type": "task_complete"}},
        ]
        _write_lines(self.codex / "2026" / "12" / f"rollout-{sid}.jsonl", records)

    def write_antigravity(
        self, sid: str, calls: list[tuple[float, str, str]], *, start_offset: float = 0.0
    ) -> None:
        records = [{"step_index": 0, "type": "USER_INPUT", "status": "DONE", "created_at": _iso(self.t0 + start_offset),
                    "content": "<USER_REQUEST>Plan the release</USER_REQUEST>"}]
        for offset, command, output in calls:
            records += [
                {"step_index": len(records), "type": "PLANNER_RESPONSE", "status": "DONE",
                 "created_at": _iso(self.t0 + offset), "model": "gemini-3-pro",
                 "input_tokens": 300, "cache_read_tokens": 100, "output_tokens": 50,
                 "tool_calls": [{"name": "run_command", "args": {
                     "CommandLine": json.dumps(command), "Cwd": json.dumps(str(self.repo))}}]},
                {"step_index": len(records) + 1, "type": "GENERIC", "status": "DONE",
                 "created_at": _iso(self.t0 + offset + 1), "content": output},
            ]
        _write_lines(self.brain / sid / ".system_generated" / "logs" / "transcript.jsonl", records)

    # ── Engine ──
    def engine(self, hidden: tuple[str, ...] = ()) -> server.MonitorEngine:
        accounts = self.root / "accounts.json"
        accounts.write_text(json.dumps({
            "activeAccountId": "acc-1",
            "accounts": [{"id": "acc-1", "name": "AG 1", "plan": "pro"}],
            "switches": [], "observations": [],
            "providerSources": {pid: {"customPath": "", "visibility": "hide" if pid in hidden else "show"}
                                for pid in server.VALID_PROVIDERS},
        }), encoding="utf-8")
        return server.MonitorEngine(
            brain_dir=self.brain, accounts_file=accounts, turns_history_file=self.root / "turns.jsonl",
            codex_dir=self.codex, claude_dir=self.claude,
            cli_brain_explicit=True, cli_codex_explicit=True, cli_claude_explicit=True)

    def snapshot(self, **kwargs) -> dict:
        return self.engine(**kwargs).get_snapshot(range_key="all")

    def only_edge(self, snap: dict) -> dict:
        self.assertEqual(len(snap["crossRuns"]), 1, snap["crossRuns"])
        edges = snap["crossRuns"][0]["edges"]
        self.assertEqual(len(edges), 1, edges)
        return edges[0]

    def assert_edge(self, edge: dict, caller: tuple[str, str], callee: tuple[str, str]) -> None:
        self.assertEqual((edge["callerProvider"], edge["callerId"]), caller)
        self.assertEqual((edge["calleeProvider"], edge["calleeId"]), callee)

    @staticmethod
    def conversation(conversations: list[dict], sid: str) -> dict:
        return next(c for c in conversations if c["id"] == sid)


class ClaudeToCodexTests(CrossRunCase):
    def test_explicit_session_id_in_tool_result(self) -> None:
        repo = _msys(self.repo)
        self.write_claude(CLAUDE_ID, [
            (10, f'cd {repo} && timeout 90 codex exec -C {repo} "Check it"', CODEX_BANNER.format(CODEX_ID))])
        # Neither cwd nor prompt agrees, so only the printed ID can link the two.
        self.write_codex(CODEX_ID, 12, cwd=self.other, prompt="Unrelated wording entirely")
        snap = self.snapshot()
        edge = self.only_edge(snap)
        self.assert_edge(edge, ("claude", CLAUDE_ID), ("codex", CODEX_ID))
        self.assertEqual((edge["confidence"], edge["matchSignal"]), (100, "stdout_id"))
        run = snap["crossRuns"][0]
        self.assertEqual((run["directionCode"], run["directionLabel"]), ("claude->codex", "Claude → Codex"))
        self.assertEqual(run["providersInvolved"], ["claude", "codex"])
        self.assertEqual(run["providerTokens"]["codex"], 1200)
        self.assertEqual(run["codexTokens"], 1200)
        self.assertEqual((run["rootAntigravityId"], run["antigravityTokens"], run["spawnerWorkers"]), ("", 0, []))

    def test_background_run_is_recovered_from_its_log(self) -> None:
        scratch = self.root / "scratch"
        (scratch / "rapor").mkdir(parents=True)
        (scratch / "rapor" / "codex.log").write_text(CODEX_BANNER.format(CODEX_ID), encoding="utf-8")
        command = (f"s='{_msys(scratch)}'\n"
                   'mkdir -p "$s/rapor"\n'
                   'codex exec --skip-git-repo-check "Go" > "$s/rapor/codex.log" 2>&1 &')
        transcript = self.write_claude(CLAUDE_ID, [(10, command, "[1] 4242")])
        self.write_codex(CODEX_ID, 13, cwd=self.other, prompt="Unrelated wording entirely")
        self.assertNotIn(CODEX_ID, transcript.read_text(encoding="utf-8"))
        edge = self.only_edge(self.snapshot())
        self.assert_edge(edge, ("claude", CLAUDE_ID), ("codex", CODEX_ID))
        self.assertEqual((edge["confidence"], edge["matchSignal"]), (95, "log_id"))

    def test_missing_log_falls_back_to_cwd_prompt_and_time(self) -> None:
        prompt = "Review the telemetry parser for integer overflow"
        command = (f"s={_msys(self.other)}; printf '%s\\n' \"{prompt}\" | "
                   'codex exec -C "$s" - > "$s/missing.log" 2>&1')
        self.write_claude(CLAUDE_ID, [(10, command, "done")])
        self.write_codex(CODEX_ID, 16, cwd=self.other, prompt=prompt)
        edge = self.only_edge(self.snapshot())
        self.assert_edge(edge, ("claude", CLAUDE_ID), ("codex", CODEX_ID))
        self.assertEqual(edge["matchSignal"], "cwd+prompt")
        self.assertGreaterEqual(edge["confidence"], 74)
        self.assertLess(edge["confidence"], 95)

    def test_launch_outside_the_time_window_is_ignored(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Go"', "done")])
        self.write_codex(CODEX_ID, 10 + 181)
        self.assertEqual(self.snapshot()["crossRuns"], [])

    def test_works_with_antigravity_hidden(self) -> None:
        self.write_antigravity(AG_ID, [(5, "git status", "clean")])
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Go"', CODEX_BANNER.format(CODEX_ID))])
        self.write_codex(CODEX_ID, 12)
        snap = self.snapshot(hidden=("antigravity",))
        self.assertEqual(set(snap["providers"]["visibleProviders"]), {"codex", "claude"})
        self.assert_edge(self.only_edge(snap), ("claude", CLAUDE_ID), ("codex", CODEX_ID))

    def test_hidden_callee_is_not_reported(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Go"', CODEX_BANNER.format(CODEX_ID))])
        self.write_codex(CODEX_ID, 12)
        self.assertEqual(self.snapshot(hidden=("codex",))["crossRuns"], [])


class MultiProviderTests(CrossRunCase):
    def test_antigravity_launches_claude_and_codex(self) -> None:
        self.write_antigravity(AG_ID, [
            (10, f'claude -p "Draft the notes" --session-id {CLAUDE_ID}', "ok"),
            (40, 'codex exec "Check the notes"', CODEX_BANNER.format(CODEX_ID)),
        ])
        self.write_claude(CLAUDE_ID, [(12, "Working on the notes")])
        self.write_codex(CODEX_ID, 42)
        snap = self.snapshot()
        self.assertEqual(len(snap["crossRuns"]), 1)
        run = snap["crossRuns"][0]
        self.assertEqual({(e["calleeProvider"], e["calleeId"], e["depth"]) for e in run["edges"]},
                         {("claude", CLAUDE_ID, 1), ("codex", CODEX_ID, 1)})
        self.assertEqual(run["providersInvolved"][0], "antigravity")
        self.assertEqual(set(run["calleeProviders"]), {"claude", "codex"})
        # Fields that older clients read
        self.assertEqual(run["rootAntigravityId"], AG_ID)
        self.assertEqual((run["codexCount"], run["claudeCount"]), (1, 1))
        self.assertEqual([w["agId"] for w in run["spawnerWorkers"]], [AG_ID])
        self.assertEqual(run["antigravityTokens"], run["providerTokens"]["antigravity"])

    def test_codex_launches_claude(self) -> None:
        self.write_codex(CODEX_ID, 5, calls=(
            ("claude -p 'Summarize the diff' --output-format json", json.dumps({"session_id": CLAUDE_ID})),))
        self.write_claude(CLAUDE_ID, [(9, "Summary ready")])
        snap = self.snapshot()
        edge = self.only_edge(snap)
        self.assert_edge(edge, ("codex", CODEX_ID), ("claude", CLAUDE_ID))
        self.assertEqual(edge["confidence"], 100)
        self.assertEqual(snap["crossRuns"][0]["directionLabel"], "Codex → Claude")

    def test_three_hop_chain(self) -> None:
        self.write_antigravity(AG_ID, [(5, f'claude -p "Lead the audit" --session-id {CLAUDE_ID}', "ok")])
        self.write_claude(CLAUDE_ID, [(20, 'codex exec "Audit"', CODEX_BANNER.format(CODEX_ID))])
        self.write_codex(CODEX_ID, 22)
        engine = self.engine()
        snap = engine.get_snapshot(range_key="all")

        self.assertEqual(len(snap["crossRuns"]), 1)
        run = snap["crossRuns"][0]
        self.assertEqual((run["directionCode"], run["maxDepth"]), ("antigravity->claude->codex", 2))
        self.assertEqual([(e["directionCode"], e["depth"]) for e in run["edges"]],
                         [("antigravity->claude", 1), ("claude->codex", 2)])
        chain, node = [], run["tree"]
        while node:
            chain.append((node["provider"], node["id"], node["depth"]))
            node = next(iter(node["children"]), None)
        self.assertEqual(chain, [("antigravity", AG_ID, 0), ("claude", CLAUDE_ID, 1), ("codex", CODEX_ID, 2)])

        # Each session is counted once, in the run and in the summary.
        summary = snap["crossSummary"]
        self.assertEqual(run["providerCounts"], {"antigravity": 1, "claude": 1, "codex": 1})
        self.assertEqual(summary["providerTokens"], run["providerTokens"])
        self.assertEqual(summary["providerTokens"]["codex"], 1200)
        self.assertEqual(summary["combinedTokens"], sum(run["providerTokens"].values()))
        self.assertAlmostEqual(sum(summary["providerShares"].values()), 100.0, delta=0.3)
        self.assertEqual({d["directionCode"]: d["count"] for d in summary["directions"]},
                         {"antigravity->claude": 1, "claude->codex": 1})

        # Both sides of every edge are marked, also in the native provider views.
        root = self.conversation(snap["conversations"], AG_ID)
        self.assertEqual(root["crossRun"]["calleeProviders"], ["claude"])
        self.assertIsNone(root.get("crossLink"))
        for conversations in (snap["claude"]["conversations"],
                              engine.get_snapshot(range_key="all", provider="claude")["conversations"]):
            middle = self.conversation(conversations, CLAUDE_ID)
            self.assertEqual(middle["crossLink"]["callerProvider"], "antigravity")
            self.assertEqual(middle["crossRun"]["calleeProviders"], ["codex"])
            self.assertEqual(middle["crossRun"]["crossId"], middle["crossLink"]["crossId"])
        for conversations in (snap["codex"]["conversations"],
                              engine.get_snapshot(range_key="all", provider="codex")["conversations"]):
            link = self.conversation(conversations, CODEX_ID)["crossLink"]
            self.assertEqual((link["callerProvider"], link["callerId"], link["calleeProvider"]),
                             ("claude", CLAUDE_ID, "codex"))
            self.assertEqual((link["directionCode"], link["matchSignal"]), ("claude->codex", "stdout_id"))
            self.assertEqual((link["rootProvider"], link["rootId"]), ("antigravity", AG_ID))
            self.assertEqual(link["providerShares"], run["providerShares"])

    def test_subagents_share_the_link_and_cycles_are_refused(self) -> None:
        def conv(sid: str, target: dict, **extra) -> dict:
            return {"id": sid, "title": sid[:4], "startedEpoch": self.t0, "updatedEpoch": self.t0 + 60,
                    "totalTokens": 10, "outboundIds": target, **extra}

        codex = conv(CODEX_ID, {"claude": [CLAUDE_ID]}, subagents=[{"id": CODEX_ID_2, "title": "helper"}])
        claude = conv(CLAUDE_ID, {"codex": [CODEX_ID]})
        runs, _ = server.build_cross_runs({"codex": [codex], "claude": [claude]})
        self.assertEqual(len(runs), 1)
        self.assertEqual(len(runs[0]["edges"]), 1)

        codex = conv(CODEX_ID, {}, subagents=[{"id": CODEX_ID_2, "title": "helper"}])
        server.build_cross_runs({"codex": [codex], "claude": [conv(CLAUDE_ID, {"codex": [CODEX_ID]})]})
        self.assertEqual(codex["subagents"][0]["crossLink"]["callerId"], CLAUDE_ID)


class FalsePositiveTests(CrossRunCase):
    def test_concurrent_unrelated_sessions(self) -> None:
        self.write_antigravity(AG_ID, [(10, "git status", "clean")])
        self.write_claude(CLAUDE_ID, [(10, "git diff --stat", "1 file changed")])
        self.write_codex(CODEX_ID, 11, cwd=self.other)
        snap = self.snapshot()
        self.assertEqual(snap["crossRuns"], [])
        self.assertEqual(snap["crossSummary"]["totalRuns"], 0)

    def test_launch_does_not_claim_a_session_elsewhere(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Refresh the changelog entries"', "done")])
        self.write_codex(CODEX_ID, 11, cwd=self.other, prompt="Tune the database indexes")
        self.assertEqual(self.snapshot()["crossRuns"], [])

    def test_info_commands_and_file_reads(self) -> None:
        # Same folder and same second as the Codex session: only the command itself rules a match out.
        self.write_claude(CLAUDE_ID, [
            (10, "command -v codex; codex --version; codex exec --help", "codex-cli 0.1.0"),
            (11, "which codex && where codex; codex login; codex status", "ok"),
            (12, "cat codex-delegation-rules.md", "Use codex exec for reviews"),
        ])
        self.write_codex(CODEX_ID, 12)
        self.assertEqual(self.snapshot()["crossRuns"], [])

    def test_prose_mentions(self) -> None:
        self.write_claude(CLAUDE_ID, [
            (10, f'I would run codex exec "Go" here. The last one printed session id: {CODEX_ID}')])
        self.write_codex(CODEX_ID, 11)
        self.assertEqual(self.snapshot()["crossRuns"], [])

    def test_replayed_tool_use_claims_one_session(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Go"', "done")], replay=True)
        self.write_codex(CODEX_ID, 12)
        self.write_codex(CODEX_ID_2, 15)
        self.assert_edge(self.only_edge(self.snapshot()), ("claude", CLAUDE_ID), ("codex", CODEX_ID))

    def test_a_callee_has_one_caller(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'codex exec "Go"', "done")])
        self.write_claude(CLAUDE_ID_2, [(11, 'codex exec "Go"', CODEX_BANNER.format(CODEX_ID))])
        self.write_codex(CODEX_ID, 12)
        self.assert_edge(self.only_edge(self.snapshot()), ("claude", CLAUDE_ID_2), ("codex", CODEX_ID))

    def test_auditor_reading_log_cannot_steal_from_real_caller(self) -> None:
        log = self.root / "audit_target" / "codex.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(CODEX_BANNER.format(CODEX_ID), encoding="utf-8")
        self.write_claude(CLAUDE_ID, [(10, f'codex exec -C "{self.repo.as_posix()}" "Audit" > "{log.as_posix()}" 2>&1', "background")])
        self.write_codex(CODEX_ID, 20, prompt="Audit")
        # An unrelated Antigravity session started later reads the log file (never launching Codex).
        self.write_antigravity(AG_ID, [(300, f'cat "{log.as_posix()}"', CODEX_BANNER.format(CODEX_ID))], start_offset=295)
        edge = self.only_edge(self.snapshot())
        self.assert_edge(edge, ("claude", CLAUDE_ID), ("codex", CODEX_ID))
        self.assertEqual(edge["matchSignal"], "log_id")

    def test_late_inspector_without_cli_launch_does_not_claim_orphan_callee(self) -> None:
        self.write_codex(CODEX_ID, 20, prompt="Standalone run")
        codex_file = self.codex / "2026" / "12" / f"rollout-{CODEX_ID}.jsonl"
        os.utime(codex_file, (self.t0 + 41, self.t0 + 41))
        # Even a pre-existing session reading an old log 4+ minutes after Codex ended must not claim it.
        self.write_antigravity(AG_ID, [(300, 'cat codex.log', CODEX_BANNER.format(CODEX_ID))], start_offset=0)
        self.assertEqual(self.snapshot()["crossRuns"], [])
        # A session born after Codex started must also never claim it without a CLI launch.
        self.write_antigravity(AG_ID, [(300, 'cat codex.log', CODEX_BANNER.format(CODEX_ID))], start_offset=295)
        self.assertEqual(self.snapshot()["crossRuns"], [])


class SignalExtractionTests(unittest.TestCase):
    def one(self, command: str, cwd: str = "/c/work/repo") -> server.OutboundInvocation:
        found = server.extract_outbound_signals(command, epoch=1.0, cwd=cwd, caller="claude")
        self.assertEqual(len(found), 1, command)
        return found[0]

    def test_paths_are_normalized(self) -> None:
        for raw in ("/c/work/repo", "C:\\work\\repo", "c:/work/repo/", "/mnt/c/work/repo"):
            self.assertEqual(server.normalize_shell_path(raw).rstrip("/"), "C:/work/repo", raw)
        self.assertEqual(server.normalize_shell_path("$unknown/repo"), "")

    def test_wrappers(self) -> None:
        for command in ('timeout 90 codex exec "Go"', 'env A=1 codex exec "Go"', 'nohup codex.exe exec "Go" &',
                        'echo "Go" | codex exec -'):
            found = self.one(command)
            self.assertEqual((found.provider, found.cwd), ("codex", "C:/work/repo"), command)
            self.assertIn("Go", found.prompt, command)

    def test_heredoc_prompt_and_redirect(self) -> None:
        found = self.one("codex exec - <<'EOF' > out.log\nReview the parser\nEOF\n")
        self.assertIn("Review the parser", found.prompt)
        self.assertEqual(found.log_paths, ("C:/work/repo/out.log",))

    def test_powershell(self) -> None:
        found = self.one("$env:OUT='C:/logs'; Set-Location C:\\work\\other; codex exec 'Go' *> \"$env:OUT/run.log\"")
        self.assertEqual((found.cwd, found.log_paths), ("C:/work/other", ("C:/logs/run.log",)))

    def test_caller_is_never_its_own_callee(self) -> None:
        self.assertEqual(server.extract_outbound_signals('codex exec "Go"', caller="codex"), [])


class LogReadSecurityTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_network_paths_and_devices_are_never_opened(self) -> None:
        with mock.patch("builtins.open") as opened, mock.patch("os.stat") as stat_call:
            results = [server._read_log_spawn_ids(path) for path in (
                r"\\server\share\codex.log", "//server/share/codex.log", r"\\?\UNC\server\share\codex.log",
                "/dev/null", "NUL", "relative.log", "")]
            touched = opened.called or stat_call.called
        self.assertEqual(results, [[]] * 7)
        self.assertFalse(touched)

    def test_folders_and_missing_files(self) -> None:
        self.assertEqual(server._read_log_spawn_ids(str(self.root)), [])
        self.assertEqual(server._read_log_spawn_ids(str(self.root / "missing.log")), [])

    def test_link_to_a_share(self) -> None:
        link = self.root / "codex.log"
        try:
            os.symlink(r"\\server\share\codex.log", link)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks are not available")
        with mock.patch("builtins.open") as opened:
            result = server._read_log_spawn_ids(str(link))
        self.assertEqual(result, [])
        opened.assert_not_called()

    def test_only_the_first_16_kb_are_read(self) -> None:
        log = self.root / "codex.log"
        log.write_text(f"session id: {CODEX_ID}\n" + "x" * 16384 + f"\nsession id: {CODEX_ID_2}\n", encoding="utf-8")
        self.assertEqual(server._read_log_spawn_ids(str(log)), [("codex", CODEX_ID)])


class ExtensibilityTests(CrossRunCase):
    def setUp(self) -> None:
        super().setUp()
        server.register_provider_cross_spec(server.ProviderCrossSpec(
            id="custom-ai", display_name="CustomAI", cli_names=("custom-ai",),
            spawn_id_re=re.compile(r"custom-ai run id:\s*([0-9a-f-]{36})", re.I),
            id_keywords=("custom-ai run id",), spawn_subcommands=("run",)))

    def tearDown(self) -> None:
        server.unregister_provider_cross_spec("custom-ai")
        self.assertEqual(set(server.get_provider_meta()), set(server.VALID_PROVIDERS))

    def build(self, custom: dict) -> list[dict]:
        engine = self.engine()
        snap = engine.get_snapshot(range_key="all")
        self.assertIn("custom-ai", snap["providerMeta"])
        runs, _ = engine._build_cross_runs(
            snap["conversations"], snap["codex"], snap["claude"], extra_providers={"custom-ai": [custom]})
        return runs

    def custom(self, offset: float, **extra) -> dict:
        return {"id": CUSTOM_ID, "title": "Custom session", "cwd": str(self.repo), "startedEpoch": self.t0 + offset,
                "updatedEpoch": self.t0 + offset + 60, "totalTokens": 500, "inputTokens": 400,
                "outputTokens": 100, **extra}

    def test_metadata(self) -> None:
        meta = server.get_provider_meta()["custom-ai"]
        self.assertEqual(set(meta), {"id", "displayName", "shortCode", "color"})
        self.assertEqual((meta["displayName"], meta["shortCode"]), ("CustomAI", "CUS"))
        self.assertRegex(meta["color"], r"^#[0-9A-Fa-f]{6}$")

    def test_as_caller(self) -> None:
        self.write_codex(CODEX_ID, 12)
        runs = self.build(self.custom(5, outboundInvocations=[
            {"command": 'codex exec "Go"', "epoch": self.t0 + 10, "cwd": _msys(self.repo)}]))
        self.assertEqual([r["directionLabel"] for r in runs], ["CustomAI → Codex"])
        self.assert_edge(runs[0]["edges"][0], ("custom-ai", CUSTOM_ID), ("codex", CODEX_ID))
        self.assertEqual(runs[0]["providerTokens"], {"custom-ai": 500, "codex": 1200})

    def test_as_callee(self) -> None:
        self.write_claude(CLAUDE_ID, [(10, 'custom-ai run "Go"', f"custom-ai run id: {CUSTOM_ID}")])
        custom = self.custom(12)
        runs = self.build(custom)
        self.assertEqual([r["directionCode"] for r in runs], ["claude->custom-ai"])
        self.assert_edge(runs[0]["edges"][0], ("claude", CLAUDE_ID), ("custom-ai", CUSTOM_ID))
        self.assertEqual(custom["crossLink"]["callerProvider"], "claude")

    def test_builtin_providers_cannot_be_removed(self) -> None:
        self.assertFalse(server.unregister_provider_cross_spec("codex"))
        self.assertIn("codex", server.PROVIDER_REGISTRY)


class BackendSafetyTests(unittest.TestCase):
    def test_offsets_and_nanos(self):
        for raw in ("2026-01-02T03:04:05.123456789+03:00", "2026-01-01T19:04:05.123456-05:00",
                    "2026-01-02T00:04:05.123456z", "2026-01-02T00:04:05.123456"):
            for parse in (server._iso_to_epoch, server._parse_epoch_value):
                self.assertEqual(parse(raw), datetime(2026, 1, 2, 0, 4, 5, 123456, timezone.utc).timestamp())
        self.assertEqual(server._iso_to_epoch("2026-01-02T03:04:05+03:00"),
                         server._iso_to_epoch("2026-01-02T00:04:05Z"))

    def test_word_variable_and_scan_limits(self):
        scan = server._ShellScan({}, 0, "", "")
        scan.scan("$v='x';" + "$v=$v$v;" * 200 + "w=" + "z" * 2049)
        self.assertLessEqual(len(scan.variables["v"]), 2048)
        self.assertLessEqual(len(scan.variables["w"]), 2048)
        scan.variables["big"] = "a" * 2048
        self.assertFalse(scan.expand([("$big" * 2000, True)]))
        words = [scan.expand([("$big$big", True)]) for _ in range(40)]
        self.assertTrue(any(words))
        self.assertLessEqual(sum(map(len, words)), 65536)
        self.assertFalse(words[-1])

    def test_failed_heredoc_is_not_searched_again(self):
        text = "cat <<END\n" * 2000
        failed = set()
        with mock.patch.object(server.re, "compile", wraps=re.compile) as compile_re:
            for i in range(2000):
                self.assertIsNone(server._heredoc_end(text, "END", i, failed))
            self.assertEqual(compile_re.call_count, 1)
        self.assertTrue(server.extract_outbound_signals(text + 'codex exec "finish"'))

    def test_path_rejection_precedes_io(self):
        for raw in (r"\??\UNC\host\share", r"\\?\UNC\host\share", "//host/share",
                    r"\\host\share", "/sys/kernel", "/proc/self", "/dev/zero", "C:/work/CONOUT$.txt",
                    "C:/work/conin$", "C:/aux/work"):
            with self.subTest(raw=raw), mock.patch("os.lstat") as ls, mock.patch("os.path.realpath") as real:
                self.assertTrue(server._is_disallowed_custom_path(raw))
                self.assertEqual(server._safe_log_head(raw), "")
                ls.assert_not_called()
                real.assert_not_called()

    def test_ancestor_reparse_symlink_resolved_device_and_handle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            file = root / "data.log"
            file.write_bytes(b"safe")
            original = os.lstat
            for mode, attr in ((server.stat.S_IFLNK, 0), (server.stat.S_IFDIR, 0x400)):
                visited = []

                def inspect(path):
                    visited.append(Path(path))
                    if Path(path) == root:
                        return mock.Mock(st_mode=mode, st_file_attributes=attr)
                    return original(path)

                with mock.patch("os.lstat", side_effect=inspect), mock.patch("os.path.realpath") as real:
                    self.assertEqual(server._safe_log_head(str(file)), "")
                    self.assertNotIn(file, visited)
                    real.assert_not_called()
            with mock.patch("os.path.realpath", return_value="/dev/null"), mock.patch("builtins.open") as opened:
                self.assertEqual(server._safe_log_head(str(file)), "")
                opened.assert_not_called()
            with mock.patch("os.fstat", return_value=mock.Mock(st_mode=server.stat.S_IFIFO)):
                self.assertEqual(server._safe_log_head(str(file)), "")

    def test_post_size_is_checked_before_reading(self):
        from email.message import Message
        handler = server.make_handler(mock.Mock())
        for value, status in (("-1", 400), ("1.5", 400), ("+5", 400), ("1048577", 413), ("9" * 5000, 413)):
            request = object.__new__(handler)
            request.path = "/api/accounts/add"
            request.headers = Message()
            request.headers["Content-Length"] = value
            request._send_json = mock.Mock()
            request.rfile = mock.Mock()
            request.do_POST()
            request.rfile.read.assert_not_called()
            self.assertEqual(request._send_json.call_args.kwargs["status"], status)


class CrossAuditTests(CrossRunCase):
    def test_full_sibling_line_cursor_partial_appends_and_truncation_markers(self):
        path = self.root / "transcript.jsonl"
        full = self.root / "transcript_full.jsonl"
        calls = [{"name": "run_command", "id": f"call_{i}", "args": {"CommandLine": f'codex exec "job {i}"'}}
                 for i in range(2)]
        rows = [{"type": "PLANNER_RESPONSE", "tool_calls": [call], "input_tokens": 42,
                 "created_at": _iso(self.t0 + i)} for i, call in enumerate(calls)]
        full.write_bytes(b"\n" + b"{}\n" + b"".join(json.dumps(r).encode() + b"\n" for r in rows))
        path.write_bytes(b"\n{}\n" + json.dumps({**rows[0], "tool_calls": [], "truncated_fields": ["tool_calls"]}).encode()
                         + b"\n" + json.dumps({**rows[1], "tool_calls": [{"name": "run_command",
                             "args": {"CommandLine": "<truncated 500>"}}]}).encode())
        state = server.TranscriptState(AG_ID, path)
        self.assertTrue(state.update())
        self.assertEqual(state.line_index, 3)
        with path.open("ab") as stream:
            stream.write(b"\n")
        self.assertTrue(state.update())
        self.assertEqual([x.call_id for x in state.outbound_invocations], ["call_0", "call_1"])
        self.assertEqual(state._full_cursor[1], 4)
        self.assertEqual(state.total_input_tokens, 84)
        self.assertFalse(state.update())

    def test_registry_refresh_preserves_pending_ledger_and_atomic_specs(self):
        path = self.root / "transcript.jsonl"
        _write_lines(path, [{"type": "PLANNER_RESPONSE", "input_tokens": 99, "created_at": _iso(self.t0),
                             "tool_calls": [{"name": "run_command", "args": {"CommandLine": 'demo-cli run "go"'}}]}])
        state = server.TranscriptState(AG_ID, path)
        state.update()
        pending = list(state.pending_ledger_turns)
        rev, specs = server._registry_snapshot()
        self.addCleanup(server.unregister_provider_cross_spec, "demo")
        server.register_provider_cross_spec(server.ProviderCrossSpec(
            id="demo", display_name="Demo", cli_names=("demo-cli",), spawn_subcommands=("run",)))
        self.assertNotIn("demo", specs)
        self.assertGreater(server._cross_keywords("antigravity")[0], rev)
        state.update()
        self.assertEqual([i.provider for i in state.outbound_invocations], ["demo"])
        self.assertEqual(state.pending_ledger_turns, pending)
        state.pending_ledger_turns.clear()
        server.unregister_provider_cross_spec("demo")
        state.update()
        self.assertFalse(state.outbound_invocations)
        self.assertFalse(state.pending_ledger_turns)
        self.assertEqual(state.planner_turns, 1)

    def test_join_path_flag_values_and_uuid_selection(self):
        cmd = ("$dir = 'C:/work'; $file = Join-Path $dir 'prompt file'; "
               'Get-Content "$file" | codex exec --model "model name" -o "out file" --config "cfg value" -')
        inv = server.extract_outbound_signals(cmd)[0]
        self.assertEqual((inv.prompt, inv.prompt_path), ("", "C:/work/prompt file"))
        inv = server.extract_outbound_signals('$x = Get-Item "abc"; codex exec - > "$x"', cwd="C:/work")[0]
        self.assertFalse(inv.log_paths)
        for flag in ("--effort", "--output-format", "--permission-mode", "--sandbox", "--add-dir", "--output"):
            inv = server.extract_outbound_signals(f'echo "real prompt" | codex exec {flag} "wrong value" -')[0]
            self.assertEqual(inv.prompt, "real prompt")
        self.assertFalse(server.extract_outbound_signals(f'codex exec "{CODEX_ID}"')[0].session_ids)
        for sel in ("exec resume ", "fork ", "exec --session-id=", "exec --resume "):
            self.assertEqual(server.extract_outbound_signals("codex " + sel + CODEX_ID)[0].session_ids, (CODEX_ID,))

    def test_reader_and_prose_never_claim_stdout(self):
        for cmd in ("cat codex.log", "Get-Content out.log", "claude -p 'another launch'"):
            rec = server.OutboundRecorder("antigravity")
            rec.call("run_command", cmd, "", self.t0, "read")
            rec.output(CODEX_BANNER.format(CODEX_ID), self.t0, "read")
            self.assertFalse(rec.ids)
        path = self.root / "transcript.jsonl"
        _write_lines(path, [{"type": kind, "content": CODEX_BANNER.format(CODEX_ID)} for kind in
                            ("USER_INPUT", "SYSTEM_MESSAGE", "PLANNER_RESPONSE", "GENERIC")])
        state = server.TranscriptState(AG_ID, path)
        state.update()
        self.assertFalse(state.outbound_ids)

    def session(self, sid, dt=0, **extra):
        return dict(id=sid, startedEpoch=self.t0 + dt, updatedEpoch=self.t0 + dt + 10,
                    cwd="C:/work", title="Inspect build artifacts", **extra)

    def test_stdout_causality_and_fallback_priority(self):
        caller = self.session(AG_ID, -600)
        callee = self.session(CODEX_ID)
        for offset, expected in ((-495, False), (-31, False), (-30, True), (130, True), (131, False)):
            def signals(pid, mid):
                if mid == AG_ID:
                    return {("codex", CODEX_ID): (self.t0 + offset, "")}, []
            runs, _ = server.build_cross_runs({"antigravity": [caller], "codex": [callee]}, signals=signals)
            self.assertEqual(bool(runs), expected)
        caller["outboundIds"] = {"codex": [CODEX_ID]}
        caller["startedEpoch"] = self.t0
        launch = self.session(CLAUDE_ID, -2, outboundInvocations=[{"command": 'codex exec "different"',
                                                                  "epoch": self.t0 - 1}])
        runs, _ = server.build_cross_runs({"antigravity": [caller], "codex": [callee], "claude": [launch]})
        self.assertEqual(runs[0]["edges"][0]["matchSignal"], "cwd")
        self.assertEqual(runs[0]["id"], f"cross-claude-{CLAUDE_ID}")

    def test_one_invocation_one_session_unknown_ids_and_task_precedence(self):
        log = self.root / "multi.log"
        log.write_text("".join(CODEX_BANNER.format(i) for i in (CODEX_ID, CODEX_ID_2)), encoding="utf-8")
        inv = {"command": f'codex exec "Inspect build artifacts" >> "{log.as_posix()}"',
               "epoch": self.t0, "callId": "call_0"}
        root = self.session(CLAUDE_ID, outboundInvocations=[inv])
        targets = [self.session(CODEX_ID, 1), self.session(CODEX_ID_2, 2)]
        runs, _ = server.build_cross_runs({"claude": [root], "codex": targets})
        self.assertEqual(len(runs[0]["edges"]), 1)
        targets[0]["parentAgId"] = AG_ID
        runs, _ = server.build_cross_runs({"claude": [root], "codex": targets[:1],
                                            "antigravity": [self.session(AG_ID)]})
        self.assertEqual(runs[0]["edges"][0]["matchSignal"], "log_id")
        log.write_text(CODEX_BANNER.format(CUSTOM_ID), encoding="utf-8")
        inv["command"] = f'codex exec resume {CUSTOM_ID} "Inspect build artifacts" > "{log.as_posix()}"'
        other = self.session(CLAUDE_ID_2, outboundInvocations=[dict(inv)])
        targets[0].pop("parentAgId")
        runs, _ = server.build_cross_runs({"claude": [root, other], "codex": targets})
        self.assertEqual(len(runs), 2)
        self.assertTrue(all(r["edges"][0]["matchSignal"] == "cwd+prompt" for r in runs))

    def test_recursive_metrics_workers_cycles_and_sse(self):
        m = {"totalTokens": 160, "totalInputTokens": 50, "totalCacheReadTokens": 100, "totalOutputTokens": 10}
        leaf = self.session(CUSTOM_ID, metrics=m, outboundInvocations=[{"command": 'codex exec "go"', "epoch": self.t0}])
        parent = self.session(CLAUDE_ID, metrics=m, children=[leaf])
        root = self.session(AG_ID, metrics=m, children=[parent, leaf])
        leaf["children"] = [root]
        runs, _ = server.build_cross_runs({"antigravity": [root], "codex": [self.session(CODEX_ID, 1)]})
        run = runs[0]
        self.assertEqual(run["id"], f"cross-{AG_ID}")
        self.assertEqual(run["weightedProviderTokens"]["antigravity"], 330)
        self.assertEqual(run["spawnerWorkers"][0]["agWeightedTokens"], 110)
        edge = run["edges"][0]
        self.assertEqual(edge["callerMemberId"], CUSTOM_ID)
        snap = {"crossRuns": runs}
        before = server._cross_fingerprint(snap)
        for key in ("callerMemberId", "callerRole", "matchSignal", "deltaSeconds"):
            with mock.patch.dict(edge, {key: "new"}):
                self.assertNotEqual(server._cross_fingerprint(snap), before)
        snap["providerMeta"] = {"codex": {"displayName": "Changed"}}
        self.assertNotEqual(server._cross_fingerprint(snap), before)


if __name__ == "__main__":
    unittest.main()
