#!/usr/bin/env python3
"""Generate Tokyo-Night themed GitHub Stats & Top Languages SVGs from live GraphQL."""

from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import urllib.request
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Aniketchavan7")
ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      nodes {
        name
        isPrivate
        isArchived
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node { name color }
          }
        }
      }
    }
    allOwnedRepos: repositories(first: 100, ownerAffiliations: OWNER) {
      nodes { stargazerCount }
    }
    pullRequests(first: 1) { totalCount }
    mergedPRs: pullRequests(states: MERGED) { totalCount }
    issues(first: 1) { totalCount }
    repositoriesContributedTo(first: 1, contributionTypes: [COMMIT, ISSUE, PULL_REQUEST, REPOSITORY]) {
      totalCount
    }
    contributionsCollection {
      totalCommitContributions
      restrictedContributionsCount
      totalPullRequestReviewContributions
      contributionCalendar { totalContributions }
    }
  }
}
"""

ICONS = {
    "star": (
        "#e0af68",
        '<path d="M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.75.75 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z"/>',
    ),
    "commit": (
        "#9ece6a",
        '<path d="M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z"/>',
    ),
    "pr": (
        "#7dcfff",
        '<path d="M5 3.25a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0Zm6.25 7.5a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5ZM5 7.75a.75.75 0 1 1-1.5 0 .75.75 0 0 1 1.5 0Zm0 0v3.5a.75.75 0 0 1-1.5 0v-3.5a2.25 2.25 0 1 1 1.5 0Zm7.25.25a2.25 2.25 0 1 1-2.5 2.236V6.75a.75.75 0 0 0-.75-.75H7.81l1.22 1.22a.749.749 0 0 1-.326 1.275.749.749 0 0 1-.734-.215L5.47 5.78a.75.75 0 0 1 0-1.06l2.5-2.5a.751.751 0 0 1 1.042.018.751.751 0 0 1 .018 1.042L7.81 4.5H9a2.25 2.25 0 0 1 2.25 2.25v1.486A2.25 2.25 0 0 1 12.25 8Z"/>',
    ),
    "review": (
        "#bb9af7",
        '<path d="M8 2c1.981 0 3.671.992 4.933 2.078 1.27 1.091 2.187 2.345 2.637 3.023a1.62 1.62 0 0 1 0 1.798c-.45.678-1.367 1.932-2.637 3.023C11.67 13.008 9.981 14 8 14c-1.981 0-3.671-.992-4.933-2.078C1.797 10.83.88 9.576.43 8.898a1.62 1.62 0 0 1 0-1.798c.45-.677 1.367-1.931 2.637-3.022C4.33 2.992 6.019 2 8 2ZM1.679 7.932a.12.12 0 0 0 0 .136c.411.622 1.241 1.75 2.366 2.717C5.176 11.758 6.527 12.5 8 12.5c1.473 0 2.825-.742 3.955-1.715 1.124-.967 1.954-2.096 2.366-2.717a.12.12 0 0 0 0-.136c-.412-.621-1.242-1.75-2.366-2.717C10.824 4.242 9.473 3.5 8 3.5c-1.473 0-2.825.742-3.955 1.715-1.124.967-1.954 2.096-2.366 2.717ZM8 10a2 2 0 1 1-.001-3.999A2 2 0 0 1 8 10Z"/>',
    ),
    "issue": (
        "#ff9e64",
        '<path d="M8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3Z"/><path d="M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Z"/>',
    ),
    "repo": (
        "#7aa2f7",
        '<path d="M2 2.5A2.5 2.5 0 0 1 4.5 0h8.75a.75.75 0 0 1 .75.75v12.5a.75.75 0 0 1-.75.75h-2.5a.75.75 0 0 1 0-1.5h1.75v-2h-8a1 1 0 0 0-.714 1.7.75.75 0 1 1-1.072 1.05A2.495 2.495 0 0 1 2 11.5Zm10.5-1h-8a1 1 0 0 0-1 1v6.708A2.486 2.486 0 0 1 4.5 9h8ZM5 12.25a.25.25 0 0 1 .25-.25h3.5a.25.25 0 0 1 .25.25v3.25a.25.25 0 0 1-.4.2l-1.45-1.087a.249.249 0 0 0-.3 0L5.4 15.7a.25.25 0 0 1-.4-.2Z"/>',
    ),
}


def _resolve_token() -> str:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        return token.strip()
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def _post_graphql(token: str, query: str, variables: dict) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": f"{USERNAME}-stats-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def _fetch_all_time_history(token: str, created_year: int) -> tuple[int, int, dict[str, int]]:
    """Sum commits and collect multi-year daily calendar counts across all account years."""
    current_year = datetime.now(UTC).year
    spans = "\n".join(
        f'    y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z") '
        "{ totalCommitContributions restrictedContributionsCount "
        "contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } } }"
        for y in range(created_year, current_year + 1)
    )
    query = f"query($login: String!) {{\n  user(login: $login) {{\n{spans}\n  }}\n}}"
    data = _post_graphql(token, query, {"login": USERNAME})
    total_commits = 0
    total_contributions = 0
    day_counts: dict[str, int] = {}
    for y in range(created_year, current_year + 1):
        col = data.get(f"y{y}") or {}
        total_commits += int(col.get("totalCommitContributions", 0)) + int(
            col.get("restrictedContributionsCount", 0)
        )
        cal = col.get("contributionCalendar") or {}
        total_contributions += int(cal.get("totalContributions", 0))
        for week in cal.get("weeks", []):
            for day in week.get("contributionDays", []):
                ds = day["date"]
                day_counts[ds] = max(day_counts.get(ds, 0), int(day["contributionCount"]))
    return total_commits, total_contributions, day_counts


def _fetch_graphql(token: str) -> dict:
    user = _post_graphql(token, GRAPHQL_QUERY, {"login": USERNAME})
    created_year = int(str(user.get("createdAt", "2021"))[:4])
    commits, total_contribs, day_counts = _fetch_all_time_history(token, created_year)
    user["allTimeCommits"] = commits
    user["allTimeCalendarTotal"] = total_contribs
    user["calendarDayCounts"] = day_counts
    return user


def _exp_cdf(x: float) -> float:
    return 1.0 - (2.0 ** (-x))


def _activity_rank(commits: int, prs: int, issues: int, reviews: int) -> tuple[str, float]:
    """Engineering activity percentile across commits, PRs, issues, and reviews."""
    score = (
        2.0 * _exp_cdf(commits / 250.0)
        + 3.0 * _exp_cdf(prs / 50.0)
        + 1.0 * _exp_cdf(issues / 25.0)
        + 1.0 * _exp_cdf(reviews / 2.0)
    ) / 7.0
    percentile = max(0.1, (1.0 - score) * 100.0)
    thresholds = [
        (1.0, "S"),
        (12.5, "A+"),
        (25.0, "A"),
        (37.5, "A-"),
        (50.0, "B+"),
        (62.5, "B"),
        (75.0, "B-"),
        (87.5, "C+"),
        (100.0, "C"),
    ]
    grade = next(g for limit, g in thresholds if percentile <= limit)
    return grade, percentile


def _render_stats_svg(user: dict) -> str:
    contrib = user["contributionsCollection"]
    yearly_commits = int(contrib["totalCommitContributions"]) + int(
        contrib["restrictedContributionsCount"]
    )
    all_time_commits = max(int(user.get("allTimeCommits", 0)), yearly_commits)
    reviews = int(contrib["totalPullRequestReviewContributions"])
    total_prs = int(user["pullRequests"]["totalCount"])
    merged_prs = int(user["mergedPRs"]["totalCount"])
    merge_pct = (merged_prs / total_prs * 100.0) if total_prs else 0.0
    issues = int(user["issues"]["totalCount"])
    contributed_to = int(user["repositoriesContributedTo"]["totalCount"])
    stars = sum(int(r["stargazerCount"]) for r in user["allOwnedRepos"]["nodes"])

    grade, activity_pct = _activity_rank(all_time_commits, total_prs, issues, reviews)
    radius = 40.0
    circumference = 2.0 * 3.1415926535 * radius
    progress = max(0.05, min(0.995, (100.0 - activity_pct) / 100.0))
    dash_offset = circumference * (1.0 - progress)

    rows = [
        ("star", "Total Stars Earned", f"{stars:,}"),
        ("commit", "All-Time Commits", f"{all_time_commits:,}"),
        ("pr", "PRs Merged", f"{merged_prs:,} ({merge_pct:.1f}%)"),
        ("review", "PR Reviews", f"{reviews:,}"),
        ("issue", "Issues Opened", f"{issues:,}"),
        ("repo", "Contributed To", f"{contributed_to:,} repos"),
    ]

    row_svg = []
    for idx, (icon_key, label, val) in enumerate(rows):
        y = 66 + idx * 23
        color, path_markup = ICONS[icon_key]
        row_svg.append(
            f'  <g transform="translate(26, {y - 12})" fill="{color}">{path_markup}</g>\n'
            f'  <text x="50" y="{y}" class="label">{html.escape(label)}:</text>\n'
            f'  <text x="304" y="{y}" text-anchor="end" class="value">{html.escape(val)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="205" viewBox="0 0 495 205" role="img" aria-label="Aniket Chavan's GitHub Stats">
  <style>
    .title {{ font: 700 16px 'Segoe UI', Ubuntu, Sans-Serif; fill: #bb9af7; }}
    .label {{ font: 600 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c0caf5; }}
    .value {{ font: 700 13px 'JetBrains Mono', 'Fira Code', Consolas, monospace; fill: #7aa2f7; }}
    .grade {{ font: 800 26px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c0caf5; }}
    .sub {{ font: 600 10.5px 'JetBrains Mono', Consolas, monospace; fill: #7dcfff; }}
    .cap {{ font: 600 10px 'Segoe UI', Ubuntu, Sans-Serif; fill: #565f89; }}
  </style>
  <defs>
    <linearGradient id="borderGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="50%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7dcfff"/>
      <stop offset="100%" stop-color="#bb9af7"/>
    </linearGradient>
  </defs>

  <rect x="1" y="1" width="493" height="203" rx="10" fill="#1a1b26" stroke="url(#borderGrad)" stroke-width="1.5"/>
  <text x="25" y="34" class="title">{html.escape(USERNAME)}'s GitHub Stats</text>

{chr(10).join(row_svg)}

  <g transform="translate(407, 102)">
    <circle cx="0" cy="0" r="{radius:.0f}" fill="none" stroke="#292e42" stroke-width="7"/>
    <circle cx="0" cy="0" r="{radius:.0f}" fill="none" stroke="url(#ringGrad)" stroke-width="7"
            stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90)"/>
    <text x="0" y="9" text-anchor="middle" class="grade">{html.escape(grade)}</text>
  </g>
  <text x="407" y="164" text-anchor="middle" class="sub">Top {activity_pct:.1f}%</text>
  <text x="407" y="180" text-anchor="middle" class="cap">Engineering Activity</text>
</svg>
"""


def _render_top_langs_svg(user: dict) -> str:
    totals: dict[str, int] = defaultdict(int)
    colors: dict[str, str] = {}
    for repo in user["repositories"]["nodes"]:
        if repo["isPrivate"] or repo.get("isArchived"):
            continue
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            totals[name] += int(edge["size"])
            colors[name] = edge["node"]["color"] or "#7aa2f7"

    grand_total = sum(totals.values()) or 1
    top_langs = sorted(totals.items(), key=lambda kv: -kv[1])[:6]

    bar_width = 445.0
    x_cursor = 25.0
    bar_segments = []
    for name, size in top_langs:
        seg_w = (size / grand_total) * bar_width
        color = colors.get(name, "#7aa2f7")
        bar_segments.append(
            f'    <rect x="{x_cursor:.2f}" y="52" width="{max(seg_w, 2.0):.2f}" height="10" fill="{color}"/>'
        )
        x_cursor += seg_w
    remaining = 25.0 + bar_width - x_cursor
    if remaining > 0.5:
        bar_segments.append(
            f'    <rect x="{x_cursor:.2f}" y="52" width="{remaining:.2f}" height="10" fill="#565f89"/>'
        )

    items_svg = []
    for idx, (name, size) in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        x = 26 + col * 228
        y = 95 + row * 28
        pct = (size / grand_total) * 100.0
        color = colors.get(name, "#7aa2f7")
        items_svg.append(
            f'  <circle cx="{x + 5}" cy="{y - 4}" r="5" fill="{color}"/>\n'
            f'  <text x="{x + 17}" y="{y}" class="lang">{html.escape(name)} '
            f'<tspan class="pct">{pct:.1f}%</tspan></text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="175" viewBox="0 0 495 175" role="img" aria-label="Top Languages">
  <style>
    .title {{ font: 700 16px 'Segoe UI', Ubuntu, Sans-Serif; fill: #bb9af7; }}
    .lang {{ font: 600 12.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c0caf5; }}
    .pct {{ font: 600 12px 'JetBrains Mono', Consolas, monospace; fill: #7aa2f7; }}
  </style>
  <defs>
    <linearGradient id="langBorder" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="50%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <clipPath id="barClip">
      <rect x="25" y="52" width="445" height="10" rx="5"/>
    </clipPath>
  </defs>

  <rect x="1" y="1" width="493" height="173" rx="10" fill="#1a1b26" stroke="url(#langBorder)" stroke-width="1.5"/>
  <text x="25" y="34" class="title">Most Used Languages</text>

  <rect x="25" y="52" width="445" height="10" rx="5" fill="#292e42"/>
  <g clip-path="url(#barClip)">
{chr(10).join(bar_segments)}
  </g>

{chr(10).join(items_svg)}
</svg>
"""


def _format_day(day: date, include_year: bool = False) -> str:
    base = day.strftime("%b ") + str(day.day)
    return f"{base}, {day.year}" if include_year else base


def _format_streak_range(start_str: str | None, end_str: str | None, current_year: int) -> str:
    if not start_str or not end_str:
        return "No active days"
    start = date.fromisoformat(start_str)
    end = date.fromisoformat(end_str)
    include_year = start.year != end.year or end.year != current_year
    if start == end:
        return _format_day(start, include_year=end.year != current_year)
    return f"{_format_day(start, include_year=include_year)} - {_format_day(end, include_year=include_year)}"


def compute_streaks(
    day_counts: dict[str, int],
    today: date | None = None,
) -> dict[str, str | int | None]:
    """Compute current and longest UTC contribution streaks from daily calendar counts."""
    ref_today = today or datetime.now(UTC).date()
    today_iso = ref_today.isoformat()
    dates = sorted(ds for ds in day_counts if ds <= today_iso)

    best_len, best_start, best_end = 0, None, None
    run_len, run_start, run_end = 0, None, None
    prev_day: date | None = None
    for ds in dates:
        day = date.fromisoformat(ds)
        if day_counts.get(ds, 0) > 0:
            if prev_day is not None and (day - prev_day).days == 1 and run_len > 0:
                run_len += 1
                run_end = ds
            else:
                run_len = 1
                run_start = ds
                run_end = ds
            if run_len >= best_len:
                best_len, best_start, best_end = run_len, run_start, run_end
        else:
            run_len = 0
        prev_day = day

    # Allow yesterday to bridge an ongoing streak until UTC midnight passes.
    cursor = ref_today
    if day_counts.get(cursor.isoformat(), 0) == 0:
        cursor = ref_today - timedelta(days=1)

    curr_len, curr_start, curr_end = 0, None, None
    if day_counts.get(cursor.isoformat(), 0) > 0:
        curr_end = cursor.isoformat()
        while day_counts.get(cursor.isoformat(), 0) > 0:
            curr_start = cursor.isoformat()
            curr_len += 1
            cursor -= timedelta(days=1)

    return {
        "current_length": curr_len,
        "current_start": curr_start,
        "current_end": curr_end,
        "longest_length": best_len,
        "longest_start": best_start,
        "longest_end": best_end,
    }


def _render_streak_svg(user: dict, today: date | None = None) -> str:
    ref_today = today or datetime.now(UTC).date()
    day_counts: dict[str, int] = user.get("calendarDayCounts") or {}
    total_contribs = int(user.get("allTimeCalendarTotal", 0))
    created_raw = str(user.get("createdAt", "2021-01-01"))[:10]
    created_label = _format_day(date.fromisoformat(created_raw), include_year=True)
    streaks = compute_streaks(day_counts, today=ref_today)

    curr_len = int(streaks["current_length"] or 0)
    longest_len = int(streaks["longest_length"] or 0)
    curr_range = _format_streak_range(
        streaks["current_start"] if isinstance(streaks["current_start"], str) else None,
        streaks["current_end"] if isinstance(streaks["current_end"], str) else None,
        ref_today.year,
    )
    longest_range = _format_streak_range(
        streaks["longest_start"] if isinstance(streaks["longest_start"], str) else None,
        streaks["longest_end"] if isinstance(streaks["longest_end"], str) else None,
        ref_today.year,
    )

    radius = 38.0
    circumference = 2.0 * 3.1415926535 * radius
    ratio = (curr_len / longest_len) if longest_len > 0 else 0.0
    progress = max(0.08, min(1.0, ratio)) if curr_len > 0 else 0.0
    dash_offset = circumference * (1.0 - progress)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="495" height="205" viewBox="0 0 495 205" role="img" aria-label="{html.escape(USERNAME)}'s GitHub Streak">
  <style>
    .num {{ font: 800 26px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c0caf5; }}
    .curr-num {{ font: 800 28px 'Segoe UI', Ubuntu, Sans-Serif; fill: #c0caf5; }}
    .label {{ font: 600 13px 'Segoe UI', Ubuntu, Sans-Serif; fill: #7aa2f7; }}
    .curr-label {{ font: 700 13.5px 'Segoe UI', Ubuntu, Sans-Serif; fill: #7aa2f7; }}
    .dates {{ font: 600 11px 'JetBrains Mono', 'Fira Code', Consolas, monospace; fill: #565f89; }}
  </style>
  <defs>
    <linearGradient id="streakBorder" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7aa2f7"/>
      <stop offset="50%" stop-color="#bb9af7"/>
      <stop offset="100%" stop-color="#7dcfff"/>
    </linearGradient>
    <linearGradient id="streakRing" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#7dcfff"/>
      <stop offset="100%" stop-color="#bb9af7"/>
    </linearGradient>
  </defs>

  <rect x="1" y="1" width="493" height="203" rx="10" fill="#1a1b26" stroke="url(#streakBorder)" stroke-width="1.5"/>

  <line x1="165" y1="30" x2="165" y2="175" stroke="#292e42" stroke-width="1.5"/>
  <line x1="330" y1="30" x2="330" y2="175" stroke="#292e42" stroke-width="1.5"/>

  <text x="82.5" y="84" text-anchor="middle" class="num">{total_contribs:,}</text>
  <text x="82.5" y="116" text-anchor="middle" class="label">Total Contributions</text>
  <text x="82.5" y="142" text-anchor="middle" class="dates">{html.escape(created_label)} - Present</text>

  <g transform="translate(247.5, 82)">
    <circle cx="0" cy="0" r="{radius:.0f}" fill="none" stroke="#292e42" stroke-width="6.5"/>
    <circle cx="0" cy="0" r="{radius:.0f}" fill="none" stroke="url(#streakRing)" stroke-width="6.5"
            stroke-linecap="round" stroke-dasharray="{circumference:.2f}" stroke-dashoffset="{dash_offset:.2f}"
            transform="rotate(-90)"/>
    <g transform="translate(-12, -52)">
      <rect x="2" y="2" width="20" height="20" rx="10" fill="#1a1b26"/>
      <path d="M12.6 2.3c.3 2.4-.9 4.2-2.2 5.7-.9 1-1.3 2-1.1 3.1.2 1 .9 1.8 1.9 2.2-2-.1-3.8-1.6-4.1-3.8-.8.9-1.2 2.1-1.1 3.4.3 3.2 3 5.6 6.2 5.6 3.5 0 6.3-2.8 6.3-6.3 0-3.7-2.2-6.8-5.9-9.9Z" fill="#ff9e64"/>
    </g>
    <text x="0" y="10" text-anchor="middle" class="curr-num">{curr_len}</text>
  </g>
  <text x="247.5" y="146" text-anchor="middle" class="curr-label">Current Streak</text>
  <text x="247.5" y="168" text-anchor="middle" class="dates">{html.escape(curr_range)}</text>

  <text x="412.5" y="84" text-anchor="middle" class="num">{longest_len}</text>
  <text x="412.5" y="116" text-anchor="middle" class="label">Longest Streak</text>
  <text x="412.5" y="142" text-anchor="middle" class="dates">{html.escape(longest_range)}</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate GitHub stats, streak, and language SVGs.")
    parser.add_argument(
        "--streak-only",
        action="store_true",
        help="Regenerate only assets/streak.svg",
    )
    args = parser.parse_args()

    token = _resolve_token()
    user = _fetch_graphql(token)
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    (ASSETS_DIR / "streak.svg").write_text(_render_streak_svg(user), encoding="utf-8")
    if not args.streak_only:
        (ASSETS_DIR / "stats.svg").write_text(_render_stats_svg(user), encoding="utf-8")
        (ASSETS_DIR / "top-langs.svg").write_text(_render_top_langs_svg(user), encoding="utf-8")
    print("Generated assets SVGs")


if __name__ == "__main__":
    main()
