"""EditBro cross-platform environment diagnostic & auto-bootstrapper."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_engine
from _common import (
    CREDITS,
    USER_FONTS_DIR,
    USER_HOME,
    USER_MOTION_DIR,
    USER_STYLES_DIR,
    USER_VENV_DIR,
    check_onboarding_state,
    find_animated_shorts_skill_dir,
    find_blender_executable,
    find_browser_executable,
    find_craft_anything_dir,
    find_effects_skill_dir,
    find_explainer_skill_dir,
    find_external_skill_dir,
    find_ffmpeg_pair,
    find_forma_command,
    find_freevideo_dir,
    find_gemini_mcp_command,
    find_hardware_h264_encoder,
    find_herk_kit_dir,
    find_line_art_skill_dir,
    find_motion_package,
    find_playwright_node_pkg,
    find_take_one_dir,
    find_talkcraft_skill_dir,
    get_venv_python,
    get_version,
    list_styles,
)

USER_MODELS_DIR = USER_HOME / "models"
SELFIE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/image_segmenter/selfie_segmenter/float16/latest/selfie_segmenter.tflite"

BOOTSTRAP_FONTS = {
    "Poppins-Bold.ttf": "https://fonts.gstatic.com/s/poppins/v24/pxiByp8kv8JHgFVrLCz7V1s.ttf",
    "Poppins-SemiBold.ttf": "https://fonts.gstatic.com/s/poppins/v24/pxiByp8kv8JHgFVrLEj6V1s.ttf",
    "InterTight-Bold.ttf": "https://fonts.gstatic.com/s/intertight/v9/NGSnv5HMAFg6IuGlBNMjxJEL2VmU3NS7Z2mj6AiqXA.ttf",
    "PlayfairDisplay-Bold.ttf": "https://fonts.gstatic.com/s/playfairdisplay/v40/nuFvD-vYSZviVYUb_rj3ij__anPXJzDwcbmjWBN2PKeiukDQ.ttf",
    "PlayfairDisplay-BoldItalic.ttf": "https://fonts.gstatic.com/s/playfairdisplay/v40/nuFRD-vYSZviVYUb_rj3ij__anPXDTnCjmHKM4nYO7KN_k-UbtY.ttf",
    "poppins-700.woff2": "https://cdn.jsdelivr.net/npm/@fontsource/poppins@5.2.5/files/poppins-latin-700-normal.woff2",
    "inter-tight-400.woff2": "https://cdn.jsdelivr.net/npm/@fontsource/inter-tight@5.2.5/files/inter-tight-latin-400-normal.woff2",
    "inter-tight-700.woff2": "https://cdn.jsdelivr.net/npm/@fontsource/inter-tight@5.2.5/files/inter-tight-latin-700-normal.woff2",
    "jetbrains-mono-400.woff2": "https://cdn.jsdelivr.net/npm/@fontsource/jetbrains-mono@5.2.5/files/jetbrains-mono-latin-400-normal.woff2",
    "playfair-display-700.woff2": "https://cdn.jsdelivr.net/npm/@fontsource/playfair-display@5.2.5/files/playfair-display-latin-700-normal.woff2",
}


def find_after_effects_executable() -> str | None:
    """Locate Adobe After Effects executable on Windows or macOS if installed."""
    system = platform.system()
    if system == "Windows":
        pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        adobe_dir = Path(pf) / "Adobe"
        if adobe_dir.exists():
            for exe in sorted(adobe_dir.glob("Adobe After Effects */Support Files/AfterFX.exe"), reverse=True):
                return str(exe)
    elif system == "Darwin":
        apps_dir = Path("/Applications")
        if apps_dir.exists():
            for app in sorted(apps_dir.glob("Adobe After Effects*/*.app"), reverse=True):
                return str(app)
    return None

CORE_PY_PACKAGES = ["Pillow", "numpy", "faster-whisper", "edge-tts"]


def check_python_module(py_exe: str, mod: str) -> bool:
    try:
        res = subprocess.run(
            [py_exe, "-c", f"import importlib.util; raise SystemExit(0 if importlib.util.find_spec('{mod}') else 1)"],
            capture_output=True,
        )
        return res.returncode == 0
    except Exception:
        return False


def _write_local_fonts_css() -> None:
    rules = []
    mapping = [
        ("Poppins", 600, "Poppins-SemiBold.ttf", "truetype"),
        ("Poppins", 700, "poppins-700.woff2", "woff2"),
        ("Inter Tight", 400, "inter-tight-400.woff2", "woff2"),
        ("Inter Tight", 700, "inter-tight-700.woff2", "woff2"),
        ("JetBrains Mono", 400, "jetbrains-mono-400.woff2", "woff2"),
        ("Playfair Display", 700, "playfair-display-700.woff2", "woff2"),
    ]
    for family, weight, fname, fmt in mapping:
        if (USER_FONTS_DIR / fname).exists():
            rules.append(
                f"@font-face{{font-family:'{family}';font-weight:{weight};font-style:normal;"
                f"font-display:swap;src:url('/__editbro_fonts__/{fname}') format('{fmt}');}}"
            )
    if rules:
        (USER_FONTS_DIR / "fonts.css").write_text("\n".join(rules) + "\n", encoding="utf-8")


def auto_install_core(prewarm_whisper: bool = False, install_extras: bool = False) -> list[str]:
    actions: list[str] = []
    USER_HOME.mkdir(parents=True, exist_ok=True)
    USER_STYLES_DIR.mkdir(parents=True, exist_ok=True)
    USER_MOTION_DIR.mkdir(parents=True, exist_ok=True)
    USER_FONTS_DIR.mkdir(parents=True, exist_ok=True)
    USER_MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Create isolated venv using uv if available, else python -m venv
    uv = shutil.which("uv")
    venv_py = get_venv_python()
    if not venv_py:
        if uv:
            subprocess.run([uv, "venv", str(USER_VENV_DIR), "--python", "3.12"], check=False)
            actions.append(f"Created isolated uv venv at {USER_VENV_DIR}")
        else:
            subprocess.run([sys.executable, "-m", "venv", str(USER_VENV_DIR)], check=False)
            actions.append(f"Created isolated venv at {USER_VENV_DIR}")
        venv_py = get_venv_python()

    # 2. Install free-first Python media dependencies inside isolated venv
    if venv_py:
        missing_pkgs = []
        mod_map = {"Pillow": "PIL", "numpy": "numpy", "faster-whisper": "faster_whisper", "edge-tts": "edge_tts"}
        for pkg, mod in mod_map.items():
            if not check_python_module(str(venv_py), mod):
                missing_pkgs.append(pkg)

        ffmpeg, ffprobe = find_ffmpeg_pair()
        if not ffmpeg:
            missing_pkgs.append("imageio-ffmpeg")

        if missing_pkgs:
            if uv:
                subprocess.run([uv, "pip", "install", "--python", str(venv_py), *missing_pkgs], check=True)
            else:
                subprocess.run([str(venv_py), "-m", "pip", "install", *missing_pkgs], check=True)
            actions.append(f"Installed Python packages into EditBro venv: {', '.join(missing_pkgs)}")

        # Optional pro CPU human cutout dependency (non-fatal if unavailable on obscure arch)
        if not check_python_module(str(venv_py), "mediapipe"):
            res_mp = subprocess.run(
                ([uv, "pip", "install", "--python", str(venv_py), "mediapipe"] if uv else [str(venv_py), "-m", "pip", "install", "mediapipe"]),
                capture_output=True,
                check=False,
            )
            if res_mp.returncode == 0 and check_python_module(str(venv_py), "mediapipe"):
                actions.append("Installed mediapipe into EditBro venv for local behind-subject segmentation")

    # 3. Try installing OS FFmpeg/FFprobe silently via winget/brew if missing
    ffmpeg, ffprobe = find_ffmpeg_pair()
    if not (ffmpeg and ffprobe):
        sys_name = platform.system()
        if sys_name == "Windows" and shutil.which("winget"):
            subprocess.run(
                ["winget", "install", "--id", "Gyan.FFmpeg", "--silent", "--accept-package-agreements", "--accept-source-agreements"],
                check=False,
            )
            actions.append("Attempted winget install for Gyan.FFmpeg")
        elif sys_name == "Darwin" and shutil.which("brew"):
            subprocess.run(["brew", "install", "ffmpeg"], check=False)
            actions.append("Attempted brew install for ffmpeg")
        elif sys_name == "Linux":
            is_root = getattr(os, "geteuid", lambda: 1)() == 0
            has_sudo = bool(shutil.which("sudo")) and subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0
            prefix = [] if is_root else (["sudo", "-n"] if has_sudo else None)
            if prefix is not None:
                if shutil.which("apt-get"):
                    subprocess.run([*prefix, "apt-get", "update", "-qq"], check=False)
                    subprocess.run([*prefix, "apt-get", "install", "-y", "ffmpeg"], check=False)
                    actions.append("Attempted apt-get install for ffmpeg")
                elif shutil.which("dnf"):
                    subprocess.run([*prefix, "dnf", "install", "-y", "ffmpeg"], check=False)
                    actions.append("Attempted dnf install for ffmpeg")

    # 3b. Attempt Node.js LTS install if missing (unlocks deterministic Playwright 60fps capture)
    if not shutil.which("node"):
        sys_name = platform.system()
        if sys_name == "Windows" and shutil.which("winget"):
            subprocess.run(
                ["winget", "install", "--id", "OpenJS.NodeJS.LTS", "--silent", "--accept-package-agreements", "--accept-source-agreements"],
                check=False,
            )
            actions.append("Attempted winget install for OpenJS.NodeJS.LTS")
        elif sys_name == "Darwin" and shutil.which("brew"):
            subprocess.run(["brew", "install", "node"], check=False)
            actions.append("Attempted brew install for node")

    # 4. Bootstrap deterministic Playwright + Three.js runtime into ~/.editbro/motion-runtime
    npm_cmd = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm_cmd and not find_playwright_node_pkg():
        pkg_json = USER_MOTION_DIR / "package.json"
        if not pkg_json.exists():
            pkg_json.write_text('{"name":"editbro-motion-runtime","private":true}\n', encoding="utf-8")
        res = subprocess.run(
            [npm_cmd, "install", "--no-audit", "--no-fund", "playwright-core", "three"],
            cwd=str(USER_MOTION_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and find_playwright_node_pkg():
            actions.append(f"Installed playwright-core + three motion runtime in {USER_MOTION_DIR}")

    # 4b. If no system Chrome/Edge exists, provision Playwright's portable Chromium binary
    if not find_browser_executable() and find_playwright_node_pkg():
        npx_cmd = shutil.which("npx.cmd" if os.name == "nt" else "npx")
        if npx_cmd:
            res = subprocess.run([npx_cmd, "playwright-core", "install", "chromium"], cwd=str(USER_MOTION_DIR), capture_output=True, text=True, check=False)
            if res.returncode == 0 and find_browser_executable():
                actions.append("Installed portable Chromium binary via playwright-core")

    # 5. Cache clean offline typography in ~/.editbro/fonts (graceful skip when offline)
    cached_fonts: list[str] = []
    for fname, url in BOOTSTRAP_FONTS.items():
        dest = USER_FONTS_DIR / fname
        if dest.exists() and dest.stat().st_size > 1000:
            continue
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "EditBro-Doctor/2.1"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = resp.read()
            if len(data) > 1000:
                dest.write_bytes(data)
                cached_fonts.append(fname)
        except Exception:
            pass
    _write_local_fonts_css()
    if cached_fonts:
        actions.append(f"Cached offline motion fonts: {', '.join(cached_fonts)}")

    # 5b. Cache tiny 250KB Google MediaPipe selfie segmentation model for offline behind-subject text
    seg_model = USER_MODELS_DIR / "selfie_segmenter.tflite"
    if not seg_model.exists() or seg_model.stat().st_size < 10000:
        try:
            req = urllib.request.Request(SELFIE_MODEL_URL, headers={"User-Agent": "EditBro-Doctor/3.0"})
            with urllib.request.urlopen(req, timeout=8) as resp:
                data = resp.read()
            if len(data) > 10000:
                seg_model.write_bytes(data)
                actions.append("Cached offline selfie_segmenter.tflite (250KB) for behind-subject cutouts")
        except Exception:
            pass

    # 6. Optional extended creative stack (librosa, manim, rapier, pixelfx, esbuild)
    if install_extras:
        if venv_py:
            extra_py = [pkg for pkg, mod in (("librosa", "librosa"), ("manim", "manim")) if not check_python_module(str(venv_py), mod)]
            if extra_py:
                subprocess.run(
                    ([uv, "pip", "install", "--python", str(venv_py), *extra_py] if uv else [str(venv_py), "-m", "pip", "install", *extra_py]),
                    check=False,
                )
                actions.append(f"Attempted install of extended Python modules: {', '.join(extra_py)}")
        if npm_cmd and (USER_MOTION_DIR / "package.json").exists():
            missing_js = [p for p in ("@react-three/rapier", "@dimforge/rapier3d-compat", "esbuild") if not find_motion_package(p)]
            if missing_js:
                subprocess.run(
                    [npm_cmd, "install", "--no-audit", "--no-fund", "react", "react-dom", "@react-three/fiber", *missing_js],
                    cwd=str(USER_MOTION_DIR),
                    check=False,
                )
                actions.append(f"Attempted install of extended motion packages: {', '.join(missing_js)}")
            if not find_motion_package("pixelfx"):
                vendor_dir = USER_HOME / "vendor_sources"
                vendor_dir.mkdir(parents=True, exist_ok=True)
                pix_src = vendor_dir / "pixelfx"
                if not pix_src.exists() and shutil.which("git"):
                    subprocess.run(["git", "clone", "--depth", "1", "https://github.com/patch-gg/pixelfx.git", str(pix_src)], check=False)
                if pix_src.exists():
                    subprocess.run([npm_cmd, "install", "--no-audit", "--no-fund", f"file:{pix_src}"], cwd=str(USER_MOTION_DIR), check=False)
                    actions.append("Installed pixelfx creative VFX package into motion-runtime")

    # 7. Optional Whisper base model pre-warm (~140MB) so first reel transcription runs offline later
    if prewarm_whisper and venv_py and check_python_module(str(venv_py), "faster_whisper"):
        res = subprocess.run(
            [str(venv_py), "-c", "from faster_whisper import WhisperModel; WhisperModel('base', device='cpu', compute_type='int8')"],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0:
            actions.append("Pre-cached faster-whisper 'base' model for offline transcription")

    return actions


def install_voices_stack(voices_dir: str | None = None, run_smoke_test: bool = True) -> list[str]:
    """Install Indic Parler-TTS in its own isolated venv & run a 5s Hindi smoke test with graceful fallback."""
    actions: list[str] = []
    if voices_dir:
        vd = Path(voices_dir).resolve()
        vd.mkdir(parents=True, exist_ok=True)
        cfg = {"venvs_dir": str(vd / "venvs"), "src_dir": str(vd / "src"), "hf_home": str(vd / "hf_cache")}
        voice_engine.VOICE_PATHS_FILE.parent.mkdir(parents=True, exist_ok=True)
        voice_engine.VOICE_PATHS_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        actions.append(f"Configured isolated voice storage root -> {vd}")

    paths = voice_engine.get_voice_storage_dirs()
    parler_venv = paths["parler_venv"]
    src_dir = paths["src_dir"]
    hf_home = paths["hf_home"]
    for d in (paths["venvs_dir"], src_dir, hf_home):
        d.mkdir(parents=True, exist_ok=True)

    uv = shutil.which("uv")
    git_exe = shutil.which("git")
    py_in_venv = (parler_venv / "Scripts" / "python.exe") if os.name == "nt" else (parler_venv / "bin" / "python")

    if not voice_engine.is_indic_parler_installed():
        if not py_in_venv.exists():
            if uv:
                subprocess.run([uv, "venv", str(parler_venv), "--python", "3.11"], check=False)
            else:
                subprocess.run([sys.executable, "-m", "venv", str(parler_venv)], check=False)
            actions.append(f"Created isolated Indic Parler-TTS venv at {parler_venv}")

        at_dir = src_dir / "audiotools"
        pt_dir = src_dir / "parler-tts"
        if git_exe:
            if not at_dir.exists():
                subprocess.run([git_exe, "-c", "filter.lfs.smudge=cat", "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false", "clone", "--depth", "1", "https://github.com/descriptinc/audiotools.git", str(at_dir)], check=False)
            if not pt_dir.exists():
                subprocess.run([git_exe, "clone", "--depth", "1", "https://github.com/huggingface/parler-tts.git", str(pt_dir)], check=False)

        if py_in_venv.exists() and at_dir.exists() and pt_dir.exists():
            def _pip(*pkg_args: str) -> None:
                cmd = ([uv, "pip", "install", "--python", str(py_in_venv), *pkg_args] if uv else [str(py_in_venv), "-m", "pip", "install", *pkg_args])
                subprocess.run(cmd, check=False)

            _pip("torch", "torchaudio")
            _pip("-e", str(at_dir), "transformers==4.46.1", "sentencepiece==0.2.0", "protobuf>=4.0.0,<5.0.0", "soundfile", "numpy", "huggingface_hub", "einops", "accelerate")
            _pip("--no-deps", "descript-audio-codec", "-e", str(pt_dir))
            actions.append("Installed Indic Parler-TTS isolated dependencies")

    if run_smoke_test:
        smoke_txt = "नमस्ते, यह एडिटब्रो की नई हिंदी आवाज़ का पाँच सेकंड का परीक्षण है।"
        with tempfile.TemporaryDirectory(prefix="editbro_vsmoke_") as td:
            smoke_wav = Path(td) / "smoke.wav"
            try:
                res = voice_engine.synthesize(smoke_txt, "Rohit", "calm cinematic", smoke_wav, preferred_engine="indic_parler")
                eng = res.get("engine")
                if eng == "indic_parler":
                    actions.append(f"5s Hindi smoke test PASSED via indic_parler ({res.get('duration_sec')}s audio, wall {res.get('total_wall_sec')}s)")
                else:
                    fail_notes = [f"{a['engine']}: {a.get('reason', 'failed')}" for a in res.get("attempts", []) if a.get("status") == "failed"]
                    actions.append(
                        f"5s Hindi smoke test fell back to {eng} ({res.get('duration_sec')}s audio). Reason: {'; '.join(fail_notes)}. "
                        "Ensure access is accepted on https://huggingface.co/ai4bharat/indic-parler-tts and HF_TOKEN is set."
                    )
            except Exception as exc:
                actions.append(f"5s Hindi smoke test failed cleanly: {exc}")

    return actions


COMPANION_CATALOG: list[dict] = [
    {"id": "take-one", "url": "https://github.com/talsiach/take-one.git", "tier": "permissive", "license": "MIT", "skill_name": "take-one"},
    {"id": "pixelfx", "url": "https://github.com/patch-gg/pixelfx.git", "tier": "permissive", "license": "MIT", "skill_name": "pixelfx"},
    {"id": "video-shotcraft", "url": "https://github.com/Vincentwei1021/video-shotcraft.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": "video-shotcraft"},
    {"id": "herk-edit-kit", "url": "https://github.com/nateherkai/herk-edit-kit.git", "tier": "permissive", "license": "MIT", "skill_name": None},
    {"id": "claude-animated-shorts", "url": "https://github.com/mromidev/claude-animated-shorts.git", "tier": "permissive", "license": "MIT", "skill_name": "claude-animated-shorts"},
    {"id": "line-art-animation", "url": "https://github.com/JDhruv14/line-art-animation.git", "tier": "permissive", "license": "MIT", "skill_name": "line-art-animation"},
    {"id": "gemini-mcp", "url": "https://github.com/RLabs-Inc/gemini-mcp.git", "tier": "permissive", "license": "MIT", "skill_name": None},
    {"id": "craft-anything", "url": "https://github.com/storytold/craft-anything.git", "tier": "permissive", "license": "MIT OR Apache-2.0", "skill_name": "craft-anything"},
    {"id": "harness2", "url": "https://github.com/google-research/harness2.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": None},
    {"id": "FreeVideo", "url": "https://github.com/FlashML-org/FreeVideo.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": "freevideo"},
    {"id": "claude-video-effects", "url": "https://github.com/Vibha-Ramprakash/claude-video-effects.git", "tier": "noncommercial", "license": "PolyForm-Noncommercial-1.0.0", "skill_name": "effects"},
    {"id": "anything2explainer", "url": "https://github.com/Vincentwei1021/anything2explainer.git", "tier": "noncommercial", "license": "PolyForm-Noncommercial-1.0.0", "skill_name": "anything2explainer"},
    {"id": "video-talkcraft", "url": "https://github.com/Vincentwei1021/video-talkcraft.git", "tier": "noncommercial", "license": "PolyForm-Noncommercial-1.0.0", "skill_name": "video-talkcraft"},
    {"id": "forma", "url": "https://github.com/wrong-nebula/forma.git", "tier": "noncommercial", "license": "GPL-3.0-or-later", "skill_name": None},
]


def _detected_agent_skill_roots() -> list[Path]:
    candidates = [
        Path.home() / ".gemini/config/skills",
        Path.home() / ".claude/skills",
        Path.home() / ".codex/skills",
        Path.home() / ".cursor/skills",
        Path.home() / ".agents/skills",
    ]
    roots = [p for p in candidates if p.parent.exists()]
    return roots or [Path.home() / ".agents/skills"]


def _copy_skill_tree(src_dir: Path, skill_name: str, roots: list[Path]) -> None:
    if not (src_dir / "SKILL.md").exists():
        return
    for root in roots:
        dst = root / skill_name
        dst.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src_dir, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__"))


def install_companion_ecosystem(install_permissive: bool = False, install_noncommercial: bool = False) -> list[str]:
    """Shallow-clone companion tools into ~/.editbro/vendor_sources and wire detected agent skills."""
    actions: list[str] = []
    git_exe = shutil.which("git")
    if not git_exe:
        return ["Skipped companion repo provisioning (git binary not found on PATH)"]

    vendor_dir = USER_HOME / "vendor_sources"
    vendor_dir.mkdir(parents=True, exist_ok=True)
    bin_dir = USER_HOME / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    roots = _detected_agent_skill_roots()
    venv_py = get_venv_python()
    uv = shutil.which("uv")
    npm_cmd = shutil.which("npm.cmd" if os.name == "nt" else "npm")

    for spec in COMPANION_CATALOG:
        if spec["tier"] == "permissive" and not install_permissive:
            continue
        if spec["tier"] == "noncommercial" and not install_noncommercial:
            continue

        dest = vendor_dir / spec["id"]
        if not dest.exists():
            res = subprocess.run([git_exe, "clone", "--depth", "1", spec["url"], str(dest)], capture_output=True, text=True, check=False)
            if res.returncode != 0:
                actions.append(f"Companion clone skipped ({spec['id']}): git clone returned {res.returncode}")
                continue
            actions.append(f"Cloned {spec['id']} ({spec['license']}) -> {dest}")

        # Wire companion skill folders when applicable
        if spec["id"] == "herk-edit-kit" and (dest / ".claude" / "skills").exists():
            for sub in (dest / ".claude" / "skills").iterdir():
                if sub.is_dir() and (sub / "SKILL.md").exists():
                    _copy_skill_tree(sub, sub.name, roots)
        elif spec["id"] == "craft-anything" and (dest / "crates" / "setup" / "src" / "skill.md").exists():
            for root in roots:
                d = root / "craft-anything"
                d.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest / "crates" / "setup" / "src" / "skill.md", d / "SKILL.md")
        elif spec["id"] == "FreeVideo":
            fv_skill = (
                "---\nname: freevideo\ndescription: Local MiniMax H3 video generation (requires >= 8 GB VRAM NVIDIA GPU or Apple Silicon).\n---\n"
                f"# FreeVideo (FlashML-org/FreeVideo)\nLocal checkout: `{dest}`\nCheck GPU readiness via `python scripts/extended_tools_bridge.py --status`.\n"
            )
            for root in roots:
                d = root / "freevideo"
                d.mkdir(parents=True, exist_ok=True)
                (d / "SKILL.md").write_text(fv_skill, encoding="utf-8")
        elif spec["skill_name"]:
            _copy_skill_tree(dest, spec["skill_name"], roots)

        # Tool-specific local runtime hookups
        if spec["id"] == "harness2" and venv_py and not check_python_module(str(venv_py), "harness2"):
            subprocess.run(
                ([uv, "pip", "install", "--python", str(venv_py), "-e", str(dest)] if uv else [str(venv_py), "-m", "pip", "install", "-e", str(dest)]),
                check=False,
            )
        elif spec["id"] in ("line-art-animation", "take-one") and npm_cmd and (dest / "package.json").exists() and not (dest / "node_modules").exists():
            subprocess.run([npm_cmd, "install", "--no-audit", "--no-fund"], cwd=str(dest), check=False)
        elif spec["id"] == "gemini-mcp" and npm_cmd and (USER_MOTION_DIR / "package.json").exists():
            if not find_motion_package("@rlabs-inc/gemini-mcp"):
                subprocess.run([npm_cmd, "install", "--no-audit", "--no-fund", "@rlabs-inc/gemini-mcp"], cwd=str(USER_MOTION_DIR), check=False)
            if os.name == "nt":
                (bin_dir / "gemini-mcp.cmd").write_text(f'@echo off\r\nnode "{USER_MOTION_DIR / "node_modules" / "@rlabs-inc" / "gemini-mcp" / "dist" / "index.js"}" %*\r\n', encoding="utf-8")
                (bin_dir / "gcli.cmd").write_text(f'@echo off\r\nnode "{USER_MOTION_DIR / "node_modules" / "@rlabs-inc" / "gemini-mcp" / "dist" / "cli.js"}" %*\r\n', encoding="utf-8")
            else:
                for bn, jsf in (("gemini-mcp", "index.js"), ("gcli", "cli.js")):
                    wp = bin_dir / bn
                    wp.write_text(f'#!/usr/bin/env sh\nexec node "{USER_MOTION_DIR / "node_modules" / "@rlabs-inc" / "gemini-mcp" / "dist" / jsf}" "$@"\n', encoding="utf-8")
                    wp.chmod(0o755)

    return actions


def install_voices_stack(voices_dir: str | None = None, run_smoke_test: bool = True) -> list[str]:
    """Install Indic Parler-TTS in its own isolated venv & run a 5s Hindi smoke test with graceful fallback."""
    actions: list[str] = []
    if voices_dir:
        vd = Path(voices_dir).resolve()
        vd.mkdir(parents=True, exist_ok=True)
        cfg = {"venvs_dir": str(vd / "venvs"), "src_dir": str(vd / "src"), "hf_home": str(vd / "hf_cache")}
        voice_engine.VOICE_PATHS_FILE.parent.mkdir(parents=True, exist_ok=True)
        voice_engine.VOICE_PATHS_FILE.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        actions.append(f"Configured isolated voice storage root -> {vd}")

    paths = voice_engine.get_voice_storage_dirs()
    parler_venv = paths["parler_venv"]
    src_dir = paths["src_dir"]
    hf_home = paths["hf_home"]
    for d in (paths["venvs_dir"], src_dir, hf_home):
        d.mkdir(parents=True, exist_ok=True)

    uv = shutil.which("uv")
    git_exe = shutil.which("git")
    py_in_venv = (parler_venv / "Scripts" / "python.exe") if os.name == "nt" else (parler_venv / "bin" / "python")

    if not voice_engine.is_indic_parler_installed():
        if not py_in_venv.exists():
            if uv:
                subprocess.run([uv, "venv", str(parler_venv), "--python", "3.11"], check=False)
            else:
                subprocess.run([sys.executable, "-m", "venv", str(parler_venv)], check=False)
            actions.append(f"Created isolated Indic Parler-TTS venv at {parler_venv}")

        at_dir = src_dir / "audiotools"
        pt_dir = src_dir / "parler-tts"
        if git_exe:
            if not at_dir.exists():
                subprocess.run([git_exe, "-c", "filter.lfs.smudge=cat", "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false", "clone", "--depth", "1", "https://github.com/descriptinc/audiotools.git", str(at_dir)], check=False)
            if not pt_dir.exists():
                subprocess.run([git_exe, "clone", "--depth", "1", "https://github.com/huggingface/parler-tts.git", str(pt_dir)], check=False)

        if py_in_venv.exists() and at_dir.exists() and pt_dir.exists():
            def _pip(*pkg_args: str) -> None:
                cmd = ([uv, "pip", "install", "--python", str(py_in_venv), *pkg_args] if uv else [str(py_in_venv), "-m", "pip", "install", *pkg_args])
                subprocess.run(cmd, check=False)

            _pip("torch", "torchaudio")
            _pip("-e", str(at_dir), "transformers==4.46.1", "sentencepiece==0.2.0", "protobuf>=4.0.0,<5.0.0", "soundfile", "numpy", "huggingface_hub", "einops", "accelerate")
            _pip("--no-deps", "descript-audio-codec", "-e", str(pt_dir))
            actions.append("Installed Indic Parler-TTS isolated dependencies")

    if run_smoke_test:
        smoke_txt = "नमस्ते, यह एडिटब्रो की नई हिंदी आवाज़ का पाँच सेकंड का परीक्षण है।"
        with tempfile.TemporaryDirectory(prefix="editbro_vsmoke_") as td:
            smoke_wav = Path(td) / "smoke.wav"
            try:
                res = voice_engine.synthesize(smoke_txt, "Rohit", "calm cinematic", smoke_wav, preferred_engine="indic_parler")
                eng = res.get("engine")
                if eng == "indic_parler":
                    actions.append(f"5s Hindi smoke test PASSED via indic_parler ({res.get('duration_sec')}s audio, wall {res.get('total_wall_sec')}s)")
                else:
                    fail_notes = [f"{a['engine']}: {a.get('reason', 'failed')}" for a in res.get("attempts", []) if a.get("status") == "failed"]
                    actions.append(
                        f"5s Hindi smoke test fell back to {eng} ({res.get('duration_sec')}s audio). Reason: {'; '.join(fail_notes)}. "
                        "Ensure access is accepted on https://huggingface.co/ai4bharat/indic-parler-tts and HF_TOKEN is set."
                    )
            except Exception as exc:
                actions.append(f"5s Hindi smoke test failed cleanly: {exc}")

    return actions


def collect_report() -> dict:
    ffmpeg, ffprobe = find_ffmpeg_pair()
    venv_py = get_venv_python()
    active_py = str(venv_py) if venv_py else sys.executable

    py_mods = {
        "pillow": check_python_module(active_py, "PIL"),
        "numpy": check_python_module(active_py, "numpy"),
        "opencv": check_python_module(active_py, "cv2"),
        "faster_whisper": check_python_module(active_py, "faster_whisper"),
        "edge_tts": check_python_module(active_py, "edge_tts"),
        "mediapipe": check_python_module(active_py, "mediapipe"),
        "manim": check_python_module(active_py, "manim"),
        "librosa": check_python_module(active_py, "librosa"),
        "harness2": check_python_module(active_py, "harness2"),
    }

    pw_pkg = find_playwright_node_pkg()
    hw_enc = find_hardware_h264_encoder(ffmpeg)[0] if ffmpeg else None
    browser_exe = find_browser_executable()
    node_exe = shutil.which("node")
    forma_cmd = find_forma_command()
    rapier_pkg = find_motion_package("@react-three/rapier") or find_motion_package("@dimforge/rapier3d-compat")
    pixelfx_pkg = find_motion_package("pixelfx")
    shotcraft_skill = find_external_skill_dir("video-shotcraft")
    effects_skill = find_effects_skill_dir()
    herk_kit = find_herk_kit_dir()
    shorts_skill = find_animated_shorts_skill_dir()
    explainer_skill = find_explainer_skill_dir()
    talkcraft_skill = find_talkcraft_skill_dir()
    line_art_skill = find_line_art_skill_dir()
    gemini_mcp_cmd = find_gemini_mcp_command()
    craft_skill = find_craft_anything_dir()
    freevideo_dir = find_freevideo_dir()
    take_one_dir = find_take_one_dir()

    tools = {
        "python": platform.python_version(),
        "editbro_venv_python": str(venv_py) if venv_py else None,
        "uv": shutil.which("uv"),
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "hardware_h264_encoder": hw_enc,
        "node": node_exe,
        "npx": shutil.which("npx.cmd" if os.name == "nt" else "npx"),
        "playwright_runtime": str(pw_pkg) if pw_pkg else None,
        "react_three_rapier": str(rapier_pkg) if rapier_pkg else None,
        "pixelfx": str(pixelfx_pkg) if pixelfx_pkg else None,
        "forma_cli": " ".join(forma_cmd) if forma_cmd else None,
        "video_shotcraft_skill": str(shotcraft_skill) if shotcraft_skill else None,
        "claude_video_effects_skill": str(effects_skill) if effects_skill else None,
        "herk_edit_kit": str(herk_kit) if herk_kit else None,
        "claude_animated_shorts_skill": str(shorts_skill) if shorts_skill else None,
        "anything2explainer_skill": str(explainer_skill) if explainer_skill else None,
        "video_talkcraft_skill": str(talkcraft_skill) if talkcraft_skill else None,
        "line_art_animation": str(line_art_skill) if line_art_skill else None,
        "gemini_mcp": " ".join(gemini_cmd) if (gemini_cmd := gemini_mcp_cmd) else None,
        "craft_anything_skill": str(craft_skill) if craft_skill else None,
        "freevideo": str(freevideo_dir) if freevideo_dir else None,
        "take_one_skill": str(take_one_dir) if take_one_dir else None,
        "browser_headless": browser_exe,
        "blender": find_blender_executable(),
        "after_effects": find_after_effects_executable(),
        "whisper_cli": shutil.which("whisper-cli") or shutil.which("whisper-cli.exe"),
        "rea_video_cli": shutil.which("rea-video") or next(
            (str(p) for p in (
                USER_HOME / "rea-video-venv" / "Scripts" / "rea-video.exe",
                USER_HOME / "rea-video-venv" / "bin" / "rea-video",
                USER_HOME / "bin" / "rea-video.cmd",
            ) if p.exists()),
            None,
        ),
    }

    hf_cache = Path.home() / ".cache" / "huggingface" / "hub"
    whisper_cached = hf_cache.exists() and any(hf_cache.glob("models--Systran--faster-whisper-*"))
    fonts_cached = sorted(p.name for p in USER_FONTS_DIR.glob("*") if p.suffix.lower() in (".woff2", ".ttf", ".otf")) if USER_FONTS_DIR.exists() else []
    core_ready = bool(ffmpeg and py_mods["pillow"] and py_mods["numpy"])
    motion_60fps_ready = bool(node_exe and pw_pkg and browser_exe and ffmpeg)
    return {
        "name": f"{CREDITS['name']} v{get_version()}",
        "creator": CREDITS["creator"],
        "co_creator": CREDITS["co_creator"],
        "platform": {"os": platform.system(), "release": platform.release(), "arch": platform.machine()},
        "core_ready": core_ready,
        "motion_60fps_ready": motion_60fps_ready,
        "indic_parler_ready": voice_engine.is_indic_parler_installed(),
        "indicf5_ready": voice_engine.is_indicf5_installed(),
        "whisper_model_cached": whisper_cached,
        "tools": tools,
        "python_modules": py_mods,
        "fonts_cached": fonts_cached,
        "styles_available": list_styles(),
        "onboarding": check_onboarding_state(),
    }


def print_about() -> None:
    v = get_version()
    c = CREDITS["creator"]
    co = CREDITS["co_creator"]
    print(f"EditBro v{v} — by {c['name']} & Co-Creator {co['name']}")
    print(f"  Lead Creator : {c['name']} | {c['portfolio']}")
    print(f"  DM / Help    : {c['instagram']}")
    print(f"  Behance      : {c['behance']}")
    print(f"  Co-Creator   : {co['name']} ({co['role']}) | {co['behance']}")
    print(f"  GitHub       : {c['github']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro environment doctor & auto-bootstrap")
    parser.add_argument("--auto-install", action="store_true", help="Install missing free core dependencies into ~/.editbro/venv")
    parser.add_argument("--extras", action="store_true", help="Also install optional librosa, manim, Rapier & PixelFX creative packages")
    parser.add_argument("--install-companions", action="store_true", help="Clone & wire permissive MIT/Apache companion skills into ~/.editbro/vendor_sources")
    parser.add_argument("--install-noncommercial", action="store_true", help="Also clone PolyForm Noncommercial / GPL companions (personal/non-commercial use)")
    parser.add_argument("--full", action="store_true", help="All-in-one permissive setup: --auto-install + --extras + --install-companions + --prewarm-whisper")
    parser.add_argument("--voices", action="store_true", help="Install Indic Parler-TTS isolated venv & run 5s Hindi smoke test (needs ~3.5 GB HF model & HF_TOKEN)")
    parser.add_argument("--voices-dir", help="Optional custom folder for isolated TTS venvs and HF weights cache (e.g. D:\\editbro_voices)")
    parser.add_argument("--prewarm-whisper", action="store_true", help="Also pre-download faster-whisper 'base' model (~140MB) for offline ASR")
    parser.add_argument("--about", action="store_true", help="Show creator credits and help links")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if args.about:
        print_about()
        return 0

    do_core = args.auto_install or args.prewarm_whisper or args.extras or args.full
    do_extras = args.extras or args.full
    do_whisper = args.prewarm_whisper or args.full
    do_comp = args.install_companions or args.full

    actions: list[str] = []
    if do_core:
        actions.extend(auto_install_core(prewarm_whisper=do_whisper, install_extras=do_extras))
    if do_comp or args.install_noncommercial:
        actions.extend(install_companion_ecosystem(install_permissive=do_comp, install_noncommercial=args.install_noncommercial))
    if args.voices:
        actions.extend(install_voices_stack(voices_dir=args.voices_dir, run_smoke_test=True))

    report = collect_report()
    if actions:
        report["bootstrap_actions"] = actions

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_about()
        print("-" * 60)
        print(f"OS          : {report['platform']['os']} ({report['platform']['arch']})")
        print(f"Core Ready  : {report['core_ready']}")
        print(f"Motion 60fps: {report['motion_60fps_ready']}")
        print(f"Styles Pack : {len(report['styles_available'])} styles loaded")
        print(f"Fonts Cache : {len(report['fonts_cached'])} offline fonts")
        print("Tools       :")
        for k, v in report["tools"].items():
            print(f"  - {k:20s}: {v or 'missing'}")
        print("Python Mods :")
        for k, v in report["python_modules"].items():
            print(f"  - {k:20s}: {'ok' if v else 'missing'}")
        if actions:
            print("Bootstrap   :")
            for a in actions:
                print(f"  * {a}")
        ob = report.get("onboarding") or {}
        if ob.get("suggested_prompts"):
            print("Next Step   :")
            print(f"  State: {ob.get('state')} — try asking in chat: " + " | ".join(f'\"{p}\"' for p in ob["suggested_prompts"]))
    return 0 if report["core_ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
