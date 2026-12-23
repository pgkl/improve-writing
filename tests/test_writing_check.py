"""Tests for writing_check.py. Each test makes a small git repository."""
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "scripts", "writing_check.py")
sys.path.insert(0, os.path.dirname(SCRIPT))

import writing_check  # noqa: E402

PLAIN = "The build passed.\n"
WORSE = "The build passed. The config wants a string.\n"


class WritingCheck(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(folder.name)
        self.git("init", "-q", "-b", "main")
        self.commit({"seed.py": "x = 1\n"})

    def git(self, *args):
        config = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        return subprocess.run(["git", *config, *args], check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, files):
        for path, text in files.items():
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "wb") as f:
                f.write(text if isinstance(text, bytes) else text.encode())
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "c")
        return self.git("rev-parse", "HEAD")

    def check(self, *args, actions="false"):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, GITHUB_ACTIONS=actions):
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = writing_check.main(list(args) or ["--base", "HEAD~1"])
        return code, out.getvalue(), err.getvalue()

    def test_worse_file_is_a_warning_and_not_a_failure(self):
        self.commit({"a.md": PLAIN})
        self.commit({"a.md": WORSE})
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("| a.md | 3 -> 8 | 0 | 1 | WORSE (thing-as-person went up) |", out)
        self.assertIn('L1 thing-as-person: "wants"', out)
        self.assertIn("::warning file=a.md::", out)

    def test_better_file_has_no_warning(self):
        self.commit({"a.md": WORSE})
        self.commit({"a.md": PLAIN})
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("BETTER", out)
        self.assertNotIn("::warning", out)

    def test_new_file_is_scored(self):
        self.commit({"a.md": WORSE})
        out = self.check()[1]
        self.assertIn("| a.md | 8 | - | 1 | new |", out)
        self.assertIn("thing-as-person", out)

    def test_new_findings_come_first(self):
        self.commit({"a.md": "The config wants a string.\n"})
        self.commit({"a.md": "The config wants a string.\n\nThe parser refuses a date.\n"})
        out = self.check()[1]
        self.assertLess(out.index('"refuses"'), out.index('"wants"'))

    def test_skipped_files(self):
        self.commit({p: WORSE for p in ("node_modules/a.md", "x/vendor/a.md", "dist/a.md", "build/a.md", "a.py",
                                        "CHANGELOG.md", "LICENSE.txt", "requirements-dev.txt")} | {"big.md": "word " * 220_000})
        self.assertIn("No prose file was added or changed.", self.check()[1])

    def test_deleted_and_moved_files_are_skipped(self):
        self.commit({"a.md": WORSE, "b.md": WORSE + "More text.\n"})
        os.remove("a.md")
        os.rename("b.md", "c.md")
        self.commit({})
        self.assertIn("No prose file was added or changed.", self.check()[1])

    def test_extra_globs_and_keep_terms_also_from_a_subfolder(self):
        self.commit({".improve-writing/files": "# comment\ncopy/**/*.yml\n",
                     ".improve-writing/keep-terms.txt": "crucial\n"})
        self.commit({"copy/a/b.yml": "This is a crucial test.\n", "other/b.yml": WORSE})
        os.chdir("copy")
        out = self.check()[1]
        self.assertIn("| copy/a/b.yml | 5 | - | 0 | new |", out)
        self.assertNotIn("other/b.yml", out)

    def test_later_commits_on_the_base_do_not_count(self):
        self.git("switch", "-q", "-c", "topic")
        self.commit({"topic.md": PLAIN})
        self.git("switch", "-q", "main")
        self.commit({"main.md": PLAIN})
        out = self.check("--base", "main", "--head", "topic")[1]
        self.assertIn("topic.md", out)
        self.assertNotIn("main.md", out)

    def test_text_that_is_not_utf8(self):
        self.commit({"a.md": b"\xff\xfe\x00"})
        code, out, _ = self.check()
        self.assertEqual(code, 0)
        self.assertIn("not checked", out)

    def test_text_cannot_act_as_a_workflow_command(self):
        self.commit({"a.md": PLAIN})
        self.commit({"a.md": WORSE})
        lines = self.check(actions="true")[1].splitlines()
        token = lines[0].removeprefix("::stop-commands::")
        self.assertRegex(token, r"^[0-9a-f]{32}$")
        self.assertLess(lines.index(f"::{token}::"), next(i for i, x in enumerate(lines) if x.startswith("::warning")))

    def test_out_file_has_the_summary(self):
        self.commit({"a.md": WORSE})
        out = self.check("--base", "HEAD~1", "--out", "summary.out")[1]
        with open("summary.out", encoding="utf-8") as f:
            self.assertEqual(f.read(), out)

    def test_unknown_commit_exits_2(self):
        code, _, err = self.check("--base", "nope")
        self.assertEqual(code, 2)
        self.assertIn("the check itself failed", err)

    def test_command_works_through_a_link(self):
        os.symlink(SCRIPT, "writing-check")
        r = subprocess.run([sys.executable, "./writing-check", "--base", "HEAD"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("No prose file", r.stdout)


if __name__ == "__main__":
    unittest.main()
