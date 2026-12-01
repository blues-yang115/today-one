#!/usr/bin/env python3
"""把 site/ 的内容提交到 gh-pages 分支。

不修改 GitHub Pages 设置，也不强推。所有者确认打开 Pages 之前直接拒绝。
确认方式：传入 --approved，或环境变量 PAGES_APPROVED=true。
日常在确认之后运行。工作流 .github/workflows/update-pages.yml 使用同一道门。
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRANCH = "gh-pages"

GIT_ENV = {
    "GIT_AUTHOR_NAME": "today-one",
    "GIT_AUTHOR_EMAIL": "today-one@users.noreply.github.com",
    "GIT_COMMITTER_NAME": "today-one",
    "GIT_COMMITTER_EMAIL": "today-one@users.noreply.github.com",
}


class PagesNotApproved(SystemExit):
    def __init__(self):
        super().__init__(
            "所有者尚未确认打开 Pages。拒绝更新 gh-pages，也不修改 GitHub Pages 设置。"
        )


def _git(repo: Path, args: list[str], *, check: bool = True, input_text: str | None = None, extra_env: dict | None = None):
    env = os.environ.copy()
    env.update(GIT_ENV)
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=env,
        check=False,
        capture_output=True,
        text=True,
        input=input_text,
    )
    if check and completed.returncode != 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise SystemExit(detail or f"git {' '.join(args)} 失败")
    return completed


def _rev(repo: Path, ref: str) -> str | None:
    completed = _git(repo, ["rev-parse", "--verify", "--quiet", ref], check=False)
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip()
    return value or None


def _tree_from_site(repo: Path, site_dir: Path) -> str:
    files = [path for path in site_dir.rglob("*") if path.is_file()]
    if not files:
        raise SystemExit("site 目录是空的，没有可发布的页面")
    index_path = tempfile.mktemp(prefix="today-one-index-")
    env = {"GIT_INDEX_FILE": index_path}
    lines = []
    try:
        for path in sorted(files):
            blob = _git(repo, ["hash-object", "-w", str(path)]).stdout.strip()
            rel = path.relative_to(site_dir).as_posix()
            lines.append(f"100644 {blob}\t{rel}\n")
        _git(repo, ["update-index", "--index-info"], input_text="".join(lines), extra_env=env)
        return _git(repo, ["write-tree"], extra_env=env).stdout.strip()
    finally:
        if os.path.exists(index_path):
            os.remove(index_path)


def _fast_forward_to_remote(repo: Path, remote: str) -> None:
    fetched = _git(repo, ["fetch", remote, BRANCH], check=False)
    if fetched.returncode != 0:
        return
    remote_tip = _rev(repo, f"refs/remotes/{remote}/{BRANCH}")
    if remote_tip is None:
        return
    local_tip = _rev(repo, f"refs/heads/{BRANCH}")
    if local_tip is None:
        _git(repo, ["update-ref", f"refs/heads/{BRANCH}", remote_tip])
        return
    if local_tip == remote_tip:
        return
    base = _git(repo, ["merge-base", local_tip, remote_tip]).stdout.strip()
    if base != local_tip:
        raise SystemExit("gh-pages 远端和本地历史不一致，拒绝改写已推历史。")
    _git(repo, ["update-ref", f"refs/heads/{BRANCH}", remote_tip, local_tip])


def update_pages_branch(
    repo: Path,
    site_dir: Path,
    *,
    approved: bool,
    push: bool = False,
    remote: str = "origin",
    message: str = "更新今日一条页面",
) -> str:
    if not approved:
        raise PagesNotApproved()
    if not site_dir.is_dir():
        raise SystemExit("找不到 site 目录")
    if push:
        _fast_forward_to_remote(repo, remote)
    parent = _rev(repo, f"refs/heads/{BRANCH}")
    tree = _tree_from_site(repo, site_dir)
    if parent:
        parent_tree = _git(repo, ["rev-parse", f"{parent}^{{tree}}"]).stdout.strip()
        if parent_tree == tree:
            if push:
                _git(repo, ["push", remote, f"{BRANCH}:{BRANCH}"])
            return parent
    commit_args = ["commit-tree", tree, "-m", message]
    if parent:
        commit_args.extend(["-p", parent])
    commit = _git(repo, commit_args).stdout.strip()
    if parent:
        _git(repo, ["update-ref", f"refs/heads/{BRANCH}", commit, parent])
    else:
        _git(repo, ["update-ref", f"refs/heads/{BRANCH}", commit])
    if push:
        _git(repo, ["push", remote, f"{BRANCH}:{BRANCH}"])
    return commit


def _approved_from_env(flag: bool) -> bool:
    if flag:
        return True
    return os.environ.get("PAGES_APPROVED", "").strip().lower() == "true"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="把 site/ 提交到 gh-pages")
    parser.add_argument("--approved", action="store_true")
    parser.add_argument("--push", action="store_true")
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--site-dir", type=Path, default=ROOT / "site")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--message", default="更新今日一条页面")
    args = parser.parse_args(argv)
    try:
        commit = update_pages_branch(
            args.repo,
            args.site_dir,
            approved=_approved_from_env(args.approved),
            push=args.push,
            remote=args.remote,
            message=args.message,
        )
    except PagesNotApproved as exc:
        print(exc.code if isinstance(exc.code, str) else exc, file=sys.stderr)
        return 2
    print(commit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
