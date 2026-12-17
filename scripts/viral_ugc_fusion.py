#!/usr/bin/env python3
"""
EditBro — Unified Talking-Head & UGC Fusion Orchestrator
Merges:
  1) Viral Talking Head EDITS (camera_choreographer.py + subject_matte.py +
     talking_head_compositor.mjs + viral_talking_head_engine.js + 14-SFX grammar)
  2) sam-villaz-animations (transcript-driven, negation-aware semantic overlays:
     numero, perfil, orbita, ranking, comentarios — never invents facts)
With automatic timeline conflict resolution so the two engines NEVER overlap,
followed by mandatory layer-by-layer AE/Premiere export and self-checking QA gate.

Usage:
  python scripts/viral_ugc_fusion.py \
    --input "<project>/raw/clip.mp4" \
    --project "<project>" \
    [--style viral-talking-head-edits] [--hinglish] [--plan-only]
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
SAM_AUTO = REPO_ROOT / "extensions" / "sam-villaz-animations" / "scripts" / "auto_animate.py"
SAM_VALIDATE = REPO_ROOT / "extensions" / "sam-villaz-animations" / "scripts" / "validate_plan.py"


def run_step(cmd: list[str], label: str, check: bool = True) -> subprocess.CompletedProcess:
    print(f"\n[EditBro Fusion] >>> {label}", flush=True)
    res = subprocess.run(cmd, capture_output=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"{label} failed with exit code {res.returncode}")
    return res


def filter_sam_villaz_conflicts(sv_plan_path: Path, director_plan_path: Path) -> int:
    """
    Removes any Sam Villaz animation slot that collides with a full-screen
    polarity_cutaway or behind_subject beat from Viral Talking Head EDITS
    so the two engines complement each other cleanly with zero clutter.
    """
    if not sv_plan_path.exists() or not director_plan_path.exists():
        return 0
    sv_plan = json.loads(sv_plan_path.read_text(encoding="utf-8"))
    d_plan = json.loads(director_plan_path.read_text(encoding="utf-8"))

    busy_windows = []
    for key in ("cutaways", "behind_subject", "polarity_cutaways", "beats"):
        for item in d_plan.get(key, []) or []:
            if isinstance(item, dict) and item.get("kind") in ("polarity_cutaway", "behind_subject", None):
                if "in_sec" in item and "out_sec" in item:
                    busy_windows.append((float(item["in_sec"]) - 0.35, float(item["out_sec"]) + 0.35))

    anims = sv_plan.get("animaciones") or sv_plan.get("animations") or []
    kept = []
    removed = 0
    for a in anims:
        t0 = float(a.get("inicio", a.get("start", 0.0)))
        dur = float(a.get("duracion", a.get("duration", 3.0)))
        t1 = t0 + dur
        overlaps = any(not (t1 < b0 or t0 > b1) for b0, b1 in busy_windows)
        if overlaps:
            removed += 1
        else:
            kept.append(a)

    if "animaciones" in sv_plan:
        sv_plan["animaciones"] = kept
    elif "animations" in sv_plan:
        sv_plan["animations"] = kept
    sv_plan_path.write_text(json.dumps(sv_plan, indent=2, ensure_ascii=False), encoding="utf-8")
    return removed


def main():
    ap = argparse.ArgumentParser(description="EditBro Unified Talking-Head + UGC Fusion Pipeline")
    ap.add_argument("--input", required=True, help="Raw talking-head or UGC video path")
    ap.add_argument("--project", required=True, help="EditBro project directory")
    ap.add_argument("--style", default="viral-talking-head-edits", help="EditBro style pack ID")
    ap.add_argument("--hinglish", action="store_true", help="Use Roman Hinglish captions")
    ap.add_argument("--plan-only", action="store_true", help="Generate plans & moodboard without final render")
    ap.add_argument("--skip-sam-villaz", action="store_true", help="Disable Sam Villaz semantic overlay pass")
    args = ap.parse_args()

    raw_video = Path(args.input).resolve()
    project = Path(args.project).resolve()
    work = project / "work"
    deliverables = project / "deliverables"
    renders_qa = project / "renders" / "qa"
    work.mkdir(parents=True, exist_ok=True)
    deliverables.mkdir(parents=True, exist_ok=True)
    renders_qa.mkdir(parents=True, exist_ok=True)

    # 1. Dead-air silence trim
    trimmed = work / "trimmed.mp4"
    run_step([
        sys.executable, str(SCRIPTS_DIR / "silence_cut.py"),
        "--input", str(raw_video), "--out", str(trimmed)
    ], "Stage 1a: Silence Cut")

    # 2. Whisper word-level transcript
    words_json = work / "words.json"
    tr_cmd = [
        sys.executable, str(SCRIPTS_DIR / "transcribe.py"),
        str(trimmed), "--out", str(words_json), "--lang", "auto"
    ]
    if args.hinglish:
        tr_cmd.append("--hinglish")
    run_step(tr_cmd, "Stage 1b: Whisper Word Transcription")

    # Extract plain script.txt for QA coverage check
    if words_json.exists():
        wdata = json.loads(words_json.read_text(encoding="utf-8"))
        wlist = wdata.get("words", wdata) if isinstance(wdata, dict) else wdata
        script_txt = " ".join(str(w.get("word", w.get("text", ""))).strip() for w in wlist if isinstance(w, dict))
        (work / "script.txt").write_text(script_txt.strip(), encoding="utf-8")

    # 3. Viral Talking Head EDITS Pro Director Pipeline (Camera Choreographer + Rotoscope + Motion Compositor)
    ep_cmd = [
        sys.executable, str(SCRIPTS_DIR / "edit_pipeline.py"),
        "--input", str(trimmed),
        "--words", str(words_json),
        "--style", args.style,
        "--project", str(project),
        "--director", "pro",
    ]
    if args.plan_only:
        ep_cmd.append("--plan-only")
    run_step(ep_cmd, "Stage 2: Viral Talking Head EDITS Pipeline")

    if args.plan_only:
        if SAM_AUTO.exists() and not args.skip_sam_villaz:
            run_step([
                sys.executable, str(SAM_AUTO),
                str(trimmed), "--project", str(project),
                "--transcript", str(words_json),
                "--subtitles", "off", "--plan-only", "--json"
            ], "Stage 3 (Plan-Only): Sam Villaz Semantic Motion Planner", check=False)
        print("\n[EditBro Fusion] Plan-only complete. Review storyboard_studio.html & work/sam_villaz/selection_report.md.")
        return

    base_final = deliverables / "final.mp4"
    final_master = base_final

    # 4. Sam Villaz Semantic Motion Graphics Pass (auto-skips if no real spoken stats/lists/CTAs; conflict-free!)
    if SAM_AUTO.exists() and not args.skip_sam_villaz and base_final.exists():
        sv_plan_res = run_step([
            sys.executable, str(SAM_AUTO),
            str(base_final), "--project", str(project),
            "--transcript", str(words_json),
            "--subtitles", "off", "--plan-only", "--json"
        ], "Stage 3a: Sam Villaz Semantic Analysis", check=False)

        sv_plan_path = work / "sam_villaz" / "plan.json"
        if sv_plan_res.returncode == 0 and sv_plan_path.exists():
            removed = filter_sam_villaz_conflicts(sv_plan_path, work / "director_plan.json")
            sv_plan = json.loads(sv_plan_path.read_text(encoding="utf-8"))
            remaining = sv_plan.get("animaciones") or sv_plan.get("animations") or []
            print(f"[EditBro Fusion] Sam Villaz conflict filter: kept={len(remaining)}, removed={removed}")
            if remaining:
                sv_render = run_step([
                    sys.executable, str(SAM_AUTO),
                    str(base_final), "--project", str(project),
                    "--transcript", str(words_json),
                    "--plan", str(sv_plan_path),
                    "--subtitles", "off", "--json"
                ], "Stage 3b: Sam Villaz Semantic Composite", check=False)
                cand = deliverables / f"{base_final.stem}_animated.mp4"
                if sv_render.returncode == 0 and cand.exists():
                    final_master = deliverables / "final_fusion_master.mp4"
                    shutil.copy2(cand, final_master)

    # 5. Mandatory Layer-by-Layer Editable AE (.aep/.jsx) & Premiere Pro (.xml) Project Export
    proj_bundle = deliverables / f"{project.name}_EditBro_Project"
    if (work / "timeline.json").exists():
        run_step([
            sys.executable, str(SCRIPTS_DIR / "export_project.py"),
            "--timeline", str(work / "timeline.json"),
            "--out-dir", str(proj_bundle),
            "--build-aep"
        ], "Stage 4: Layer-by-Layer Editable AE & Premiere Export", check=False)

    # 6. Mandatory Self-Checking Script-vs-Video QA Gate (score >= 85, 0 blockers)
    if final_master.exists():
        qa_res = run_step([
            sys.executable, str(SCRIPTS_DIR / "viral_talking_head_qa.py"),
            "--video", str(final_master),
            "--timeline", str(work / "timeline.json" if (work / "timeline.json").exists() else words_json),
            "--script", str(work / "script.txt"),
            "--project-dir", str(proj_bundle),
            "--out-dir", str(renders_qa),
        ], "Stage 5: Viral Talking Head & UGC Self-Check QA Gate", check=False)
        print(f"\n[EditBro Fusion] Final Master: {final_master}")
        print(f"[EditBro Fusion] QA Exit Code: {qa_res.returncode} (0 = PASS >= 85, 2 = NEEDS_POLISH)")


if __name__ == "__main__":
    main()
