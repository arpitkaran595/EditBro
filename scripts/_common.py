"""Shared cross-platform utilities for EditBro scripts."""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
STYLES_DIR = REPO_ROOT / "styles"
USER_HOME = Path.home() / ".editbro"
USER_STYLES_DIR = USER_HOME / "styles"
USER_VENV_DIR = USER_HOME / "venv"
USER_MOTION_DIR = USER_HOME / "motion-runtime"
USER_FONTS_DIR = USER_HOME / "fonts"
USER_PROFILE_PATH = USER_HOME / "profile.json"
ENGINES_DIR = REPO_ROOT / "engines"

CREDITS = {
    "name": "EditBro",
    "version_file": REPO_ROOT / "VERSION",
    "creator": {
        "name": "Arpit Ak",
        "portfolio": "https://arpitkaran595.github.io/arpit-portfolio/",
        "instagram": "https://instagram.com/i_am__arpittt",
        "behance": "https://www.behance.net/arpit-designs/projects",
        "github": "https://github.com/arpitkaran595/EditBro",
    },
    "co_creator": {
        "name": "Shubham Sachdeva",
        "role": "Co-Creator & Tester",
        "behance": "https://www.behance.net/shubhamsachdeva6",
    },
}


def get_version() -> str:
    try:
        return CREDITS["version_file"].read_text(encoding="utf-8").strip()
    except OSError:
        return "1.0.0"


def get_venv_python() -> Path | None:
    if os.name == "nt":
        candidate = USER_VENV_DIR / "Scripts" / "python.exe"
    else:
        candidate = USER_VENV_DIR / "bin" / "python"
    return candidate if candidate.exists() else None


def find_browser_executable() -> str | None:
    """Locate Chrome, Chromium, or Edge across Windows, macOS, and Linux."""
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(name)
        if found:
            return found

    candidates: list[Path] = []
    system = platform.system()
    if system == "Windows":
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_var)
            if not base:
                continue
            b = Path(base)
            candidates.extend([
                b / "Google/Chrome/Application/chrome.exe",
                b / "Microsoft/Edge/Application/msedge.exe",
                b / "BraveSoftware/Brave-Browser/Application/brave.exe",
            ])
    elif system == "Darwin":
        candidates.extend([
            Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
            Path("/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"),
            Path("/Applications/Chromium.app/Contents/MacOS/Chromium"),
        ])
    else:
        candidates.extend([
            Path("/usr/bin/google-chrome"),
            Path("/usr/bin/chromium"),
            Path("/usr/bin/chromium-browser"),
            Path("/snap/bin/chromium"),
        ])

    for path in candidates:
        if path.exists():
            return str(path)

    # Check Playwright-managed Chromium cache as fallback on bare VMs without system Chrome/Edge
    pw_cache = (
        Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "ms-playwright"
        if system == "Windows"
        else Path.home() / (".cache/ms-playwright" if system != "Darwin" else "Library/Caches/ms-playwright")
    )
    if pw_cache.exists():
        patterns = ["chromium-*/chrome-win*/chrome.exe"] if system == "Windows" else (
            ["chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/*"] if system == "Darwin"
            else ["chromium-*/chrome-linux*/chrome"]
        )
        for pat in patterns:
            for found in sorted(pw_cache.glob(pat), reverse=True):
                if found.is_file():
                    return str(found)
    return None


def find_blender_executable() -> str | None:
    """Locate Blender across PATH and standard Windows/macOS/Linux install folders."""
    found = shutil.which("blender")
    if found:
        return found
    system = platform.system()
    if system == "Windows":
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
            base = os.environ.get(env_var)
            if not base:
                continue
            bf = Path(base) / "Blender Foundation"
            if bf.exists():
                exes = sorted(bf.glob("Blender*/blender.exe"), reverse=True)
                if exes:
                    return str(exes[0])
    elif system == "Darwin":
        p = Path("/Applications/Blender.app/Contents/MacOS/Blender")
        if p.exists():
            return str(p)
    else:
        for p in (Path("/usr/bin/blender"), Path("/snap/bin/blender")):
            if p.exists():
                return str(p)
    return None


def find_ffmpeg_pair() -> tuple[str | None, str | None]:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return ffmpeg, ffprobe
    # Fallback to imageio-ffmpeg if installed in venv
    venv_py = get_venv_python()
    if not ffmpeg and venv_py:
        try:
            out = subprocess.check_output(
                [str(venv_py), "-c", "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())"],
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()
            if out and Path(out).exists():
                ffmpeg = out
        except Exception:
            pass
    return ffmpeg, ffprobe


def escape_ffmpeg_filter_path(path: Path | str) -> str:
    """Escape a filesystem path cleanly for FFmpeg filter arguments (ass/subtitles) on all OSes."""
    resolved = str(Path(path).resolve()).replace("\\", "/")
    if os.name == "nt" and len(resolved) >= 2 and resolved[1] == ":":
        resolved = resolved[0] + r"\:" + resolved[2:]
    resolved = resolved.replace("'", r"\'")
    return resolved


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, text=True, capture_output=True, check=check)


def _probe_via_ffmpeg_stderr(ffmpeg: str, path: Path) -> dict[str, Any]:
    """Fallback media metadata parser using `ffmpeg -i` when standalone ffprobe is absent."""
    proc = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], text=True, capture_output=True)
    txt = proc.stderr or ""
    dur = 0.0
    m_dur = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    if m_dur:
        dur = int(m_dur.group(1)) * 3600 + int(m_dur.group(2)) * 60 + float(m_dur.group(3))

    v_codec = None
    width = height = 0
    fps = 30.0
    m_vid = re.search(r"Stream\s+#\d+:\d+.*?Video:\s*([a-zA-Z0-9_]+).*?(\d{2,5})x(\d{2,5})(.*?)(?:\r?\n|$)", txt)
    if m_vid:
        v_codec = m_vid.group(1)
        width, height = int(m_vid.group(2)), int(m_vid.group(3))
        m_fps = re.search(r"(\d+(?:\.\d+)?)\s*(?:fps|tbr)", m_vid.group(4))
        if m_fps:
            fps = round(float(m_fps.group(1)), 3)

    a_codec = None
    sr = ch = 0
    m_aud = re.search(r"Stream\s+#\d+:\d+.*?Audio:\s*([a-zA-Z0-9_]+)[^,\r\n]*,\s*(\d+)\s*Hz,\s*([^,\r\n]+)", txt)
    if m_aud:
        a_codec = m_aud.group(1)
        sr = int(m_aud.group(2))
        ch = 1 if "mono" in m_aud.group(3).lower() else 2

    return {
        "duration": round(dur, 3),
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "width": width,
        "height": height,
        "fps": fps,
        "video_codec": v_codec,
        "audio_codec": a_codec,
        "sample_rate": sr,
        "channels": ch,
    }


def probe_media(path: Path) -> dict[str, Any]:
    """Return structured ffprobe stream + format metadata (with ffmpeg fallback if ffprobe is absent)."""
    ffmpeg, ffprobe = find_ffmpeg_pair()
    if not ffprobe:
        if ffmpeg:
            return _probe_via_ffmpeg_stderr(ffmpeg, path)
        raise RuntimeError("Neither ffprobe nor ffmpeg found. Run `python scripts/doctor.py --auto-install`.")

    res = run_cmd([
        ffprobe,
        "-v", "error",
        "-show_entries",
        "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels",
        "-of", "json",
        str(path),
    ])
    data = json.loads(res.stdout or "{}")
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), {})

    fps = 30.0
    rate = v_stream.get("r_frame_rate", "30/1")
    if "/" in rate:
        num, den = rate.split("/", 1)
        if float(den) > 0:
            fps = round(float(num) / float(den), 3)

    return {
        "duration": round(float(fmt.get("duration") or 0.0), 3),
        "size_bytes": int(fmt.get("size") or 0),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": fps,
        "video_codec": v_stream.get("codec_name"),
        "audio_codec": a_stream.get("codec_name"),
        "sample_rate": int(a_stream.get("sample_rate") or 0),
        "channels": int(a_stream.get("channels") or 0),
    }


def measure_loudness(path: Path) -> dict[str, float | None]:
    """Measure integrated LUFS, LRA, and True Peak via FFmpeg ebur128."""
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return {"integrated_lufs": None, "lra_lu": None, "true_peak_dbtp": None}

    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        text=True,
        capture_output=True,
    )
    txt = proc.stderr or ""
    lufs = lra = peak = None
    # Match final Summary block
    m_i = re.findall(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS", txt)
    m_lra = re.findall(r"LRA:\s+(-?\d+(?:\.\d+)?)\s+LU", txt)
    m_tp = re.findall(r"Peak:\s+(-?\d+(?:\.\d+)?)\s+dBFS", txt)
    if m_i:
        lufs = float(m_i[-1])
    if m_lra:
        lra = float(m_lra[-1])
    if m_tp:
        peak = float(m_tp[-1])
    return {"integrated_lufs": lufs, "lra_lu": lra, "true_peak_dbtp": peak}


def load_style(style_id_or_path: str) -> dict[str, Any]:
    """Load a style.json from user custom library, repo styles, or direct file path."""
    candidate = Path(style_id_or_path)
    if candidate.is_file():
        return json.loads(candidate.read_text(encoding="utf-8-sig"))

    for root in (USER_STYLES_DIR, STYLES_DIR):
        s_file = root / style_id_or_path / "style.json"
        if s_file.exists():
            return json.loads(s_file.read_text(encoding="utf-8-sig"))
    raise FileNotFoundError(f"Style '{style_id_or_path}' not found in {USER_STYLES_DIR} or {STYLES_DIR}")


def list_styles() -> list[str]:
    names: set[str] = set()
    for root in (STYLES_DIR, USER_STYLES_DIR):
        if root.exists():
            for d in root.iterdir():
                if d.is_dir() and (d / "style.json").exists():
                    names.add(d.name)
    return sorted(names)


def find_playwright_node_pkg() -> Path | None:
    """Locate playwright-core ESM entrypoint from ~/.editbro/motion-runtime or workspace node_modules."""
    candidates = [
        USER_MOTION_DIR / "node_modules" / "playwright-core" / "index.mjs",
        REPO_ROOT / "node_modules" / "playwright-core" / "index.mjs",
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


def find_hardware_h264_encoder(ffmpeg: str | None = None) -> tuple[str, list[str]]:
    """Return fastest verified H.264 encoder & preset args on this OS, falling back safely to libx264."""
    ff = ffmpeg or find_ffmpeg_pair()[0]
    if not ff:
        return "libx264", ["-preset", "medium"]

    system = platform.system()
    if system == "Darwin":
        candidates = [("h264_videotoolbox", ["-b:v", "6M"])]
    elif system == "Windows":
        candidates = [("h264_nvenc", ["-preset", "p4"]), ("h264_qsv", ["-preset", "medium"]), ("h264_amf", [])]
    else:
        candidates = [("h264_nvenc", ["-preset", "p4"])]

    try:
        enc_list = subprocess.check_output([ff, "-v", "error", "-encoders"], text=True, stderr=subprocess.DEVNULL)
    except Exception:
        return "libx264", ["-preset", "medium"]

    for enc, extra in candidates:
        if enc not in enc_list:
            continue
        # Dry-run 2 blank frames so driverless CI VMs don't report unusable hardware encoders
        probe = subprocess.run(
            [ff, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1:r=30", "-c:v", enc, *extra, "-f", "null", "-"],
            capture_output=True,
        )
        if probe.returncode == 0:
            return enc, extra
    return "libx264", ["-preset", "medium"]


def render_html_screenshot(html_file: Path, png_out: Path, width: int, height: int) -> bool:
    """Render a local HTML file to PNG using an isolated headless Chrome/Edge profile."""
    browser = find_browser_executable()
    if not browser:
        return False
    png_out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="editbro_chr_") as tmp_profile:
        cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--user-data-dir={tmp_profile}",
            f"--window-size={width},{height}",
            f"--screenshot={png_out}",
            html_file.resolve().as_uri(),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        return res.returncode == 0 and png_out.exists()


def find_forma_command() -> list[str] | None:
    """Locate standalone Forma CLI binary or Node WASM entrypoint (~/.editbro/forma)."""
    exe = shutil.which("forma") or shutil.which("forma-3d")
    if exe:
        return [exe]
    cmd_wrapper = USER_HOME / "bin" / ("forma.cmd" if os.name == "nt" else "forma")
    if cmd_wrapper.exists():
        return [str(cmd_wrapper)]
    wasm_cli = USER_HOME / "forma" / "bin" / "forma.mjs"
    node_exe = shutil.which("node")
    if wasm_cli.exists() and node_exe:
        return [node_exe, str(wasm_cli)]
    return None


def find_motion_package(pkg_name: str) -> Path | None:
    """Locate an npm package inside ~/.editbro/motion-runtime or repo node_modules."""
    parts = [p for p in pkg_name.split("/") if p]
    for base in (USER_MOTION_DIR / "node_modules", REPO_ROOT / "node_modules"):
        cand = base.joinpath(*parts)
        if cand.exists():
            return cand
    return None


def find_external_skill_dir(skill_name: str) -> Path | None:
    """Locate an installed companion skill folder across supported agent roots."""
    roots = (
        Path.home() / ".gemini/config/skills",
        Path.home() / ".claude/skills",
        Path.home() / ".codex/skills",
        Path.home() / ".cursor/skills",
        Path.home() / ".agents/skills",
    )
    for r in roots:
        cand = r / skill_name
        if (cand / "SKILL.md").exists():
            return cand
    return None


def find_effects_skill_dir() -> Path | None:
    """Locate a user-installed Vibha-Ramprakash/claude-video-effects directory."""
    direct = find_external_skill_dir("effects")
    if direct and (direct / "scripts" / "fx.py").exists():
        return direct
    for cand in (
        USER_HOME / "vendor_sources" / "claude-video-effects",
        Path.home() / ".claude/skills/claude-video-effects",
        Path.home() / ".gemini/config/skills/claude-video-effects",
    ):
        if (cand / "scripts" / "fx.py").exists():
            return cand
    return None


def find_herk_kit_dir() -> Path | None:
    """Locate local nateherkai/herk-edit-kit checkout or installed skill pack."""
    for cand in (USER_HOME / "vendor_sources" / "herk-edit-kit",):
        if (cand / "package.json").exists() and (cand / ".claude" / "skills").exists():
            return cand
    return find_external_skill_dir("motion-showreel") or find_external_skill_dir("cut-mistakes")


def find_animated_shorts_skill_dir() -> Path | None:
    """Locate local mromidev/claude-animated-shorts skill."""
    return (
        find_external_skill_dir("claude-animated-shorts")
        or find_external_skill_dir("cartoon-3d-short")
        or (USER_HOME / "vendor_sources" / "claude-animated-shorts" if (USER_HOME / "vendor_sources" / "claude-animated-shorts" / "SKILL.md").exists() else None)
    )


def find_explainer_skill_dir() -> Path | None:
    """Locate local Vincentwei1021/anything2explainer skill."""
    return (
        find_external_skill_dir("anything2explainer")
        or (USER_HOME / "vendor_sources" / "anything2explainer" if (USER_HOME / "vendor_sources" / "anything2explainer" / "SKILL.md").exists() else None)
    )


def find_talkcraft_skill_dir() -> Path | None:
    """Locate local Vincentwei1021/video-talkcraft skill."""
    return (
        find_external_skill_dir("video-talkcraft")
        or (USER_HOME / "vendor_sources" / "video-talkcraft" if (USER_HOME / "vendor_sources" / "video-talkcraft" / "SKILL.md").exists() else None)
    )


def find_line_art_skill_dir() -> Path | None:
    """Locate local JDhruv14/line-art-animation skill."""
    return (
        find_external_skill_dir("line-art-animation")
        or (USER_HOME / "vendor_sources" / "line-art-animation" if (USER_HOME / "vendor_sources" / "line-art-animation" / "SKILL.md").exists() else None)
    )


def find_gemini_mcp_command() -> list[str] | None:
    """Locate RLabs-Inc/gemini-mcp CLI/server entrypoint."""
    gcli = USER_HOME / "bin" / ("gcli.cmd" if os.name == "nt" else "gcli")
    if gcli.exists():
        return [str(gcli)]
    pkg = find_motion_package("@rlabs-inc/gemini-mcp")
    node_exe = shutil.which("node")
    if pkg and (pkg / "dist" / "index.js").exists() and node_exe:
        return [node_exe, str(pkg / "dist" / "index.js")]
    return None


def find_craft_anything_dir() -> Path | None:
    """Locate local storytold/craft-anything skill or repository."""
    return (
        find_external_skill_dir("craft-anything")
        or (USER_HOME / "vendor_sources" / "craft-anything" if (USER_HOME / "vendor_sources" / "craft-anything" / "Cargo.toml").exists() else None)
    )


def find_freevideo_dir() -> Path | None:
    """Locate local FlashML-org/FreeVideo checkout or skill."""
    vs_dir = USER_HOME / "vendor_sources" / "FreeVideo"
    if vs_dir.exists():
        return vs_dir
    return find_external_skill_dir("freevideo")


def find_take_one_dir() -> Path | None:
    """Locate local talsiach/take-one checkout or installed skill."""
    vs_dir = USER_HOME / "vendor_sources" / "take-one"
    if (vs_dir / "SKILL.md").exists():
        return vs_dir
    return find_external_skill_dir("take-one")


def find_companion_dir(vendor_id: str, skill_name: str | None = None, skill_subpath: str = ".") -> Path | None:
    """Locate an installed companion skill folder or vendor_sources checkout uniformly."""
    if skill_name:
        ext = find_external_skill_dir(skill_name)
        if ext is not None:
            return ext
    vs_dir = USER_HOME / "vendor_sources" / vendor_id
    if vs_dir.exists():
        sub = (vs_dir / skill_subpath).resolve() if skill_subpath != "." else vs_dir
        if sub.exists():
            return sub
        return vs_dir
    return None


def load_user_profile() -> dict[str, Any]:
    """Load persisted local EditBro creator profile (~/.editbro/profile.json)."""
    if not USER_PROFILE_PATH.exists():
        return {}
    try:
        return json.loads(USER_PROFILE_PATH.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}


def save_user_profile(updates: dict[str, Any]) -> Path:
    """Merge and persist user profile updates safely inside ~/.editbro/profile.json."""
    from datetime import datetime, timezone

    USER_HOME.mkdir(parents=True, exist_ok=True)
    cur = load_user_profile()
    cur.update(updates)
    cur["updated_at"] = datetime.now(timezone.utc).isoformat()
    USER_PROFILE_PATH.write_text(json.dumps(cur, indent=2, ensure_ascii=False), encoding="utf-8")
    return USER_PROFILE_PATH


def parse_changelog_since(prev_version: str | None = None, limit: int = 8) -> dict[str, Any]:
    """Extract changelog version sections and top highlights since prev_version."""
    cl_file = REPO_ROOT / "CHANGELOG.md"
    cur_ver = get_version()
    if not cl_file.exists():
        return {"current_version": cur_ver, "previous_version": prev_version, "highlights": []}

    lines = cl_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    highlights: list[str] = []
    versions_included: list[str] = []
    in_scope = False

    for line in lines:
        m_ver = re.match(r"^##\s+\[([^\]]+)\]", line.strip())
        if m_ver:
            sec_ver = m_ver.group(1).strip()
            if prev_version and sec_ver == prev_version:
                break
            in_scope = True
            versions_included.append(sec_ver)
            if not prev_version and len(versions_included) > 1:
                break
            continue
        if in_scope:
            m_b = re.match(r"^\s*-\s+\*\*(.+?)\*\*\s*(.*)$", line)
            if m_b:
                title = re.sub(r"\s*\(`[^`]+`.*?\)", "", m_b.group(1)).strip(" :")
                detail = m_b.group(2).lstrip(": ").strip()
                item = f"{title}: {detail}" if detail and len(title) < 42 else title
                highlights.append(item[:110])
                if len(highlights) >= limit:
                    break

    return {
        "current_version": cur_ver,
        "previous_version": prev_version,
        "versions": versions_included,
        "highlights": highlights,
    }


def check_onboarding_state() -> dict[str, Any]:
    """Determine whether the user is newly installed, recently updated, or already onboarded."""
    profile = load_user_profile()
    cur_ver = get_version()
    last_ver = profile.get("last_seen_version")
    has_welcome = bool(profile.get("welcome_video_generated") and profile.get("name"))

    if not profile or not has_welcome:
        return {
            "state": "fresh_install",
            "current_version": cur_ver,
            "last_seen_version": last_ver,
            "profile": profile,
            "suggested_prompts": [
                "Show me what is EditBro",
                "Create my personalized EditBro welcome video",
            ],
        }
    if last_ver != cur_ver:
        cl = parse_changelog_since(last_ver)
        return {
            "state": "updated",
            "current_version": cur_ver,
            "last_seen_version": last_ver,
            "profile": profile,
            "changelog_highlights": cl.get("highlights", []),
            "suggested_prompts": [
                "Show me what's changed",
                "What is this update for?",
            ],
        }
    return {
        "state": "ready",
        "current_version": cur_ver,
        "last_seen_version": last_ver,
        "profile": profile,
        "suggested_prompts": [],
    }

