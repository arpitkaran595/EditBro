"""EditBro 1-command setup & status helper for Official ElevenLabs MCP (elevenlabs/elevenlabs-mcp, MIT).

Lets any EditBro user connect their free ElevenLabs account (10,000 free characters/month)
in 1 command. When monthly ElevenLabs credits run out (or if no key is set), EditBro's
voice_engine.py automatically falls back to 100% free local/Edge TTS (indic_parler -> indicf5
-> edge-tts -> offline) with zero broken workflows.

Security: Never hardcodes or echoes API keys. Registers `${ELEVENLABS_API_KEY}` env reference
in ~/.gemini/antigravity/mcp_config.json.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_engine
from _common import USER_HOME

ANTIGRAVITY_MCP_CONFIG = Path.home() / ".gemini" / "antigravity" / "mcp_config.json"
ELEVENLABS_VENV_DIR = USER_HOME / "venvs" / "elevenlabs_mcp"


def _uvx_bin() -> str | None:
    return shutil.which("uvx.exe" if os.name == "nt" else "uvx") or shutil.which("uvx")


def _venv_exe() -> Path:
    return (
        ELEVENLABS_VENV_DIR / "Scripts" / "elevenlabs-mcp.exe"
        if os.name == "nt"
        else ELEVENLABS_VENV_DIR / "bin" / "elevenlabs-mcp"
    )


def read_registered_config() -> dict | None:
    if not ANTIGRAVITY_MCP_CONFIG.exists():
        return None
    try:
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
        return (data.get("mcpServers") or {}).get("elevenlabs")
    except Exception:
        return None


def status_dict() -> dict:
    uvx = _uvx_bin()
    venv_exe = _venv_exe()
    api_key_set = bool(voice_engine.get_elevenlabs_api_key())
    quota = voice_engine.get_elevenlabs_quota() if api_key_set else None
    reg = read_registered_config()
    set_key_cmd = (
        'setx ELEVENLABS_API_KEY "<your_key_from_elevenlabs_io>"'
        if os.name == "nt"
        else 'export ELEVENLABS_API_KEY="<your_key_from_elevenlabs_io>"'
    )
    return {
        "repo": "https://github.com/elevenlabs/elevenlabs-mcp",
        "license": "MIT",
        "uvx_path": uvx,
        "isolated_venv_exe": str(venv_exe) if venv_exe.exists() else None,
        "installed": bool(uvx or venv_exe.exists()),
        "api_key_set": api_key_set,
        "monthly_quota": quota,
        "auto_fallback_chain": list(voice_engine.ENGINE_ORDER),
        "antigravity_config": str(ANTIGRAVITY_MCP_CONFIG),
        "antigravity_registered": reg is not None,
        "set_api_key_command": set_key_cmd,
        "claude_code_register_command": (
            'claude mcp add --scope user elevenlabs -e ELEVENLABS_API_KEY="${ELEVENLABS_API_KEY}" -- uvx elevenlabs-mcp'
        ),
    }


def ensure_installed() -> tuple[str, list[str]]:
    """Prefer uvx (zero-bloat); fallback to isolated venv at ~/.editbro/venvs/elevenlabs_mcp."""
    uvx = _uvx_bin()
    if uvx:
        return uvx, ["elevenlabs-mcp"]

    venv_exe = _venv_exe()
    if not venv_exe.exists():
        ELEVENLABS_VENV_DIR.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "venv", str(ELEVENLABS_VENV_DIR)], check=True)
        pip = (
            ELEVENLABS_VENV_DIR / "Scripts" / "pip.exe"
            if os.name == "nt"
            else ELEVENLABS_VENV_DIR / "bin" / "pip"
        )
        subprocess.run([str(pip), "install", "--upgrade", "elevenlabs-mcp"], check=True)
    if not venv_exe.exists():
        raise FileNotFoundError(f"elevenlabs-mcp executable not found at {venv_exe}")
    return str(venv_exe), []


def register_antigravity(command: str, args: list[str]) -> Path:
    ANTIGRAVITY_MCP_CONFIG.parent.mkdir(parents=True, exist_ok=True)
    if ANTIGRAVITY_MCP_CONFIG.exists():
        data = json.loads(ANTIGRAVITY_MCP_CONFIG.read_text(encoding="utf-8"))
    else:
        data = {}

    servers = data.setdefault("mcpServers", {})
    servers["elevenlabs"] = {
        "command": command,
        "args": args,
        "env": {
            "ELEVENLABS_API_KEY": "${ELEVENLABS_API_KEY}",
        },
    }
    ANTIGRAVITY_MCP_CONFIG.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return ANTIGRAVITY_MCP_CONFIG


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Install & register official ElevenLabs MCP (10k free credits/mo + automatic free TTS fallback)."
    )
    parser.add_argument("--check", action="store_true", help="Print JSON status & remaining free quota and exit")
    parser.add_argument("--install", action="store_true", help="Install elevenlabs-mcp (via uvx or isolated venv)")
    parser.add_argument(
        "--register-antigravity",
        action="store_true",
        help="Register elevenlabs MCP globally in ~/.gemini/antigravity/mcp_config.json",
    )
    args = parser.parse_args()

    if args.check:
        print(json.dumps(status_dict(), indent=2))
        return 0

    do_install = args.install or (not args.install and not args.register_antigravity)
    do_register = args.register_antigravity or (not args.install and not args.register_antigravity)

    cmd, cmd_args = (ensure_installed() if do_install else (_uvx_bin() or str(_venv_exe()), ["elevenlabs-mcp"] if _uvx_bin() else []))
    if do_register:
        register_antigravity(cmd, cmd_args)

    info = status_dict()
    print(json.dumps(info, indent=2))
    if not info["api_key_set"]:
        print("\nNext step (get your free 10,000 credits/month API key at https://elevenlabs.io):")
        print(f"  {info['set_api_key_command']}")
        print("Then restart your agent. Whenever monthly credits run out, EditBro automatically falls back to free TTS!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
