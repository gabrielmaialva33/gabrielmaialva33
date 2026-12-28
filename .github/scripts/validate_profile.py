#!/usr/bin/env python3
"""Repository-local checks for the GitHub profile and its automation."""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
WORKFLOWS = ROOT / ".github" / "workflows"
EXPECTED_TELEGRAM_URL = "https://t.me/sr_mrootx"
EXPECTED_3D_ASSETS = {"profile-night-rainbow.svg"}
EXPECTED_CARDS = {
    f"{card}-{theme}.svg" for card in ("header", "activity") for theme in ("dark", "light")
}
SHA_PATTERN = re.compile(r"[0-9a-f]{40}")

errors: list[str] = []


def report(message: str) -> None:
    errors.append(message)


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        report(f"Unable to read {path.relative_to(ROOT)}: {exc}")
        return ""


readme = read_text(README)

if readme.count("<!--START_SECTION:waka-->") != 1:
    report("README.md must contain exactly one WakaTime start marker.")
if readme.count("<!--END_SECTION:waka-->") != 1:
    report("README.md must contain exactly one WakaTime end marker.")

if len(readme.splitlines()) > 250:
    report("README.md exceeded the 250-line maintainability budget.")

image_sources = re.findall(r'<img\b[^>]*\bsrc=["\']([^"\']+)', readme, re.IGNORECASE)
image_sources.extend(re.findall(r'<source\b[^>]*\bsrcset=["\']([^"\']+)', readme, re.IGNORECASE))
image_sources.extend(re.findall(r"!\[[^\]]*\]\(([^)\s]+)", readme))

if len(image_sources) > 25:
    report(f"README.md contains {len(image_sources)} images; the limit is 25.")

for source in image_sources:
    if not source.startswith(("./", "../")):
        continue

    clean_source = source.split("#", 1)[0].split("?", 1)[0]
    target = (ROOT / clean_source).resolve()

    try:
        target.relative_to(ROOT.resolve())
    except ValueError:
        report(f"Local image escapes the repository: {source}")
        continue

    if not target.is_file():
        report(f"Local image does not exist: {source}")

telegram_urls = set(re.findall(r"https://t\.me/[^\s\"'<>)]+", readme))
if telegram_urls != {EXPECTED_TELEGRAM_URL}:
    report(
        "Telegram links must be consistent. "
        f"Expected only {EXPECTED_TELEGRAM_URL}, found {sorted(telegram_urls)}."
    )

for forbidden in (
    "AI Code Time",
    "AI Coding This Week",
    "Estimated AI Cost",
    "Input Tokens",
    "AI-written",
    "sr__mrootx",
    "https://t.me/mrootx",
):
    if forbidden in readme:
        report(f"README.md contains forbidden or stale content: {forbidden!r}.")

profile_assets_dir = ROOT / "profile-3d-contrib"
actual_3d_assets = {path.name for path in profile_assets_dir.glob("*.svg")}
if actual_3d_assets != EXPECTED_3D_ASSETS:
    report(
        "Only the published 3D calendar should be tracked. "
        f"Expected {sorted(EXPECTED_3D_ASSETS)}, found {sorted(actual_3d_assets)}."
    )

actual_cards = {path.name for path in (ROOT / "profile").glob("*.svg")}
if actual_cards != EXPECTED_CARDS:
    report(f"profile/ must hold {sorted(EXPECTED_CARDS)}, found {sorted(actual_cards)}.")
for name in sorted(EXPECTED_CARDS & actual_cards):
    try:
        ElementTree.parse(ROOT / "profile" / name)
    except ElementTree.ParseError as exc:
        report(f"profile/{name} is not valid XML: {exc}")
for card in ("header", "activity"):
    pair = (
        r'<picture>\s*<source media="\(prefers-color-scheme: dark\)" srcset="\./profile/'
        + card + r'-dark\.svg" />\s*<img src="\./profile/' + card + r'-light\.svg"[^>]*\balt="[^"]+'
    )
    if len(re.findall(pair, readme)) != 1:
        report(f"README.md must embed the {card} card once, dark in <source> and light in <img>.")

if (ROOT / "assets").exists():
    report("The unused assets/ directory should not be tracked.")

workflow_files = sorted(WORKFLOWS.glob("*.yml")) + sorted(WORKFLOWS.glob("*.yaml"))
if not workflow_files:
    report("No GitHub Actions workflows were found.")

uses_pattern = re.compile(r"^\s*-?\s*uses:\s*([^\s#]+)", re.MULTILINE)
for workflow in workflow_files:
    content = read_text(workflow)
    for match in uses_pattern.finditer(content):
        action = match.group(1)
        if action.startswith(("./", "docker://")):
            continue
        if "@" not in action:
            report(f"{workflow.name}: action has no revision: {action}")
            continue
        reference = action.rsplit("@", 1)[1]
        if not SHA_PATTERN.fullmatch(reference):
            report(f"{workflow.name}: action is not pinned to a full commit SHA: {action}")

profile_workflow = read_text(WORKFLOWS / "profile-3d.yml")
snake_workflow = read_text(WORKFLOWS / "snake.yml")
stats_workflow = read_text(WORKFLOWS / "update-stats.yml")
cards_workflow = read_text(WORKFLOWS / "cards.yml")

for name, content in (
    ("profile-3d.yml", profile_workflow),
    ("snake.yml", snake_workflow),
    ("cards.yml", cards_workflow),
):
    if "secrets.GH_TOKEN" in content:
        report(f"{name} must use the workflow-scoped GitHub token, not the personal token.")

if "GITHUB_TOKEN: ${{ github.token }}" not in cards_workflow:
    report("cards.yml must pass the workflow-scoped token to the renderer.")

for required_setting in (
    'PUSH_TOKEN: ${{ github.token }}',
    'SHOW_AI_CODE_TIME: "False"',
    'SHOW_AI_CODING: "False"',
    'SHOW_LINES_OF_CODE: "False"',
    'SHOW_EDITORS: "False"',
):
    if required_setting not in stats_workflow:
        report(f"update-stats.yml is missing required hardening setting: {required_setting}")

if errors:
    print("Profile validation failed:", file=sys.stderr)
    for error in errors:
        print(f"  - {error}", file=sys.stderr)
    raise SystemExit(1)

print(
    "Profile validation passed: "
    f"{len(readme.splitlines())} README lines, "
    f"{len(image_sources)} images, "
    f"{len(workflow_files)} workflows."
)
