"""EditBro Shotcraft & CapCut/JianYing draft bridge (uses installed video-shotcraft skill)."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_external_skill_dir


def find_shot_cards(query: str | None = None, limit: int = 30) -> list[dict]:
    """Scan installed video-shotcraft skill for categorized 124+ shot recipe cards."""
    skill_dir = find_external_skill_dir("video-shotcraft")
    if not skill_dir:
        return []
    shots_dir = skill_dir / "references" / "shots"
    if not shots_dir.exists():
        return []

    q = (query or "").strip().lower()
    cards: list[dict] = []
    for md in sorted(shots_dir.rglob("*.md")):
        cat = md.parent.name if md.parent != shots_dir else "general"
        if q and q not in md.stem.lower() and q not in cat.lower():
            continue
        cards.append({"id": md.stem, "category": cat, "path": str(md)})
        if len(cards) >= limit:
            break
    return cards


def export_jianying_draft(timeline_json: Path, draft_dir: Path, project_dir: Path | None = None) -> Path:
    """Export an EditBro timeline JSON into a self-contained CapCut / JianYing draft folder."""
    tl = json.loads(timeline_json.read_text(encoding="utf-8"))
    width = int(tl.get("resolution", {}).get("width", 1920))
    height = int(tl.get("resolution", {}).get("height", 1080))
    fps = int(tl.get("fps", 60))

    draft_dir.mkdir(parents=True, exist_ok=True)
    res_dir = draft_dir / "Resources"
    res_dir.mkdir(exist_ok=True)

    videos_mat: list[dict] = []
    audios_mat: list[dict] = []
    texts_mat: list[dict] = []
    v_segs: list[dict] = []
    a_segs: list[dict] = []
    t_segs: list[dict] = []

    def _copy_res(src_str: str) -> str:
        p = Path(src_str)
        if not p.is_absolute() and project_dir:
            p = project_dir / src_str
        if p.exists():
            dst = res_dir / p.name
            if not dst.exists():
                shutil.copy2(p, dst)
            return f"Resources/{p.name}"
        return src_str

    tracks = tl.get("tracks", {})
    for clip in tracks.get("cuts", []):
        if clip.get("id") == "master_cut":
            continue
        in_us = int(round(float(clip.get("in_sec", 0.0)) * 1_000_000))
        dur_sec = float(clip.get("duration_sec", float(clip.get("out_sec", 2.0)) - float(clip.get("in_sec", 0.0))))
        dur_us = max(100_000, int(round(dur_sec * 1_000_000)))
        mid = str(uuid.uuid4())
        rel = _copy_res(str(clip.get("path", "")))
        videos_mat.append({"id": mid, "type": "video", "path": rel, "duration": dur_us, "width": width, "height": height})
        v_segs.append({"id": str(uuid.uuid4()), "material_id": mid, "source_timerange": {"start": 0, "duration": dur_us}, "target_timerange": {"start": in_us, "duration": dur_us}})

    for au in tracks.get("music", []) + tracks.get("sfx", []):
        src = str(au.get("path", ""))
        if not src:
            continue
        ts = int(round(float(au.get("time_sec", au.get("in_sec", 0.0))) * 1_000_000))
        dur_us = max(200_000, int(round(float(au.get("out_sec", float(au.get("time_sec", 0.0)) + 1.5)) * 1_000_000)) - ts)
        mid = str(uuid.uuid4())
        audios_mat.append({"id": mid, "type": "music", "path": _copy_res(src), "duration": dur_us})
        a_segs.append({"id": str(uuid.uuid4()), "material_id": mid, "source_timerange": {"start": 0, "duration": dur_us}, "target_timerange": {"start": ts, "duration": dur_us}})

    for cap in tracks.get("captions", []):
        start_us = int(round(float(cap.get("start", 0.0)) * 1_000_000))
        end_us = int(round(float(cap.get("end", 1.0)) * 1_000_000))
        mid = str(uuid.uuid4())
        texts_mat.append({"id": mid, "type": "text", "content": str(cap.get("text", ""))})
        t_segs.append({"id": str(uuid.uuid4()), "material_id": mid, "target_timerange": {"start": start_us, "duration": max(100_000, end_us - start_us)}})

    draft = {
        "canvas_config": {"width": width, "height": height, "ratio": f"{width}:{height}"},
        "fps": fps,
        "duration": int(round(float(tl.get("duration_sec", 10.0)) * 1_000_000)),
        "materials": {"videos": videos_mat, "audios": audios_mat, "texts": texts_mat},
        "tracks": [
            {"id": str(uuid.uuid4()), "type": "video", "segments": v_segs},
            {"id": str(uuid.uuid4()), "type": "audio", "segments": a_segs},
            {"id": str(uuid.uuid4()), "type": "text", "segments": t_segs},
        ],
    }
    (draft_dir / "draft_content.json").write_text(json.dumps(draft, indent=2), encoding="utf-8")
    (draft_dir / "draft_meta_info.json").write_text(
        json.dumps({"draft_name": tl.get("project_name", "EditBro_Draft"), "draft_fold_path": str(draft_dir)}, indent=2),
        encoding="utf-8",
    )
    return draft_dir


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect video-shotcraft recipes or export JianYing/CapCut draft JSON")
    parser.add_argument("--list-cards", nargs="?", const="", help="List/search installed video-shotcraft shot cards")
    parser.add_argument("--timeline", help="EditBro timeline.json path for JianYing draft export")
    parser.add_argument("--draft-out", help="Destination draft folder")
    args = parser.parse_args()

    if args.list_cards is not None:
        print(json.dumps(find_shot_cards(args.list_cards or None), indent=2))
        return 0
    if args.timeline and args.draft_out:
        out = export_jianying_draft(Path(args.timeline), Path(args.draft_out))
        print(json.dumps({"status": "exported", "draft_dir": str(out)}, indent=2))
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
