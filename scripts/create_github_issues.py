#!/usr/bin/env python3
"""
Mirror ROADMAP.md tasks into GitHub Issues.

Run this on YOUR OWN machine -- it needs a GitHub personal access token with
`repo` scope (classic) or `Issues: write` (fine-grained), passed via the
GITHUB_TOKEN environment variable. Claude has no GitHub token in its sandbox
and cannot do this step for you.

Requires: pip install requests --break-system-packages

Usage
-----
    export GITHUB_TOKEN=ghp_xxx...
    python scripts/create_github_issues.py                    # create everything missing
    python scripts/create_github_issues.py --dry-run          # preview only
    python scripts/create_github_issues.py --phase 1          # only Phase 1 tasks
    python scripts/create_github_issues.py --repo owner/name  # override default repo

It reads ROADMAP.md, finds every checklist task line (`- [ ] **1.4** ...`),
and for each one not already present as an issue (matched by exact title),
creates a GitHub Issue titled "1.4: RBAC module ..." with the task text as
the body and its `area:*`/`stretch-goal` labels applied. Safe to re-run --
already-created issues (matched by title) are skipped.
"""
import argparse
import os
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ROADMAP_PATH = REPO_ROOT / "ROADMAP.md"
DEFAULT_REPO = "ereshadul/SnowEngineer"
API_ROOT = "https://api.github.com"

TASK_START = re.compile(r"^- \[([ xX])\] \*\*(\d+\.\d+)\*\*\s*(.*)$")
PHASE_HEADER = re.compile(r"^## (Phase \d+.*)$")
LABEL_TOKEN = re.compile(r"`(area:[a-zA-Z0-9_-]+|stretch-goal|phase:[a-zA-Z0-9_-]+)`")


def parse_roadmap(text):
    phase = None
    tasks = []
    current = None

    def flush():
        if current is not None:
            tasks.append(current)

    for raw_line in text.splitlines():
        line = raw_line.rstrip()

        ph = PHASE_HEADER.match(line)
        if ph:
            phase = ph.group(1).strip()
            continue

        ts = TASK_START.match(line)
        if ts:
            flush()
            checked, task_id, rest = ts.groups()
            labels = LABEL_TOKEN.findall(rest)
            title_text = LABEL_TOKEN.sub("", rest).strip()
            title_text = title_text.lstrip("-— ").strip()
            current = {
                "id": task_id,
                "phase": phase,
                "labels": labels,
                "first_line": title_text,
                "body_lines": [],
                "checked": checked.lower() == "x",
            }
            continue

        stripped = line.strip()
        if current is not None:
            if stripped.startswith("##") or stripped == "---":
                flush()
                current = None
                continue
            if stripped:
                current["body_lines"].append(stripped)

    flush()
    return tasks


def _full_text(task):
    parts = [task["first_line"]] + task["body_lines"]
    return " ".join(p for p in parts if p).strip()


def build_issue_payload(task):
    full_text = _full_text(task)
    if len(full_text) <= 120:
        short_title = full_text
    else:
        cut = full_text[:117].rsplit(" ", 1)[0].rstrip()
        short_title = cut + "..."
    title = "{}: {}".format(task["id"], short_title)

    body_parts = []
    if task["phase"]:
        body_parts.append("_{}_".format(task["phase"]))
    body_parts.append(full_text)
    body_parts.append("\n---\nSynced from `ROADMAP.md`, task `{}`.".format(task["id"]))
    body = "\n\n".join(body_parts)
    return {"title": title, "body": body, "labels": task["labels"]}


def github_request(method, url, token, **kwargs):
    import requests

    headers = {
        "Authorization": "Bearer {}".format(token),
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    return requests.request(method, url, headers=headers, timeout=30, **kwargs)


def ensure_labels_exist(repo, token, labels):
    for name in labels:
        resp = github_request(
            "POST", "{}/repos/{}/labels".format(API_ROOT, repo), token, json={"name": name}
        )
        if resp.status_code not in (201, 422):
            print("  warning: could not create label {!r}: {} {}".format(name, resp.status_code, resp.text))


def existing_issue_titles(repo, token):
    titles = set()
    page = 1
    while True:
        resp = github_request(
            "GET",
            "{}/repos/{}/issues".format(API_ROOT, repo),
            token,
            params={"state": "all", "per_page": 100, "page": page},
        )
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        for issue in batch:
            titles.add(issue["title"])
        page += 1
    return titles


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--repo", default=DEFAULT_REPO, help="owner/repo (default: {})".format(DEFAULT_REPO))
    parser.add_argument(
        "--phase", help="Only create issues for tasks whose ID starts with this phase number, e.g. '1'"
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without creating anything")
    args = parser.parse_args()

    token = os.environ.get("GITHUB_TOKEN")
    if not token and not args.dry_run:
        print(
            "GITHUB_TOKEN env var not set. Export a personal access token first, "
            "or pass --dry-run to preview without one.",
            file=sys.stderr,
        )
        sys.exit(1)

    if not ROADMAP_PATH.exists():
        print("Can't find {}".format(ROADMAP_PATH), file=sys.stderr)
        sys.exit(1)

    tasks = parse_roadmap(ROADMAP_PATH.read_text(encoding="utf-8"))
    if args.phase:
        tasks = [t for t in tasks if t["id"].split(".")[0] == args.phase]

    suffix = " (phase {} only)".format(args.phase) if args.phase else ""
    print("Parsed {} tasks from ROADMAP.md{}".format(len(tasks), suffix))

    all_labels = sorted(set(label for t in tasks for label in t["labels"]))

    if args.dry_run:
        for t in tasks:
            payload = build_issue_payload(t)
            print("\n[dry-run] Would create issue: {}".format(payload["title"]))
            print("           labels: {}".format(payload["labels"]))
        return

    existing = existing_issue_titles(args.repo, token)
    ensure_labels_exist(args.repo, token, all_labels)

    created, skipped = 0, 0
    for t in tasks:
        payload = build_issue_payload(t)
        if payload["title"] in existing:
            skipped += 1
            continue
        resp = github_request("POST", "{}/repos/{}/issues".format(API_ROOT, args.repo), token, json=payload)
        if resp.status_code == 201:
            print("Created: {}".format(payload["title"]))
            created += 1
        else:
            print("  failed ({}): {} -- {}".format(resp.status_code, payload["title"], resp.text))

    print("\nDone. Created {}, skipped {} already-existing.".format(created, skipped))


if __name__ == "__main__":
    main()
