"""Interactive Visual Storyboard / Moodboard HTML Studio (drag/resize/edit/delete/timeline + browser video download + lossless CLI apply)."""

from __future__ import annotations

import argparse
import base64
import html
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import find_ffmpeg_pair, probe_media


def _extract_filmstrip_b64(video_path: Path | None, width: int = 360) -> list[dict]:
    """Extract 4 lightweight JPEG frames embedded cleanly as data URLs so the HTML studio previews real footage offline."""
    if not video_path or not video_path.exists():
        return []
    ffmpeg, _ = find_ffmpeg_pair()
    if not ffmpeg:
        return []
    try:
        meta = probe_media(video_path)
        dur = max(0.5, float(meta.get("duration") or 1.0))
    except Exception:
        return []

    frames: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="eb_strip_") as td:
        for idx, ratio in enumerate((0.08, 0.35, 0.65, 0.9)):
            ts = round(dur * ratio, 2)
            jpg = Path(td) / f"f{idx}.jpg"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-ss", f"{ts:.2f}", "-i", str(video_path), "-frames:v", "1", "-vf", f"scale={width}:-1", "-q:v", "5", str(jpg)],
                capture_output=True,
                check=False,
            )
            if jpg.exists():
                b64 = base64.b64encode(jpg.read_bytes()).decode("ascii")
                frames.append({"time_sec": ts, "data_url": f"data:image/jpeg;base64,{b64}"})
    return frames


def build_interactive_studio_html(
    timeline: dict,
    out_html: Path,
    video_rel_src: str = "",
    embed_keyframes: bool = True,
) -> Path:
    """Write a complete self-contained visual storyboard & moodboard HTML editor + direct video exporter."""
    res = timeline.get("resolution", {})
    w = int(res.get("width", 1080))
    h = int(res.get("height", 1920))
    dur = max(1.0, float(timeline.get("duration_sec") or 6.0))
    tracks = timeline.get("tracks", {})
    sub_cfg = timeline.get("subtitle_config") or {
        "anim": "strip_banner_90" if h > w else "pill_capsule",
        "font_name": "Poppins",
        "font_size_px": int(round(77 * h / 1920)) if h > w else int(round(48 * h / 1350)),
        "bottom_px": int(round(688 * h / 1920)) if h > w else int(round(h * 0.148)),
        "strip_height_px": int(round(109 * h / 1920)),
        "strip_opacity": 0.90,
        "text_color": "#111111" if h > w else "#FFFFFF",
        "accent_color": "#D97706" if h > w else "#FACC15",
    }

    cuts = tracks.get("cuts", [])
    vid_path = Path(cuts[0]["path"]) if cuts and cuts[0].get("path") else None
    filmstrip = _extract_filmstrip_b64(vid_path if embed_keyframes else None)

    state_payload = {
        "project_name": timeline.get("project_name", "EditBro_Project"),
        "style_id": timeline.get("style_id", "hormozi-kinetic-pop"),
        "aspect_ratio": timeline.get("aspect_ratio", "9:16" if h > w else "16:9"),
        "width": w,
        "height": h,
        "fps": int(timeline.get("fps", 30)),
        "duration_sec": dur,
        "video_src": video_rel_src or (vid_path.as_uri() if vid_path and vid_path.exists() else ""),
        "subtitle_config": sub_cfg,
        "captions": tracks.get("captions", []),
        "layers": tracks.get("layers", []),
        "broll": tracks.get("broll", []),
        "sfx": tracks.get("sfx", []),
        "keyframes": filmstrip,
    }

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(str(state_payload['project_name']))} — EditBro Interactive Visual Studio</title>
<style>
  :root {{
    --bg: #0D0E12; --panel: #151821; --raised: #1D212E; --ink: #F5F7FA; --muted: #9BA3B4;
    --gold: #E5A93B; --line: rgba(255,255,255,0.10); --accent: #38BDF8;
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: var(--bg); color: var(--ink); min-height: 100vh; display: flex; flex-direction: column; }}
  header {{
    height: 54px; padding: 0 18px; background: var(--panel); border-bottom: 1px solid var(--line);
    display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
  }}
  .brand {{ font-weight: 700; font-size: 14px; display: flex; align-items: center; gap: 10px; }}
  .badge {{ font-size: 11px; padding: 3px 8px; border-radius: 99px; background: rgba(229,169,59,0.18); color: var(--gold); border: 1px solid rgba(229,169,59,0.4); }}
  .top-actions {{ display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }}
  button, .btn-file {{
    font-family: inherit; font-size: 12px; font-weight: 600; padding: 7px 12px; border-radius: 7px;
    border: 1px solid var(--line); background: var(--raised); color: var(--ink); cursor: pointer;
  }}
  button:hover {{ border-color: var(--gold); }}
  .btn-gold {{ background: var(--gold); color: #111; border-color: var(--gold); }}
  .btn-blue {{ background: #2563EB; color: #FFF; border-color: #2563EB; }}
  .btn-danger {{ background: rgba(239,68,68,0.16); color: #FCA5A5; border-color: rgba(239,68,68,0.4); }}

  .workspace {{ flex: 1; display: grid; grid-template-columns: 310px 1fr 340px; min-height: 0; }}
  .sidebar {{ background: var(--panel); border-right: 1px solid var(--line); padding: 14px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }}
  .inspector {{ background: var(--panel); border-left: 1px solid var(--line); padding: 14px; overflow-y: auto; display: flex; flex-direction: column; gap: 14px; }}
  .stage-col {{ display: flex; flex-direction: column; min-width: 0; background: #07080B; }}

  .stage-wrap {{
    flex: 1; display: flex; align-items: center; justify-content: center; padding: 14px; position: relative; min-height: 320px;
  }}
  canvas#stage {{
    max-width: 100%; max-height: 62vh; background: #000; border: 1px solid var(--line); border-radius: 10px;
    box-shadow: 0 22px 60px rgba(0,0,0,0.65); cursor: grab;
  }}
  canvas#stage:active {{ cursor: grabbing; }}
  .stage-hint {{ position: absolute; bottom: 10px; left: 50%; transform: translateX(-50%); font-size: 11px; color: var(--muted); background: rgba(13,14,18,0.85); padding: 4px 10px; border-radius: 99px; pointer-events: none; }}

  .timeline-dock {{ background: var(--panel); border-top: 1px solid var(--line); padding: 10px 16px 14px; }}
  .tl-controls {{ display: flex; align-items: center; gap: 12px; margin-bottom: 10px; flex-wrap: wrap; }}
  .tl-scrubber {{ flex: 1; accent-color: var(--gold); }}
  .tl-tracks {{ position: relative; background: #0B0C10; border: 1px solid var(--line); border-radius: 8px; padding: 8px 0; overflow-x: auto; }}
  .tl-playhead {{ position: absolute; top: 0; bottom: 0; width: 2px; background: #EF4444; pointer-events: none; z-index: 10; }}
  .tl-row {{ height: 28px; position: relative; border-bottom: 1px solid rgba(255,255,255,0.04); display: flex; align-items: center; }}
  .tl-clip {{
    position: absolute; height: 22px; border-radius: 5px; background: rgba(56,189,248,0.22); border: 1px solid rgba(56,189,248,0.65);
    font-size: 11px; padding: 0 8px; display: flex; align-items: center; overflow: hidden; white-space: nowrap; cursor: move; user-select: none;
  }}
  .tl-clip.behind {{ background: rgba(168,85,247,0.28); border-color: rgba(192,132,252,0.85); }}
  .tl-clip.active {{ box-shadow: 0 0 0 2px var(--gold); background: rgba(229,169,59,0.28); border-color: var(--gold); }}
  .tl-handle-l, .tl-handle-r {{ position: absolute; top: 0; bottom: 0; width: 7px; cursor: ew-resize; background: rgba(255,255,255,0.22); }}
  .tl-handle-l {{ left: 0; }} .tl-handle-r {{ right: 0; }}

  h3 {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; color: var(--gold); margin-bottom: 8px; }}
  .card {{ background: var(--raised); border: 1px solid var(--line); border-radius: 9px; padding: 11px; }}
  .layer-list {{ display: flex; flex-direction: column; gap: 6px; }}
  .layer-btn {{ text-align: left; display: flex; justify-content: space-between; align-items: center; gap: 8px; width: 100%; }}
  .layer-btn.active {{ border-color: var(--gold); background: rgba(229,169,59,0.14); }}
  label {{ display: block; font-size: 11px; color: var(--muted); margin: 7px 0 3px; }}
  input, select, textarea {{
    width: 100%; background: #0E1016; border: 1px solid var(--line); border-radius: 6px; padding: 6px 8px;
    color: var(--ink); font-family: inherit; font-size: 12px;
  }}
  .row2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }}
  .check-row {{ display: flex; align-items: center; gap: 8px; margin-top: 8px; font-size: 12px; }}
  .check-row input {{ width: auto; }}
  #export-status {{ font-size: 12px; color: var(--accent); margin-left: 6px; }}

  @media (max-width: 1040px) {{
    .workspace {{ grid-template-columns: 1fr; }}
    .sidebar, .inspector {{ border: none; border-bottom: 1px solid var(--line); }}
  }}
</style>
</head>
<body>
<header>
  <div class="brand">
    <span>EditBro Studio · Visual Moodboard &amp; Tweaker</span>
    <span class="badge" id="meta-badge"></span>
    <span id="export-status"></span>
  </div>
  <div class="top-actions">
    <label class="btn-file" style="margin:0;">Load Local Video <input type="file" id="vid-picker" accept="video/*" style="display:none;"></label>
    <button type="button" onclick="toggleGuides()">Safe Guides</button>
    <button type="button" class="btn-gold" onclick="downloadMoodboardJson()">Save Approved Moodboard (.json)</button>
    <button type="button" class="btn-blue" id="btn-export-vid" onclick="renderAndDownloadVideo()">Download Updated Video</button>
  </div>
</header>

<div class="workspace">
  <aside class="sidebar">
    <div class="card">
      <h3>Add / Layer Elements</h3>
      <div class="row2">
        <button type="button" onclick="addLayer('text')">+ Text</button>
        <button type="button" onclick="addLayer('behind')">+ Behind Subject</button>
      </div>
      <div class="row2" style="margin-top:6px;">
        <button type="button" onclick="addLayer('shape')">+ Highlight Bar</button>
        <button type="button" onclick="duplicateSelected()">Duplicate</button>
      </div>
    </div>

    <div class="card">
      <h3>Layers Stack</h3>
      <div class="layer-list" id="layer-list"></div>
    </div>

    <div class="card">
      <h3>Subtitles Master Style</h3>
      <label>Animation Mode</label>
      <select id="sub-anim" onchange="updateSubCfg('anim', this.value)">
        <option value="strip_banner_90">90% Strip Banner (688px / Poppins 77)</option>
        <option value="pill_capsule">Dark Capsule Pill (4:5 Guide)</option>
        <option value="pop_bounce">Pop Elastic Bounce</option>
        <option value="slide_up_fade">Slide Up + Fade</option>
        <option value="karaoke_fill">Karaoke Word Sweep</option>
        <option value="karaoke_box">Karaoke Bold Yellow Box</option>
        <option value="word_slam">Single Word Kinetic Slam</option>
      </select>
      <div class="row2">
        <div><label>Font Size (px)</label><input type="number" id="sub-size" oninput="updateSubCfg('font_size_px', +this.value)"></div>
        <div><label>Bottom Pos (px)</label><input type="number" id="sub-bottom" oninput="updateSubCfg('bottom_px', +this.value)"></div>
      </div>
      <div class="row2">
        <div><label>Text Color</label><input type="color" id="sub-col" oninput="updateSubCfg('text_color', this.value)"></div>
        <div><label>Accent Highlight</label><input type="color" id="sub-acc" oninput="updateSubCfg('accent_color', this.value)"></div>
      </div>
      <label>Font Family</label>
      <select id="sub-font" onchange="updateSubCfg('font_name', this.value)">
        <option value="Poppins">Poppins Bold</option>
        <option value="Inter Tight">Inter Tight</option>
        <option value="Playfair Display">Playfair Display</option>
        <option value="JetBrains Mono">JetBrains Mono</option>
      </select>
    </div>
  </aside>

  <main class="stage-col">
    <div class="stage-wrap">
      <canvas id="stage"></canvas>
      <div class="stage-hint">Drag any text/graphic directly on canvas · Drag clip edges below for Start/End timing</div>
    </div>

    <div class="timeline-dock">
      <div class="tl-controls">
        <button type="button" id="btn-play" onclick="togglePlay()">Play Preview</button>
        <span id="tc-readout" style="font-family:Consolas,monospace;font-size:12px;">0.00s / 0.00s</span>
        <input type="range" class="tl-scrubber" id="tl-scrubber" min="0" max="10" step="0.02" value="0" oninput="seekTo(+this.value)">
      </div>
      <div class="tl-tracks" id="tl-tracks"></div>
    </div>
  </main>

  <aside class="inspector">
    <div class="card" id="layer-inspector">
      <h3>Selected Layer Properties</h3>
      <div id="ins-empty" style="font-size:12px;color:var(--muted);">Click any layer on canvas or timeline to drag, edit, resize, retime, or delete it.</div>
      <div id="ins-fields" style="display:none;">
        <label>Layer Name</label><input id="f-name" oninput="setProp('name', this.value)">
        <label>Text Content</label><textarea id="f-text" rows="2" oninput="setProp('text', this.value)"></textarea>
        <div class="row2">
          <div><label>X (px)</label><input type="number" id="f-x" oninput="setProp('x', +this.value)"></div>
          <div><label>Y (px)</label><input type="number" id="f-y" oninput="setProp('y', +this.value)"></div>
        </div>
        <div class="row2">
          <div><label>Font Size / Width</label><input type="number" id="f-size" oninput="setPropSize(+this.value)"></div>
          <div><label>Opacity (%)</label><input type="number" min="0" max="100" id="f-op" oninput="setProp('opacity', +this.value)"></div>
        </div>
        <div class="row2">
          <div><label>Start (in_sec)</label><input type="number" step="0.1" id="f-in" oninput="setProp('in_sec', Math.max(0, +this.value))"></div>
          <div><label>End (out_sec)</label><input type="number" step="0.1" id="f-out" oninput="setProp('out_sec', Math.min(STATE.duration_sec, +this.value))"></div>
        </div>
        <div class="row2">
          <div><label>Color</label><input type="color" id="f-col" oninput="setProp('color', this.value)"></div>
          <div><label>Order</label>
            <div class="row2"><button type="button" onclick="moveOrder(-1)">Back</button><button type="button" onclick="moveOrder(1)">Front</button></div>
          </div>
        </div>
        <div class="check-row"><input type="checkbox" id="f-behind" onchange="setProp('behind_subject', this.checked)"><label for="f-behind" style="margin:0;color:var(--ink);">Render Behind Character Cutout</label></div>
        <div style="margin-top:12px;">
          <button type="button" class="btn-danger" style="width:100%;" onclick="deleteSelected()">Delete This Element</button>
        </div>
      </div>
    </div>

    <div class="card">
      <h3>Approved Moodboard Handoff</h3>
      <p style="font-size:11.5px;line-height:1.5;color:var(--muted);">
        1. Drag/tweak layers above.<br>
        2. Hit <b>Download Updated Video</b> for instant browser render, OR <b>Save Approved Moodboard (.json)</b> and run:<br>
        <code style="display:block;margin-top:6px;padding:6px;background:#090A0E;border-radius:5px;color:#F5F7FA;font-size:10.5px;">python scripts/storyboard_studio.py --apply approved_moodboard.json --timeline work/timeline.json --out deliverables/final.mp4</code>
      </p>
    </div>
  </aside>
</div>

<video id="src-video" muted playsinline style="display:none;" crossorigin="anonymous"></video>
<script>
  const STATE = {json.dumps(state_payload)};
  STATE.layers = (STATE.layers || []).map((l, i) => ({{
    id: l.id || ('lyr_' + i), type: l.type || 'text', name: l.name || l.text || ('Layer ' + (i+1)),
    text: l.text ?? '', x: l.x ?? Math.round(STATE.width * 0.14), y: l.y ?? Math.round(STATE.height * 0.24),
    width: l.width ?? 420, height: l.height ?? 14, font_size: l.font_size ?? 64,
    color: l.color || '#FACC15', opacity: l.opacity ?? 100,
    in_sec: l.in_sec ?? 0, out_sec: l.out_sec ?? STATE.duration_sec,
    behind_subject: !!l.behind_subject
  }}));

  let curT = 0, playing = false, showGuides = true, selectedId = STATE.layers.find(l => l.type !== 'solid')?.id || STATE.layers[0]?.id || null;
  let dragMode = null, dragOffX = 0, dragOffY = 0;

  const canvas = document.getElementById('stage');
  canvas.width = STATE.width; canvas.height = STATE.height;
  const ctx = canvas.getContext('2d');
  const vid = document.getElementById('src-video');
  let hasLiveVideo = false;

  if (STATE.video_src) {{
    vid.src = STATE.video_src;
    vid.onloadeddata = () => {{ hasLiveVideo = true; renderFrame(); }};
  }}
  const kfImgs = (STATE.keyframes || []).map(k => {{
    const img = new Image(); img.src = k.data_url; return {{ t: k.time_sec, img }};
  }});

  document.getElementById('vid-picker').addEventListener('change', (e) => {{
    const f = e.target.files?.[0];
    if (!f) return;
    vid.src = URL.createObjectURL(f);
    vid.onloadeddata = () => {{ hasLiveVideo = true; renderFrame(); }};
  }});

  document.getElementById('tl-scrubber').max = STATE.duration_sec;
  document.getElementById('meta-badge').textContent = `${{STATE.aspect_ratio}} · ${{STATE.width}}x${{STATE.height}} · ${{STATE.duration_sec.toFixed(1)}}s`;
  document.getElementById('sub-anim').value = STATE.subtitle_config.anim || 'strip_banner_90';
  document.getElementById('sub-size').value = STATE.subtitle_config.font_size_px || 77;
  document.getElementById('sub-bottom').value = STATE.subtitle_config.bottom_px || 688;
  document.getElementById('sub-col').value = STATE.subtitle_config.text_color || '#111111';
  document.getElementById('sub-acc').value = STATE.subtitle_config.accent_color || '#D97706';
  document.getElementById('sub-font').value = STATE.subtitle_config.font_name || 'Poppins';

  function toggleGuides() {{ showGuides = !showGuides; renderFrame(); }}

  function activeCaptionAt(t) {{
    return (STATE.captions || []).find(c => t >= c.start && t <= c.end) || null;
  }}

  function renderFrame() {{
    const W = STATE.width, H = STATE.height;
    ctx.clearRect(0, 0, W, H);
    ctx.fillStyle = '#0B0D12';
    ctx.fillRect(0, 0, W, H);

    if (hasLiveVideo && vid.readyState >= 2) {{
      if (Math.abs(vid.currentTime - curT) > 0.08 && !playing) vid.currentTime = Math.min(curT, vid.duration || curT);
      ctx.drawImage(vid, 0, 0, W, H);
    }} else if (kfImgs.length) {{
      let best = kfImgs[0];
      for (const kf of kfImgs) if (Math.abs(kf.t - curT) < Math.abs(best.t - curT)) best = kf;
      if (best.img.complete) ctx.drawImage(best.img, 0, 0, W, H);
    }}

    // Draw ordered layers (behind_subject first with visual badge outline when selected)
    const drawLayerList = (filterFn) => {{
      STATE.layers.filter(l => filterFn(l) && curT >= l.in_sec && curT <= l.out_sec).forEach(l => {{
        ctx.save();
        ctx.globalAlpha = Math.max(0, Math.min(1, (l.opacity ?? 100) / 100));
        if (l.type === 'solid') {{
          ctx.fillStyle = l.color || '#0B0D12';
          ctx.fillRect(0, 0, W, H);
        }} else if (l.type === 'shape') {{
          ctx.fillStyle = l.color || '#FACC15';
          ctx.fillRect(l.x, l.y, l.width || 360, l.height || 14);
        }} else if (l.type === 'text') {{
          const fs = l.font_size || 64;
          ctx.font = `700 ${{fs}}px "${{STATE.subtitle_config.font_name || 'Poppins'}}", Segoe UI, sans-serif`;
          ctx.fillStyle = l.color || '#FACC15';
          ctx.fillText(l.text || '', l.x, l.y + fs);
        }}
        if (l.id === selectedId) {{
          ctx.globalAlpha = 1;
          ctx.strokeStyle = l.behind_subject ? '#C084FC' : '#E5A93B';
          ctx.lineWidth = 3;
          ctx.setLineDash([8, 6]);
          const bw = l.type === 'shape' ? (l.width || 360) : Math.max(180, (l.text || '').length * (l.font_size || 64) * 0.56);
          const bh = l.type === 'shape' ? Math.max(24, l.height || 14) : (l.font_size || 64) * 1.25;
          ctx.strokeRect(l.x - 8, l.y - 6, bw + 16, bh + 12);
        }}
        ctx.restore();
      }});
    }};
    drawLayerList(l => l.type === 'solid' || l.behind_subject);
    drawLayerList(l => l.type !== 'solid' && !l.behind_subject);

    // Draw Live Subtitle Block with exact 688px / 4:5 geometry
    const cap = activeCaptionAt(curT);
    const sc = STATE.subtitle_config;
    const subFs = sc.font_size_px || 77;
    const bottomPx = sc.bottom_px || 688;
    const subTxt = cap ? cap.text : 'Live Subtitle Preview';
    const anim = sc.anim || 'strip_banner_90';

    ctx.save();
    ctx.font = `700 ${{subFs}}px "${{sc.font_name || 'Poppins'}}", Segoe UI, sans-serif`;
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    if (anim === 'strip_banner_90') {{
      const sh = sc.strip_height_px || Math.round(subFs * 1.42);
      const sy = H - bottomPx - sh;
      ctx.fillStyle = 'rgba(255,255,255,0.90)';
      ctx.fillRect(0, sy, W, sh);
      ctx.fillStyle = sc.text_color || '#111111';
      ctx.fillText(subTxt, W / 2, sy + sh / 2);
    }} else if (anim === 'pill_capsule') {{
      const tw = ctx.measureText(subTxt).width + 58;
      const ph = Math.round(subFs * 1.55);
      const px = (W - tw) / 2, py = H - bottomPx - ph;
      ctx.fillStyle = 'rgba(22,22,24,0.88)';
      ctx.beginPath(); ctx.roundRect(px, py, tw, ph, 14); ctx.fill();
      ctx.fillStyle = sc.text_color || '#FFFFFF';
      ctx.fillText(subTxt, W / 2, py + ph / 2);
    }} else if (anim === 'karaoke_box') {{
      const txtUp = subTxt.toUpperCase();
      const tw = ctx.measureText(txtUp).width + 36;
      const bh = Math.round(subFs * 1.38);
      ctx.fillStyle = sc.accent_color || '#FACC15';
      ctx.beginPath(); ctx.roundRect((W - tw) / 2, H - bottomPx - bh / 2, tw, bh, 10); ctx.fill();
      ctx.fillStyle = '#0A0B0E';
      ctx.fillText(txtUp, W / 2, H - bottomPx);
    }} else {{
      ctx.lineWidth = 6; ctx.strokeStyle = '#000';
      ctx.strokeText(subTxt, W / 2, H - bottomPx);
      ctx.fillStyle = sc.accent_color || '#FACC15';
      ctx.fillText(subTxt, W / 2, H - bottomPx);
    }}
    ctx.restore();

    if (showGuides) {{
      ctx.save();
      ctx.strokeStyle = 'rgba(56,189,248,0.45)';
      ctx.lineWidth = 2;
      ctx.strokeRect(W * 0.06, H * 0.12, W * 0.88, H * 0.72);
      ctx.restore();
    }}
    document.getElementById('tc-readout').textContent = `${{curT.toFixed(2)}}s / ${{STATE.duration_sec.toFixed(2)}}s`;
    document.getElementById('tl-scrubber').value = curT;
    const ph = document.getElementById('tl-playhead');
    if (ph) ph.style.left = `${{(curT / STATE.duration_sec) * 100}}%`;
  }}

  function seekTo(t) {{ curT = Math.max(0, Math.min(STATE.duration_sec, t)); renderFrame(); }}

  let rafId = null, lastTs = 0;
  function tick(ts) {{
    if (!playing) return;
    if (lastTs) {{
      curT += (ts - lastTs) / 1000;
      if (curT > STATE.duration_sec) curT = 0;
      renderFrame();
    }}
    lastTs = ts;
    rafId = requestAnimationFrame(tick);
  }}
  function togglePlay() {{
    playing = !playing;
    document.getElementById('btn-play').textContent = playing ? 'Pause' : 'Play Preview';
    lastTs = 0;
    if (playing) {{ if (hasLiveVideo) vid.play().catch(()=>{{}}); tick(performance.now()); }}
    else {{ if (hasLiveVideo) vid.pause(); cancelAnimationFrame(rafId); }}
  }}

  // Direct Canvas Drag & Drop
  canvas.addEventListener('mousedown', (e) => {{
    const rect = canvas.getBoundingClientRect();
    const cx = (e.clientX - rect.left) * (STATE.width / rect.width);
    const cy = (e.clientY - rect.top) * (STATE.height / rect.height);
    const hit = [...STATE.layers].reverse().find(l =>
      l.type !== 'solid' && curT >= l.in_sec && curT <= l.out_sec &&
      cx >= l.x - 20 && cx <= l.x + Math.max(180, l.width || 300) && cy >= l.y - 20 && cy <= l.y + 130
    );
    if (hit) {{
      selectedId = hit.id; dragMode = 'canvas'; dragOffX = cx - hit.x; dragOffY = cy - hit.y;
      syncUI(); renderFrame();
    }}
  }});
  window.addEventListener('mousemove', (e) => {{
    if (!dragMode) return;
    const sel = STATE.layers.find(l => l.id === selectedId);
    if (!sel) return;
    if (dragMode === 'canvas') {{
      const rect = canvas.getBoundingClientRect();
      sel.x = Math.round((e.clientX - rect.left) * (STATE.width / rect.width) - dragOffX);
      sel.y = Math.round((e.clientY - rect.top) * (STATE.height / rect.height) - dragOffY);
      syncInspector(); renderFrame();
    }}
  }});
  window.addEventListener('mouseup', () => {{ dragMode = null; }});

  function syncUI() {{
    const list = document.getElementById('layer-list');
    list.innerHTML = STATE.layers.map(l => `
      <button type="button" class="layer-btn ${{l.id === selectedId ? 'active' : ''}}" onclick="selectLayer('${{l.id}}')">
        <span>${{l.behind_subject ? '[BG-SUB] ' : ''}}${{l.name}}</span>
        <span style="color:var(--muted);font-size:10px;">${{l.in_sec.toFixed(1)}}-${{l.out_sec.toFixed(1)}}s</span>
      </button>
    `).join('');

    const tracks = document.getElementById('tl-tracks');
    tracks.innerHTML = '<div class="tl-playhead" id="tl-playhead"></div>' + STATE.layers.filter(l => l.type !== 'solid').map(l => {{
      const left = (l.in_sec / STATE.duration_sec) * 100;
      const wPct = Math.max(4, ((l.out_sec - l.in_sec) / STATE.duration_sec) * 100);
      return `<div class="tl-row">
        <div class="tl-clip ${{l.behind_subject ? 'behind' : ''}} ${{l.id === selectedId ? 'active' : ''}}"
             style="left:${{left}}%;width:${{wPct}}%;" onmousedown="startTlDrag(event, '${{l.id}}', 'move')">
          <div class="tl-handle-l" onmousedown="startTlDrag(event, '${{l.id}}', 'l')"></div>
          <span>${{l.name}}</span>
          <div class="tl-handle-r" onmousedown="startTlDrag(event, '${{l.id}}', 'r')"></div>
        </div>
      </div>`;
    }}).join('');
    syncInspector();
  }}

  function startTlDrag(ev, id, mode) {{
    ev.stopPropagation();
    selectedId = id; syncUI();
    const barRow = document.getElementById('tl-tracks').getBoundingClientRect();
    const l = STATE.layers.find(x => x.id === id);
    const startX = ev.clientX, origIn = l.in_sec, origOut = l.out_sec;
    const onMove = (mEv) => {{
      const dt = ((mEv.clientX - startX) / Math.max(100, barRow.width)) * STATE.duration_sec;
      if (mode === 'move') {{
        const len = origOut - origIn;
        l.in_sec = Math.max(0, Math.min(STATE.duration_sec - len, +(origIn + dt).toFixed(2)));
        l.out_sec = +(l.in_sec + len).toFixed(2);
      }} else if (mode === 'l') {{
        l.in_sec = Math.max(0, Math.min(l.out_sec - 0.2, +(origIn + dt).toFixed(2)));
      }} else if (mode === 'r') {{
        l.out_sec = Math.min(STATE.duration_sec, Math.max(l.in_sec + 0.2, +(origOut + dt).toFixed(2)));
      }}
      syncUI(); renderFrame();
    }};
    const onUp = () => {{ window.removeEventListener('mousemove', onMove); window.removeEventListener('mouseup', onUp); }};
    window.addEventListener('mousemove', onMove); window.addEventListener('mouseup', onUp);
  }}

  function syncInspector() {{
    const l = STATE.layers.find(x => x.id === selectedId);
    document.getElementById('ins-empty').style.display = l ? 'none' : 'block';
    document.getElementById('ins-fields').style.display = l ? 'block' : 'none';
    if (!l) return;
    document.getElementById('f-name').value = l.name || '';
    document.getElementById('f-text').value = l.text || '';
    document.getElementById('f-x').value = l.x ?? 0;
    document.getElementById('f-y').value = l.y ?? 0;
    document.getElementById('f-size').value = l.type === 'shape' ? (l.width || 360) : (l.font_size || 64);
    document.getElementById('f-op').value = l.opacity ?? 100;
    document.getElementById('f-in').value = l.in_sec ?? 0;
    document.getElementById('f-out').value = l.out_sec ?? STATE.duration_sec;
    document.getElementById('f-col').value = (l.color && l.color.startsWith('#')) ? l.color : '#FACC15';
    document.getElementById('f-behind').checked = !!l.behind_subject;
  }}

  function selectLayer(id) {{ selectedId = id; syncUI(); renderFrame(); }}
  function setProp(k, v) {{ const l = STATE.layers.find(x => x.id === selectedId); if (l) {{ l[k] = v; syncUI(); renderFrame(); }} }}
  function setPropSize(v) {{ const l = STATE.layers.find(x => x.id === selectedId); if (l) {{ if (l.type==='shape') l.width = v; else l.font_size = v; renderFrame(); }} }}
  function updateSubCfg(k, v) {{ STATE.subtitle_config[k] = v; renderFrame(); }}
  function addLayer(kind) {{
    const id = 'lyr_' + Date.now();
    STATE.layers.push({{
      id, type: kind === 'shape' ? 'shape' : 'text',
      name: kind === 'behind' ? 'Behind Character Title' : (kind === 'shape' ? 'Accent Bar' : 'New Text'),
      text: kind === 'shape' ? '' : (kind === 'behind' ? 'DEPTH' : 'Editable Title'),
      x: Math.round(STATE.width * 0.16), y: Math.round(STATE.height * (kind === 'behind' ? 0.22 : 0.35)),
      width: 420, height: 14, font_size: kind === 'behind' ? 130 : 64, color: '#FACC15', opacity: 100,
      in_sec: Math.round(curT * 10) / 10, out_sec: Math.min(STATE.duration_sec, +(curT + 2.5).toFixed(1)),
      behind_subject: kind === 'behind'
    }});
    selectedId = id; syncUI(); renderFrame();
  }}
  function duplicateSelected() {{
    const src = STATE.layers.find(x => x.id === selectedId); if (!src) return;
    const copy = JSON.parse(JSON.stringify(src)); copy.id = 'lyr_' + Date.now(); copy.name += ' Copy'; copy.y += 45;
    STATE.layers.push(copy); selectedId = copy.id; syncUI(); renderFrame();
  }}
  function deleteSelected() {{ STATE.layers = STATE.layers.filter(x => x.id !== selectedId); selectedId = STATE.layers[0]?.id || null; syncUI(); renderFrame(); }}
  function moveOrder(delta) {{
    const idx = STATE.layers.findIndex(x => x.id === selectedId);
    const nxt = idx + delta;
    if (idx < 0 || nxt < 0 || nxt >= STATE.layers.length) return;
    const [item] = STATE.layers.splice(idx, 1); STATE.layers.splice(nxt, 0, item);
    syncUI(); renderFrame();
  }}

  function buildApprovedMoodboardPayload() {{
    return {{
      project_name: STATE.project_name,
      style_id: STATE.style_id,
      aspect: STATE.aspect_ratio,
      duration_sec: STATE.duration_sec,
      subtitle_config: STATE.subtitle_config,
      layers: STATE.layers,
      beats: STATE.layers.filter(l => l.type !== 'solid').map(l => ({{
        id: l.id, kind: l.behind_subject ? 'behind_subject' : 'floating_card',
        headline: l.text || l.name, x: l.x, y: l.y, in_sec: l.in_sec, out_sec: l.out_sec,
        color: l.color, opacity: l.opacity, behind_subject: !!l.behind_subject
      }}))
    }};
  }}

  function downloadMoodboardJson() {{
    const blob = new Blob([JSON.stringify(buildApprovedMoodboardPayload(), null, 2)], {{ type: 'application/json' }});
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'approved_moodboard.json'; a.click();
  }}

  async function renderAndDownloadVideo() {{
    if (typeof canvas.captureStream !== 'function' || typeof MediaRecorder === 'undefined') {{
      alert('Your browser does not support client-side video recording. Save approved_moodboard.json instead!'); return;
    }}
    const status = document.getElementById('export-status');
    status.textContent = 'Recording updated video in browser...';
    const mime = MediaRecorder.isTypeSupported('video/mp4;codecs=avc1') ? 'video/mp4' : 'video/webm;codecs=vp9';
    const ext = mime.startsWith('video/mp4') ? 'mp4' : 'webm';
    const stream = canvas.captureStream(STATE.fps || 30);
    const rec = new MediaRecorder(stream, {{ mimeType: mime, videoBitsPerSecond: 6000000 }});
    const chunks = [];
    rec.ondataavailable = (e) => {{ if (e.data && e.data.size > 0) chunks.push(e.data); }};
    rec.onstop = () => {{
      const blob = new Blob(chunks, {{ type: mime }});
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
      a.download = `${{STATE.project_name}}_tweaked.${{ext}}`; a.click();
      status.textContent = `Downloaded ${{STATE.project_name}}_tweaked.${{ext}}!`;
    }};
    playing = false; curT = 0;
    if (hasLiveVideo) {{ vid.currentTime = 0; vid.play().catch(()=>{{}}); }}
    rec.start();
    const startMs = performance.now();
    const loop = () => {{
      curT = (performance.now() - startMs) / 1000;
      if (curT >= STATE.duration_sec) {{
        if (hasLiveVideo) vid.pause();
        renderFrame();
        rec.stop();
        return;
      }}
      renderFrame();
      requestAnimationFrame(loop);
    }};
    requestAnimationFrame(loop);
  }}

  syncUI();
  renderFrame();
</script>
</body>
</html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(doc, encoding="utf-8")
    return out_html


def apply_approved_moodboard(
    moodboard_path: Path,
    timeline_path: Path,
    out_mp4: Path,
) -> dict:
    """Apply user-edited approved_moodboard.json to lossless re-render video via edit_pipeline or motion_render."""
    plan = json.loads(moodboard_path.read_text(encoding="utf-8-sig"))
    tl = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
    proj_dir = timeline_path.parent.parent

    # Synchronize edited layer properties cleanly into timeline.json as well
    if "layers" in plan:
        tl.setdefault("tracks", {})["layers"] = plan["layers"]
    if "subtitle_config" in plan:
        tl["subtitle_config"] = plan["subtitle_config"]
    timeline_path.write_text(json.dumps(tl, indent=2), encoding="utf-8")

    cuts = tl.get("tracks", {}).get("cuts", [])
    vo_info = tl.get("vo", {})
    words_p = Path(vo_info["words_json"]) if vo_info.get("words_json") and Path(vo_info["words_json"]).exists() else None
    music_list = tl.get("tracks", {}).get("music", [])
    music_p = Path(music_list[0]["path"]) if music_list and music_list[0].get("path") and Path(music_list[0]["path"]).exists() else None

    if cuts and cuts[0].get("path") and Path(cuts[0]["path"]).exists():
        import edit_pipeline
        return edit_pipeline.render_edit(
            Path(cuts[0]["path"]),
            words_p,
            plan.get("style_id") or tl.get("style_id", "hormozi-kinetic-pop"),
            proj_dir,
            music_p,
            preview=False,
            out_mp4=out_mp4,
            plan_json=moodboard_path,
        )
    raise FileNotFoundError("No raw cut source found inside timeline.json cuts[]; rerun motion_render.py with --params.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build interactive Storyboard/Moodboard HTML studio or apply approved moodboard JSON")
    parser.add_argument("--timeline", required=True, help="Path to work/timeline.json")
    parser.add_argument("--out-html", help="Output storyboard_studio.html path")
    parser.add_argument("--apply", help="Path to user-downloaded approved_moodboard.json to render final MP4")
    parser.add_argument("--out", help="Output MP4 path when using --apply")
    args = parser.parse_args()

    tl_p = Path(args.timeline).resolve()
    if args.apply:
        if not args.out:
            raise SystemExit("--out <output.mp4> is required when using --apply")
        res = apply_approved_moodboard(Path(args.apply).resolve(), tl_p, Path(args.out).resolve())
        print(json.dumps(res, indent=2))
        return 0

    tl = json.loads(tl_p.read_text(encoding="utf-8-sig"))
    out_h = Path(args.out_html).resolve() if args.out_html else (tl_p.parent.parent / "renders" / "storyboard_studio.html")
    build_interactive_studio_html(tl, out_h)
    print(json.dumps({"status": "studio_ready", "html": str(out_h)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
