"""Render the profile banner from real GitHub contribution data.

Run by .github/workflows/banner.yml every day. Writes assets/banner-dark.svg
and assets/banner-light.svg. The grid shows the last WEEKS weeks of the
user's actual contribution calendar; nothing is generated or filled in.

Data source: the GitHub GraphQL API (needs GITHUB_TOKEN), falling back to
the public contributions page.

Local run with a saved calendar:  python scripts/render_banner.py --data days.json
where days.json is a list of {"date": "YYYY-MM-DD", "level": 0-4}.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import urllib.request
from pathlib import Path

USER = "sathiyalabs"
WEEKS = 28
ROOT = Path(__file__).resolve().parent.parent

LEVELS = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionLevel } }
      }
    }
  }
}
"""


def fetch_graphql(token: str) -> tuple[list[dict], int]:
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [
        {"date": d["date"], "level": LEVELS[d["contributionLevel"]]}
        for w in cal["weeks"]
        for d in w["contributionDays"]
    ]
    return days, cal["totalContributions"]


def fetch_html() -> tuple[list[dict], int]:
    req = urllib.request.Request(
        f"https://github.com/users/{USER}/contributions",
        headers={"User-Agent": "profile-banner-renderer"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        page = resp.read().decode()
    days = []
    for tag in re.findall(r"<td[^>]*data-date=[^>]*>", page):
        date = re.search(r'data-date="([\d-]+)"', tag)
        level = re.search(r'data-level="(\d)"', tag)
        if date and level:
            days.append({"date": date.group(1), "level": int(level.group(1))})
    total = re.search(r"([\d,]+)\s+contributions?\s+in the last year", page)
    return days, int(total.group(1).replace(",", "")) if total else 0


def last_weeks(days: list[dict], weeks: int) -> list[list[int | None]]:
    """Columns of 7 days (Sunday first), ending with the week of the latest day."""
    by_date = {d["date"]: d["level"] for d in days}
    latest = max(dt.date.fromisoformat(d) for d in by_date)
    end_sunday = latest - dt.timedelta(days=(latest.weekday() + 1) % 7)
    start = end_sunday - dt.timedelta(weeks=weeks - 1)
    cols = []
    for w in range(weeks):
        col = []
        for i in range(7):
            day = start + dt.timedelta(weeks=w, days=i)
            col.append(by_date.get(day.isoformat()) if day <= latest else None)
        cols.append(col)
    return cols


THEMES = {
    "dark": dict(
        bg="#0d1117", bg2="#161b22", fg="#f0f6fc", mute="#8b949e", line="#30363d",
        accent="#e3b341", blue="#58a6ff",
        cells=["#21262d", "#0e4429", "#006d32", "#26a641", "#39d353"],
    ),
    "light": dict(
        bg="#ffffff", bg2="#f6f8fa", fg="#1f2328", mute="#59636e", line="#d1d9e0",
        accent="#9a6700", blue="#0969da",
        cells=["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
    ),
}

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def render(theme: str, cols: list[list[int | None]], total: int, updated: str) -> str:
    t = THEMES[theme]
    size, gap = 12, 3
    x0 = 1150 - len(cols) * (size + gap) + gap
    y0 = 70
    rects = []
    for c, col in enumerate(cols):
        for r, level in enumerate(col):
            if level is None:
                continue
            x, y = x0 + c * (size + gap), y0 + r * (size + gap)
            fade = ""
            if level:
                fade = (
                    f'<animate attributeName="opacity" from="0" to="1" dur="0.4s" '
                    f'begin="{c * 0.04:.2f}s" fill="freeze"/>'
                )
            rects.append(
                f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="2.5" '
                f'fill="{t["cells"][level]}" opacity="{0 if level else 1}">{fade}</rect>'
            )
    grid_bottom = y0 + 7 * (size + gap)
    caption = f"{total} contributions in the last year · live, updated {updated}"
    return f"""<svg width="1200" height="300" viewBox="0 0 1200 300" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="t d">
  <title id="t">Sathiya Narayanan L</title>
  <desc id="d">CS at SRMIST. Full-stack TypeScript and ML in Python. Now building StudySquad. {html.escape(caption)}.</desc>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{t['bg']}"/><stop offset="1" stop-color="{t['bg2']}"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="300" rx="12" fill="url(#bg)"/>
  <rect x="0.5" y="0.5" width="1199" height="299" rx="12" fill="none" stroke="{t['line']}"/>
  <rect x="0" y="40" width="5" height="220" rx="2" fill="{t['accent']}"/>
  <text x="60" y="122" font-family="Georgia, 'Times New Roman', serif" font-size="64" fill="{t['fg']}">Sathiya Narayanan L</text>
  <text x="62" y="166" font-family="{MONO}" font-size="19" letter-spacing="0.5" fill="{t['mute']}">CS @ SRMIST  ·  Full-stack TypeScript  ·  ML in Python</text>
  <line x1="62" y1="196" x2="680" y2="196" stroke="{t['line']}"/>
  <text x="62" y="238" font-family="{MONO}" font-size="19" fill="{t['fg']}"><tspan fill="{t['accent']}">$</tspan> now building <tspan fill="{t['blue']}">StudySquad</tspan><tspan fill="{t['mute']}"> · a 3D library for college students</tspan><tspan fill="{t['accent']}"> _<animate attributeName="fill-opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1.1s" repeatCount="indefinite"/></tspan></text>
  {''.join(rects)}
  <text x="1150" y="{grid_bottom + 22}" text-anchor="end" font-family="{MONO}" font-size="12.5" fill="{t['mute']}">{html.escape(caption)}</text>
</svg>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", help="JSON list of {date, level} to render instead of fetching")
    parser.add_argument("--total", type=int, default=None)
    args = parser.parse_args()

    if args.data:
        days = json.loads(Path(args.data).read_text())
        total = args.total if args.total is not None else 0
    elif os.environ.get("GITHUB_TOKEN"):
        try:
            days, total = fetch_graphql(os.environ["GITHUB_TOKEN"])
        except Exception as exc:  # noqa: BLE001 - fall back to the public page
            print(f"GraphQL failed ({exc}); using the public contributions page")
            days, total = fetch_html()
    else:
        days, total = fetch_html()

    if not days:
        raise SystemExit("No contribution data found; leaving the banner unchanged.")

    cols = last_weeks(days, WEEKS)
    updated = dt.date.fromisoformat(max(d["date"] for d in days)).strftime("%-d %b %Y")
    for theme in THEMES:
        out = ROOT / "assets" / f"banner-{theme}.svg"
        out.write_text(render(theme, cols, total, updated))
        print(f"wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
