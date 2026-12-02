#!/usr/bin/env python3
"""Fail when the profile's PR tables drift from live GitHub state.

ReadMe.md carries two curated tables: ``--merged upstream`` and ``--status=open``.
A PR moves between them by hand, so both go stale: a merged contribution can be
closed-unmerged, and an "under review" row can merge or get closed. This script
reads every PR linked in those two sections and asserts the promised state, so
the nightly workflow notices before a reader does.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "ReadMe.md"

PR_URL_RE = re.compile(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/pull/(\d+)")

# README heading marker -> the state every PR in that section must be in.
SECTIONS: tuple[tuple[str, str], ...] = (
    ("merged upstream", "merged"),
    ("status=open", "open"),
)

PR = tuple[str, str, int]


def _resolve_token() -> str:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        return token.strip()
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def parse_tables(text: str) -> dict[str, list[PR]]:
    """Map each expected state to the PRs linked under that section's heading."""
    tables: dict[str, list[PR]] = {expect: [] for _, expect in SECTIONS}
    current: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current = next((expect for marker, expect in SECTIONS if marker in line), None)
            continue
        if current is None or not line.startswith("|"):
            continue
        for owner, repo, number in PR_URL_RE.findall(line):
            pr = (owner, repo, int(number))
            if pr not in tables[current]:
                tables[current].append(pr)
    return tables


def fetch_pr_state(token: str, pr: PR) -> str:
    """Return 'merged', 'open' or 'closed' for a PR."""
    owner, repo, number = pr
    request = urllib.request.Request(
        f"https://api.github.com/repos/{owner}/{repo}/pulls/{number}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "aniketchavan7-profile-check",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"HTTP {exc.code}") from exc
    if payload.get("merged_at"):
        return "merged"
    return str(payload.get("state", "unknown"))


def main() -> int:
    token = _resolve_token()
    tables = parse_tables(README_PATH.read_text(encoding="utf-8"))

    failures: list[str] = []
    checked = 0
    for expect in ("merged", "open"):
        prs = tables[expect]
        if not prs:
            print(
                f"FAIL: no PRs parsed from the '{expect}' table in ReadMe.md "
                "(heading renamed or table restructured?)",
                file=sys.stderr,
            )
            return 1
        for pr in prs:
            checked += 1
            label = f"{pr[0]}/{pr[1]}#{pr[2]}"
            try:
                actual = fetch_pr_state(token, pr)
            except Exception as exc:  # noqa: BLE001 - report and keep checking
                print(f"ERROR {label}: lookup failed ({exc})")
                failures.append(f"{label}: lookup failed ({exc})")
                continue
            if actual == expect:
                print(f"ok    {label} ({expect})")
            else:
                print(f"STALE {label}: table says {expect}, GitHub says {actual}")
                failures.append(f"{label}: table says {expect}, GitHub says {actual}")

    if failures:
        print(
            f"\n{len(failures)} stale PR table entr"
            f"{'y' if len(failures) == 1 else 'ies'} in ReadMe.md:",
            file=sys.stderr,
        )
        for failure in failures:
            print(f"  - {failure}", file=sys.stderr)
        return 1

    print(f"\nAll {checked} listed PRs still match their tables.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
