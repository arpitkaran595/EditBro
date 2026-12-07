"""EditBro unified bridge for gemini-mcp, craft-anything, line-art-animation, harness2, and FreeVideo."""

from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess

from _common import (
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

    return {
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


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro bridge for gemini-mcp, craft-anything, line-art, harness2, FreeVideo")
    parser.add_argument("--status", action="store_true", help="Print installation and hardware readiness status")
    args = parser.parse_args()
    print(json.dumps(status_report(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
