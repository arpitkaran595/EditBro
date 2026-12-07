"""External MIT bridge for Vibha-Ramprakash/claude-video-effects (56 talking-head effects).

EditBro does NOT bundle upstream PolyForm Noncommercial source files, fonts, or models.
When the user installs claude-video-effects locally (~/.claude/skills/effects or
~/.gemini/config/skills/effects), this bridge discovers it, maps plain-language prompts
(English or Hinglish) to matching face-tracked/behind-head effects without requiring any
slash command, extracts spoken word timings, and invokes fx.py via subprocess.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

from _common import find_effects_skill_dir, get_venv_python

EFFECT_REPO_URL = "https://github.com/Vibha-Ramprakash/claude-video-effects"

# Plain-language intent keywords -> canonical fx names for zero-command auto-routing
INTENT_KEYWORDS: list[tuple[tuple[str, ...], str, str]] = [
    (("orbit", "circle head", "spin around head", "reels around"), "orbit", "Reels/cards orbit behind & around your head"),
    (("behind head", "giant word", "backdrop word", "piche text", "peeche text", "piche word"), "backdrop-word", "Giant typographic word placed behind head"),
    (("spotlight", "kill the lights", "dim room", "highlight me"), "spotlight", "Dims room while keeping presenter lit with glowing backdrop word"),
    (("glitter", "sparkle", "gold rays"), "glitter-spotlight", "Golden rays + sparkles behind speaker"),
    (("locked on", "face track", "brackets", "follow face"), "locked-on", "Target brackets lock onto face with smooth follow cam"),
    (("lean in", "punch in", "quick zoom"), "lean-in", "Snappy rhythmic zoom punch-in on emphasis word"),
    (("slow push", "cinematic push", "blur background", "bokeh"), "slow-push", "Slow cinematic push-in as room blurs"),
    (("over the shoulder", "ots", "corner zoom", "two graphs"), "over-the-shoulder-zoom", "Camera pushes into corners revealing glass charts beside head"),
    (("glass widget", "widgets", "frosted glass", "floating cards"), "glass-widgets", "Frosted glass UI widgets orbit around presenter"),
    (("liquid glass", "climbing graph", "bento", "metric chart"), "liquid-glass-graph", "Liquid glass chart counts up metrics"),
    (("iphone", "toggles", "switches", "ios settings"), "apple-toggles", "iOS settings switches flip on progressively"),
    (("imessage", "messages", "text bubbles", "chat popup"), "messages", "Layered glass iMessage notifications stack up"),
    (("comment", "instagram comment", "comment box"), "comment-box", "Animated IG comment bar types and posts"),
    (("follow", "tap follow", "subscribe tap"), "tap", "Follow button flips cleanly to Following"),
    (("grid", "profile grid", "3x3"), "place-in-grid", "Speaker shrinks into 3x3 profile grid center"),
    (("phone fan", "hand of phones"), "phone-fan", "Reels fan out like held phones under headline"),
    (("carousel", "3d spin"), "carousel-spin", "Cards spin around speaker in 3D carousel"),
    (("led", "neon sign"), "led-sign", "Room dims while glowing LED sign types behind head"),
    (("confetti", "celebration", "burst"), "confetti-slam", "Headline slams in with front+back confetti"),
    (("fire", "flame"), "fire-word", "Bold headline slams behind head with flickering flame"),
    (("knockout", "cutout text", "see through"), "knockout-text", "Color block with knocked-out video-through text"),
    (("logo", "logos", "brand spin"), "logo-pop", "Logo tiles pop and orbit behind speaker"),
    (("speed ramp", "velocity", "4x", "motion blur"), "speed-ramp", "Dynamic zoom surge with visual speed-ramp curve"),
    (("strike", "cross out", "wrong word"), "huge-strike", "Serif word behind head gets crossed out by red line"),
    (("crayon", "underline", "marker draw"), "crayon-write", "Red crayon writes & underlines word behind head"),
    (("reject", "stamp", "denied"), "reject-stamp", "Red stamp slams down on screen"),
    (("countdown", "flip clock", "3 2 1"), "countdown-flip", "Retro flip countdown above head"),
    (("todo", "to-do", "tick off"), "todo", "Live checklist card beside speaker ticks items"),
    (("checklist", "task list"), "checklist", "Task checklist animates under chin"),
    (("receipt", "the bill", "ticket"), "the-bill", "Printed receipt unrolls above head"),
    (("moody", "dark teal", "cinematic grade"), "moody", "Moody teal-shadow film grade"),
    (("swipe", "before after", "before and after"), "swipe", "Interactive before/after grade wipe across frame"),
    (("timeline", "editing timeline", "rec timecode"), "timeline", "Dark editorial timeline overlay + REC playhead"),
    (("headline", "split headline"), "split-headline", "Sliding headline pushes presenter to lower frame"),
    (("match cut", "news pages"), "match-cut", "News clippings match-cut behind head"),
    (("scribble", "doodle"), "scribble", "Hand-drawn marker doodles animate around speaker"),
    (("magazine", "cover star", "editorial"), "cover-star", "Editorial magazine masthead behind presenter"),
    (("wave trim", "silence trim", "waveform"), "wave-trim", "Visual waveform collapses silent gaps cleanly"),
    (("tape", "yellow tape"), "tape-label", "Caption banner lands like yellow tape on chest"),
    (("select", "resize box"), "select-resize", "Bounding box with handles scales highlighted stat"),
    (("dots", "dot reveal"), "dot-reveal", "Glowing dot matrix resolves into speaker shot"),
]


def locate_effects_repo() -> Path | None:
    """Return path to locally installed claude-video-effects directory, or None."""
    return find_effects_skill_dir()


def _python_for_effects(repo_dir: Path) -> str:
    for rel in (Path(".venv/Scripts/python.exe"), Path(".venv/bin/python")):
        cand = repo_dir / rel
        if cand.exists():
            return str(cand)
    venv_py = get_venv_python()
    return str(venv_py) if venv_py else sys.executable


def list_effects(repo_dir: Path | None = None) -> list[dict]:
    """Query fx.py --list on the user's installed claude-video-effects copy."""
    root = repo_dir or locate_effects_repo()
    if not root:
        raise RuntimeError(
            f"claude-video-effects not installed. Run: git clone {EFFECT_REPO_URL} ~/.claude/skills/effects "
            "(PolyForm Noncommercial 1.0.0 — personal/non-commercial use)"
        )
    py = _python_for_effects(root)
    res = subprocess.run([py, str(root / "scripts" / "fx.py"), "--list"], capture_output=True, text=True, check=True)
    items: list[dict] = []
    for line in res.stdout.splitlines():
        m = re.match(r"^\s*(\d+)\.\s+([a-z0-9-]+)\s+(.+)$", line.strip())
        if m:
            items.append({"index": int(m.group(1)), "fx": m.group(2), "description": m.group(3).strip()})
    return items


def match_effects_from_prompt(prompt: str, max_results: int = 5) -> list[dict]:
    """Match natural-language Hinglish/English descriptions to canonical fx IDs."""
    text = prompt.lower().strip()
    hits: list[dict] = []
    seen: set[str] = set()
    for keys, fx_id, reason in INTENT_KEYWORDS:
        if any(k in text for k in keys) or fx_id.replace("-", " ") in text or fx_id in text:
            if fx_id not in seen:
                seen.add(fx_id)
                hits.append({"fx": fx_id, "reason": reason})
        if len(hits) >= max_results:
            break
    if not hits:
        # Sensible modern talking-head starter fallback for underspecified prompts
        hits = [
            {"fx": "locked-on", "reason": "Default face-tracked framing"},
            {"fx": "backdrop-word", "reason": "Default behind-head depth typography"},
        ][:max_results]
    return hits


def apply_effects_plan(
    video_path: Path,
    plan: dict | list,
    out_path: Path,
    *,
    still: str | None = None,
    width: int | None = None,
    repo_dir: Path | None = None,
) -> Path:
    """Write <out_stem>_effects.json and execute local claude-video-effects fx.py --plan."""
    root = repo_dir or locate_effects_repo()
    if not root:
        raise RuntimeError(
            f"claude-video-effects not installed. Run: git clone {EFFECT_REPO_URL} ~/.claude/skills/effects"
        )
    payload = {"effects": plan} if isinstance(plan, list) else plan
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plan_file = out_path.with_name(f"{out_path.stem}_plan.json")
    plan_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    cmd = [_python_for_effects(root), str(root / "scripts" / "fx.py"), "--plan", str(plan_file), str(video_path), str(out_path)]
    if still:
        cmd += ["--still", still]
    if width:
        cmd += ["--width", str(int(width))]
    subprocess.run(cmd, check=True)
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro external bridge for claude-video-effects (56 talking-head VFX)")
    parser.add_argument("--list", action="store_true", help="List effects from local claude-video-effects install")
    parser.add_argument("--match", type=str, help="Suggest matching effects for a natural-language prompt")
    parser.add_argument("--video", type=Path, help="Input talking-head video path")
    parser.add_argument("--fx", type=str, help="Single effect name (e.g. orbit, backdrop-word, spotlight)")
    parser.add_argument("--plan", type=Path, help="Existing JSON plan path")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=3.5)
    parser.add_argument("--text", type=str, default=None)
    parser.add_argument("--still", type=str, default=None, help="Timestamp(s) for fast check PNG instead of video")
    parser.add_argument("--width", type=int, default=None)
    parser.add_argument("-o", "--out", type=Path, help="Output MP4 or check PNG path")
    args = parser.parse_args()

    if args.list:
        print(json.dumps(list_effects(), indent=2))
        return 0
    if args.match:
        print(json.dumps({"prompt": args.match, "suggested_effects": match_effects_from_prompt(args.match)}, indent=2))
        return 0
    if args.video and args.out:
        if args.plan:
            plan_obj = json.loads(args.plan.read_text(encoding="utf-8"))
        elif args.fx:
            entry = {"fx": args.fx, "start": args.start, "end": args.end}
            if args.text:
                entry["text"] = args.text
            plan_obj = {"effects": [entry]}
        else:
            raise SystemExit("Provide either --fx or --plan when rendering with --video")
        res = apply_effects_plan(args.video, plan_obj, args.out, still=args.still, width=args.width)
        print(json.dumps({"status": "ok", "output": str(res)}, indent=2))
        return 0

    loc = locate_effects_repo()
    print(json.dumps({"installed": loc is not None, "path": str(loc) if loc else None, "repo": EFFECT_REPO_URL}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
