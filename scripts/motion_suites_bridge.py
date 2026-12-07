"""External MIT bridge for companion motion & video storytelling suites.

Bridges locally installed companion ecosystems without bundling noncommercial code:
  - nateherkai/herk-edit-kit (MIT)
  - mromidev/claude-animated-shorts (MIT)
  - Vincentwei1021/anything2explainer (PolyForm Noncommercial 1.0.0 — external runner only)
  - Vincentwei1021/video-talkcraft (PolyForm Noncommercial 1.0.0 — external runner only)
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from _common import (
    USER_HOME,
    find_animated_shorts_skill_dir,
    find_explainer_skill_dir,
    find_external_skill_dir,
    find_herk_kit_dir,
    find_talkcraft_skill_dir,
)

SUITES = {
    "herk-edit-kit": {
        "repo": "https://github.com/nateherkai/herk-edit-kit",
        "license": "MIT",
        "summary": "15 HyperFrames + GSAP editing skills, cut-mistakes/silences, 406 draft cards",
    },
    "claude-animated-shorts": {
        "repo": "https://github.com/mromidev/claude-animated-shorts",
        "license": "MIT",
        "summary": "Vertical 9:16 2D ink-outline cartoon characters in painted 3D Three.js + Remotion worlds",
    },
    "anything2explainer": {
        "repo": "https://github.com/Vincentwei1021/anything2explainer",
        "license": "PolyForm-Noncommercial-1.0.0",
        "summary": "Black-canvas dot/starfield Remotion science & tech explainers with chapter HUD",
    },
    "video-talkcraft": {
        "repo": "https://github.com/Vincentwei1021/video-talkcraft",
        "license": "PolyForm-Noncommercial-1.0.0",
        "summary": "Apple-paradigm voice-synced talking-head motion suite with 108 recipe cards",
    },
}

SUITE_KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("cartoon 3d", "bean head", "animated short", "bridge style", "story short", "ink outline"), "claude-animated-shorts"),
    (("black canvas explainer", "dot matrix", "science explainer", "anything2explainer", "rag explainer", "article to video"), "anything2explainer"),
    (("talkcraft", "108 cards", "focus dim", "apple paradigm", "koubo", "voice synced motion"), "video-talkcraft"),
    (("herk", "hyperframes showreel", "cut mistakes", "gsap card", "motion-showreel", "ais"), "herk-edit-kit"),
]


def status_report() -> dict[str, dict]:
    """Return installation status and discovered paths for all 4 companion suites."""
    herk_dir = find_herk_kit_dir()
    shorts_dir = find_animated_shorts_skill_dir()
    explainer_dir = find_explainer_skill_dir()
    talkcraft_dir = find_talkcraft_skill_dir()

    herk_skills = [
        name
        for name in (
            "cut-mistakes", "cut-silences", "edit-video", "gsap", "hyperframes",
            "hyperframes-cli", "hyperframes-registry", "hyperframes-video-beats",
            "make-a-video", "motion-showreel", "short-form-edit", "short-form-video",
            "style-library", "video-storytelling", "website-to-hyperframes",
        )
        if find_external_skill_dir(name) or (herk_dir and (herk_dir / ".claude" / "skills" / name / "SKILL.md").exists())
    ]

    paths = {
        "herk-edit-kit": herk_dir,
        "claude-animated-shorts": shorts_dir,
        "anything2explainer": explainer_dir,
        "video-talkcraft": talkcraft_dir,
    }
    report: dict[str, dict] = {}
    for key, meta in SUITES.items():
        p = paths[key]
        entry = {
            "installed": p is not None,
            "path": str(p) if p else None,
            "repo": meta["repo"],
            "license": meta["license"],
            "summary": meta["summary"],
        }
        if key == "herk-edit-kit":
            entry["installed_subskills"] = herk_skills
        report[key] = entry
    return report


def route_suite_from_prompt(prompt: str) -> dict:
    """Route a plain-language Hinglish/English prompt to the matching companion suite."""
    low = prompt.lower().strip()
    matches = []
    for keys, suite_id in SUITE_KEYWORDS:
        if any(k in low for k in keys) or suite_id in low:
            matches.append({"suite": suite_id, **SUITES[suite_id]})
    return {"prompt": prompt, "matches": matches, "installed_status": status_report()}


def list_demo_artifacts() -> dict[str, list[str]]:
    """Discover real demo renders/frames inside local companion vendor checkouts."""
    out: dict[str, list[str]] = {}
    vs = USER_HOME / "vendor_sources"
    herk_demos = [
        str(p)
        for p in sorted((vs / "herk-edit-kit" / "video-projects").glob("*/final.mp4"))
        if "aisoc" not in p.parent.name.lower()
    ]
    out["herk-edit-kit"] = herk_demos
    out["anything2explainer"] = [
        str(p) for p in sorted((vs / "anything2explainer" / "examples" / "rag" / "frames").glob("*.jpg"))[:12]
    ]
    out["claude-animated-shorts"] = [
        str(p) for p in sorted((vs / "claude-animated-shorts" / "references" / "sheets").glob("short*_sheet.jpg"))[:8]
    ]
    out["video-talkcraft"] = [
        str(p) for p in sorted((vs / "video-talkcraft" / "workbench" / "public" / "cardthumbs").glob("*"))[:12]
    ]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro bridge for companion video-skill suites")
    parser.add_argument("--status", action="store_true", help="Report installed suite status")
    parser.add_argument("--route", type=str, help="Route a natural-language prompt to suites")
    parser.add_argument("--demos", action="store_true", help="List real demo projects/frames in vendor_sources")
    args = parser.parse_args()

    if args.route:
        print(json.dumps(route_suite_from_prompt(args.route), indent=2))
        return 0
    if args.demos:
        print(json.dumps(list_demo_artifacts(), indent=2))
        return 0
    print(json.dumps(status_report(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
