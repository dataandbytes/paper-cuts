"""Run with: python -m unittest discover tests"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "papercuts.py"


class LedgerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.ledger = self.dir / "private" / "ledger.jsonl"

    def run_cli(self, *args, ok=True):
        env = dict(os.environ, PAPERCUTS_LEDGER=str(self.ledger))
        done = subprocess.run([sys.executable, str(SCRIPT), *args], env=env, capture_output=True,
                              text=True, encoding="utf-8")
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def weekly_report(self, fix=True):
        self.run_cli("log", "Weekly report", "--minutes", "40", "--date", "2026-01-05")
        for day in ("12", "19", "26"):
            self.run_cli("log", "--id", "weekly-report", "--minutes", "40", "--date", f"2026-01-{day}")
        if fix:
            self.run_cli("fix", "weekly-report", "--what", "Saved query", "--kind", "template",
                         "--cost", "30", "--date", "2026-02-02")

    def test_same_title_is_the_same_cut(self):
        self.run_cli("log", "Weekly report")
        self.assertIn("seen 2x", self.run_cli("log", "weekly REPORT"))

    def test_unknown_minutes_stay_unknown(self):
        self.run_cli("log", "Slow VPN", "--date", "2026-01-05")
        self.assertIn("minutes unknown", self.run_cli("rank", "--date", "2026-01-06"))
        self.run_cli("log", "Slow VPN", "--minutes", "5", "--date", "2026-01-06")
        self.assertIn("5 min (+1 without minutes)", self.run_cli("rank", "--date", "2026-01-06"))

    def test_silence_is_not_success(self):
        self.weekly_report()
        out = self.run_cli("check", "--date", "2026-03-02")
        self.assertIn("unproven", out)
        self.assertNotIn("saved", out)

    def test_holding_needs_two_clears(self):
        self.weekly_report()
        self.run_cli("clear", "weekly-report", "--date", "2026-02-09")
        self.assertIn("unproven", self.run_cli("check", "--date", "2026-03-02"))
        self.run_cli("clear", "weekly-report", "--date", "2026-02-16")
        out = self.run_cli("check", "--date", "2026-03-02")
        self.assertIn("holding", out)
        # 4 weeks at one 40-minute hit a week = 160, minus 30 to build.
        self.assertIn("160 min, minus 30 min to build = 130 min net", out)

    def test_too_early_and_not_working_and_better(self):
        self.weekly_report()
        self.assertIn("too early", self.run_cli("check", "--date", "2026-02-10"))
        self.run_cli("log", "--id", "weekly-report", "--minutes", "40", "--date", "2026-02-09")
        self.assertIn("better", self.run_cli("check", "--date", "2026-03-02"))
        for day in ("16", "23"):
            self.run_cli("log", "--id", "weekly-report", "--minutes", "40", "--date", f"2026-02-{day}")
        self.run_cli("log", "--id", "weekly-report", "--minutes", "40", "--date", "2026-03-02")
        self.assertIn("not working", self.run_cli("check", "--date", "2026-03-02"))

    def test_no_baseline(self):
        self.run_cli("log", "Slow VPN", "--date", "2026-01-05")
        self.run_cli("fix", "slow-vpn", "--what", "x", "--kind", "default", "--date", "2026-01-06")
        self.assertIn("no baseline", self.run_cli("check", "--date", "2026-02-06"))

    def test_one_fix_at_a_time(self):
        self.weekly_report()
        self.run_cli("log", "Slow VPN")
        args = ("fix", "slow-vpn", "--what", "x", "--kind", "default")
        self.assertIn("Still testing", self.run_cli(*args, ok=False))
        self.run_cli(*args, "--also")

    def test_accepted_leaves_ranking_and_shows_in_export(self):
        self.weekly_report(fix=False)
        self.run_cli("close", "weekly-report", "--outcome", "kept", ok=False)
        self.run_cli("close", "weekly-report", "--outcome", "accepted", "--date", "2026-01-27")
        self.assertIn("No cuts", self.run_cli("rank", "--date", "2026-01-28"))
        out = self.run_cli("export", "--since", "2026-01-01", "--date", "2026-12-31")
        self.assertIn("| Weekly report | 4x | 160 min | accepted as is |", out)

    def test_bad_input_changes_nothing(self):
        self.run_cli("log", "Slow VPN")
        saved = self.ledger.read_text(encoding="utf-8")
        self.run_cli("log", "--id", "nope", ok=False)
        self.run_cli("log", "Slow VPN", "--minutes", "-3", ok=False)
        self.run_cli("clear", "nope", ok=False)
        self.assertEqual(saved, self.ledger.read_text(encoding="utf-8"))
        self.ledger.write_text(saved + "{broken\n", encoding="utf-8")
        self.assertIn("line 2 is damaged", self.run_cli("rank", ok=False))

    def test_undo(self):
        self.run_cli("log", "Résumé テスト")
        self.run_cli("log", "Slow VPN")
        self.run_cli("undo")
        self.assertEqual(len(self.ledger.read_text(encoding="utf-8").splitlines()), 1)

    def test_scan_reads_only_the_owner_and_logs_nothing(self):
        repo = self.dir / "repo"
        repo.mkdir()

        def git(*args, day="2026-01-01", who="me@example.com"):
            env = dict(os.environ, GIT_AUTHOR_DATE=f"{day}T12:00:00", GIT_COMMITTER_DATE=f"{day}T12:00:00",
                       GIT_AUTHOR_EMAIL=who, GIT_AUTHOR_NAME="x", GIT_COMMITTER_EMAIL=who, GIT_COMMITTER_NAME="x")
            subprocess.run(["git", "-C", str(repo), *args], env=env, check=True, capture_output=True)

        git("init")
        git("config", "user.email", "me@example.com")
        for n in range(1, 4):
            (repo / "config.yml").write_text(str(n))
            git("add", ".")
            git("commit", "-m", f"fix config for release {n}", day=f"2026-01-0{n}")
        for n in range(1, 4):
            git("commit", "--allow-empty", "-m", "colleague chore", day=f"2026-01-0{n}", who="them@example.com")
        out = self.run_cli("scan", str(repo), "--date", "2026-01-10")
        self.assertIn("3 of your commits", out)
        self.assertIn("3x, 2026-01-01 to 2026-01-03", out)
        self.assertIn("3x config.yml", out)
        self.assertNotIn("colleague", out)
        self.assertFalse(self.ledger.exists())


if __name__ == "__main__":
    unittest.main()
