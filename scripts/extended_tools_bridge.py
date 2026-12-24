"""EditBro unified bridge for optional permissive & specialized companion tools and skills."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
from pathlib import Path

from _common import (
    find_companion_dir,
    find_craft_anything_dir,
    find_freevideo_dir,
    find_gemini_mcp_command,
    find_line_art_skill_dir,
)

TOOLS_META = {
    "gemini-mcp": {
        "repo": "https://github.com/RLabs-Inc/gemini-mcp",
        "license": "MIT",
        "summary": "Gemini MCP Server + gcli (deep research, image/Veo generation, structured output)",
    },
    "craft-anything": {
        "repo": "https://github.com/storytold/craft-anything",
        "license": "MIT OR Apache-2.0",
        "summary": "Clean-room Rust architecture analyzer & craft-anything agent workflow",
    },
    "line-art-animation": {
        "repo": "https://github.com/JDhruv14/line-art-animation",
        "license": "MIT",
        "summary": "Animated ink-on-paper SVG walkers, day/night cycles, and TypeScript motion primitives",
    },
    "harness2": {
        "repo": "https://github.com/google-research/harness2",
        "license": "Apache-2.0",
        "summary": "Google Research recursive Propose-Probe-Compose agent harnessing framework",
    },
    "FreeVideo": {
        "repo": "https://github.com/FlashML-org/FreeVideo",
        "license": "Apache-2.0",
        "summary": "Local MiniMax H3 video generation (requires >= 8 GB VRAM NVIDIA GPU or Apple Silicon)",
    },
    "huashu-motion": {
        "repo": "https://github.com/alchaincyf/huashu-motion",
        "license": "MIT",
        "skill_name": "huashu-motion",
        "subpath": "skills/huashu-motion",
        "summary": "Commercial launch film generator with GSAP timeline & click-on-frame interactive studio",
    },
    "rossark-motion-skill": {
        "repo": "https://github.com/rossark0/rossark-motion-skill",
        "license": "MIT",
        "skill_name": "rossark-motion-skill",
        "subpath": ".",
        "summary": "Calm, believable 60 fps SVG & React Native / SwiftUI animation principles and templates",
    },
    "reanimate": {
        "repo": "https://github.com/NiazMorshed2007/reanimate",
        "license": "MIT",
        "skill_name": "reanimate",
        "subpath": "skills/reanimate",
        "summary": "Frame-by-frame animation reverse engineering and motion-faithful pixel comparison",
    },
    "argo": {
        "repo": "https://github.com/shreyaskarnik/argo",
        "license": "MIT",
        "skill_name": "argo-guide",
        "subpath": "skills/argo-guide",
        "summary": "Turn Playwright demo scripts into narrated product demo MP4s with animated overlays",
    },
    "explainroo": {
        "repo": "https://github.com/vincentsch/explainroo",
        "license": "MIT",
        "skill_name": "explainroo",
        "subpath": "skills/explainroo",
        "summary": "Code-drawn canvas explainer video studio with local Kokoro TTS & Whisper word sync",
    },
    "video-director": {
        "repo": "https://github.com/win4r/video-director",
        "license": "MIT",
        "skill_name": "video-director",
        "subpath": "video-director",
        "summary": "Gated directing workflow, timeline validation & critic review rubric for coded videos",
    },
    "motion-design-skill": {
        "repo": "https://github.com/lottiefiles/motion-design-skill",
        "license": "MIT",
        "skill_name": "motion-design",
        "subpath": "skills/motion-design",
        "summary": "LottieFiles universal UI motion timing, easing, choreography & Disney principles",
    },
    "papercraft": {
        "repo": "https://github.com/xikhar/papercraft",
        "license": "MIT",
        "skill_name": "papercraft",
        "subpath": "skills/papercraft",
        "summary": "Handcrafted pop-up diorama & cardstock 3D/Canvas motion aesthetic",
    },
    "mg-styles-15": {
        "repo": "https://github.com/Vincentwei1021/mg-styles-15",
        "license": "MIT",
        "skill_name": None,
        "subpath": ".",
        "summary": "15 code-rendered motion design style prompts, harnesses & reference rubrics",
    },
    "earshot": {
        "repo": "https://github.com/Leonxlnx/earshot",
        "license": "MIT",
        "skill_name": "earshot",
        "subpath": "skills/earshot",
        "summary": "Zero-model code-rendered sound effects & real-sound synthesis + audio measurement CLI",
    },
    "humanizer": {
        "repo": "https://github.com/blader/humanizer",
        "license": "MIT",
        "skill_name": "humanizer",
        "subpath": ".",
        "summary": "Remove AI-generated writing tells from scripts, captions & launch copy",
    },
    "i-have-adhd": {
        "repo": "https://github.com/ayghri/i-have-adhd",
        "license": "MIT",
        "skill_name": "i-have-adhd",
        "subpath": "skills/i-have-adhd",
        "summary": "ADHD-friendly concise action-first formatting & clear state summaries",
    },
    "marketingskills": {
        "repo": "https://github.com/coreyhaines31/marketingskills",
        "license": "MIT",
        "skill_name": "marketing-ideas",
        "subpath": "skills",
        "summary": "53 agent marketing skills (launch, video, copywriting, CRO, SEO, social & growth)",
    },
    "gsap-skills": {
        "repo": "https://github.com/greensock/gsap-skills",
        "license": "MIT",
        "skill_name": "gsap-core",
        "subpath": "skills/gsap-core",
        "summary": "Official GSAP motion skills (core, timeline, scrolltrigger, react, performance)",
    },
    "emilkowalski-skills": {
        "repo": "https://github.com/emilkowalski/skills",
        "license": "MIT",
        "skill_name": "choreograph",
        "subpath": "skills/choreograph",
        "summary": "UI motion choreography, animation vocabulary, spring taste & review skills",
    },
    "hyperframes": {
        "repo": "https://github.com/heygen-com/hyperframes",
        "license": "Apache-2.0",
        "skill_name": "hyperframes",
        "subpath": "skills/hyperframes",
        "summary": "HTML-to-video HyperFrames skills (style-sampling, reverse-any-video, media-use)",
    },
    "davinci-resolve-skills": {
        "repo": "https://github.com/ChaiWithJai/davinci-resolve-claude-skills",
        "license": "MIT",
        "skill_name": "davinci-resolve-color-grade-webcam",
        "subpath": "skills/davinci-resolve-color-grade-webcam",
        "summary": "DaVinci Resolve color grading, audio cleanup, screen-recording cut & multi-platform export",
    },
    "vladmdgolam-agent-skills": {
        "repo": "https://github.com/vladmdgolam/agent-skills",
        "license": "MIT",
        "skill_name": "blender-mcp",
        "subpath": "skills/blender-mcp",
        "summary": "3D & shader skills (blender-mcp, cinema4d-mcp, threejs-perf-loading, fluid-interfaces)",
    },
    "atlas-agent-teams": {
        "repo": "https://github.com/monumentalsystems/atlas-agent-teams",
        "license": "MIT",
        "skill_name": "blender-3d-workflow",
        "subpath": "teams/3d-design/skills/blender",
        "summary": "Blender 3D pipeline workflow skill (modeling, rigging, shading & export)",
    },
    "ecc-motion": {
        "repo": "https://github.com/affaan-m/everything-claude-code",
        "license": "MIT",
        "skill_name": "blender-motion-state-inspection",
        "subpath": "skills/blender-motion-state-inspection",
        "summary": "Blender motion-state inspection, advanced motion patterns & video-editing skills",
    },
    "cut-video": {
        "repo": "https://github.com/louisedesadeleer/cut-video",
        "license": "MIT",
        "skill_name": "cut-video",
        "subpath": ".",
        "summary": "Tighten talking-head recordings cleanly by cutting silences, fillers & dead air",
    },
    "daymade-video-skills": {
        "repo": "https://github.com/daymade/claude-code-skills",
        "license": "MIT",
        "skill_name": "video-comparer",
        "subpath": "video-comparer",
        "summary": "Frame-by-frame video comparison QA (`video-comparer`) and reference downloaders",
    },
    "01coder-agent-skills": {
        "repo": "https://github.com/sugarforever/01coder-agent-skills",
        "license": "MIT",
        "skill_name": "subtitle-correction",
        "subpath": "skills/subtitle-correction",
        "summary": "Subtitle/caption proofreading (`subtitle-correction`), video planner & slides-video",
    },
    "alirezarezvani-video": {
        "repo": "https://github.com/alirezarezvani/claude-skills",
        "license": "MIT",
        "skill_name": "demo-video",
        "subpath": "engineering/demo-video/skills/demo-video",
        "summary": "Product demo video, animatic, beat-board & conform workflow skills",
    },
    "claude-code-video-toolkit": {
        "repo": "https://github.com/digitalsamba/claude-code-video-toolkit",
        "license": "MIT",
        "skill_name": "video-toolkit",
        "subpath": "skills/video-toolkit",
        "summary": "Modular agent video production skills (`video-toolkit`, `video-design`, `moviepy`)",
    },
    "motion-graphics-skills": {
        "repo": "https://github.com/charlie947/motion-graphics-skills",
        "license": "MIT",
        "skill_name": "apple-launch-film",
        "subpath": "skills/apple-launch-film",
        "summary": "15 launch-grade code-rendered motion skills (`apple-launch-film`, `title-sequence-3d`, `animated-chart`, `reference-to-motion`)",
    },
    "stageshow": {
        "repo": "https://github.com/benjitaylor/skills/tree/main/stageshow",
        "license": "MIT",
        "skill_name": "stageshow",
        "subpath": "stageshow",
        "summary": "Faux product UI & animated cursor walkthrough kit (phones, windows, bento, Dynamic Island & camera choreography)",
    },
    "agent-reach": {
        "repo": "https://github.com/Panniantong/agent-reach",
        "license": "MIT",
        "skill_name": "agent-reach",
        "subpath": "agent_reach/skill",
        "summary": "Zero-API-fee read-only web & social search/reader CLI (YouTube, X/Twitter, Reddit, GitHub, Bilibili, XiaoHongShu)",
    },
    "cinematic-skill": {
        "repo": "https://github.com/Moh4696/cinematic-skill",
        "license": "MIT",
        "skill_name": "cinematic-film",
        "subpath": "skills/cinematic-film",
        "summary": "Skia-in-Python narrated cinematic films & continuous-camera evidence-wall/blueprint/studio documentaries with word-synced hits",
    },
    "teardown": {
        "repo": "https://github.com/elvarofficial/teardown",
        "license": "MIT",
        "skill_name": "teardown",
        "subpath": ".",
        "summary": "Interactive 3D machine/mechanism cutaway simulators with live telemetry gauges, exploded views, 60fps capture & procedural score",
    },
    "cinetic": {
        "repo": "https://github.com/Leonxlnx/cinetic",
        "license": "MIT",
        "skill_name": "cinetic",
        "subpath": "skills/cinetic",
        "summary": "Frontier-lab Remotion 4 / React launch film director kit with carried transitions, 3D camera, product UI & frame measurement",
    },
    "huashu-art-motion": {
        "repo": "https://github.com/alchaincyf/huashu-art-motion",
        "license": "MIT",
        "skill_name": "huashu-art-motion",
        "subpath": ".",
        "summary": "Artistic editorial motion-graphics direction and stylized visual composition skill",
    },
    "motionmaxxing": {
        "repo": "https://github.com/Tejashmakwana/motionmaxxing",
        "license": "Apache-2.0",
        "skill_name": "motionmaxxing",
        "subpath": ".",
        "summary": "Seek-safe GSAP motion director trained on 53 frame-accurate pro recreations with scripted look.py & lint.mjs QA gates",
    },
    "anidoodle": {
        "repo": "https://github.com/alexgreensh/anidoodle",
        "license": "Apache-2.0",
        "skill_name": "anidoodle",
        "subpath": "skills/anidoodle",
        "summary": "Code-drawn 2D/3D stills, films, explainers and web animations in 32 visual styles with deterministic scores & narration",
    },
    "opencut": {
        "repo": "https://github.com/opencut-app/opencut",
        "license": "MIT",
        "skill_name": "opencut",
        "subpath": ".",
        "summary": "Open-source CapCut alternative web NLE (external desktop/web editor companion for manual timeline polish)",
    },
    "openmontage": {
        "repo": "https://github.com/openmontageinc/openmontage",
        "license": "AGPL-3.0",
        "skill_name": "openmontage-creative-director",
        "subpath": "skills/openmontage-creative-director",
        "summary": "External AGPL-3.0 agentic video production system (auto-detected only if installed separately by the user; zero files bundled in EditBro)",
    },
    "video-use": {
        "repo": "https://github.com/browser-use/video-use",
        "license": "MIT",
        "skill_name": "video-use",
        "subpath": ".",
        "summary": "Coding-agent video editing skill (browser-use/video-use, MIT) for programmatic clip editing & multi-step video workflows",
    },
    "OpenChatCut": {
        "repo": "https://github.com/0xsline/OpenChatCut",
        "license": "AGPL-3.0",
        "skill_name": "OpenChatCut",
        "subpath": ".",
        "summary": "External AGPL-3.0 local-first conversational AI NLE with multi-track timeline & MCP (not bundled in EditBro)",
    },
    "buttercut": {
        "repo": "https://github.com/barefootford/buttercut",
        "license": "PolyForm-Noncommercial-1.0.0 (+ Commercial Output)",
        "skill_name": "buttercut",
        "subpath": "skills",
        "summary": "External PolyForm Noncommercial FCPXML/Claude Code video editing companion (Copyright 2025 TubeSalt LLC; zero files bundled in EditBro)",
    },
    "Monet": {
        "repo": "https://github.com/Monet-AI-Editor/Monet",
        "license": "MIT",
        "skill_name": "Monet",
        "subpath": ".",
        "summary": "Terminal-native open-source AI desktop video editor with embedded PTY, editorctl CLI, MCP bridge & Monet Canvas",
    },
    "flow-mcp": {
        "repo": "https://github.com/GTAI-1/flow-mcp",
        "license": "ISC",
        "skill_name": None,
        "subpath": ".",
        "summary": "Google Flow MCP server (Veo/Imagen AI video & B-roll generation using your Google AI subscription credits via local Chrome CDP; 1-command setup via scripts/setup_flow_mcp.py)",
    },
    "elevenlabs-mcp": {
        "repo": "https://github.com/elevenlabs/elevenlabs-mcp",
        "license": "MIT",
        "skill_name": None,
        "subpath": ".",
        "summary": "Official ElevenLabs MCP server (free 10k chars/month studio voices & SFX; auto-falls back to EditBro free TTS when credits exhaust; 1-command setup via scripts/setup_elevenlabs_mcp.py)",
    },
    "stickman-video-director": {
        "repo": "https://github.com/doorlessai/stickman-video-director",
        "license": "MIT",
        "skill_name": "directing-stickman-videos",
        "subpath": "skills/directing-stickman-videos",
        "summary": "Turn any script into animated stickman videos for faceless YouTube, Shorts & TikTok (20+ styles with VO, captions & SFX)",
    },
    "explainer-video": {
        "repo": "https://github.com/doorlessai/explainer-video",
        "license": "MIT",
        "skill_name": "explainer-video",
        "subpath": "skills/explainer-video",
        "summary": "Recreate visual styles of 100+ viral YouTube 3D & animation channels (Vox, Kurzgesagt, Fern, 3Blue1Brown) in pure Three.js & Canvas code ($0 AI video cost)",
    },
    "motion-skills": {
        "repo": "https://github.com/iart-ai/motion-skills",
        "license": "MIT",
        "skill_name": "animated-infographic",
        "subpath": "skills",
        "summary": "56 open-source motion-graphics, data-viz, explainer, WebGL & Manim skills (19 installable packs by iart.ai)",
    },
    "animate": {
        "repo": "https://github.com/cth9191/animate",
        "license": "MIT",
        "skill_name": "animate",
        "subpath": ".",
        "summary": "Procedural single-file Canvas animation in any style (7 built-in styles or matched from references, beat-mapped music & real product screenshots)",
    },
}


def check_nvidia_vram_gb() -> float | None:
    """Return total GPU VRAM in GB via nvidia-smi if available."""
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if out:
            mb = max(float(line.strip()) for line in out.splitlines() if line.strip())
            return round(mb / 1024.0, 2)
    except Exception:
        pass
    return None


def status_report() -> dict[str, dict]:
    gemini_cmd = find_gemini_mcp_command()
    craft_dir = find_craft_anything_dir()
    line_dir = find_line_art_skill_dir()
    freevideo_dir = find_freevideo_dir()
    has_harness2 = importlib.util.find_spec("harness2") is not None
    vram_gb = check_nvidia_vram_gb()

    report: dict[str, dict] = {
        "gemini-mcp": {**TOOLS_META["gemini-mcp"], "installed": gemini_cmd is not None, "command": gemini_cmd},
        "craft-anything": {**TOOLS_META["craft-anything"], "installed": craft_dir is not None, "path": str(craft_dir) if craft_dir else None},
        "line-art-animation": {**TOOLS_META["line-art-animation"], "installed": line_dir is not None, "path": str(line_dir) if line_dir else None},
        "harness2": {**TOOLS_META["harness2"], "installed": has_harness2},
        "FreeVideo": {
            **TOOLS_META["FreeVideo"],
            "installed": freevideo_dir is not None,
            "path": str(freevideo_dir) if freevideo_dir else None,
            "gpu_vram_gb": vram_gb,
            "meets_min_8gb_vram": (vram_gb is not None and vram_gb >= 7.5),
        },
    }
    for key, meta in TOOLS_META.items():
        if key in report:
            continue
        p = find_companion_dir(key, meta.get("skill_name"), meta.get("subpath", "."))
        entry = {**meta, "installed": p is not None, "path": str(p) if p else None}
        if key == "earshot":
            entry["python_module_ready"] = importlib.util.find_spec("earshot") is not None
        elif key == "cinematic-skill":
            entry["python_module_ready"] = importlib.util.find_spec("skia") is not None
        elif key == "agent-reach":
            local_ar = Path.home() / ".local" / "bin" / ("agent-reach.exe" if os.name == "nt" else "agent-reach")
            entry["cli_ready"] = bool(shutil.which("agent-reach") or shutil.which("agent-reach.exe") or local_ar.exists())
        elif key == "flow-mcp":
            flow_dist = Path.home() / ".editbro" / "flow-mcp" / "dist" / "index.js"
            entry["installed"] = flow_dist.exists()
            entry["path"] = str(flow_dist.parent.parent) if flow_dist.exists() else None
            entry["setup_script"] = "scripts/setup_flow_mcp.py"
        elif key == "elevenlabs-mcp":
            el_venv = Path.home() / ".editbro" / "venvs" / "elevenlabs_mcp"
            entry["installed"] = bool(shutil.which("uvx") or shutil.which("uvx.exe") or el_venv.exists())
            entry["api_key_set"] = bool((os.environ.get("ELEVENLABS_API_KEY") or "").strip())
            entry["setup_script"] = "scripts/setup_elevenlabs_mcp.py"
        report[key] = entry
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro bridge for gemini-mcp, craft-anything, line-art, harness2, FreeVideo")
    parser.add_argument("--status", action="store_true", help="Print installation and hardware readiness status")
    args = parser.parse_args()
    print(json.dumps(status_report(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
