"""Smoke tests: every script starts, and the run log and dashboard do their core job."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from clearstack.dashboard import load_runs, render_page  # noqa: E402

RECORD = ROOT / "skills" / "clear-mode" / "scripts" / "record"
SCRIPTS = sorted((ROOT / "skills").glob("*/scripts/*"))
SCRIPTS = [p for p in SCRIPTS if p.is_file()]


class ScriptsStartTest(unittest.TestCase):
    def test_every_script_prints_help(self):
        self.assertTrue(SCRIPTS)
        for script in SCRIPTS:
            with self.subTest(script=script.name):
                result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage", result.stdout.lower())


class RunLogTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.TemporaryDirectory()
        self.addCleanup(self.state.cleanup)
        self.env = {**os.environ, "XDG_STATE_HOME": self.state.name}
        self.log = Path(self.state.name) / "clearstack" / "runs.jsonl"

    def record(self, *args):
        return subprocess.run([str(RECORD), *args], env=self.env, capture_output=True, text=True)

    def test_a_run_writes_start_note_and_end_under_one_id(self):
        run_id = self.record("start", "--task", "fix drift").stdout.strip()
        self.record("note", run_id, "fixed in the hook")
        self.record("end", run_id, "--status", "done", "--verified", "0px drift")
        events = [json.loads(line) for line in self.log.read_text().splitlines()]
        self.assertEqual([e["event"] for e in events], ["start", "note", "end"])
        self.assertEqual({e["run"] for e in events}, {run_id})

    def test_unknown_run_is_refused(self):
        result = self.record("end", "cr-19700101-000000", "--status", "done")
        self.assertNotEqual(result.returncode, 0)

    def test_dashboard_groups_and_escapes_what_the_log_holds(self):
        run_id = self.record("start", "--task", "<script>alert(1)</script>").stdout.strip()
        self.record("end", run_id, "--status", "done")
        page = render_page(load_runs(self.log), selected_id=run_id)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)


if __name__ == "__main__":
    unittest.main()
