"""Self-contained collected per-video NLE bundle exporter (AE JSX/.aep + linked Premiere/Resolve XML + FCPXML native titles + stems + fonts + visual studio HTML)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.dom import minidom

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import USER_FONTS_DIR
from doctor import find_after_effects_executable
from storyboard_studio import build_interactive_studio_html


def _hex_to_rgb01(hex_str: str) -> list[float]:
    h = (hex_str or "#FFFFFF").lstrip("#")
    if len(h) != 6:
        return [1.0, 1.0, 1.0]
    try:
        return [round(int(h[0:2], 16) / 255.0, 4), round(int(h[2:4], 16) / 255.0, 4), round(int(h[4:6], 16) / 255.0, 4)]
    except ValueError:
        return [1.0, 1.0, 1.0]


def _js(val) -> str:
    return json.dumps(val, ensure_ascii=False)


def _safe_copy(src_str: str, dest_dir: Path, prefix: str = "") -> Path | None:
    if not src_str:
        return None
    src = Path(src_str)
    if not src.exists() or not src.is_file():
        return None
    dest_dir.mkdir(parents=True, exist_ok=True)
    name = f"{prefix}{src.name}" if prefix and not src.name.startswith(prefix) else src.name
    dst = dest_dir / name
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
    return dst


def _write_srt_from_captions(captions: list[dict], srt_out: Path) -> None:
    def _fmt(sec: float) -> str:
        ms = max(0, int(round(float(sec) * 1000)))
        h, rem = divmod(ms, 3600000)
        m, rem = divmod(rem, 60000)
        s, ms = divmod(rem, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

    lines = []
    for idx, c in enumerate(captions, 1):
        txt = str(c.get("text", "")).strip()
        if not txt:
            continue
        lines.append(f"{idx}\n{_fmt(c.get('start', 0))} --> {_fmt(c.get('end', 1.5))}\n{txt}\n")
    srt_out.parent.mkdir(parents=True, exist_ok=True)
    srt_out.write_text("\n".join(lines), encoding="utf-8")


def collect_project_bundle(timeline: dict, bundle_dir: Path, project_dir: Path) -> tuple[dict, dict]:
    """Copy all video, B-roll, audio stems, SFX, matte, motion PNGs, subtitles, and fonts into one linked folder."""
    d_open = bundle_dir / "00_OPEN_PROJECT"
    d_foot = bundle_dir / "01_Footage"
    d_aud = bundle_dir / "02_Audio_Stems"
    d_mot = bundle_dir / "03_Motion_Layers"
    d_sub = bundle_dir / "04_Subtitles"
    d_fnt = bundle_dir / "05_Fonts"
    for d in (d_open, d_foot, d_aud, d_mot, d_sub, d_fnt):
        d.mkdir(parents=True, exist_ok=True)

    rel_tl = json.loads(json.dumps(timeline))
    tracks = rel_tl.setdefault("tracks", {})

    def _rel(p: Path | None) -> str:
        if not p:
            return ""
        return str(p.relative_to(bundle_dir)).replace("\\", "/")

    # 1. Footage: main cuts, B-roll & subject matte if available
    for ci, cut in enumerate(tracks.get("cuts", []), 1):
        copied = _safe_copy(cut.get("path", ""), d_foot, prefix=f"cut{ci:02d}_")
        if copied:
            cut["path"] = _rel(copied)
            cut["abs_path"] = str(copied.resolve())

    for bi, br in enumerate(tracks.get("broll", []), 1):
        copied = _safe_copy(br.get("path", ""), d_foot, prefix=f"broll{bi:02d}_")
        if copied:
            br["path"] = _rel(copied)
            br["abs_path"] = str(copied.resolve())

    matte_src = project_dir / "work" / "subject_matte.mp4"
    matte_dst = _safe_copy(str(matte_src), d_foot) if matte_src.exists() else None
    if matte_dst:
        rel_tl["subject_matte"] = _rel(matte_dst)
        rel_tl["subject_matte_abs"] = str(matte_dst.resolve())

    # 2. Audio Stems + Individual SFX
    vo = rel_tl.get("vo") or {}
    if vo.get("path"):
        vo_c = _safe_copy(vo["path"], d_aud, prefix="vo_")
        if vo_c:
            vo["path"] = _rel(vo_c)
            vo["abs_path"] = str(vo_c.resolve())

    for st_dir in (project_dir / "deliverables" / "stems", project_dir / "work" / "stems"):
        if st_dir.exists():
            for wf in st_dir.glob("*.wav"):
                _safe_copy(str(wf), d_aud)

    for mi, mu in enumerate(tracks.get("music", []), 1):
        copied = _safe_copy(mu.get("path", ""), d_aud, prefix=f"music{mi:02d}_")
        if copied:
            mu["path"] = _rel(copied)
            mu["abs_path"] = str(copied.resolve())

    for si, sx in enumerate(tracks.get("sfx", []), 1):
        copied = _safe_copy(sx.get("path", ""), d_aud / "sfx")
        if copied:
            sx["path"] = _rel(copied)
            sx["abs_path"] = str(copied.resolve())

    # 3. Motion Layer Graphics & Director Plan
    work_dir = project_dir / "work"
    if work_dir.exists():
        for png in sorted(list(work_dir.glob("behind_*.png")) + list(work_dir.glob("card_*.png"))):
            _safe_copy(str(png), d_mot)
        if (work_dir / "director_plan.json").exists():
            _safe_copy(str(work_dir / "director_plan.json"), d_mot)
    (d_mot / "layers_manifest.json").write_text(json.dumps(tracks.get("layers", []), indent=2), encoding="utf-8")

    # 4. Subtitles (SRT + Native Text JSON + Words)
    caps = tracks.get("captions", [])
    srt_path = d_sub / "subtitles.srt"
    _write_srt_from_captions(caps, srt_path)
    (d_sub / "subtitles_layers.json").write_text(
        json.dumps({"subtitle_config": rel_tl.get("subtitle_config", {}), "captions": caps}, indent=2),
        encoding="utf-8",
    )
    if vo.get("words_json") and Path(vo["words_json"]).exists():
        _safe_copy(vo["words_json"], d_sub)

    # 5. Fonts used (user ~/.editbro/fonts + bundled repo assets/fonts so fresh installs always include pro OFL fonts)
    bundled_fonts = Path(__file__).resolve().parent.parent / "assets" / "fonts"
    for fdir in (bundled_fonts, USER_FONTS_DIR):
        if fdir.exists():
            for fp in fdir.iterdir():
                if fp.suffix.lower() in (".ttf", ".otf", ".woff2"):
                    _safe_copy(str(fp), d_fnt)

    return rel_tl, {
        "open_dir": d_open,
        "footage_dir": d_foot,
        "stems_dir": d_aud,
        "motion_dir": d_mot,
        "subtitles_dir": d_sub,
        "fonts_dir": d_fnt,
        "srt_path": srt_path,
    }


def build_after_effects_jsx(timeline: dict, aep_out_name: str) -> str:
    """Generate Adobe After Effects ExtendScript building relative-linked media, Track-Matted subject layers, Shape bars & editable Text subtitles."""
    name = timeline.get("project_name", "EditBro_Project")
    res = timeline.get("resolution", {})
    w = int(res.get("width", 1920))
    h = int(res.get("height", 1080))
    fps = int(timeline.get("fps", 30))
    dur = max(1.0, float(timeline.get("duration_sec") or 10.0))
    tracks = timeline.get("tracks", {})

    layers = tracks.get("layers", [])
    cuts = tracks.get("cuts", [])
    broll = tracks.get("broll", [])
    captions = tracks.get("captions", [])
    sfx = tracks.get("sfx", [])
    music = tracks.get("music", [])
    vo = timeline.get("vo", {})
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

    payload = {
        "name": name,
        "w": w,
        "h": h,
        "fps": fps,
        "dur": dur,
        "aepFile": aep_out_name,
        "subjectMatte": timeline.get("subject_matte", ""),
        "layers": layers,
        "cuts": cuts,
        "broll": broll,
        "captions": captions,
        "subConfig": sub_cfg,
        "sfx": sfx,
        "music": music,
        "vo": vo,
        "rgbMap": {
            c: _hex_to_rgb01(c)
            for c in (
                {l.get("color", "#FFFFFF") for l in layers}
                | {
                    timeline.get("params", {}).get("palette", {}).get("background", "#0B0D12"),
                    sub_cfg.get("text_color", "#FFFFFF"),
                    sub_cfg.get("accent_color", "#FACC15"),
                }
            )
        },
    }

    return f"""#target aftereffects
/*
 * EditBro Native After Effects Self-Contained Project Builder
 * Relative-linked against this collected project bundle so ZERO files ever go offline.
 * Usage: File -> Scripts -> Run Script File... (or double-click Build_AEP_Now.bat).
 */
(function () {{
  var SPEC = {_js(payload)};
  var BUNDLE_ROOT = new File($.fileName).parent.parent.fsName;

  function clamp(v, lo, hi) {{ return Math.max(lo, Math.min(hi, v)); }}
  function resolveAsset(relOrAbs) {{
    if (!relOrAbs) return '';
    var direct = new File(relOrAbs);
    if (direct.exists) return direct.fsName;
    return BUNDLE_ROOT + '/' + relOrAbs.replace(/^\\.\\//, '');
  }}
  function hexToRgb01(hex) {{
    if (SPEC.rgbMap && SPEC.rgbMap[hex]) return SPEC.rgbMap[hex];
    if (!hex) return [1, 1, 1];
    hex = hex.replace('#', '');
    if (hex.length !== 6) return [1, 1, 1];
    return [parseInt(hex.substr(0,2),16)/255, parseInt(hex.substr(2,2),16)/255, parseInt(hex.substr(4,2),16)/255];
  }}
  function ensureFolder(parent, name) {{
    for (var i = 1; i <= app.project.numItems; i++) {{
      var it = app.project.item(i);
      if (it instanceof FolderItem && it.name === name && it.parentFolder === parent) return it;
    }}
    return app.project.items.addFolder(name);
  }}
  function safeImport(relPath, folder) {{
    var p = resolveAsset(relPath);
    if (!p) return null;
    var f = new File(p);
    if (!f.exists) return null;
    try {{
      var item = app.project.importFile(new ImportOptions(f));
      if (folder) item.parentFolder = folder;
      return item;
    }} catch (e) {{ return null; }}
  }}
  function applyEase(prop) {{
    try {{
      var ease = new KeyframeEase(0, 75);
      for (var k = 1; k <= prop.numKeys; k++) {{
        var val = prop.keyValue(k);
        if (val instanceof Array && val.length === 2) prop.setTemporalEaseAtKey(k, [ease, ease], [ease, ease]);
        else if (val instanceof Array && val.length === 3) prop.setTemporalEaseAtKey(k, [ease, ease, ease], [ease, ease, ease]);
        else prop.setTemporalEaseAtKey(k, [ease], [ease]);
      }}
    }} catch (e) {{}}
  }}

  app.beginUndoGroup('EditBro Build — ' + SPEC.name);
  if (!app.project) app.newProject();

  var binMedia = ensureFolder(app.project.rootFolder, '01_Footage');
  var binAudio = ensureFolder(app.project.rootFolder, '02_Audio_Stems');
  var binComps = ensureFolder(app.project.rootFolder, '03_Comps');

  var comp = app.project.items.addComp(SPEC.name, SPEC.w, SPEC.h, 1.0, SPEC.dur, SPEC.fps);
  comp.parentFolder = binComps;

  // 1. Base Video Cuts & Linked B-Roll Clips
  var baseFootageItem = null;
  for (var i = 0; i < SPEC.cuts.length; i++) {{
    var cut = SPEC.cuts[i];
    var mItem = safeImport(cut.path, binMedia);
    if (mItem) {{
      if (!baseFootageItem) baseFootageItem = mItem;
      var vl = comp.layers.add(mItem);
      vl.name = 'V1_' + (cut.name || ('Cut_' + (i + 1)));
      if (typeof cut.in_sec === 'number') vl.startTime = cut.in_sec;
      if (typeof cut.out_sec === 'number') vl.outPoint = Math.min(SPEC.dur, cut.out_sec);
    }}
  }}
  for (var b = 0; b < SPEC.broll.length; b++) {{
    var br = SPEC.broll[b];
    var bItem = safeImport(br.path, binMedia);
    if (bItem) {{
      var bl = comp.layers.add(bItem);
      bl.name = 'V2_BRoll_' + (b + 1);
      bl.startTime = br.in_sec || 0;
      if (br.out_sec) bl.outPoint = br.out_sec;
      if (typeof br.opacity === 'number') bl.property('Transform').property('Opacity').setValue(br.opacity);
    }}
  }}

  // 2. Separately Editable Motion, Shape, Solid & Text Layers (with Depth Ordering)
  var hasBehind = false;
  for (var j = 0; j < SPEC.layers.length; j++) {{
    var lyr = SPEC.layers[j];
    var inT = clamp(lyr.in_sec || 0, 0, SPEC.dur);
    var outT = clamp(lyr.out_sec || SPEC.dur, inT + 0.1, SPEC.dur);
    if (lyr.behind_subject) hasBehind = true;

    if (lyr.type === 'solid') {{
      var sL = comp.layers.addSolid(hexToRgb01(lyr.color), lyr.name || 'BG_Solid', SPEC.w, SPEC.h, 1.0, SPEC.dur);
      sL.inPoint = inT; sL.outPoint = outT;
      if (typeof lyr.opacity === 'number') sL.property('Transform').property('Opacity').setValue(lyr.opacity);
      sL.moveToEnd();
    }} else if (lyr.type === 'shape') {{
      var shL = comp.layers.addShape();
      shL.name = lyr.name || ('Shape_' + (j + 1));
      var grp = shL.property('Contents').addProperty('ADBE Vector Group');
      var rect = grp.property('Contents').addProperty('ADBE Vector Shape - Rect');
      rect.property('Size').setValue([lyr.width || 400, lyr.height || 12]);
      var fill = grp.property('Contents').addProperty('ADBE Vector Graphic - Fill');
      fill.property('Color').setValue(hexToRgb01(lyr.color));
      shL.property('Transform').property('Position').setValue([lyr.x || SPEC.w / 2, lyr.y || SPEC.h / 2]);
      shL.inPoint = inT; shL.outPoint = outT;
      if (lyr.keyframes && lyr.keyframes.opacity) {{
        var opP = shL.property('Transform').property('Opacity');
        for (var ok = 0; ok < lyr.keyframes.opacity.length; ok++) opP.setValueAtTime(lyr.keyframes.opacity[ok][0], lyr.keyframes.opacity[ok][1]);
        applyEase(opP);
      }}
    }} else if (lyr.type === 'text') {{
      var txL = comp.layers.addText(lyr.text || '');
      txL.name = (lyr.behind_subject ? 'BG_SUB_' : 'TXT_') + (lyr.name || ('Text_' + (j + 1)));
      var docProp = txL.property('Source Text');
      var doc = docProp.value;
      doc.font = (SPEC.subConfig && SPEC.subConfig.font_name === 'Poppins') ? 'Poppins-Bold' : 'Arial-BoldMT';
      doc.fontSize = lyr.font_size || 64;
      doc.fillColor = hexToRgb01(lyr.color);
      docProp.setValue(doc);
      txL.property('Transform').property('Position').setValue([lyr.x || 120, lyr.y || 320]);
      txL.inPoint = inT; txL.outPoint = outT;
      if (lyr.keyframes && lyr.keyframes.position) {{
        var pProp = txL.property('Transform').property('Position');
        for (var pk = 0; pk < lyr.keyframes.position.length; pk++) pProp.setValueAtTime(lyr.keyframes.position[pk][0], [lyr.keyframes.position[pk][1], lyr.keyframes.position[pk][2]]);
        applyEase(pProp);
      }}
    }}
  }}

  // 2b. Foreground Speaker Cutout via Track Matte (keeps BEHIND_SUBJECT text genuinely behind speaker!)
  if (hasBehind && baseFootageItem && SPEC.subjectMatte) {{
    var matteItem = safeImport(SPEC.subjectMatte, binMedia);
    if (matteItem) {{
      var fgLayer = comp.layers.add(baseFootageItem);
      fgLayer.name = 'FG_Subject_Cutout';
      fgLayer.audioEnabled = false;
      var matteLayer = comp.layers.add(matteItem);
      matteLayer.name = 'MATTE_Subject_Luma';
      matteLayer.enabled = false;
      matteLayer.moveBefore(fgLayer);
      try {{ fgLayer.setTrackMatte(matteLayer, TrackMatteType.LUMA); }} catch (e) {{ fgLayer.trackMatteType = TrackMatteType.LUMA; }}
    }}
  }}

  // 3. Editable Subtitles Strip & Native AE Text Layers (exact 688px / 4:5 specs)
  var sc = SPEC.subConfig || {{}};
  var subBottom = sc.bottom_px || Math.round(SPEC.h * 0.15);
  var subFs = sc.font_size_px || 64;
  if (sc.anim === 'strip_banner_90' && SPEC.captions.length) {{
    var stripH = sc.strip_height_px || Math.round(subFs * 1.42);
    var stripSh = comp.layers.addShape();
    stripSh.name = 'Sub_Backdrop_Strip_90';
    var sg = stripSh.property('Contents').addProperty('ADBE Vector Group');
    var sr = sg.property('Contents').addProperty('ADBE Vector Shape - Rect');
    sr.property('Size').setValue([SPEC.w, stripH]);
    var sf = sg.property('Contents').addProperty('ADBE Vector Graphic - Fill');
    sf.property('Color').setValue([1, 1, 1]);
    stripSh.property('Transform').property('Position').setValue([SPEC.w / 2, SPEC.h - subBottom - stripH / 2]);
    stripSh.property('Transform').property('Opacity').setValue((sc.strip_opacity || 0.90) * 100);
  }}
  for (var c = 0; c < SPEC.captions.length; c++) {{
    var cap = SPEC.captions[c];
    var capL = comp.layers.addText(cap.text || '');
    capL.name = 'Sub_' + (c + 1);
    var cDocProp = capL.property('Source Text');
    var cDoc = cDocProp.value;
    try {{ cDoc.font = 'Poppins-Bold'; }} catch (e) {{}}
    cDoc.fontSize = subFs;
    cDoc.fillColor = hexToRgb01(sc.text_color || '#FFFFFF');
    cDoc.justification = ParagraphJustification.CENTER_JUSTIFY;
    cDocProp.setValue(cDoc);
    capL.property('Transform').property('Position').setValue([SPEC.w / 2, SPEC.h - subBottom]);
    capL.inPoint = clamp(cap.start || 0, 0, SPEC.dur);
    capL.outPoint = clamp(cap.end || (cap.start + 1.5), capL.inPoint + 0.08, SPEC.dur);
  }}

  // 4. Separate Linked Audio Stems
  if (SPEC.vo && SPEC.vo.path) {{
    var voItem = safeImport(SPEC.vo.path, binAudio);
    if (voItem) {{
      var voL = comp.layers.add(voItem); voL.name = 'A1_Voiceover';
      voL.startTime = SPEC.vo.offset_sec || 0;
    }}
  }}
  for (var m = 0; m < SPEC.music.length; m++) {{
    var mu = SPEC.music[m];
    var muItem = safeImport(mu.path, binAudio);
    if (muItem) {{
      var muL = comp.layers.add(muItem); muL.name = 'A2_Music_Bed';
      muL.property('Audio').property('Audio Levels').setValue([mu.duck_db || -10, mu.duck_db || -10]);
      muL.outPoint = SPEC.dur;
    }}
  }}
  for (var s = 0; s < SPEC.sfx.length; s++) {{
    var sx = SPEC.sfx[s];
    var sxItem = safeImport(sx.path, binAudio);
    if (sxItem) {{
      var sxL = comp.layers.add(sxItem); sxL.name = 'A3_SFX_' + (s + 1);
      sxL.startTime = sx.time_sec || 0;
    }}
  }}

  var outAep = new File(new File($.fileName).parent.fsName + '/' + SPEC.aepFile);
  app.project.save(outAep);
  app.endUndoGroup();
}})();
"""


def build_premiere_resolve_xml(timeline: dict, bundle_dir: Path) -> str:
    """Build FCP7 XMEML v5 XML referencing collected bundle assets + editable graphics track."""
    name = timeline.get("project_name", "EditBro_Timeline")
    res = timeline.get("resolution", {})
    w = int(res.get("width", 1920))
    h = int(res.get("height", 1080))
    fps = int(timeline.get("fps", 30))
    dur_sec = max(1.0, float(timeline.get("duration_sec") or 10.0))
    dur_frames = max(1, int(round(dur_sec * fps)))
    tracks = timeline.get("tracks", {})

    def _uri(item: dict) -> str:
        rel = str(item.get("path", ""))
        if not rel:
            return ""
        p = (bundle_dir / rel).resolve()
        return p.as_uri() if p.exists() else str(item.get("abs_path") or rel)

    root = ET.Element("xmeml", version="5")
    seq = ET.SubElement(root, "sequence", id="seq-1")
    ET.SubElement(seq, "name").text = name
    ET.SubElement(seq, "duration").text = str(dur_frames)
    rate = ET.SubElement(seq, "rate")
    ET.SubElement(rate, "timebase").text = str(fps)
    ET.SubElement(rate, "ntsc").text = "FALSE"

    media = ET.SubElement(seq, "media")
    video = ET.SubElement(media, "video")
    sc = ET.SubElement(ET.SubElement(video, "format"), "samplecharacteristics")
    ET.SubElement(sc, "width").text = str(w)
    ET.SubElement(sc, "height").text = str(h)

    v1 = ET.SubElement(video, "track")
    for ci, cut in enumerate(tracks.get("cuts", []), 1):
        c_in = int(round(float(cut.get("in_sec", 0)) * fps))
        c_out = max(c_in + 1, int(round(float(cut.get("out_sec", dur_sec)) * fps)))
        clip = ET.SubElement(v1, "clipitem", id=f"v1-{ci}")
        ET.SubElement(clip, "name").text = cut.get("name", f"Cut {ci}")
        ET.SubElement(clip, "duration").text = str(c_out - c_in)
        ET.SubElement(clip, "start").text = str(c_in)
        ET.SubElement(clip, "end").text = str(c_out)
        if cut.get("path"):
            f_el = ET.SubElement(clip, "file", id=f"file-v1-{ci}")
            ET.SubElement(f_el, "name").text = Path(cut["path"]).name
            ET.SubElement(f_el, "pathurl").text = _uri(cut)

    v2 = ET.SubElement(video, "track")
    for bi, br in enumerate(tracks.get("broll", []), 1):
        b_in = int(round(float(br.get("in_sec", 0)) * fps))
        b_out = max(b_in + 1, int(round(float(br.get("out_sec", dur_sec)) * fps)))
        clip = ET.SubElement(v2, "clipitem", id=f"v2-{bi}")
        ET.SubElement(clip, "name").text = f"B-Roll {bi}"
        ET.SubElement(clip, "start").text = str(b_in)
        ET.SubElement(clip, "end").text = str(b_out)
        if br.get("path"):
            f_el = ET.SubElement(clip, "file", id=f"file-v2-{bi}")
            ET.SubElement(f_el, "name").text = Path(br["path"]).name
            ET.SubElement(f_el, "pathurl").text = _uri(br)

    # V3 Editable Text/Subtitle Track
    v3 = ET.SubElement(video, "track")
    for gi, cap in enumerate(tracks.get("captions", []), 1):
        g_in = int(round(float(cap.get("start", 0)) * fps))
        g_out = max(g_in + 1, int(round(float(cap.get("end", 1.5)) * fps)))
        gen = ET.SubElement(v3, "generatoritem", id=f"txt-{gi}")
        ET.SubElement(gen, "name").text = str(cap.get("text", f"Subtitle {gi}"))
        ET.SubElement(gen, "start").text = str(g_in)
        ET.SubElement(gen, "end").text = str(g_out)

    audio = ET.SubElement(media, "audio")
    a1 = ET.SubElement(audio, "track")
    vo = timeline.get("vo", {})
    if vo.get("path"):
        vo_off = int(round(float(vo.get("offset_sec", 0.0)) * fps))
        clip = ET.SubElement(a1, "clipitem", id="a1-vo")
        ET.SubElement(clip, "name").text = "Voiceover Stem"
        ET.SubElement(clip, "start").text = str(vo_off)
        ET.SubElement(clip, "end").text = str(dur_frames)
        f_el = ET.SubElement(clip, "file", id="file-vo")
        ET.SubElement(f_el, "name").text = Path(vo["path"]).name
        ET.SubElement(f_el, "pathurl").text = _uri(vo)

    a2 = ET.SubElement(audio, "track")
    for mi, mu in enumerate(tracks.get("music", []), 1):
        if mu.get("path"):
            clip = ET.SubElement(a2, "clipitem", id=f"a2-mu-{mi}")
            ET.SubElement(clip, "name").text = f"Music Stem {mi}"
            ET.SubElement(clip, "start").text = "0"
            ET.SubElement(clip, "end").text = str(dur_frames)
            f_el = ET.SubElement(clip, "file", id=f"file-mu-{mi}")
            ET.SubElement(f_el, "name").text = Path(mu["path"]).name
            ET.SubElement(f_el, "pathurl").text = _uri(mu)

    a3 = ET.SubElement(audio, "track")
    for si, sx in enumerate(tracks.get("sfx", []), 1):
        if sx.get("path"):
            s_in = int(round(float(sx.get("time_sec", 0.0)) * fps))
            clip = ET.SubElement(a3, "clipitem", id=f"a3-sx-{si}")
            ET.SubElement(clip, "name").text = Path(sx["path"]).stem
            ET.SubElement(clip, "start").text = str(s_in)
            ET.SubElement(clip, "end").text = str(min(dur_frames, s_in + fps))
            f_el = ET.SubElement(clip, "file", id=f"file-sx-{si}")
            ET.SubElement(f_el, "name").text = Path(sx["path"]).name
            ET.SubElement(f_el, "pathurl").text = _uri(sx)

    return minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ")


def build_fcpxml(timeline: dict, bundle_dir: Path) -> str:
    """Build FCPXML 1.10 with collected local asset URLs + native editable <title> subtitle & graphic layers."""
    name = timeline.get("project_name", "EditBro_Timeline")
    res = timeline.get("resolution", {})
    w = int(res.get("width", 1920))
    h = int(res.get("height", 1080))
    fps = max(1, int(timeline.get("fps", 30)))
    dur_sec = max(1.0, float(timeline.get("duration_sec") or 10.0))
    tracks = timeline.get("tracks", {})
    sc = timeline.get("subtitle_config") or {}

    root = ET.Element("fcpxml", version="1.10")
    resources = ET.SubElement(root, "resources")
    ET.SubElement(resources, "format", id="r1", name=f"FFVideoFormat{h}p{fps}", frameDuration=f"1/{fps}s", width=str(w), height=str(h))
    ET.SubElement(resources, "effect", id="eff_title", name="Basic Title", uid=".../Titles.localized/Bumper:Opener.localized/Basic Title.localized/Basic Title.moti")

    assets: list[tuple[str, str, float]] = []
    for ci, cut in enumerate(tracks.get("cuts", []), 1):
        rel = str(cut.get("path", ""))
        if rel:
            aid = f"r_cut_{ci}"
            abs_p = (bundle_dir / rel).resolve()
            ET.SubElement(resources, "asset", id=aid, name=Path(rel).name, src=(abs_p.as_uri() if abs_p.exists() else rel), hasVideo="1", hasAudio="1")
            assets.append((aid, Path(rel).stem, float(cut.get("out_sec", dur_sec)) - float(cut.get("in_sec", 0.0))))

    lib = ET.SubElement(root, "library")
    evt = ET.SubElement(lib, "event", name="EditBro Exports")
    proj = ET.SubElement(evt, "project", name=name)
    seq = ET.SubElement(proj, "sequence", format="r1", duration=f"{dur_sec:.2f}s")
    spine = ET.SubElement(seq, "spine")

    anchor_el = None
    if assets:
        aid, cname, cdur = assets[0]
        anchor_el = ET.SubElement(spine, "asset-clip", ref=aid, name=cname, duration=f"{max(0.1, cdur):.2f}s")
    else:
        anchor_el = ET.SubElement(spine, "gap", name="Base_Timeline", duration=f"{dur_sec:.2f}s")

    # Add Editable Title Layers directly onto spine anchor (lane 2 = subtitles, lane 3 = overlays)
    for gi, cap in enumerate(tracks.get("captions", []), 1):
        st = float(cap.get("start", 0.0))
        en = max(st + 0.1, float(cap.get("end", st + 1.2)))
        t_el = ET.SubElement(anchor_el, "title", ref="eff_title", lane="2", offset=f"{st:.2f}s", duration=f"{en - st:.2f}s", name=f"Sub_{gi}")
        txt = ET.SubElement(t_el, "text")
        ts = ET.SubElement(txt, "text-style", ref=f"ts_{gi}")
        ts.text = str(cap.get("text", ""))
        tsd = ET.SubElement(t_el, "text-style-def", id=f"ts_{gi}")
        ET.SubElement(tsd, "text-style", font=str(sc.get("font_name", "Poppins")), fontSize=str(sc.get("font_size_px", 77)), bold="1")

    for li, lyr in enumerate(tracks.get("layers", []), 1):
        if lyr.get("type") == "text" and lyr.get("text"):
            st = float(lyr.get("in_sec", 0.0))
            en = max(st + 0.1, float(lyr.get("out_sec", dur_sec)))
            t_el = ET.SubElement(anchor_el, "title", ref="eff_title", lane="3", offset=f"{st:.2f}s", duration=f"{en - st:.2f}s", name=str(lyr.get("name", f"Title_{li}")))
            txt = ET.SubElement(t_el, "text")
            ts = ET.SubElement(txt, "text-style", ref=f"tls_{li}")
            ts.text = str(lyr["text"])

    return minidom.parseString(ET.tostring(root, encoding="utf-8")).toprettyxml(indent="  ")


def export_project_bundle(timeline_path: Path, out_dir: Path, project_dir: Path | None = None, build_aep: bool = False) -> dict:
    tl = json.loads(timeline_path.read_text(encoding="utf-8-sig"))
    out_dir.mkdir(parents=True, exist_ok=True)
    proj = project_dir or timeline_path.parent.parent
    name = tl.get("project_name", "editbro_project")

    rel_tl, dirs = collect_project_bundle(tl, out_dir, proj)
    d_open = dirs["open_dir"]

    jsx_path = d_open / "After_Effects_Builder.jsx"
    xml_path = d_open / "Premiere_DaVinci_Timeline.xml"
    fcpxml_path = d_open / "DaVinci_FinalCut_Timeline.fcpxml"
    params_path = d_open / "project_params.json"
    tweak_path = d_open / "tweak.html"
    aep_path = d_open / f"{name}.aep"

    jsx_path.write_text(build_after_effects_jsx(rel_tl, f"{name}.aep"), encoding="utf-8")
    xml_path.write_text(build_premiere_resolve_xml(rel_tl, out_dir), encoding="utf-8")
    fcpxml_path.write_text(build_fcpxml(rel_tl, out_dir), encoding="utf-8")

    # 1-Click Windows batch launcher so beginners build real .aep in one click
    bat_path = d_open / "Build_AEP_Now.bat"
    ae_exe = find_after_effects_executable()
    if ae_exe:
        bat_path.write_text(f'@echo off\n"{ae_exe}" -noui -r "%~dp0After_Effects_Builder.jsx"\n', encoding="utf-8")

    if build_aep and ae_exe and os.name == "nt":
        subprocess.run([ae_exe, "-noui", "-r", str(jsx_path)], capture_output=True, check=False)

    params = rel_tl.get("params") or {"project_name": name, "style_id": rel_tl.get("style_id"), "fps": rel_tl.get("fps", 30), "subtitle_config": rel_tl.get("subtitle_config", {})}
    params_path.write_text(json.dumps(params, indent=2), encoding="utf-8")

    cuts = rel_tl.get("tracks", {}).get("cuts", [])
    rel_vid = f"../{cuts[0]['path']}" if cuts and cuts[0].get("path") else ""
    build_interactive_studio_html(tl, tweak_path, video_rel_src=rel_vid)

    manifest = {
        "status": "exported",
        "project_name": name,
        "collected_bundle_root": str(out_dir),
        "after_effects_jsx": str(jsx_path),
        "native_aep": str(aep_path) if aep_path.exists() else None,
        "premiere_resolve_xml": str(xml_path),
        "final_cut_fcpxml": str(fcpxml_path),
        "project_params_json": str(params_path),
        "zero_credit_tweak_ui": str(tweak_path),
        "footage_dir": str(dirs["footage_dir"]),
        "stems_dir": str(dirs["stems_dir"]),
        "motion_layers_dir": str(dirs["motion_dir"]),
        "subtitles_srt": str(dirs["srt_path"]),
        "fonts_dir": str(dirs["fonts_dir"]),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Export collected self-contained EditBro bundle (AE JSX/AEP + linked XML + FCPXML + Stems + Fonts + Visual Studio)")
    parser.add_argument("--timeline", required=True, help="Path to project work/timeline.json")
    parser.add_argument("--out-dir", required=True, help="Output folder (e.g., deliverables/<Project>_EditBro_Project)")
    parser.add_argument("--project", help="Optional EditBro project root")
    parser.add_argument("--build-aep", action="store_true", help="Invoke installed Adobe After Effects headless to compile .aep immediately")
    args = parser.parse_args()

    res = export_project_bundle(
        Path(args.timeline).resolve(),
        Path(args.out_dir).resolve(),
        Path(args.project).resolve() if args.project else None,
        build_aep=args.build_aep,
    )
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
