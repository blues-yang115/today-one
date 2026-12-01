#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import update_pages_branch  # noqa: E402


def git(repo, *args, check=True):
    env = os.environ.copy()
    env.update(update_pages_branch.GIT_ENV)
    completed = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    if check and completed.returncode != 0:
        raise AssertionError(completed.stderr or completed.stdout)
    return completed


class PagesBranchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="today-one-pages-"))
        git(self.tmp, "init", "-b", "main")
        (self.tmp / "README").write_text("base\n", encoding="utf-8")
        git(self.tmp, "add", "README")
        git(self.tmp, "commit", "-m", "init")
        self.site = self.tmp / "site"
        self.site.mkdir()
        (self.site / "index.html").write_text("<p>one</p>\n", encoding="utf-8")
        (self.site / ".nojekyll").write_text("", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_refuses_without_approval(self):
        with self.assertRaises(SystemExit) as caught:
            update_pages_branch.update_pages_branch(self.tmp, self.site, approved=False)
        self.assertIn("尚未确认", str(caught.exception))
        completed = git(self.tmp, "rev-parse", "--verify", "refs/heads/gh-pages", check=False)
        self.assertNotEqual(completed.returncode, 0)
        source = (ROOT / "scripts" / "update_pages_branch.py").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "update-pages.yml").read_text(encoding="utf-8")
        self.assertNotIn("--force", source)
        self.assertNotIn("--force", workflow)
        self.assertNotIn("push -f", source)
        self.assertNotIn("configure-pages", workflow)
        self.assertNotIn("deploy-pages", workflow)

    def test_commits_site_root_without_rewriting_history(self):
        first = update_pages_branch.update_pages_branch(
            self.tmp, self.site, approved=True, push=False, message="first"
        )
        listed = git(self.tmp, "ls-tree", "-r", "--name-only", "gh-pages").stdout.split()
        self.assertEqual(listed, [".nojekyll", "index.html"])
        self.assertEqual(git(self.tmp, "show", "gh-pages:index.html").stdout, "<p>one</p>\n")
        (self.site / "index.html").write_text("<p>two</p>\n", encoding="utf-8")
        (self.site / "cards").mkdir()
        (self.site / "cards" / "index.html").write_text("card\n", encoding="utf-8")
        second = update_pages_branch.update_pages_branch(
            self.tmp, self.site, approved=True, push=False, message="second"
        )
        self.assertNotEqual(first, second)
        self.assertEqual(git(self.tmp, "rev-parse", "gh-pages^").stdout.strip(), first)
        self.assertEqual(git(self.tmp, "rev-list", "--count", "gh-pages").stdout.strip(), "2")
        self.assertEqual(git(self.tmp, "show", "main:README").stdout, "base\n")

    def test_unchanged_tree_does_not_add_a_commit(self):
        first = update_pages_branch.update_pages_branch(self.tmp, self.site, approved=True, push=False)
        second = update_pages_branch.update_pages_branch(self.tmp, self.site, approved=True, push=False)
        self.assertEqual(first, second)
        self.assertEqual(git(self.tmp, "rev-list", "--count", "gh-pages").stdout.strip(), "1")


if __name__ == "__main__":
    unittest.main()
