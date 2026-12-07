"""Personalized Per-User EditBro Welcome & Update Demo Video Generator.

Builds bespoke 60fps showcase videos tailored to each creator's name, niche, pain point,
recent project context, and installed EditBro changelog highlights.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio_master
import music_bed
import sfx_forge
import tts_free
from _common import (
    REPO_ROOT,
    find_ffmpeg_pair,
    get_version,
    load_user_profile,
    parse_changelog_since,
    save_user_profile,
)

NICHE_SPECS = {
    "reels": {
        "label": "Talking-Head Reels & Shorts",
        "superpower": "Dead-air cuts + Behind-head cutouts + 688px Karaoke",
        "deliverables": ["Auto-trimmed 9:16 Reel", "MediaPipe behind-speaker titles", "Tactile HTML moodboard"],
    },
    "saas": {
        "label": "SaaS Explainers & Launch Films",
        "superpower": "Zoom match-cuts + Shape morphs + Whisper-locked UI",
        "deliverables": ["60fps Chromium motion cards", "Word-locked reveal timing", "Ducked CC0 synth groove"],
    },
    "doc": {
        "label": "YouTube Docs & Video Essays",
        "superpower": "Archival paper highlights + 7-layer clone + -16 LUFS",
        "deliverables": ["Vox editorial paper cuts", "Automated B-roll + citations", "YT chapters + CTR thumbnails"],
    },
    "3d": {
        "label": "3D Product Shorts & CAD Orbits",
        "superpower": "Three.js physics + Bezier camera orbits + Studio lighting",
        "deliverables": ["CubicBezier multi-angle pan", "8 procedural 3D looks", "After Effects + CapCut export"],
    },
}


def _classify_niche(video_type: str) -> str:
    vt = (video_type or "").lower()
    if any(k in vt for k in ("saas", "launch", "app", "tech", "explainer", "startup", "software")):
        return "saas"
    if any(k in vt for k in ("3d", "product", "cad", "arch", "blender", "forma", "music")):
        return "3d"
    if any(k in vt for k in ("doc", "youtube", "essay", "long", "education")):
        return "doc"
    return "reels"


def _clean_pain(pain: str) -> str:
    txt = re.sub(r"\s+", " ", (pain or "").strip())
    return txt[:80] if txt else "spending hours manually trimming pauses and syncing captions"


def _extract_token_time(words: list[dict], keyword: str, fallback: float) -> float:
    kw = re.sub(r"[^a-z0-9]", "", keyword.lower())
    for w in words:
        tok = re.sub(r"[^a-z0-9]", "", str(w.get("word", "")).lower())
        if kw and (tok == kw or kw in tok):
            return float(w.get("start", fallback))
    return fallback


def build_welcome_payload(
    name: str,
    video_type: str,
    pain: str,
    lang: str = "hinglish",
) -> dict:
    """Construct personalized Hinglish/English narration script & visual beats for first-time user."""
    clean_name = (name or "Creator").strip().split()[0][:24]
    niche_key = _classify_niche(video_type)
    niche = NICHE_SPECS[niche_key]
    pain_clean = _clean_pain(pain)
    ver = get_version()

    if lang.lower().startswith("hi"):
        script = (
            f"Arre {clean_name}! {niche['label']} banana pasand hai, par {pain_clean} se pakk chuke ho? "
            f"EditBro mein apni raw clip ya idea bhejo. Pehle aapke {niche['label']} ke liye tight pacing, "
            f"{niche['superpower']}, aur bina spoiler wale motion cards ready hote hain. "
            f"Phir studio CC0 sound design, voice-ducked energetic groove, aur editable timeline export—all locally on your system. "
            f"Bas apni agli clip drop karo {clean_name}, baaki EditBro sambhal lega!"
        )
        hooks = [
            {"kicker": f"MADE FOR {clean_name.upper()}", "headline": f"Hey {clean_name},", "sub": f"No more {pain_clean[:44]}"},
            {"kicker": niche["label"].upper(), "headline": "Built For Your Flow", "rows": niche["deliverables"]},
            {"kicker": "SOUND + NLE FREEDOM", "headline": "Zero Lock-In Studio", "rows": ["50 Hz Ducked CC0 Groove", "30 Real CC0 SFX + Stems", "AE · Premiere · Resolve · CapCut"]},
            {"kicker": f"EDITBRO v{ver} READY", "headline": f"Your Move, {clean_name}.", "sub": "Drop any clip or plain idea in chat."},
        ]
    else:
        script = (
            f"Hey {clean_name}! Love making {niche['label']}, yet tired of {pain_clean}? "
            f"Welcome to EditBro. Just describe what you want in plain chat—no memorizing commands. "
            f"EditBro builds {niche['superpower']} around your exact style, locks every reveal to speech, "
            f"ducks fresh music behind your voice, and hands you editable After Effects, Premiere, and CapCut files. "
            f"Drop your next clip anytime {clean_name}—let's ship something wild."
        )
        hooks = [
            {"kicker": f"MADE FOR {clean_name.upper()}", "headline": f"Hey {clean_name},", "sub": f"Tired of {pain_clean[:44]}?"},
            {"kicker": niche["label"].upper(), "headline": "Built Around Your Style", "rows": niche["deliverables"]},
            {"kicker": "SOUND + NLE FREEDOM", "headline": "Own Every Timeline", "rows": ["50 Hz Vocal-Pocket Ducking", "30 Real CC0 SFX + Stems", "AE · Premiere · Resolve · CapCut"]},
            {"kicker": f"EDITBRO v{ver} READY", "headline": f"Let's Cut, {clean_name}.", "sub": "Drop your next raw clip or idea in chat."},
        ]

    return {
        "mode": "welcome",
        "name": clean_name,
        "video_type": video_type or niche["label"],
        "niche_key": niche_key,
        "pain": pain_clean,
        "lang": lang,
        "version": ver,
        "script": script,
        "beats": hooks,
    }


def build_update_payload(
    profile: dict,
    prev_version: str | None = None,
    recent_context: str = "",
    lang: str | None = None,
) -> dict:
    """Construct personalized 'What's New For You' script combining user history & changelog delta."""
    clean_name = (profile.get("name") or "Creator").strip().split()[0][:24]
    video_type = profile.get("video_type") or "creator videos"
    chosen_lang = lang or profile.get("language") or "hinglish"
    niche_key = _classify_niche(video_type)
    cl = parse_changelog_since(prev_version, limit=4)
    cur_ver = cl["current_version"]
    highlights = cl.get("highlights") or [
        "Offline CC0 Music Bed + 30 Real SFX",
        "SaaS Match-Cut & Shape Morph Engine",
        "One-Command Companion Auto-Installer",
    ]
    ctx_clean = re.sub(r"\s+", " ", (recent_context or "").strip())
    ctx_phrase = ctx_clean[:68] if ctx_clean else f"your {video_type} edits"

    short_rows = [h.split(":")[0][:38] for h in highlights[:3]]
    while len(short_rows) < 3:
        short_rows.append("Personalized 60fps Creator Pipeline")

    if chosen_lang.lower().startswith("hi"):
        script = (
            f"Good news {clean_name}! EditBro update ho gaya hai version {cur_ver} pe. "
            f"Jo aap {ctx_phrase} bana rahe the, ab usmein teen naye upgrades seedha kaam aayenge: "
            f"{short_rows[0]}, {short_rows[1]}, aur {short_rows[2]}. "
            f"Matlab aapki purani workflow ab aur tez, tighter pacing aur better ducked audio ke saath ready hai. "
            f"Bas bolo kya edit karna hai {clean_name}, naya engine turant chalu ho jayega!"
        )
    else:
        script = (
            f"Big update for you, {clean_name}! EditBro just jumped to version {cur_ver}. "
            f"Remember {ctx_phrase}? This release unlocks three direct upgrades for your exact edits: "
            f"{short_rows[0]}, {short_rows[1]}, and {short_rows[2]}. "
            f"Every trick is built right in—better match cuts, ducked music, and personalized workflow control. "
            f"Tell EditBro what you're shipping next, {clean_name}, and try the upgrade live!"
        )

    beats = [
        {"kicker": f"UPDATED TO v{cur_ver}", "headline": f"Hey {clean_name}, Look!", "sub": f"New tools unlocked for {ctx_phrase[:38]}"},
        {"kicker": "WHAT CHANGED FOR YOUR WORKFLOW", "headline": "3 Fresh Upgrades", "rows": short_rows},
        {"kicker": f"APPLIED TO {NICHE_SPECS[niche_key]['label'].upper()}", "headline": "Ready In Your Chat", "rows": [f"Upgrades: {ctx_phrase[:34]}", "Zero-Spoiler Beat Timing", "Full NLE + CapCut Bundle"]},
        {"kicker": f"EDITBRO v{cur_ver} LIVE", "headline": f"Try It Now, {clean_name}.", "sub": "Use any plain prompt to test the new engine."},
    ]

    return {
        "mode": "update",
        "name": clean_name,
        "video_type": video_type,
        "niche_key": niche_key,
        "recent_context": ctx_phrase,
        "lang": chosen_lang,
        "previous_version": prev_version or cl.get("previous_version"),
        "version": cur_ver,
        "highlights": highlights,
        "script": script,
        "beats": beats,
    }


def _build_personalized_html(payload: dict, words: list[dict], duration_sec: float, engines_root: str = "/__editbro_engines__") -> str:
    """Render deterministic 60fps SaaS-grade personalized showcase HTML with zoom match cuts & wordReveal."""
    beats = payload["beats"]
    t_cut1 = round(duration_sec * 0.23, 3)
    t_cut2 = round(duration_sec * 0.56, 3)
    t_cut3 = round(duration_sec * 0.80, 3)

    # Lock Scene 2 rows cleanly to spoken word timestamps when possible
    w_mid_start = t_cut1 + 0.35
    r1_t = round(max(w_mid_start, w_mid_start + 0.35), 3)
    r2_t = round(max(r1_t + 0.65, t_cut1 + (t_cut2 - t_cut1) * 0.38), 3)
    r3_t = round(max(r2_t + 0.65, t_cut1 + (t_cut2 - t_cut1) * 0.68), 3)

    w_s3_start = t_cut2 + 0.32
    s3_r1 = round(w_s3_start + 0.22, 3)
    s3_r2 = round(w_s3_start + (t_cut3 - t_cut2) * 0.36, 3)
    s3_r3 = round(w_s3_start + (t_cut3 - t_cut2) * 0.68, 3)

    payload_json = json.dumps({
        "name": payload["name"],
        "version": payload["version"],
        "mode": payload["mode"],
        "beats": beats,
        "cuts": [t_cut1, t_cut2, t_cut3],
        "duration": round(duration_sec, 3),
        "s2_rows_t": [r1_t, r2_t, r3_t],
        "s3_rows_t": [s3_r1, s3_r2, s3_r3],
        "words": words,
    }, ensure_ascii=False)

    b0 = beats[0]
    b1 = beats[1]
    b2 = beats[2]
    b3 = beats[3]
    rows1 = "".join(f'<div class="rowCard" id="s2r{i}"><span class="idx">0{i+1}</span><span class="rtxt">{html.escape(r)}</span></div>' for i, r in enumerate(b1.get("rows", [])[:3]))
    rows2 = "".join(f'<div class="pillCard" id="s3r{i}"><span class="dot"></span><span>{html.escape(r)}</span></div>' for i, r in enumerate(b2.get("rows", [])[:3]))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>EditBro Personalized Demo — {html.escape(payload['name'])}</title>
<link rel="stylesheet" href="/__editbro_fonts__/fonts.css" />
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1920px; height: 1080px; overflow: hidden; background: #0B0D12; font-family: 'Inter Tight', 'Poppins', system-ui, sans-serif; color: #F8FAFC; }}
  .stage {{ position: relative; width: 1920px; height: 1080px; overflow: hidden; transform-origin: center center; }}
  .scene {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 80px 120px; opacity: 0; pointer-events: none; }}
  .kicker {{ font-family: 'JetBrains Mono', monospace; font-size: 20px; letter-spacing: 0.16em; text-transform: uppercase; color: #FACC15; margin-bottom: 18px; }}
  .heroTitle {{ font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 112px; line-height: 1.02; letter-spacing: -0.03em; text-align: center; }}
  .heroSub {{ margin-top: 26px; font-size: 36px; font-weight: 500; color: #CBD5E1; text-align: center; max-width: 1240px; }}
  .glowOrb {{ position: absolute; width: 920px; height: 920px; border-radius: 999px; background: radial-gradient(circle, rgba(250,204,21,0.22), rgba(56,189,248,0.08) 55%, transparent 72%); filter: blur(40px); z-index: 0; }}
  .paperBg {{ background: #F7F3EA; color: #141413; }}
  .paperBg .kicker {{ color: #EA580C; }}
  .gridOverlay {{ position: absolute; inset: 0; background-image: linear-gradient(to right, rgba(20,20,19,0.06) 1px, transparent 1px), linear-gradient(to bottom, rgba(20,20,19,0.06) 1px, transparent 1px); background-size: 64px 64px; pointer-events: none; }}
  .glassCard {{ position: relative; z-index: 2; width: 1420px; padding: 64px 72px; border-radius: 32px; background: rgba(255,255,255,0.88); border: 1px solid rgba(20,20,19,0.12); box-shadow: 0 32px 80px rgba(0,0,0,0.10); }}
  .sectionHead {{ font-family: 'Poppins', sans-serif; font-weight: 800; font-size: 66px; letter-spacing: -0.025em; margin-bottom: 34px; }}
  .rows {{ display: flex; flex-direction: column; gap: 20px; }}
  .rowCard {{ display: flex; align-items: center; gap: 26px; padding: 26px 32px; border-radius: 20px; background: #FFFFFF; border: 1px solid rgba(20,20,19,0.10); box-shadow: 0 8px 24px rgba(0,0,0,0.05); opacity: 0; }}
  .idx {{ font-family: 'JetBrains Mono', monospace; font-weight: 700; font-size: 24px; padding: 10px 18px; border-radius: 12px; background: #EA580C; color: #FFFFFF; }}
  .rtxt {{ font-size: 34px; font-weight: 700; color: #141413; }}
  .darkBento {{ position: relative; z-index: 2; width: 1380px; padding: 64px 72px; border-radius: 32px; background: linear-gradient(145deg, rgba(24,29,40,0.95), rgba(15,18,26,0.96)); border: 1px solid rgba(255,255,255,0.14); box-shadow: 0 36px 96px rgba(0,0,0,0.45); }}
  .pillGrid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px; margin-top: 28px; }}
  .pillCard {{ display: flex; align-items: center; gap: 16px; padding: 28px 26px; border-radius: 22px; background: rgba(255,255,255,0.06); border: 1px solid rgba(250,204,21,0.28); font-size: 27px; font-weight: 700; opacity: 0; }}
  .dot {{ width: 14px; height: 14px; border-radius: 99px; background: #38BDF8; flex-shrink: 0; }}
  .badgeRow {{ display: inline-flex; align-items: center; gap: 14px; margin-top: 34px; padding: 14px 28px; border-radius: 999px; background: rgba(250,204,21,0.16); border: 1px solid rgba(250,204,21,0.45); font-size: 24px; font-weight: 700; color: #FACC15; }}
  .capWrap {{ position: absolute; left: 0; right: 0; bottom: 52px; display: none; justify-content: center; z-index: 20; pointer-events: none; }}
  .capPill {{ display: inline-flex; flex-wrap: wrap; gap: 10px; padding: 14px 28px; border-radius: 999px; background: rgba(11,13,18,0.84); border: 1px solid rgba(255,255,255,0.16); box-shadow: 0 14px 36px rgba(0,0,0,0.35); }}
  .cw {{ font-family: 'Poppins', sans-serif; font-weight: 700; font-size: 32px; color: #E2E8F0; transition: color 80ms linear; }}
  .cw.active {{ color: #FACC15; transform: scale(1.06); }}
  .cw.past {{ color: #FFFFFF; }}
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="scene" id="sc0">
    <div class="glowOrb" id="orb0"></div>
    <div style="position:relative;z-index:2;text-align:center;">
      <div class="kicker">{html.escape(b0['kicker'])}</div>
      <div class="heroTitle">{html.escape(b0['headline'])}</div>
      <div class="heroSub">{html.escape(b0.get('sub', ''))}</div>
      <div class="badgeRow"><span>EditBro v{html.escape(payload['version'])}</span><span>·</span><span>@{html.escape(payload['name'].lower())}</span></div>
    </div>
  </div>
  <div class="scene paperBg" id="sc1">
    <div class="gridOverlay"></div>
    <div class="glassCard" id="card1">
      <div class="kicker">{html.escape(b1['kicker'])}</div>
      <div class="sectionHead">{html.escape(b1['headline'])}</div>
      <div class="rows">{rows1}</div>
    </div>
  </div>
  <div class="scene" id="sc2">
    <div class="glowOrb" style="background:radial-gradient(circle, rgba(56,189,248,0.22), rgba(250,204,21,0.08) 55%, transparent 72%);"></div>
    <div class="darkBento" id="card2">
      <div class="kicker">{html.escape(b2['kicker'])}</div>
      <div class="sectionHead" style="color:#F8FAFC;">{html.escape(b2['headline'])}</div>
      <div class="pillGrid">{rows2}</div>
    </div>
  </div>
  <div class="scene" id="sc3">
    <div class="glowOrb"></div>
    <div style="position:relative;z-index:2;text-align:center;">
      <div class="kicker">{html.escape(b3['kicker'])}</div>
      <div class="heroTitle">{html.escape(b3['headline'])}</div>
      <div class="heroSub">{html.escape(b3.get('sub', ''))}</div>
    </div>
  </div>
</div>
<div class="capWrap" id="capWrap"><div class="capPill" id="capPill"></div></div>

<script type="module">
import {{
  clamp, easeOutCubic, spring, morphInset, microBreathe, zoomMatchCut, wordReveal, continuousFloat, groupWords, syncCaptions
}} from '{engines_root}/motion_core.js';

const DATA = {payload_json};
const stage = document.getElementById('stage');
const scenes = [0,1,2,3].map(i => document.getElementById('sc'+i));
const capWrap = document.getElementById('capWrap');
const capPill = document.getElementById('capPill');
const groups = groupWords(DATA.words || [], 5);

window.VIDEO = {{ w: 1920, h: 1080, duration: DATA.duration }};

window.seek = (t) => {{
  const [c1, c2, c3] = DATA.cuts;
  const active = t < c1 ? 0 : (t < c2 ? 1 : (t < c3 ? 2 : 3));

  // Zoom match-cut pulse across cut boundaries + subtle camera breathe
  const zm = Math.max(
    zoomMatchCut(t, c1, 0.24, 1.15),
    zoomMatchCut(t, c2, 0.24, 1.15),
    zoomMatchCut(t, c3, 0.24, 1.15),
  );
  const breathe = microBreathe(t, 1.0, 1.03, 0.55);
  stage.style.transform = `scale(${{(breathe * zm).toFixed(4)}})`;

  scenes.forEach((sc, idx) => {{
    sc.style.opacity = idx === active ? '1' : '0';
  }});

  if (active === 1) {{
    const pMorph = clamp((t - c1) / 0.42);
    scenes[1].style.clipPath = morphInset(pMorph, [12, 16, 12, 16, 48], [0, 0, 0, 0, 0]);
    document.getElementById('card1').style.transform = continuousFloat(t, 4, 0.3, 1.4, 0.5);
    DATA.s2_rows_t.forEach((rt, i) => {{
      const el = document.getElementById('s2r'+i);
      if (!el) return;
      const r = wordReveal(t, rt, 0.25);
      el.style.opacity = r.opacity.toFixed(3);
      el.style.transform = `translateY(${{r.translateY.toFixed(2)}}px)`;
    }});
  }}

  if (active === 2) {{
    const pMorph = clamp((t - c2) / 0.42);
    document.getElementById('card2').style.clipPath = morphInset(pMorph, [18, 18, 18, 18, 60], [0, 0, 0, 0, 32]);
    DATA.s3_rows_t.forEach((rt, i) => {{
      const el = document.getElementById('s3r'+i);
      if (!el) return;
      const r = wordReveal(t, rt, 0.25);
      el.style.opacity = r.opacity.toFixed(3);
      el.style.transform = `translateY(${{r.translateY.toFixed(2)}}px) scale(${{(0.92 + 0.08 * clamp(r.progress)).toFixed(3)}})`;
    }});
  }}

  syncCaptions(t, 0.0, groups, capWrap, capPill);
}};

window.seek(0);
</script>
</body>
</html>"""


def render_personalized_demo(
    payload: dict,
    out_mp4: Path,
    fps: int = 30,
    offline_tts: bool = False,
) -> dict:
    """Synthesize voiceover, CC0 music bed, non-repeating SFX, render deterministic frames & master MP4."""
    out_mp4 = Path(out_mp4).resolve()
    work_dir = out_mp4.parent / f"_work_{payload['mode']}"
    work_dir.mkdir(parents=True, exist_ok=True)
    sfx_dir = work_dir / "sfx"

    vo_wav = work_dir / "vo.wav"
    vo_res = tts_free.generate_voiceover(
        payload["script"],
        vo_wav,
        lang="en-in" if str(payload.get("lang", "")).startswith("hi") else payload.get("lang", "en"),
        offline=offline_tts,
    )
    with wave.open(str(vo_wav), "rb") as wf:
        vo_dur = max(4.0, wf.getnframes() / float(max(1, wf.getframerate())))
    total_dur = round(vo_dur + 0.85, 2)

    music_wav = work_dir / "music.wav"
    mood = "saas_synth_uplift" if payload["niche_key"] == "saas" else "tech_house_groove"
    music_bed.generate_cc0_music(music_wav, duration_sec=total_dur, mood=mood, seed=sum(ord(c) for c in payload["name"]))
    sfx_forge.forge_all(sfx_dir)

    t_cut1 = round(total_dur * 0.23, 3)
    t_cut2 = round(total_dur * 0.56, 3)
    t_cut3 = round(total_dur * 0.80, 3)
    sfx_cues = [
        {"time_sec": 0.08, "path": str(sfx_forge.pick_variation(sfx_dir, "impact", 0)), "gain": 0.16},
        {"time_sec": max(0.2, t_cut1 - 0.06), "path": str(sfx_forge.pick_variation(sfx_dir, "whoosh", 0)), "gain": 0.14},
        {"time_sec": round(t_cut1 + 0.35, 3), "path": str(sfx_forge.pick_variation(sfx_dir, "pop", 0)), "gain": 0.14},
        {"time_sec": round(t_cut1 + (t_cut2 - t_cut1) * 0.38, 3), "path": str(sfx_forge.pick_variation(sfx_dir, "pop", 1)), "gain": 0.14},
        {"time_sec": round(t_cut1 + (t_cut2 - t_cut1) * 0.68, 3), "path": str(sfx_forge.pick_variation(sfx_dir, "pop", 2)), "gain": 0.14},
        {"time_sec": max(0.4, t_cut2 - 0.06), "path": str(sfx_forge.pick_variation(sfx_dir, "whoosh", 1)), "gain": 0.14},
        {"time_sec": max(0.6, t_cut3 - 0.06), "path": str(sfx_forge.pick_variation(sfx_dir, "chime", 0)), "gain": 0.16},
    ]

    html_file = work_dir / f"{payload['mode']}_scene.html"
    html_file.write_text(_build_personalized_html(payload, vo_res["words"], total_dur), encoding="utf-8")

    node_exe = shutil.which("node")
    ffmpeg, _ = find_ffmpeg_pair()
    if not (node_exe and ffmpeg):
        raise RuntimeError("Node.js and FFmpeg are required to render personalized demos.")

    silent_mp4 = work_dir / "silent.mp4"
    env = {**os.environ, "EDITBRO_FFMPEG": ffmpeg}
    frame_js = REPO_ROOT / "scripts" / "frame_render.mjs"
    subprocess.run([node_exe, str(frame_js), str(html_file), str(silent_mp4), str(fps), "1", "4"], env=env, check=True)

    master_res = audio_master.mix_and_master(
        silent_mp4,
        out_mp4,
        vo_wav=vo_wav,
        music_wav=music_wav,
        sfx_cues=sfx_cues,
        target_lufs=-14.5,
        music_volume=0.40,
    )

    if payload["mode"] == "welcome":
        save_user_profile({
            "name": payload["name"],
            "video_type": payload["video_type"],
            "niche_key": payload["niche_key"],
            "top_pain": payload["pain"],
            "language": payload["lang"],
            "welcome_video_generated": True,
            "last_seen_version": payload["version"],
            "last_welcome_video": str(out_mp4),
        })
    else:
        save_user_profile({
            "last_seen_version": payload["version"],
            "last_update_video": str(out_mp4),
        })

    return {
        "status": "ok",
        "mode": payload["mode"],
        "user": payload["name"],
        "version": payload["version"],
        "duration_sec": total_dur,
        "tts_engine": vo_res["engine"],
        "video": str(out_mp4),
        "loudness": master_res.get("loudness", {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="EditBro Personalized Per-User Welcome & Update Demo Video Generator")
    parser.add_argument("--mode", choices=["welcome", "update"], default="welcome")
    parser.add_argument("--name", help="User/creator first name or handle")
    parser.add_argument("--video-type", default="Reels and tech explainers", help="Types of videos the user creates")
    parser.add_argument("--pain", default="spending hours cutting dead air and animating captions", help="Biggest editing headache")
    parser.add_argument("--lang", default="hinglish", help="Preferred voiceover language (hinglish / en / hi)")
    parser.add_argument("--context", default="", help="Recent editing tasks/chat summary for personalized update videos")
    parser.add_argument("--from-version", help="Previous version for update changelog diff")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--offline-tts", action="store_true", help="Force offline TTS engine")
    parser.add_argument("--plan-only", action="store_true", help="Print personalized script & beats JSON without heavy rendering")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    args = parser.parse_args()

    profile = load_user_profile()
    if args.mode == "welcome":
        name = args.name or profile.get("name") or "Creator"
        payload = build_welcome_payload(name, args.video_type, args.pain, lang=args.lang)
    else:
        if args.name:
            profile["name"] = args.name
        if args.video_type and "video_type" not in profile:
            profile["video_type"] = args.video_type
        prev_v = args.from_version or profile.get("last_seen_version")
        payload = build_update_payload(profile, prev_version=prev_v, recent_context=args.context, lang=args.lang if args.name else None)

    if args.plan_only:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    res = render_personalized_demo(payload, Path(args.out), fps=args.fps, offline_tts=args.offline_tts)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
