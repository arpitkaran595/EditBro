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
    find_companion_dir,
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
    {"id": "huashu-motion", "url": "https://github.com/alchaincyf/huashu-motion.git", "tier": "permissive", "license": "MIT", "skill_name": "huashu-motion", "skill_subpath": "skills/huashu-motion"},
    {"id": "rossark-motion-skill", "url": "https://github.com/rossark0/rossark-motion-skill.git", "tier": "permissive", "license": "MIT", "skill_name": "rossark-motion-skill", "skill_subpath": "."},
    {"id": "reanimate", "url": "https://github.com/NiazMorshed2007/reanimate.git", "tier": "permissive", "license": "MIT", "skill_name": "reanimate", "skill_subpath": "skills/reanimate"},
    {"id": "argo", "url": "https://github.com/shreyaskarnik/argo.git", "tier": "permissive", "license": "MIT", "skill_name": "argo-guide", "skill_subpath": "skills/argo-guide"},
    {"id": "explainroo", "url": "https://github.com/vincentsch/explainroo.git", "tier": "permissive", "license": "MIT", "skill_name": "explainroo", "skill_subpath": "skills/explainroo"},
    {"id": "video-director", "url": "https://github.com/win4r/video-director.git", "tier": "permissive", "license": "MIT", "skill_name": "video-director", "skill_subpath": "video-director"},
    {"id": "motion-design-skill", "url": "https://github.com/lottiefiles/motion-design-skill.git", "tier": "permissive", "license": "MIT", "skill_name": "motion-design", "skill_subpath": "skills/motion-design"},
    {"id": "papercraft", "url": "https://github.com/xikhar/papercraft.git", "tier": "permissive", "license": "MIT", "skill_name": "papercraft", "skill_subpath": "skills/papercraft"},
    {"id": "mg-styles-15", "url": "https://github.com/Vincentwei1021/mg-styles-15.git", "tier": "permissive", "license": "MIT", "skill_name": None, "sparse_exclude": ["demos/", "assets/"]},
    {"id": "earshot", "url": "https://github.com/Leonxlnx/earshot.git", "tier": "permissive", "license": "MIT", "skill_name": "earshot", "skill_subpath": "skills/earshot", "extra_skills": {"real-sound": "skills/real-sound"}},
    {"id": "humanizer", "url": "https://github.com/blader/humanizer.git", "tier": "permissive", "license": "MIT", "skill_name": "humanizer", "skill_subpath": "."},
    {"id": "i-have-adhd", "url": "https://github.com/ayghri/i-have-adhd.git", "tier": "permissive", "license": "MIT", "skill_name": "i-have-adhd", "skill_subpath": "skills/i-have-adhd"},
    {"id": "marketingskills", "url": "https://github.com/coreyhaines31/marketingskills.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills"},
    {"id": "gsap-skills", "url": "https://github.com/greensock/gsap-skills.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills"},
    {"id": "emilkowalski-skills", "url": "https://github.com/emilkowalski/skills.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills"},
    {"id": "hyperframes", "url": "https://github.com/heygen-com/hyperframes.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": None, "subskills_dir": "skills", "sparse_include": ["skills", "LICENSE"], "disable_lfs": True},
    {"id": "davinci-resolve-skills", "url": "https://github.com/ChaiWithJai/davinci-resolve-claude-skills.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills"},
    {"id": "vladmdgolam-agent-skills", "url": "https://github.com/vladmdgolam/agent-skills.git", "tier": "permissive", "license": "MIT", "skill_name": "blender-mcp", "skill_subpath": "skills/blender-mcp", "extra_skills": {"cinema4d-mcp": "skills/cinema4d-mcp", "threejs-perf-loading": "skills/threejs-perf-loading", "fluid-interfaces": "skills/fluid-interfaces"}},
    {"id": "atlas-agent-teams", "url": "https://github.com/monumentalsystems/atlas-agent-teams.git", "tier": "permissive", "license": "MIT", "skill_name": "blender-3d-workflow", "skill_subpath": "teams/3d-design/skills/blender", "sparse_include": ["teams/3d-design/skills/blender", "LICENSE"]},
    {"id": "ecc-motion", "url": "https://github.com/affaan-m/everything-claude-code.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills", "sparse_include": ["skills/blender-motion-state-inspection", "skills/motion-advanced", "skills/motion-patterns", "skills/video-editing", "LICENSE"]},
    {"id": "cut-video", "url": "https://github.com/louisedesadeleer/cut-video.git", "tier": "permissive", "license": "MIT", "skill_name": "cut-video", "skill_subpath": "."},
    {"id": "daymade-video-skills", "url": "https://github.com/daymade/claude-code-skills.git", "tier": "permissive", "license": "MIT", "skill_name": "video-comparer", "skill_subpath": "video-comparer", "sparse_include": ["video-comparer", "asr-transcribe-to-text", "youtube-downloader", "LICENSE"]},
    {"id": "01coder-agent-skills", "url": "https://github.com/sugarforever/01coder-agent-skills.git", "tier": "permissive", "license": "MIT", "skill_name": "subtitle-correction", "skill_subpath": "skills/subtitle-correction", "extra_skills": {"producing-video": "skills/producing-video", "slides-video": "skills/slides-video", "video-planner": "skills/video-planner"}},
    {"id": "alirezarezvani-video", "url": "https://github.com/alirezarezvani/claude-skills.git", "tier": "permissive", "license": "MIT", "skill_name": "demo-video", "skill_subpath": "engineering/demo-video/skills/demo-video", "extra_skills": {"video-animatic": "video/skills/video-animatic", "video-beat-board": "video/skills/video-beat-board", "video-conform": "video/skills/video-conform"}, "sparse_include": ["engineering/demo-video", "video", "LICENSE"]},
    {"id": "claude-code-video-toolkit", "url": "https://github.com/digitalsamba/claude-code-video-toolkit.git", "tier": "permissive", "license": "MIT", "skill_name": "video-toolkit", "skill_subpath": "skills/video-toolkit", "subskills_dir": ".claude/skills", "sparse_exclude": ["demos/", "examples/", "assets/"]},
    {"id": "motion-graphics-skills", "url": "https://github.com/charlie947/motion-graphics-skills.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": "skills"},
    {"id": "stageshow", "url": "https://github.com/benjitaylor/skills.git", "tier": "permissive", "license": "MIT", "skill_name": "stageshow", "skill_subpath": "stageshow", "sparse_include": ["stageshow"]},
    {"id": "agent-reach", "url": "https://github.com/Panniantong/agent-reach.git", "tier": "permissive", "license": "MIT", "skill_name": "agent-reach", "skill_subpath": "agent_reach/skill", "sparse_include": ["agent_reach", "LICENSE", "pyproject.toml", "README.md"]},
    {"id": "cinematic-skill", "url": "https://github.com/Moh4696/cinematic-skill.git", "tier": "permissive", "license": "MIT", "skill_name": "cinematic-film", "skill_subpath": "skills/cinematic-film", "sparse_include": ["skills/cinematic-film", "LICENSE", "requirements.txt"]},
    {"id": "teardown", "url": "https://github.com/elvarofficial/teardown.git", "tier": "permissive", "license": "MIT", "skill_name": "teardown", "skill_subpath": "."},
    {"id": "cinetic", "url": "https://github.com/Leonxlnx/cinetic.git", "tier": "permissive", "license": "MIT", "skill_name": "cinetic", "skill_subpath": "skills/cinetic", "sparse_include": ["skills/cinetic", "LICENSE"]},
    {"id": "huashu-art-motion", "url": "https://github.com/alchaincyf/huashu-art-motion.git", "tier": "permissive", "license": "MIT", "skill_name": "huashu-art-motion", "skill_subpath": "."},
    {"id": "motionmaxxing", "url": "https://github.com/Tejashmakwana/motionmaxxing.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": "motionmaxxing", "skill_subpath": "."},
    {"id": "anidoodle", "url": "https://github.com/alexgreensh/anidoodle.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": "anidoodle", "skill_subpath": "skills/anidoodle", "sparse_include": ["skills/anidoodle", "LICENSE"]},
    {"id": "pixelfx", "url": "https://github.com/patch-gg/pixelfx.git", "tier": "permissive", "license": "MIT", "skill_name": "pixelfx"},
    {"id": "video-shotcraft", "url": "https://github.com/Vincentwei1021/video-shotcraft.git", "tier": "permissive", "license": "Apache-2.0", "skill_name": "video-shotcraft"},
    {"id": "herk-edit-kit", "url": "https://github.com/nateherkai/herk-edit-kit.git", "tier": "permissive", "license": "MIT", "skill_name": None, "subskills_dir": ".claude/skills"},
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
            lfs_flags = ["-c", "filter.lfs.smudge=cat", "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false"] if spec.get("disable_lfs") else []
            if spec.get("sparse_exclude") or spec.get("sparse_include"):
                res = subprocess.run([git_exe, *lfs_flags, "clone", "--depth", "1", "--filter=blob:none", "--no-checkout", spec["url"], str(dest)], capture_output=True, text=True, check=False)
                if res.returncode == 0:
                    if spec.get("sparse_exclude"):
                        excludes = [f"!{e}" for e in spec["sparse_exclude"]]
                        subprocess.run([git_exe, "-C", str(dest), "sparse-checkout", "set", "--no-cone", "/*", *excludes], capture_output=True, check=False)
                    else:
                        subprocess.run([git_exe, "-C", str(dest), "sparse-checkout", "set", *spec["sparse_include"]], capture_output=True, check=False)
                    subprocess.run([git_exe, "-C", str(dest), *lfs_flags, "checkout"], capture_output=True, check=False)
            else:
                res = subprocess.run([git_exe, *lfs_flags, "clone", "--depth", "1", spec["url"], str(dest)], capture_output=True, text=True, check=False)
            if res.returncode != 0:
                actions.append(f"Companion clone skipped ({spec['id']}): git clone returned {res.returncode}")
                continue
            actions.append(f"Cloned {spec['id']} ({spec['license']}) -> {dest}")

        # Wire companion skill folders cleanly via catalog metadata
        subskills_dir = spec.get("subskills_dir")
        if subskills_dir and (dest / subskills_dir).exists():
            for sub in (dest / subskills_dir).iterdir():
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
        elif spec["id"] == "agent-reach":
            skill_src = dest / "agent_reach" / "skill"
            _copy_skill_tree(skill_src, "agent-reach", roots)
            en_skill = skill_src / "SKILL_en.md"
            if en_skill.exists():
                for root in roots:
                    dst_md = root / "agent-reach" / "SKILL.md"
                    if dst_md.parent.exists() and not (dst_md.parent.is_symlink()):
                        shutil.copy2(en_skill, dst_md)
        elif spec["skill_name"]:
            subpath = spec.get("skill_subpath", ".")
            skill_src = dest if subpath == "." else (dest / subpath)
            _copy_skill_tree(skill_src, spec["skill_name"], roots)

        for extra_name, extra_rel in (spec.get("extra_skills") or {}).items():
            _copy_skill_tree(dest / extra_rel, extra_name, roots)

        # Tool-specific local runtime hookups
        if spec["id"] == "agent-reach":
            ar_bin = shutil.which("agent-reach") or shutil.which("agent-reach.exe")
            local_ar = Path.home() / ".local" / "bin" / ("agent-reach.exe" if os.name == "nt" else "agent-reach")
            if not ar_bin and local_ar.exists():
                ar_bin = str(local_ar)
            if not ar_bin and uv:
                subprocess.run([uv, "tool", "install", "--from", str(dest), "agent-reach"], check=False)
                if local_ar.exists():
                    ar_bin = str(local_ar)
                else:
                    ar_bin = shutil.which("agent-reach") or shutil.which("agent-reach.exe")
                if ar_bin:
                    actions.append("Installed isolated Panniantong/agent-reach CLI via uv")
            if ar_bin:
                if os.name == "nt":
                    (bin_dir / "agent-reach.cmd").write_text(f'@echo off\r\n"{ar_bin}" %*\r\n', encoding="utf-8")
                else:
                    wp = bin_dir / "agent-reach"
                    wp.write_text(f'#!/usr/bin/env sh\nexec "{ar_bin}" "$@"\n', encoding="utf-8")
                    wp.chmod(0o755)
        elif spec["id"] == "cinematic-skill" and venv_py and not check_python_module(str(venv_py), "skia"):
            subprocess.run(
                ([uv, "pip", "install", "--python", str(venv_py), "skia-python>=87.6"] if uv else [str(venv_py), "-m", "pip", "install", "skia-python>=87.6"]),
                check=False,
            )
            actions.append("Installed skia-python for Moh4696/cinematic-skill into EditBro isolated venv")
        elif spec["id"] == "harness2" and venv_py and not check_python_module(str(venv_py), "harness2"):
            subprocess.run(
                ([uv, "pip", "install", "--python", str(venv_py), "-e", str(dest)] if uv else [str(venv_py), "-m", "pip", "install", "-e", str(dest)]),
                check=False,
            )
        elif spec["id"] == "earshot" and venv_py and not check_python_module(str(venv_py), "earshot"):
            subprocess.run(
                ([uv, "pip", "install", "--python", str(venv_py), "-e", str(dest)] if uv else [str(venv_py), "-m", "pip", "install", "-e", str(dest)]),
                check=False,
            )
            actions.append("Installed zero-model earshot SFX engine into EditBro isolated venv")
            if os.name == "nt":
                (bin_dir / "earshot.cmd").write_text(f'@echo off\r\n"{venv_py}" -m earshot %*\r\n', encoding="utf-8")
            else:
                wp = bin_dir / "earshot"
                wp.write_text(f'#!/usr/bin/env sh\nexec "{venv_py}" -m earshot "$@"\n', encoding="utf-8")
                wp.chmod(0o755)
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
        "earshot": check_python_module(active_py, "earshot"),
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
        "huashu_motion_skill": str(p) if (p := find_companion_dir("huashu-motion", "huashu-motion", "skills/huashu-motion")) else None,
        "rossark_motion_skill": str(p) if (p := find_companion_dir("rossark-motion-skill", "rossark-motion-skill")) else None,
        "reanimate_skill": str(p) if (p := find_companion_dir("reanimate", "reanimate", "skills/reanimate")) else None,
        "argo_guide_skill": str(p) if (p := find_companion_dir("argo", "argo-guide", "skills/argo-guide")) else None,
        "explainroo_skill": str(p) if (p := find_companion_dir("explainroo", "explainroo", "skills/explainroo")) else None,
        "video_director_skill": str(p) if (p := find_companion_dir("video-director", "video-director", "video-director")) else None,
        "motion_design_skill": str(p) if (p := find_companion_dir("motion-design-skill", "motion-design", "skills/motion-design")) else None,
        "papercraft_skill": str(p) if (p := find_companion_dir("papercraft", "papercraft", "skills/papercraft")) else None,
        "mg_styles_15": str(p) if (p := find_companion_dir("mg-styles-15")) else None,
        "earshot_skill": str(p) if (p := find_companion_dir("earshot", "earshot", "skills/earshot")) else None,
        "humanizer_skill": str(p) if (p := find_companion_dir("humanizer", "humanizer")) else None,
        "i_have_adhd_skill": str(p) if (p := find_companion_dir("i-have-adhd", "i-have-adhd", "skills/i-have-adhd")) else None,
        "marketingskills": str(p) if (p := find_companion_dir("marketingskills", "marketing-ideas")) else None,
        "gsap_skills": str(p) if (p := find_companion_dir("gsap-skills", "gsap-core", "skills/gsap-core")) else None,
        "emilkowalski_skills": str(p) if (p := find_companion_dir("emilkowalski-skills", "choreograph", "skills/choreograph")) else None,
        "hyperframes_skills": str(p) if (p := find_companion_dir("hyperframes", "hyperframes", "skills/hyperframes")) else None,
        "davinci_resolve_skills": str(p) if (p := find_companion_dir("davinci-resolve-skills", "davinci-resolve-color-grade-webcam", "skills/davinci-resolve-color-grade-webcam")) else None,
        "blender_mcp_skill": str(p) if (p := find_companion_dir("vladmdgolam-agent-skills", "blender-mcp", "skills/blender-mcp")) else None,
        "blender_3d_workflow": str(p) if (p := find_companion_dir("atlas-agent-teams", "blender-3d-workflow", "teams/3d-design/skills/blender")) else None,
        "ecc_motion_skills": str(p) if (p := find_companion_dir("ecc-motion", "blender-motion-state-inspection", "skills/blender-motion-state-inspection")) else None,
        "cut_video_skill": str(p) if (p := find_companion_dir("cut-video", "cut-video")) else None,
        "video_comparer_skill": str(p) if (p := find_companion_dir("daymade-video-skills", "video-comparer", "video-comparer")) else None,
        "subtitle_correction_skill": str(p) if (p := find_companion_dir("01coder-agent-skills", "subtitle-correction", "skills/subtitle-correction")) else None,
        "demo_video_skills": str(p) if (p := find_companion_dir("alirezarezvani-video", "demo-video", "engineering/demo-video/skills/demo-video")) else None,
        "claude_code_video_toolkit": str(p) if (p := find_companion_dir("claude-code-video-toolkit", "video-toolkit", "skills/video-toolkit")) else None,
        "motion_graphics_skills": str(p) if (p := find_companion_dir("motion-graphics-skills", "apple-launch-film", "skills/apple-launch-film")) else None,
        "stageshow_skill": str(p) if (p := find_companion_dir("stageshow", "stageshow", "stageshow")) else None,
        "cinematic_film_skill": str(p) if (p := find_companion_dir("cinematic-skill", "cinematic-film", "skills/cinematic-film")) else None,
        "teardown_skill": str(p) if (p := find_companion_dir("teardown", "teardown", ".")) else None,
        "cinetic_skill": str(p) if (p := find_companion_dir("cinetic", "cinetic", "skills/cinetic")) else None,
        "huashu_art_motion_skill": str(p) if (p := find_companion_dir("huashu-art-motion", "huashu-art-motion", ".")) else None,
        "motionmaxxing_skill": str(p) if (p := find_companion_dir("motionmaxxing", "motionmaxxing", ".")) else None,
        "anidoodle_skill": str(p) if (p := find_companion_dir("anidoodle", "anidoodle", "skills/anidoodle")) else None,
        "motion_design_3d_local": str(p) if (p := find_companion_dir("motion-design-3d", "motion-design-3d", ".")) else None,
        "master_animated_shorts_local": str(p) if (p := find_companion_dir("master-animated-shorts", "master-animated-shorts", ".")) else None,
        "skia_python": check_python_module(str(venv_py), "skia") if venv_py else False,
        "agent_reach_skill": str(p) if (p := find_companion_dir("agent-reach", "agent-reach", "agent_reach/skill")) else None,
        "agent_reach_cli": (
            shutil.which("agent-reach")
            or shutil.which("agent-reach.exe")
            or (str(p) if (p := Path.home() / ".local" / "bin" / ("agent-reach.exe" if os.name == "nt" else "agent-reach")).exists() else None)
        ),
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
