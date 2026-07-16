#!/usr/bin/env python3
"""
Task-aware git helper for SnowEngineer.

IMPORTANT: run this on YOUR OWN machine, not inside a Claude sandbox --
it needs your real GitHub credentials (SSH key or credential manager) to
push. Claude has no push access to your repo.

Usage
-----
One-time, first run against the fresh empty GitHub repo:

    python scripts/git_update.py --init "0.5: repo scaffold"

    This wipes any existing .git folder in the repo root (so a stale clone
    with old history doesn't linger), re-initializes a clean repo, points
    origin at github.com/ereshadul/SnowEngineer.git, then stages, commits,
    and pushes everything currently in the working tree as the first commit.

Every time after that, once you finish a roadmap task:

    python scripts/git_update.py "1.4: RBAC module"

    Stages all changes, commits with a consistent "SnowEngineer: <message>"
    format, and pushes. Prefix the message with the ROADMAP.md task ID
    (e.g. "1.4") so commit history stays mapped to the roadmap and to any
    GitHub Issues created by create_github_issues.py.

Other flags:

    --dry-run     Show exactly what would run, change nothing.
    --no-push     Commit locally only, skip the push (e.g. offline).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REMOTE_URL = "https://github.com/ereshadul/SnowEngineer.git"
BRANCH = "master"


def run(cmd, **kwargs):
    print(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=REPO_ROOT, check=True, **kwargs)


def git_init_fresh(dry_run: bool):
    git_dir = REPO_ROOT / ".git"
    if dry_run:
        if git_dir.exists():
            print(f"[dry-run] Would remove {git_dir}")
        print("[dry-run] Would run: git init")
        print(f"[dry-run] Would run: git branch -M {BRANCH}")
        print(f"[dry-run] Would run: git remote add origin {REMOTE_URL}")
        return
    if git_dir.exists():
        print(f"Removing existing {git_dir} ...")
        shutil.rmtree(git_dir)
    run(["git", "init"])
    run(["git", "branch", "-M", BRANCH])
    run(["git", "remote", "add", "origin", REMOTE_URL])


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "message",
        help="Commit message, prefixed with the ROADMAP.md task ID, e.g. '1.4: RBAC module'.",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Wipe and re-initialize git history before committing. One-time use.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Print what would happen, do nothing."
    )
    parser.add_argument(
        "--no-push", action="store_true", help="Commit locally but skip the push."
    )
    args = parser.parse_args()

    if args.init:
        git_init_fresh(args.dry_run)

    commit_message = f"SnowEngineer: {args.message}"

    if args.dry_run:
        print("[dry-run] Would run: git add -A")
        print(f"[dry-run] Would run: git commit -m {commit_message!r}")
        if not args.no_push:
            print(f"[dry-run] Would run: git push -u origin {BRANCH}")
        return

    run(["git", "add", "-A"])

    staged = subprocess.run(
        ["git", "diff", "--cached", "--quiet"], cwd=REPO_ROOT
    )
    if staged.returncode == 0:
        print("Nothing staged -- working tree matches the last commit. Nothing to do.")
        return

    run(["git", "commit", "-m", commit_message])

    if args.no_push:
        return

    try:
        run(["git", "push", "-u", "origin", BRANCH])
    except subprocess.CalledProcessError:
        print(
            "\nPush failed -- the commit is still saved locally. Common causes:\n"
            "  - not authenticated to GitHub yet on this machine\n"
            "  - origin history diverged (if you just ran --init against a repo\n"
            "    that already has commits on GitHub, try once with:\n"
            "    git push -u origin master --force)\n",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    main()
