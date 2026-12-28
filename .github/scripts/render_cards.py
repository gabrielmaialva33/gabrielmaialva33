#!/usr/bin/env python3
"""Render the profile header and activity cards into profile/.

The activity card's alt text in README.md is rewritten with the same numbers,
because screen readers cannot see inside an <img>.

Each card is written twice, one file per theme, and the README picks one with
<picture>. A prefers-color-scheme query inside the SVG would follow the OS
instead of the theme selected on GitHub.

Only the standard library is used. GITHUB_TOKEN needs read access to public data.
"""

from __future__ import annotations

import json
import os
import random
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "profile"
README = ROOT / "README.md"
LOGIN = os.environ.get("PROFILE_LOGIN", "gabrielmaialva33")
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

# "Maia's Universe" set in Rubik Wet Paint (SIL Open Font License) and converted to
# outlines, because an SVG inside <img> cannot load a web font.
TITLE = (Path(__file__).parent / "title.path").read_text(encoding="utf-8").strip()

RED, GREEN, OVERLAP, CAT = "#d9261c", "#6fd01f", "#e8591c", "#0c0b0b"

THEMES = {
    "dark": {
        "sticker": "#f1eeea", "edge": "#f1eeea", "blood": "#e5281d", "name": "#83dc33",
        "title": "#f1eeea", "text": "#b3aca7", "bar": "#e5281d", "flash": "#ff8a7d", "peak": "#83dc33",
        "axis": "#3d3836", "muted": "#9a928d",
    },
    "light": {
        "sticker": "#ffffff", "edge": "#cfc9c4", "blood": "#c21a12", "name": "#39730a",
        "title": "#1a1716", "text": "#4f4845", "bar": "#c9211a", "flash": "#7a0f0a", "peak": "#4c930f",
        "axis": "#d6d0cc", "muted": "#6b635f",
    },
}

QUERY = """
query($login: String!, $external: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
  search(query: $external, type: ISSUE) { issueCount }
}
"""


REPOSITORIES = """
query($login: String!, $cursor: String) {
  user(login: $login) {
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER, isFork: false,
                 privacy: PUBLIC, orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes { stargazerCount }
    }
  }
}
"""


def graphql(query: str, variables: dict) -> dict:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is required.")
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    # Never publish a card built from a partial answer.
    if payload.get("errors"):
        sys.exit(f"GitHub API error: {payload['errors']}")
    return payload["data"]


def count_stars() -> int:
    total, cursor = 0, None
    while True:
        data = graphql(REPOSITORIES, {"login": LOGIN, "cursor": cursor})
        page = data["user"]["repositories"]
        total += sum(repo["stargazerCount"] for repo in page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return total
        cursor = page["pageInfo"]["endCursor"]


def fetch() -> dict:
    data = graphql(QUERY, {
        "login": LOGIN,
        "external": f"author:{LOGIN} is:pr is:merged is:public -user:{LOGIN}",
    })
    calendar = data["user"]["contributionsCollection"]["contributionCalendar"]
    return {
        "total": calendar["totalContributions"],
        "weeks": [
            (
                date.fromisoformat(week["contributionDays"][0]["date"]),
                sum(day["contributionCount"] for day in week["contributionDays"]),
            )
            for week in calendar["weeks"]
        ],
        "stars": count_stars(),
        "external": data["search"]["issueCount"],
    }


def stipple(cx: int, cy: int, radius: int, side: int, count: int) -> str:
    """Printed grain that gets denser towards one side of a circle."""
    rng = random.Random(1313)  # Fixed seed: the same input always gives the same file.
    dots = []
    while len(dots) < count:
        x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
        if x * x + y * y < 0.95 and rng.random() < max(0.02, x * side) ** 1.8:
            dots.append(f"M{cx + x * radius:.0f} {cy + y * radius:.0f}h0")
    return "".join(dots)


def header(t: dict) -> str:
    circles = '<circle cx="380" cy="362" r="320"/><circle cx="612" cy="395" r="330"/>'
    # The head is a separate shape so it can tilt; it overlaps the body at the neck.
    body = (
        "M470 270L445 300C330 315 215 420 208 560C206 600 208 620 212 632C180 636 165 670 178 700"
        "C200 745 330 758 440 748L478 738C490 752 540 748 560 742C590 746 610 735 606 712"
        "C602 690 580 688 566 692C560 640 560 580 578 535C615 480 630 420 620 345L600 280Z"
    )
    head = (
        "M445 300C436 270 440 230 455 205C448 170 448 130 460 108C480 118 500 140 518 164"
        "C540 160 570 160 592 165C610 145 630 120 655 110C660 125 662 160 655 195"
        "C660 205 668 225 668 250C670 290 650 325 620 345C570 365 490 350 445 300Z"
    )
    bat = (
        "M0-6L5-14L8-5C22-20 44-20 60-8C46-8 40 0 38 10C30 2 22 4 16 12C12 6 6 8 0 18"
        "C-6 8-12 6-16 12C-22 4-30 2-38 10C-40 0-46-8-60-8C-44-20-22-20-8-5L-5-14Z"
    )
    # Position, scale and delay. Without animation the bats simply rest there.
    bats = "".join(
        f'<g transform="translate({x} {y}) scale({size})"><g class="fly" style="animation-delay:{delay}s">'
        f'<path class="flap" d="{bat}"/></g></g>'
        for x, y, size, delay in ((225, 215, 0.9, 0), (790, 190, 1.1, -5), (300, 130, 0.6, -9))
    )
    drops = "".join(
        f'<path class="drop" style="animation-delay:{delay}s" d="M{x} {y}q6 11 0 16q-6-5 0-16Z"/>'
        for x, y, delay in ((112, 252, 1.1), (228, 262, 0), (370, 262, 2.4), (512, 256, 3.6), (606, 256, 1.8))
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 404" role="img" aria-labelledby="t d">
<title id="t">Maia's Universe</title>
<desc id="d">Gabriel Maia, senior software developer. A sticker of a black cat with green eyes in front of a red and a green circle.</desc>
<style>
text{{font-family:{FONT}}}
.drop{{opacity:0}}
@media (prefers-reduced-motion:no-preference){{
.drop{{animation:drip 5s ease-in infinite}}
.sticker{{transform-origin:500px 400px;animation:sway 9s ease-in-out infinite}}
.body{{transform-origin:400px 750px;animation:breathe 4s ease-in-out infinite}}
.head{{transform-origin:545px 320px;animation:tilt 11s ease-in-out infinite}}
.eyes{{transform-origin:575px 254px;animation:blink 5.5s infinite}}
.pupils{{animation:look 11s ease-in-out infinite}}
.grain{{animation:grain .9s steps(1) infinite}}
.fly{{animation:fly 14s linear infinite}}
.flap{{animation:flap .38s ease-in-out infinite alternate}}
}}
@keyframes drip{{0%,30%{{transform:scaleY(.2);opacity:0}}45%{{transform:none;opacity:1}}55%{{transform:none;opacity:1}}85%{{opacity:1}}100%{{transform:translateY(32px);opacity:0}}}}
@keyframes sway{{0%,100%{{transform:rotate(-1.6deg)}}50%{{transform:rotate(1.6deg)}}}}
@keyframes breathe{{50%{{transform:scale(1.012,1.018)}}}}
@keyframes tilt{{0%,30%,100%{{transform:none}}38%,58%{{transform:rotate(-7deg)}}66%,84%{{transform:rotate(4deg)}}}}
@keyframes blink{{0%,92%,96%,100%{{transform:none}}94%,98%{{transform:scaleY(.06)}}}}
@keyframes look{{0%,30%,100%{{transform:none}}38%,58%{{transform:translateX(-10px)}}66%,84%{{transform:translateX(9px)}}}}
@keyframes grain{{25%{{transform:translate(4px,-3px)}}50%{{transform:translate(-3px,4px)}}75%{{transform:translate(3px,3px)}}}}
@keyframes fly{{0%{{transform:translate(-700px,140px)}}50%{{transform:translate(150px,-40px)}}100%{{transform:translate(1000px,60px)}}}}
@keyframes flap{{to{{transform:scaleY(.35)}}}}
</style>
<defs>
<clipPath id="red"><circle cx="380" cy="362" r="320"/></clipPath>
<clipPath id="both">{circles}</clipPath>
<path id="body" d="{body}"/><path id="head" d="{head}"/>
</defs>
<path d="{TITLE}" fill="{t["blood"]}"/>
<g class="drops" fill="{t["blood"]}">{drops}</g>
<text x="62" y="326" font-size="27" font-weight="700" fill="{t["name"]}">Gabriel Maia, senior software developer</text>
<text x="62" y="361" font-size="23" fill="{t["text"]}">Backends, MCP runtimes and tools for coding agents</text>
<g transform="translate(712 8) scale(.47)"><g class="sticker">
<g fill="{t["edge"]}" stroke="{t["edge"]}" stroke-width="66" stroke-linejoin="round">{circles}<use href="#body"/><use href="#head"/></g>
<g fill="{t["sticker"]}" stroke="{t["sticker"]}" stroke-width="60" stroke-linejoin="round">{circles}<use href="#body"/><use href="#head"/></g>
<circle cx="612" cy="395" r="330" fill="{GREEN}"/>
<path class="grain" d="{stipple(612, 395, 330, 1, 520)}" stroke="#17480a" stroke-width="6" stroke-linecap="round"/>
<circle cx="380" cy="362" r="320" fill="{RED}"/>
<circle cx="612" cy="395" r="330" fill="{OVERLAP}" clip-path="url(#red)"/>
<path class="grain" d="{stipple(380, 362, 320, -1, 420)}" stroke="#7d0d0a" stroke-width="5" stroke-linecap="round"/>
<g clip-path="url(#both)" fill="{CAT}">{bats}</g>
<use class="body" href="#body" fill="{CAT}"/>
<path d="M440 578C453 610 463 650 469 684H458C457 650 448 612 440 578Z" fill="{RED}"/>
<g class="head">
<path d="M650 296L716 292M650 306L714 326M646 316L700 348" stroke="{CAT}" stroke-width="3"/>
<use href="#head" fill="{CAT}"/>
<path d="M568 290H594L581 306Z" fill="{GREEN}"/>
<g class="eyes"><path d="M499 236C522 230 554 238 558 271C530 279 504 263 499 236ZM640 236C618 230 594 240 593 270C620 277 641 262 640 236Z" fill="#a5f03c"/><g class="pupils" fill="{CAT}"><ellipse cx="531" cy="253" rx="6" ry="16"/><ellipse cx="616" cy="253" rx="6" ry="16"/></g></g>
</g>
</g></g>
</svg>
'''


def describe(data: dict) -> str:
    highest = max(count for _, count in data["weeks"])
    return (
        f"{data['total']:,} contributions in the last year, {data['external']:,} pull requests merged "
        f"in other projects and {data['stars']:,} stars on my repositories. "
        f"Bars show contributions per week; the busiest week had {highest:,}."
    )


def activity(t: dict, data: dict) -> str:
    left, right, top, base = 10, 830, 150, 262
    weeks = data["weeks"]
    step = (right - left) / len(weeks)
    highest = max(count for _, count in weeks)
    peak = max(range(len(weeks)), key=lambda i: weeks[i][1])

    bars, months, previous = [], [], None
    for index, (start, count) in enumerate(weeks):
        x = left + index * step
        if count:
            width = step - 3
            height = max(2.0, (base - top) * count / highest)
            radius = min(3.0, height)
            color = t["peak"] if index == peak else t["bar"]
            bars.append(
                f'<path class="bar" style="animation-delay:{index * 0.03:.2f}s,{2 + index * 0.07:.2f}s" '
                f'd="M{x:.1f} {base}V{base - height + radius:.1f}q0 -{radius:.1f} {radius:.1f} -{radius:.1f}'
                f'h{width - 2 * radius:.1f}q{radius:.1f} 0 {radius:.1f} {radius:.1f}V{base}Z" color="{color}" fill="currentColor"/>'
            )
        # Label only the first week of a month, away from the right edge.
        if start.month != previous and start.day <= 7 and x < right - 36:
            months.append(f'<text x="{x:.1f}" y="288" font-size="19" fill="{t["muted"]}">{start:%b}</text>')
        previous = start.month

    peak_x = min(max(left + peak * step + step / 2, left + 100), right - 100)
    peak_label = (
        f'<text x="{peak_x:.1f}" y="{top - 12}" font-size="19" text-anchor="middle" fill="{t["text"]}">'
        f"Busiest week: {highest:,}</text>"
        if highest else ""
    )
    figures = "".join(
        f'<text x="{x}" y="46" font-size="44" font-weight="700" letter-spacing="-1" fill="{t["title"]}">{value:,}</text>'
        f'<text x="{x}" y="76" font-size="21" fill="{t["text"]}">{label}</text>'
        for x, value, label in (
            (left, data["total"], "contributions in a year"),
            (285, data["external"], "PRs merged in other projects"),
            (610, data["stars"], "stars on my repos"),
        )
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 312" role="img" aria-labelledby="t d">
<title id="t">GitHub activity of {LOGIN}</title>
<desc id="d">{describe(data)}</desc>
<style>
text{{font-family:{FONT}}}
@media (prefers-reduced-motion:no-preference){{
.bar{{transform-origin:0 {base}px;animation:grow .7s cubic-bezier(.2,.8,.2,1) backwards,wave 7s ease-in-out infinite}}
}}
@keyframes grow{{from{{transform:scaleY(0)}}}}
@keyframes wave{{0%,16%,100%{{fill:currentColor}}8%{{fill:{t["flash"]}}}}}
</style>
{figures}
{peak_label}
{"".join(bars)}
<path d="M{left} {base}.5H{right}" stroke="{t["axis"]}"/>
{"".join(months)}
</svg>
'''


def update_readme(data: dict) -> None:
    text = README.read_text(encoding="utf-8")
    text, count = re.subn(
        r'(<img src="\./profile/activity-light\.svg"[^>]*\balt=")[^"]*',
        lambda match: match[1] + describe(data),
        text,
    )
    if count != 1:
        sys.exit("README.md must embed the activity card exactly once.")
    README.write_text(text, encoding="utf-8")


def main() -> None:
    data = fetch()
    OUTPUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (OUTPUT / f"header-{name}.svg").write_text(header(theme), encoding="utf-8")
        (OUTPUT / f"activity-{name}.svg").write_text(activity(theme, data), encoding="utf-8")
    update_readme(data)
    print(f"Rendered cards: {data['total']} contributions, {data['external']} external PRs, {data['stars']} stars.")


if __name__ == "__main__":
    main()
