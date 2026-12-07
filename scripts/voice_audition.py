"""STEP 5 & STEP 6 Voice Audition & Locking Tool for EditBro Hindi Narration.

Generates the SAME ~20-second Hindi paragraph across all named Indic Parler-TTS Hindi
speakers (Rohit, Divya, Aman, Rani) x 3 styles ('calm cinematic', 'energetic friend',
'warm explainer'), writes WAVs to voices/auditions/, and creates voices/audition.html.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_engine
from _common import REPO_ROOT

DEFAULT_AUDITION_TEXT = (
    "रात के साढ़े तीन बजे हैं, client का message आता है कि वीडियो सुबह तक चाहिए। "
    "ऐसे समय में manual editing में घंटे खराब करने की जगह, EditBro आपकी timeline खुद संभालता है। "
    "Pauses हटाता है, captions सजाता है, और पूरा edit मिनटों में तैयार कर देता है।"
)

DEFAULT_VOICES_DIR = REPO_ROOT / "voices"


def generate_auditions(
    text: str = DEFAULT_AUDITION_TEXT,
    out_root: Path | None = None,
    seed: int = 42,
    preferred_engine: str | None = None,
) -> dict:
    """Render 12 speaker x style Hindi auditions + interactive voices/audition.html page."""
    root = (out_root or DEFAULT_VOICES_DIR).resolve()
    aud_dir = root / "auditions"
    aud_dir.mkdir(parents=True, exist_ok=True)

    jobs: list[dict] = []
    meta_rows: list[dict] = []
    for spk in voice_engine.INDIC_PARLER_HINDI_SPEAKERS:
        for sty in ("calm cinematic", "energetic friend", "warm explainer"):
            slug = f"{spk.lower()}_{sty.replace(' ', '_')}"
            wav_p = aud_dir / f"{slug}.wav"
            jobs.append({
                "text": text,
                "voice_id": spk,
                "style": sty,
                "seed": seed,
                "speed": 1.0,
                "out_wav": str(wav_p),
            })
            meta_rows.append({
                "id": slug,
                "speaker": spk,
                "style": sty,
                "wav_rel": f"auditions/{slug}.wav",
                "wav_abs": str(wav_p),
            })

    results = voice_engine.synthesize_batch(jobs, preferred_engine=preferred_engine)
    for row, res in zip(meta_rows, results):
        row["engine"] = res.get("engine")
        row["duration_sec"] = res.get("duration_sec")
        row["elapsed_sec"] = res.get("elapsed_sec")
        row["device"] = res.get("device")

    html_path = root / "audition.html"
    cards = []
    for row in meta_rows:
        cmd_snippet = (
            f"python scripts/voice_audition.py --lock --speaker \"{row['speaker']}\" "
            f"--style \"{row['style']}\" --seed {seed}"
        )
        cards.append(
            f'<div class="card">'
            f'<div class="top"><span class="spk">{html.escape(row["speaker"])}</span>'
            f'<span class="sty">{html.escape(row["style"])}</span></div>'
            f'<div class="meta">Engine: {html.escape(str(row.get("engine")))} · '
            f'Dur: {row.get("duration_sec")}s · Gen: {row.get("elapsed_sec") or "—"}s</div>'
            f'<audio controls preload="metadata" src="{html.escape(row["wav_rel"])}"></audio>'
            f'<div class="cmd"><code>{html.escape(cmd_snippet)}</code></div>'
            f'</div>'
        )

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>EditBro Hindi Voice Auditions</title>
<style>
  body {{ margin: 0; font-family: system-ui, -apple-system, sans-serif; background: #0B0D12; color: #F8FAFC; padding: 36px; }}
  h1 {{ margin: 0 0 8px; font-size: 28px; }}
  p.sub {{ color: #94A3B8; margin: 0 0 24px; max-width: 820px; line-height: 1.5; }}
  .quote {{ background: #161B22; border-left: 4px solid #FACC15; padding: 14px 18px; border-radius: 8px; margin-bottom: 28px; font-size: 16px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(330px, 1fr)); gap: 18px; }}
  .card {{ background: #141923; border: 1px solid #263042; border-radius: 14px; padding: 18px; display: flex; flex-direction: column; gap: 10px; }}
  .top {{ display: flex; justify-content: space-between; align-items: center; }}
  .spk {{ font-size: 20px; font-weight: 700; color: #FACC15; }}
  .sty {{ font-size: 13px; padding: 4px 10px; border-radius: 99px; background: rgba(56,189,248,0.15); color: #38BDF8; font-weight: 600; }}
  .meta {{ font-size: 12px; color: #94A3B8; }}
  audio {{ width: 100%; height: 38px; }}
  .cmd code {{ font-size: 11px; color: #CBD5E1; word-break: break-all; display: block; background: #0B0D12; padding: 8px; border-radius: 6px; }}
</style>
</head>
<body>
  <h1>EditBro Hindi Voice Auditions</h1>
  <p class="sub">Listen to every named speaker across all 3 styles (calm cinematic, energetic friend, warm explainer), then tell EditBro which speaker + style you want to lock into <code>voices/launch_voice.json</code>.</p>
  <div class="quote">{html.escape(text)}</div>
  <div class="grid">{''.join(cards)}</div>
</body>
</html>"""
    html_path.write_text(page, encoding="utf-8")
    manifest = root / "auditions" / "manifest.json"
    manifest.write_text(json.dumps({"text": text, "seed": seed, "samples": meta_rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "status": "ok",
        "audition_html": str(html_path),
        "auditions_dir": str(aud_dir),
        "count": len(meta_rows),
        "samples": meta_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Hindi voice auditions or lock chosen launch voice")
    parser.add_argument("--generate", action="store_true", help="Generate all speaker x style audition WAVs + voices/audition.html")
    parser.add_argument("--text", default=DEFAULT_AUDITION_TEXT, help="Custom 20s Hindi audition paragraph")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--engine", choices=list(voice_engine.ENGINE_ORDER), help="Force engine override")
    parser.add_argument("--lock", action="store_true", help="Lock chosen speaker + style into voices/launch_voice.json")
    parser.add_argument("--speaker", help="Speaker name (Rohit/Divya/Aman/Rani)")
    parser.add_argument("--style", help="Style (calm cinematic / energetic friend / warm explainer)")
    parser.add_argument("--speed", type=float, default=1.0)
    parser.add_argument("--set-default", action="store_true", help="Also set as user-level default Hindi voice")
    args = parser.parse_args()

    if args.lock:
        if not args.speaker or not args.style:
            raise SystemExit("--lock requires --speaker and --style")
        desc = voice_engine.build_parler_description(args.speaker, args.style)
        out_p = voice_engine.save_launch_voice(
            speaker_name=args.speaker,
            style_description=desc,
            engine=args.engine or "indic_parler",
            seed=args.seed,
            speed=args.speed,
        )
        if args.set_default:
            voice_engine.save_user_default_voice(
                speaker_name=args.speaker,
                style_description=desc,
                engine=args.engine or "indic_parler",
                seed=args.seed,
                speed=args.speed,
            )
        print(json.dumps({"status": "locked", "path": str(out_p), "config": voice_engine.load_voice_config()}, indent=2, ensure_ascii=False))
        return 0

    res = generate_auditions(text=args.text, seed=args.seed, preferred_engine=args.engine)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
