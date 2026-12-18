"""EditBro 1-command universal setup & status helper for Google Flow MCP (GTAI-1/flow-mcp, ISC License).

Installs GTAI-1/flow-mcp cleanly into ~/.editbro/flow-mcp (outside OneDrive/Desktop),
builds dist/index.js, supports ANY Chromium-based browser (Chrome, Edge, Brave, Chromium,
or a custom executable path via --browser / FLOW_MCP_CHROME), and registers it globally in
Antigravity's ~/.gemini/antigravity/mcp_config.json so it works across every chat & project.

Note: Users must run the one-time interactive `npm run login` in their chosen browser to sign
into their own Google account. EditBro never automates login or stores Google credentials.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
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


def detect_chromium_browsers() -> dict[str, str]:
    """Return {browser_key: executable_path} for all detected Chromium-based browsers."""
    system = platform.system()
    candidates: dict[str, list[str]] = {}

    if system == "Windows":
        local_app = os.environ.get("LOCALAPPDATA", "")
        candidates = {
            "chrome": [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                str(Path(local_app) / "Google/Chrome/Application/chrome.exe") if local_app else "",
            ],
            "edge": [
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                str(Path(local_app) / "Microsoft/Edge/Application/msedge.exe") if local_app else "",
            ],
            "brave": [
                r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
                r"C:\Program Files (x86)\BraveSoftware\Brave-Browser\Application\brave.exe",
                str(Path(local_app) / "BraveSoftware/Brave-Browser/Application/brave.exe") if local_app else "",
            ],
            "chromium": [
                r"C:\Program Files\Chromium\Application\chrome.exe",
                str(Path(local_app) / "Chromium/Application/chrome.exe") if local_app else "",
            ],
        }
    elif system == "Darwin":
        candidates = {
            "chrome": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
            "edge": ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
            "brave": ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
            "chromium": ["/Applications/Chromium.app/Contents/MacOS/Chromium"],
        }
    else:
        candidates = {
            "chrome": [shutil.which("google-chrome") or "", shutil.which("google-chrome-stable") or ""],
            "edge": [shutil.which("microsoft-edge") or "", shutil.which("microsoft-edge-stable") or ""],
            "brave": [shutil.which("brave-browser") or "", shutil.which("brave") or ""],
            "chromium": [shutil.which("chromium") or "", shutil.which("chromium-browser") or ""],
        }

    found: dict[str, str] = {}
    for name, paths in candidates.items():
        for raw in paths:
            if raw and Path(raw).exists():
                found[name] = str(Path(raw))
                break
    return found


def resolve_browser(choice: str | None) -> str | None:
    """Resolve --browser (auto|chrome|edge|brave|chromium|<path>) to an executable path."""
    detected = detect_chromium_browsers()
    if choice and choice.lower() != "auto":
        key = choice.lower()
        if key in detected:
            return detected[key]
        p = Path(choice).expanduser()
        if p.exists():
            return str(p.resolve())
        raise FileNotFoundError(
            f"Browser '{choice}' not found. Detected Chromium browsers: {list(detected.keys())}"
        )

    env_path = os.environ.get("FLOW_MCP_CHROME")
    if env_path and Path(env_path).exists():
        return env_path

    # Auto-pick first available Chromium browser
    for pref in ("chrome", "edge", "brave", "chromium"):
        if pref in detected:
            return detected[pref]
    return None


def read_registered_flow_config() -> dict | None:
    if not ANTIGRAVITY_MCP_CONFIG.exists():
        return None
    try:
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
        return (data.get("mcpServers") or {}).get("flow")
    except Exception:
        return None


def _login_command(browser_path: str | None) -> str:
    npm = Path(_npm_bin()).name
    if os.name == "nt":
        prefix = f'$env:FLOW_MCP_CHROME="{browser_path}"; ' if browser_path else ""
        return f'{prefix}cd "{FLOW_DIR}"; {npm} run login'
    prefix = f'FLOW_MCP_CHROME="{browser_path}" ' if browser_path else ""
    return f'cd "{FLOW_DIR}" && {prefix}npm run login'


def status_dict(browser_path: str | None = None) -> dict:
    dist = _dist_entry()
    node = _node_bin()
    reg = read_registered_flow_config()
    active_browser = (
        browser_path
        or ((reg or {}).get("env") or {}).get("FLOW_MCP_CHROME")
        or resolve_browser("auto")
    )
    return {
        "repo": "https://github.com/GTAI-1/flow-mcp",
        "license": "ISC",
        "install_dir": str(FLOW_DIR),
        "installed": dist.exists(),
        "dist_entry": str(dist) if dist.exists() else None,
        "node_path": node,
        "detected_browsers": detect_chromium_browsers(),
        "selected_browser": active_browser,
        "antigravity_config": str(ANTIGRAVITY_MCP_CONFIG),
        "antigravity_registered": reg is not None,
        "one_time_login_command": _login_command(active_browser),
        "claude_code_register_command": (
            f'claude mcp add --scope user flow -e FLOW_MCP_CHROME="{active_browser}" -- "{node}" "{dist}"'
            if active_browser
            else f'claude mcp add --scope user flow -- "{node}" "{dist}"'
        ),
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


def register_antigravity(dist: Path, browser_path: str | None = None) -> Path:
    ANTIGRAVITY_MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    if ANTIGRAVITY_MCP_CONFIG.exists():
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
    else:
        data = {}

    servers = data.setdefault("mcpServers", {})
    entry: dict = {
        "command": _node_bin(),
        "args": [str(dist)],
    }
    if browser_path:
        entry["env"] = {"FLOW_MCP_CHROME": browser_path}
    servers["flow"] = entry
    ANTIGRAVITY_MCP_CONFIG.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return ANTIGRAVITY_MCP_CONFIG


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install and register GTAI-1/flow-mcp (Google Flow MCP) for EditBro with any Chromium browser."
    )
    parser.add_argument("--check", action="store_true", help="Print JSON status & detected browsers and exit")
    parser.add_argument("--install", action="store_true", help="Clone, npm install, and build flow-mcp")
    parser.add_argument(
        "--register-antigravity",
        action="store_true",
        help="Register flow MCP globally in ~/.gemini/antigravity/mcp_config.json",
    )
    parser.add_argument(
        "--browser",
        default="auto",
        help="Browser to drive Google Flow: auto, chrome, edge, brave, chromium, or a full executable path",
    )
    args = parser.parse_args()

    browser_path = resolve_browser(args.browser)

    if args.check:
        print(json.dumps(status_dict(browser_path if args.browser != "auto" else None), indent=2))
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
        register_antigravity(dist, browser_path)

    info = status_dict(browser_path)
    print(json.dumps(info, indent=2))
    print("\nNext step (one-time manual Google sign-in in your chosen browser):")
    print(f"  {info['one_time_login_command']}")
    print("Then restart/reload MCP in your agent so the `flow` tools appear globally.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
