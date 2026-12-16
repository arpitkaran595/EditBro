"""sam-villaz-animations · environment check & (permission-gated) setup.

  python setup.py                       # check only (default) — never installs anything
  python setup.py --json                # machine-readable status (used by EditBro doctor/agents)
  python setup.py --install-python-deps # pip install faster-whisper into EditBro's venv (~/.editbro/venv)
  python setup.py --install-puppeteer   # npm i puppeteer inside this skill (only if no playwright-core + Chrome/Edge)
  python setup.py --prewarm-whisper     # download/cache the faster-whisper "small" model

System software (Node.js, FFmpeg, Python, Chrome) is never installed automatically: ask the user first.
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

SKILL_ROOT = Path(__file__).resolve().parent.parent
HOME_EB = Path.home() / ".editbro"


def venv_python() -> Path | None:
    for c in (HOME_EB / "venv" / "Scripts" / "python.exe", HOME_EB / "venv" / "bin" / "python"):
        if c.exists():
            return c
    return None


def cmd_version(cmd: list[str]) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0] if r.returncode == 0 and out else None
    except Exception:
        return None


def check() -> dict:
    st: dict = {"os": platform.system(), "skill_root": str(SKILL_ROOT)}
    st["node"] = cmd_version(["node", "-v"])
    st["ffmpeg"] = cmd_version(["ffmpeg", "-hide_banner", "-version"])
    st["ffprobe"] = bool(shutil.which("ffprobe"))
    enc = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout if st["ffmpeg"] else ""
    st["encoders"] = {e: (f" {e} " in enc) for e in ("prores_ks", "libx264", "hevc_videotoolbox", "png")}
    st["python"] = sys.version.split()[0]
    vp = venv_python()
    st["editbro_venv"] = str(vp) if vp else None
    fw = None
    for py in [p for p in (vp, Path(sys.executable)) if p]:
        v = cmd_version([str(py), "-c", "import faster_whisper; print(faster_whisper.__version__)"])
        if v:
            fw = {"python": str(py), "version": v}
            break
    st["faster_whisper"] = fw
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    st["whisper_small_cached"] = (hub / "models--Systran--faster-whisper-small").exists()
    eng = subprocess.run(["node", "--input-type=module", "-e",
                          f"import {{ detectEngine }} from {json.dumps((SKILL_ROOT / 'scripts' / 'lib' / 'browser.mjs').as_uri())};"
                          "const e = await detectEngine(); console.log(JSON.stringify(e ? {name: e.name, executable: e.executable || null} : null));"],
                         capture_output=True, text=True) if st["node"] else None
    try:
        st["browser_engine"] = json.loads(eng.stdout.strip()) if eng and eng.stdout.strip() else None
    except json.JSONDecodeError:
        st["browser_engine"] = None
    if st["browser_engine"] and st["browser_engine"]["name"] == "playwright-core" and not st["browser_engine"]["executable"]:
        st["browser_engine"]["problem"] = "no Chrome/Edge/Chromium found"
    st["templates"] = sorted(p.name for p in (SKILL_ROOT / "assets" / "animations").glob("*.html"))
    missing = []
    if not st["node"]:
        missing.append("Node.js (system install — ask user)")
    if not st["ffmpeg"] or not st["ffprobe"]:
        missing.append("FFmpeg + ffprobe (system install — ask user)")
    if st["ffmpeg"] and not st["encoders"]["prores_ks"]:
        missing.append("FFmpeg build without prores_ks (needed for alpha layers)")
    if not st["browser_engine"] or st["browser_engine"].get("problem"):
        missing.append("headless browser: run setup.py --install-puppeteer, or install Chrome/Edge")
    if not fw:
        missing.append("faster-whisper: run setup.py --install-python-deps")
    if len(st["templates"]) < 6:
        missing.append("animation templates missing in assets/animations/")
    st["missing"] = missing
    st["ready"] = not missing
    return st


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--install-python-deps", action="store_true")
    ap.add_argument("--install-puppeteer", action="store_true")
    ap.add_argument("--prewarm-whisper", action="store_true")
    args = ap.parse_args()
    if args.install_python_deps:
        py = venv_python() or Path(sys.executable)
        subprocess.check_call([str(py), "-m", "pip", "install", "faster-whisper"])
    if args.install_puppeteer:
        subprocess.check_call(["npm", "i", "puppeteer", "--no-audit", "--no-fund"], cwd=str(SKILL_ROOT), shell=os.name == "nt")
    if args.prewarm_whisper:
        py = venv_python() or Path(sys.executable)
        subprocess.check_call([str(py), "-c", "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"])
    st = check()
    if args.json:
        print(json.dumps(st, indent=1))
    else:
        print(f"sam-villaz-animations @ {st['skill_root']}")
        for k in ("os", "node", "ffmpeg", "python", "editbro_venv", "faster_whisper", "whisper_small_cached", "browser_engine", "encoders", "templates"):
            print(f"  {k:<22} {st[k]}")
        print("READY" if st["ready"] else "MISSING:\n  - " + "\n  - ".join(st["missing"]))
    return 0 if st["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
