import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MINE = Path(__file__).resolve().parent.parent / "skills" / "clear-reflect" / "scripts" / "mine"


def _assistant(calls, cost=0.01, cache_read=0, output=10):
    return {"type": "message", "message": {
        "role": "assistant",
        "usage": {"input": 5, "output": output, "cacheRead": cache_read, "cacheWrite": 0,
                  "cost": {"total": cost}},
        "content": [{"type": "toolCall", "id": cid, "name": name, "arguments": args}
                    for cid, name, args in calls],
    }}


def _result(call_id, tool, chars):
    return {"type": "message", "message": {
        "role": "toolResult", "toolCallId": call_id, "toolName": tool,
        "content": [{"type": "text", "text": "x" * chars}],
    }}


def _user(text):
    return {"type": "message", "message": {"role": "user", "content": [{"type": "text", "text": text}]}}


class MineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.sessions = root / "sessions"
        self.skills = root / "skills"
        self.sessions.mkdir()
        for name in ("used-by-read", "used-by-prompt", "never-used"):
            (self.skills / name).mkdir(parents=True)
            (self.skills / name / "SKILL.md").write_text(f"---\nname: {name}\ndescription: Does {name}.\n---\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write_session(self, name, entries):
        path = self.sessions / "--proj--" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("".join(json.dumps(e) + "\n" for e in
                                [{"type": "session", "cwd": "/proj"}] + entries))

    def run_mine(self, *extra):
        return subprocess.run(
            [sys.executable, str(MINE), "--sessions", str(self.sessions),
             "--skills-dir", str(self.skills), *extra],
            capture_output=True, text=True)

    def report(self):
        result = self.run_mine("--format", "json")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_oversized_result_carry_stops_at_compaction(self):
        self.write_session("a.jsonl", [
            _assistant([("c1", "bash", {"command": "cd /w && nl -ba big.ts"})]),
            _result("c1", "bash", 40000),
            _assistant([]),
            _assistant([]),
            {"type": "compaction"},
            _assistant([]),
        ])
        [group] = self.report()["findings"]["oversized_results"]
        self.assertEqual(group["shape"], "bash: nl")
        self.assertEqual(group["count"], 1)
        # Resent on turns 2 and 3; the compaction at turn 3 drops it before turn 4.
        self.assertEqual(group["carry_tokens"], 40000 // 4 * 2)

    def test_small_results_are_not_oversized(self):
        self.write_session("a.jsonl", [
            _assistant([("c1", "read", {"path": "a.ts"})]),
            _result("c1", "read", 19000),
        ])
        self.assertEqual(self.report()["findings"]["oversized_results"], [])

    def test_repeats_flag_commands_rerun_across_compaction(self):
        check = {"command": "npm run  verify:pr"}
        self.write_session("a.jsonl", [
            _assistant([("c1", "bash", check)]),
            _assistant([("c2", "bash", check)]),
            {"type": "compaction"},
            _assistant([("c3", "bash", {"command": "npm run verify:pr"})]),
            _assistant([("c4", "bash", {"command": "git status"})]),
            _assistant([("c5", "bash", {"command": "git status"})]),
        ])
        [repeat] = self.report()["findings"]["repeated_commands"]
        self.assertEqual(repeat["command"], "npm run verify:pr")
        self.assertEqual(repeat["count"], 3)
        self.assertTrue(repeat["across_compaction"])

    def test_amplification_flags_resend_heavy_sessions(self):
        self.write_session("heavy.jsonl", [_assistant([], cost=3.0, cache_read=600_000, output=10)
                                           for _ in range(2)])
        self.write_session("light.jsonl", [_assistant([], cost=1.0, cache_read=1000, output=500)])
        amp = self.report()["findings"]["context_amplification"]
        self.assertEqual(amp["sessions_above"], 1)
        self.assertEqual(amp["cost_share_pct"], 85.7)
        self.assertTrue(amp["worst_sessions"][0]["session"].endswith("heavy.jsonl"))

    def test_unused_skills_counts_reads_and_prompt_expansions(self):
        self.write_session("a.jsonl", [
            _user('<skill name="used-by-prompt" location="/x/SKILL.md">'),
            _assistant([("c1", "read", {"path": str(self.skills / "used-by-read" / "SKILL.md")})]),
        ])
        skills = self.report()["findings"]["unused_skills"]
        self.assertEqual([u["name"] for u in skills["unused"]], ["never-used"])
        self.assertEqual(skills["used_count"], 2)

    def test_no_sessions_fails_loudly(self):
        result = self.run_mine()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no sessions", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_summary_names_each_detector(self):
        self.write_session("a.jsonl", [_assistant([])])
        result = self.run_mine()
        self.assertEqual(result.returncode, 0, result.stderr)
        for heading in ("Oversized tool results", "Repeated commands",
                        "Context amplification", "Unused skills"):
            self.assertIn(heading, result.stdout)


if __name__ == "__main__":
    unittest.main()
