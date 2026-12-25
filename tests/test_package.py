"""Checks that the skill's files agree with each other. No Claude runs, no network."""
import json
import re
import subprocess
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "papercuts.py"


def read(path):
    return path.read_text(encoding="utf-8")


class PackageTest(unittest.TestCase):
    def test_frontmatter(self):
        match = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", read(ROOT / "SKILL.md"))
        self.assertIsNotNone(match, "SKILL.md needs a name and a one-line description")
        self.assertEqual(match[1], "paper-cuts")
        self.assertLessEqual(len(match[2]), 1024)
        self.assertNotRegex(match[2], "[<>]")

    def test_local_links_exist(self):
        for doc in [ROOT / "README.md", ROOT / "SKILL.md", *(ROOT / "references").glob("*.md")]:
            for link in re.findall(r"\]\(([^)#]+)", read(doc)):
                if "://" not in link:
                    self.assertTrue((doc.parent / link).exists(), f"{doc.name}: {link}")

    def test_documented_commands_match_the_script(self):
        text = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True,
                              encoding="utf-8", check=True).stdout
        real = set(re.search(r"\{([a-z,]+)\}", text)[1].split(","))
        table = read(ROOT / "SKILL.md").split("| Command | Purpose |")[1].split("\n\n")[0]
        self.assertEqual(set(re.findall(r"^\| `([a-z]+)", table, re.M)), real)

    def test_documented_verdicts_and_kinds_match_the_script(self):
        code = read(SCRIPT)
        verdicts = read(ROOT / "SKILL.md").split("| Verdict |")[1].split("\n\n")[0]
        names = re.findall(r"^\| `([a-z ]+)`", verdicts, re.M)
        self.assertEqual(len(names), 6)
        for name in names:
            self.assertIn(f'"{name}"', code)
        kinds = re.findall(r"^\| `([a-z]+)`", read(ROOT / "references" / "fixes.md"), re.M)
        listed = re.search(r"^KINDS = (\[.+\])$", code, re.M)[1]
        self.assertEqual(kinds, json.loads(listed))

    @unittest.skipUnless((ROOT / "evals").is_dir(), "evals are not part of the installed skill")
    def test_eval_cases_are_complete(self):
        cases = [p for p in (ROOT / "evals").iterdir() if p.is_dir() and p.name != "results"]
        self.assertTrue(cases)
        for case in cases:
            with self.subTest(case=case.name):
                self.assertIn(f"\nname: {case.name}\n", read(case / "case.yaml"))
                self.assertEqual(read(case / "prompt.md").count("\n---\n"), 1)
                self.assertTrue((case / "place-files.sh").exists())
                graders = list((case / "graders").glob("*.md"))
                self.assertTrue(graders)
                for grader in graders:
                    self.assertTrue(read(grader).startswith("---\ntype: "), grader.name)
                for line in read(case / "files" / "ledger.jsonl").splitlines():
                    event = json.loads(line)
                    date.fromisoformat(event["date"])
                    self.assertIn(event["type"], {"hit", "clear", "fix", "close"})


if __name__ == "__main__":
    unittest.main()
