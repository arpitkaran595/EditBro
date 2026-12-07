"""Universal cross-platform installer & updater for EditBro across coding agents."""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CREDITS, REPO_ROOT, USER_HOME, USER_STYLES_DIR, check_onboarding_state, get_version

AGENT_SKILL_DIRS = {
    "antigravity": Path.home() / ".gemini/config/skills/editbro",
    "claude_code": Path.home() / ".claude/skills/editbro",
    "codex": Path.home() / ".codex/skills/editbro",
    "cursor": Path.home() / ".cursor/skills/editbro",
    "windsurf": Path.home() / ".codeium/windsurf/skills/editbro",
    "agents_universal": Path.home() / ".agents/skills/editbro",
}

COPY_ITEMS = [
    "SKILL.md",
    "VERSION",
    "LICENSE",
    "CREDITS.md",
    "THIRD_PARTY_NOTICES.md",
    "LICENSES",
    "SECURITY.md",
    "DISCLAIMER.md",
    "README.md",
    "package.json",
    "contracts",
    "assets",
    "workflows",
    "modules",
    "styles",
    "scripts",
    "engines",
    "extensions",
]


def sync_skill_to_target(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for item in COPY_ITEMS:
        src = REPO_ROOT / item
        if not src.exists():
            continue
        dst = dest / item
        if src.is_dir():
            if dst.exists():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        else:
            shutil.copy2(src, dst)


def detect_existing_agents() -> list[str]:
    detected = []
    for name, skill_dir in AGENT_SKILL_DIRS.items():
        if skill_dir.parent.parent.exists():
            detected.append(name)
    return detected or ["agents_universal"]


def update_from_git() -> dict:
    if (REPO_ROOT / ".git").exists():
        proc = subprocess.run(["git", "-C", str(REPO_ROOT), "pull", "--ff-only"], capture_output=True, text=True)
        return {"git_pull_rc": proc.returncode, "stdout": proc.stdout.strip(), "stderr": proc.stderr.strip()}
    return {"git_pull_rc": None, "note": "Not a git checkout; install via `npx skills update editbro`."}


def main() -> int:
    parser = argparse.ArgumentParser(description="Install or update EditBro skill across agent directories")
    parser.add_argument("--clients", nargs="*", help="Specific agent keys or 'all' (default: detected)")
    parser.add_argument("--update", action="store_true", help="Pull latest changes first and refresh installed copies")
    args = parser.parse_args()

    USER_HOME.mkdir(parents=True, exist_ok=True)
    USER_STYLES_DIR.mkdir(parents=True, exist_ok=True)

    update_info = update_from_git() if args.update else None

    if args.clients and "all" in args.clients:
        targets = list(AGENT_SKILL_DIRS.keys())
    elif args.clients:
        targets = [c for c in args.clients if c in AGENT_SKILL_DIRS]
    else:
        targets = detect_existing_agents()

    installed: list[str] = []
    for t in targets:
        dest = AGENT_SKILL_DIRS[t]
        sync_skill_to_target(dest)
        installed.append(f"{t}: {dest}")

    onboard = check_onboarding_state()
    print(json.dumps({
        "name": f"EditBro v{get_version()} by {CREDITS['creator']['name']}",
        "co_creator": CREDITS["co_creator"]["name"],
        "custom_styles_preserved": str(USER_STYLES_DIR),
        "update": update_info,
        "installed": installed,
        "onboarding_state": onboard["state"],
        "suggested_prompts": onboard.get("suggested_prompts", []),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
