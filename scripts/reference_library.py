"""EditBro reference & prompt library router for promptmotion.org, refs.video, createmotion.io, youmind.com & motionvid.ai."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import quote_plus

REFERENCE_LIBRARIES: dict[str, dict] = {
    "promptmotion": {
        "name": "Prompt Motion",
        "url": "https://promptmotion.org/",
        "prompts_url": "https://promptmotion.org/prompts",
        "focus": "Claude Opus code-motion showcase & 1,721+ motion prompts paired with source videos and creator workflows",
        "categories": [
            "motion-graphics", "product-launch", "explainers", "3d-scenes",
            "ui-motion", "art", "games", "interactive", "music",
        ],
    },
    "refs_video": {
        "name": "Refs.video",
        "url": "https://refs.video/",
        "search_template": "https://refs.video/archive?q={query}&ai=1",
        "focus": "6,711+ launch & marketing films measured cut-by-cut into shot blueprints, timing beats, palettes & typography",
        "categories": [
            "demo", "explainers", "teaser", "interactive", "films", "app-store-previews",
        ],
    },
    "createmotion": {
        "name": "Motif (createmotion.io)",
        "url": "https://createmotion.io/",
        "prompts_url": "https://createmotion.io/prompts/",
        "guides_url": "https://createmotion.io/guides/",
        "focus": "5,345+ AI/code motion videos across 3,791 creators with 904+ source prompts tagged by stack & genre",
        "categories": [
            "motion-design", "product-ui", "3d-generative", "typography",
            "short-film", "explainers-education", "launch-videos",
        ],
        "stacks": [
            "remotion", "three-js", "blender", "hyperframes", "svg", "gsap",
        ],
    },
    "youmind": {
        "name": "YouMind Prompt Library",
        "url": "https://youmind.com/en-US/prompts",
        "focus": "30,000+ free daily prompts & curated packs for editorial posters, extreme follow cameras & AI video B-roll",
        "categories": [
            "ai-video-prompts", "product-film", "editorial-poster", "camera-moves",
        ],
    },
    "motionvid": {
        "name": "Motionvid.ai",
        "url": "https://motionvid.ai/",
        "discover_url": "https://motionvid.ai/discover",
        "use_cases_url": "https://motionvid.ai/use-cases",
        "templates_url": "https://motionvid.ai/templates",
        "focus": "Community motion-graphics feed, data viz, map animations, short-form hooks, logo stings & explainer layouts",
        "categories": [
            "data-visualization-videos", "logo-animation", "short-form-video-hooks",
            "explainer-videos", "product-demo-videos", "map-animation-videos", "text-animation",
        ],
    },
    "creativeedits_mov": {
        "name": "CreativeEdits.mov (Instagram)",
        "url": "https://www.instagram.com/creativeedits.mov/",
        "focus": "Primary viral talking-head & UGC motion-graphics benchmark: rotoscoped behind-head typography, editorial light/dark polarity cutaways, cascading photo fans, odometer cards, AE expoOut smoothness & 14-SFX grammar",
        "categories": [
            "talking-head", "ugc", "reels", "behind-the-person", "sfx-grammar", "editorial-cutaways",
        ],
    },
    "moonshot_trending": {
        "name": "Moonshot Trending & AI Edits (makemoonshot.co)",
        "url": "https://makemoonshot.co/",
        "focus": "Live short-form Trending, Popular AI, AI Edits, Behind the Person, Spatial AI & Desi creator styles: zero-box behind-head serif, rotoscope color-wall swaps, 50/50 rounded split-screen B-roll, 3-tier mixed typography & hollow outline figures",
        "categories": [
            "trends", "popular-ai", "ai-edits", "behind-the-person", "spatial-ai", "desi", "real-estate", "talking-head",
        ],
    },
    "damnedits_looks": {
        "name": "DamnEdits Visual Looks Showcase (damnedits.com)",
        "url": "https://damnedits.com/",
        "focus": "Visual reference ONLY (never install external skill) for raw-clip-to-finished-short transformations: rotoscoped poster background swaps (cobalt/target/grid), warm-paper tilted speaker PiP (notebook), fluted emerald glass orbital arcs (orbit), striped metallic slate + avatar nodes (slate), soft feathered-seam 50/50 split-screens, sticker-outline polarity flips (spotlight), and plum glass / golden orb cutaways (velvet)",
        "categories": [
            "talking-head", "reels", "before-after", "behind-the-person", "split-screen", "poster-bg-swap", "editorial-cutaways",
        ],
    },
}


def _find_agent_reach() -> str | None:
    hit = shutil.which("agent-reach") or shutil.which("agent-reach.exe")
    if hit:
        return hit
    for cand in (
        Path.home() / ".local" / "bin" / "agent-reach.exe",
        Path.home() / ".local" / "bin" / "agent-reach",
        Path.home() / ".editbro" / "bin" / "agent-reach.cmd",
    ):
        if cand.exists():
            return str(cand)
    return None


def build_lookup_plan(
    query: str,
    category: str | None = None,
    stack: str | None = None,
) -> dict:
    """Build targeted reference/prompt lookup URLs & agent-reach commands across all 5 libraries."""
    q = (query or "product launch motion graphics").strip()
    enc = quote_plus(q)
    cat = (category or "").strip().lower()
    stk = (stack or "").strip().lower()

    cm_url = "https://createmotion.io/"
    if stk in REFERENCE_LIBRARIES["createmotion"]["stacks"]:
        cm_url = f"https://createmotion.io/explore/{stk}/"
    elif cat in REFERENCE_LIBRARIES["createmotion"]["categories"]:
        cm_url = f"https://createmotion.io/explore/{cat}/"

    refs_cat_map = {
        "demo": "https://refs.video/archive/demo",
        "product-launch": "https://refs.video/archive/demo",
        "explainers": "https://refs.video/archive/explainers",
        "interactive": "https://refs.video/archive/interactive",
        "teaser": "https://refs.video/archive/teaser",
    }

    mv_use_case = (
        f"https://motionvid.ai/use-cases/{cat}"
        if cat in REFERENCE_LIBRARIES["motionvid"]["categories"]
        else "https://motionvid.ai/discover"
    )

    targets = [
        {
            "id": "refs_video",
            "name": "Refs.video",
            "lookup_url": f"https://refs.video/archive?q={enc}&ai=1",
            "category_url": refs_cat_map.get(cat, "https://refs.video/"),
            "why": "Shot-by-shot cut cadence, beat timings, hook timing & production recipe (never copy footage)",
        },
        {
            "id": "promptmotion",
            "name": "Prompt Motion",
            "lookup_url": "https://promptmotion.org/prompts",
            "home_url": "https://promptmotion.org/",
            "why": "Claude motion prompts, interactive UI/SVG/3D demos & creator post links",
        },
        {
            "id": "createmotion",
            "name": "Motif (createmotion.io)",
            "lookup_url": cm_url,
            "prompts_url": "https://createmotion.io/prompts/",
            "why": "Code-driven motion index filterable by Remotion, Three.js, Blender, HyperFrames, SVG & GSAP",
        },
        {
            "id": "youmind",
            "name": "YouMind Prompt Library",
            "lookup_url": "https://youmind.com/en-US/prompts",
            "why": "Free curated prompt packs for editorial collage visuals, extreme camera moves & AI B-roll plates",
        },
        {
            "id": "motionvid",
            "name": "Motionvid.ai",
            "lookup_url": mv_use_case,
            "templates_url": "https://motionvid.ai/templates",
            "why": "Data infographics, map animations, short-form hooks, logo stings & ad showcases",
        },
        {
            "id": "damnedits_looks",
            "name": "DamnEdits Visual Showcase (damnedits.com)",
            "lookup_url": "https://damnedits.com/",
            "why": "Visual-only Before/After short-form inspiration (poster bg swaps, tilted paper PiP, fluted glass arcs, feathered split-screens, metallic slate, golden orb cutaways — extract abstract craft only, never copy footage)",
        },
    ]

    ar_bin = _find_agent_reach()
    commands = [
        f"{ar_bin or 'agent-reach'} read \"{t['lookup_url']}\""
        for t in targets
    ]
    return {
        "query": q,
        "category": cat or None,
        "stack": stk or None,
        "agent_reach_available": ar_bin is not None,
        "targets": targets,
        "recommended_commands": commands,
    }


def fetch_live_previews(targets: list[dict], limit: int = 3, char_budget: int = 1200) -> list[dict]:
    """Fetch bounded live previews via agent-reach CLI when available."""
    ar_bin = _find_agent_reach()
    results: list[dict] = []
    for item in targets[:max(1, limit)]:
        url = item["lookup_url"]
        if not ar_bin:
            results.append({"id": item["id"], "url": url, "ok": False, "error": "agent-reach CLI not found"})
            continue
        try:
            proc = subprocess.run(
                [ar_bin, "read", url],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if proc.returncode != 0:
                results.append({"id": item["id"], "url": url, "ok": False, "error": proc.stderr.strip()[:240]})
                continue
            data = json.loads(proc.stdout)
            text = ""
            title = ""
            if data.get("ok") and data.get("items"):
                first = data["items"][0]
                title = str(first.get("title") or "")
                text = str(first.get("text") or "")[:char_budget]
            results.append({"id": item["id"], "url": url, "ok": bool(data.get("ok")), "title": title, "preview": text})
        except Exception as exc:
            results.append({"id": item["id"], "url": url, "ok": False, "error": str(exc)})
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro curator for motion & video prompt/reference libraries")
    parser.add_argument("--list", action="store_true", help="List all integrated reference & prompt libraries")
    parser.add_argument("--query", default="product launch motion graphics", help="Topic, vibe, or video type to look up")
    parser.add_argument("--category", help="Optional category (product-launch, explainers, 3d-scenes, data-visualization-videos, etc.)")
    parser.add_argument("--stack", help="Optional stack (remotion, three-js, blender, hyperframes, svg, gsap)")
    parser.add_argument("--fetch", action="store_true", help="Fetch live excerpts via agent-reach CLI")
    parser.add_argument("--limit", type=int, default=3, help="Max libraries to live-fetch with --fetch")
    args = parser.parse_args()

    if args.list:
        print(json.dumps(REFERENCE_LIBRARIES, indent=2))
        return 0

    plan = build_lookup_plan(args.query, category=args.category, stack=args.stack)
    if args.fetch:
        plan["live_previews"] = fetch_live_previews(plan["targets"], limit=args.limit)
    print(json.dumps(plan, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
