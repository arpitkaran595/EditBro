"""EditBro 1-command setup & status helper for Google Flow MCP (GTAI-1/flow-mcp, ISC License).

Installs GTAI-1/flow-mcp cleanly into ~/.editbro/flow-mcp (outside OneDrive/Desktop),
builds dist/index.js, and optionally registers it globally in Antigravity's
~/.gemini/antigravity/mcp_config.json so it works across every chat and project.

Note: Users must run the one-time interactive `npm run login` in Chrome to sign into
their own Google account. EditBro never automates login or stores Google credentials.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

FLOW_REPO = "https://github.com/GTAI-1/flow-mcp.git"
FLOW_DIR = Path.home() / ".editbro" / "flow-mcp"
ANTIGRAVITY_MCP_CONFIG = Path.home() / ".gemini" / "antigravity" / "mcp_config.json"


def _npm_bin() -> str:
    if os.name == "nt":
        return shutil.which("npm.cmd") or shutil.which("npm") or "npm.cmd"
    return shutil.which("npm") or "npm"


def _node_bin() -> str:
    found = shutil.which("node.exe" if os.name == "nt" else "node") or shutil.which("node")
    if found:
        return str(Path(found).resolve())
    return "node"


def _dist_entry() -> Path:
    return FLOW_DIR / "dist" / "index.js"


def is_registered_in_antigravity() -> bool:
    if not ANTIGRAVITY_MCP_CONFIG.exists():
        return False
    try:
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
        return "flow" in (data.get("mcpServers") or {})
    except Exception:
        return False


def status_dict() -> dict:
    dist = _dist_entry()
    node = _node_bin()
    npm = _npm_bin()
    login_cmd = (
        f'cd "{FLOW_DIR}"; {Path(npm).name} run login'
        if os.name == "nt"
        else f'cd "{FLOW_DIR}" && npm run login'
    )
    return {
        "repo": "https://github.com/GTAI-1/flow-mcp",
        "license": "ISC",
        "install_dir": str(FLOW_DIR),
        "installed": dist.exists(),
        "dist_entry": str(dist) if dist.exists() else None,
        "node_path": node,
        "antigravity_config": str(ANTIGRAVITY_MCP_CONFIG),
        "antigravity_registered": is_registered_in_antigravity(),
        "one_time_login_command": login_cmd,
        "claude_code_register_command": f'claude mcp add --scope user flow -- "{node}" "{dist}"',
    }


def install_flow_mcp() -> Path:
    FLOW_DIR.parent.mkdir(parents=True, exist_ok=True)
    if (FLOW_DIR / ".git").exists():
        subprocess.run(["git", "-C", str(FLOW_DIR), "pull", "--ff-only"], check=False)
    else:
        subprocess.run(["git", "clone", "--depth", "1", FLOW_REPO, str(FLOW_DIR)], check=True)

    npm = _npm_bin()
    subprocess.run([npm, "install"], cwd=str(FLOW_DIR), check=True)
    subprocess.run([npm, "run", "build"], cwd=str(FLOW_DIR), check=True)

    dist = _dist_entry()
    if not dist.exists():
        raise FileNotFoundError(f"flow-mcp build succeeded but {dist} was not created.")
    return dist


def register_antigravity(dist: Path) -> Path:
    ANTIGRAVITY_MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    if ANTIGRAVITY_MCP_CONFIG.exists():
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
    else:
        data = {}

    servers = data.setdefault("mcpServers", {})
    servers["flow"] = {
        "command": _node_bin(),
        "args": [str(dist)],
    }
    ANTIGRAVITY_MCP_CONFIG.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return ANTIGRAVITY_MCP_CONFIG


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install and register GTAI-1/flow-mcp (Google Flow MCP) for EditBro."
    )
    parser.add_argument("--check", action="store_true", help="Print JSON status and exit")
    parser.add_argument("--install", action="store_true", help="Clone, npm install, and build flow-mcp")
    parser.add_argument(
        "--register-antigravity",
        action="store_true",
        help="Register flow MCP globally in ~/.gemini/antigravity/mcp_config.json",
    )
    args = parser.parse_args()

    if args.check:
        print(json.dumps(status_dict(), indent=2))
        return 0

    do_install = args.install or (not args.install and not args.register_antigravity)
    do_register = args.register_antigravity or (not args.install and not args.register_antigravity)

    dist = _dist_entry()
    if do_install:
        dist = install_flow_mcp()
    elif not dist.exists():
        print(f"ERROR: {dist} not found. Run with --install first.", file=sys.stderr)
        return 1

    if do_register:
        register_antigravity(dist)

    info = status_dict()
    print(json.dumps(info, indent=2))
    print("\nNext step (one-time manual Google sign-in in Chrome):")
    print(f"  {info['one_time_login_command']}")
    print("Then restart/reload MCP in your agent so the `flow` tools appear globally.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
