"""Smoke & integration tests for EditBro core scripts and style library."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

from unittest import mock

import _common
import analyze_reference
import audio_master
import beat_sync
import behance_builder
import blender_outro
import doctor
import edit_pipeline
import effects_bridge
import export_project
import extended_tools_bridge
import forma_cad
import hindi_text_prep
import init_project
import reference_library
import install_skill
import manim_render
import motion_render
import motion_suites_bridge
import music_bed
import music_video_prep
import onboarding_demo
import reframe_safe
import sfx_forge
import shotcraft_bridge
import silence_cut
import stock_media
import storyboard_studio
import subject_matte
import take_one_bridge
import thumbnail_gen
import transcribe
import tts_free
import voice_engine
import watch_video


class EditBroSuiteTests(unittest.TestCase):
    def test_styles_library_integrity(self) -> None:
        styles = _common.list_styles()
        self.assertGreaterEqual(len(styles), 14)
        required = {"id", "name", "category", "aspect_ratios", "fps", "pacing", "palette", "typography", "captions", "color_grade", "motion", "audio"}
        for sid in styles:
            data = _common.load_style(sid)
            self.assertTrue(required.issubset(data.keys()), f"Missing keys in {sid}")
            self.assertTrue((REPO / "styles" / sid / "STYLE.md").exists(), f"Missing STYLE.md in {sid}")

    def test_init_project_and_sfx_and_end_to_end_render(self) -> None:
        ffmpeg, ffprobe = _common.find_ffmpeg_pair()
        self.assertIsNotNone(ffmpeg, "ffmpeg must be available for render tests")
        self.assertIsNotNone(ffprobe, "ffprobe must be available for probe tests")

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            proj = tmp_path / "demo_proj"
            init_project.init_project(proj, "hinglish-creator-tech", "Test Creator", "9:16", "hinglish")
            self.assertTrue((proj / "brand" / "design.json").exists())
            self.assertTrue((proj / "work" / "timeline.json").exists())

            # 1. Curated Real CC0 Kit + Stereo Studio DSP SFX
            sfx = sfx_forge.forge_all(proj / "assets" / "sfx")
            self.assertGreaterEqual(len(sfx), 12)
            for wav_file in sfx.values():
                self.assertGreater(Path(wav_file).stat().st_size, 1000)
            self.assertTrue(sfx_forge.pick_variation(proj / "assets" / "sfx", "whoosh", 0).exists())
            self.assertNotEqual(
                sfx_forge.pick_variation(proj / "assets" / "sfx", "pop", 0),
                sfx_forge.pick_variation(proj / "assets" / "sfx", "pop", 1),
            )

            # 2. Synthesize 5.2s dummy raw clip so Pro Director hits zoom_punch + behind_subject + split_screen
            raw_clip = proj / "raw" / "sample.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=#1E293B:s=1080x1920:d=5.2:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=5.2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(raw_clip),
                ],
                check=True,
            )

            # 3. Analyze clip (cadence + visual look inference)
            ref_report = analyze_reference.analyze(raw_clip, proj / "work" / "ref", summary_only=True)
            self.assertEqual(ref_report["aspect_ratio"], "9:16")
            self.assertIn("cut_cadence", ref_report)
            self.assertIn("inferred_look_id", ref_report.get("visual_metrics", {}))
            self.assertTrue(Path(ref_report["contact_sheet"]).exists())

            # 4. Write sample word timings and run EditBro Pro Director pipeline (with behind_subject + split_screen + 688px captions)
            words_file = proj / "work" / "words.json"
            words_file.write_text(
                json.dumps({
                    "words": [
                        {"word": "EditBro", "start": 0.2, "end": 0.9},
                        {"word": "renders", "start": 1.0, "end": 1.9},
                        {"word": "behind", "start": 2.1, "end": 2.9},
                        {"word": "subject", "start": 3.0, "end": 3.9},
                        {"word": "cleanly", "start": 4.1, "end": 4.9},
                    ]
                }),
                encoding="utf-8",
            )
            plan_res = edit_pipeline.render_edit(
                raw_clip, words_file, "hormozi-kinetic-pop", proj, None, preview=True,
                out_mp4=proj / "renders" / "preview.mp4", plan_only=True,
            )
            self.assertEqual(plan_res["status"], "planned")
            self.assertTrue(Path(plan_res["storyboard_studio"]).exists())

            out_res = edit_pipeline.render_edit(
                raw_clip, words_file, "hormozi-kinetic-pop", proj, None, preview=True,
                out_mp4=proj / "renders" / "preview.mp4", director_mode="pro",
            )
            self.assertTrue(Path(out_res["output"]).exists())
            self.assertTrue(Path(out_res["qa_sheet"]).exists())
            self.assertTrue(Path(out_res["timeline_json"]).exists())
            self.assertTrue(Path(out_res["director_plan"]).exists())
            self.assertTrue(Path(out_res["storyboard_studio"]).exists())

            # 5. Reframe 9:16 -> 1:1 with salience face-track + safe zone overlay
            sq = proj / "deliverables" / "square.mp4"
            reframe_safe.reframe_video(Path(out_res["output"]), sq, "1:1", "face-track")
            self.assertEqual(reframe_safe.probe_media(sq)["width"], 1080)
            self.assertEqual(reframe_safe.probe_media(sq)["height"], 1080)
            guide = proj / "work" / "safe.png"
            reframe_safe.render_safe_guide(Path(out_res["output"]), guide, "universal")
            self.assertTrue(guide.exists())

            # 6. Thumbnail & Behance export
            if _common.find_browser_executable():
                thumb = proj / "deliverables" / "thumb.png"
                tres = thumbnail_gen.render_thumbnail("EDIT FASTER", "Zero Paid APIs", "EDITBRO", "warm-paper-monograph", "youtube", thumb, video_path=Path(out_res["output"]))
                self.assertEqual(tres["status"], "ok")
                self.assertTrue(thumb.exists())

                spec = proj / "work" / "behance.json"
                spec.write_text(
                    json.dumps({
                        "title": "EditBro Demo",
                        "tagline": "Crafted automatically from one raw clip.",
                        "style_id": "warm-paper-monograph",
                        "slides": [
                            {"tag": "SLIDE 01", "title": "Hero Frame", "description": "Automated captions & grading.", "tags": ["FFmpeg", "ASS"], "image": str(thumb)}
                        ],
                    }),
                    encoding="utf-8",
                )
                bres = behance_builder.build_behance_bundle(spec, proj / "deliverables")
                self.assertEqual(bres["status"], "ok")
                self.assertTrue(Path(bres["png"]).exists())
                self.assertGreaterEqual(len(bres.get("carousel_slides", [])), 2)
                for slide_p in bres["carousel_slides"]:
                    self.assertTrue(Path(slide_p).exists())

                # 7. Storyboard-to-MP4 deterministic motion renderer + CC0 SFX mix
                sb = proj / "work" / "storyboard.json"
                sb.write_text(
                    json.dumps({
                        "style_id": "saas-launch-cinema",
                        "aspect_ratio": "9:16",
                        "fps": 30,
                        "scenes": [
                            {"kicker": "BEAT 01", "headline": "Zero Raw Footage", "highlight": "Pure Motion", "duration": 1.2, "metrics": [{"value": "14", "label": "Styles"}]},
                            {"kicker": "BEAT 02", "headline": "Built Locally", "highlight": "Free-First", "duration": 1.2},
                        ],
                    }),
                    encoding="utf-8",
                )
                vo_wav = proj / "assets" / "audio" / "vo.wav"
                subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=2.4", str(vo_wav)], check=True)
                motion_out = proj / "renders" / "motion_test.mp4"
                m_timeline = proj / "work" / "motion_timeline.json"
                m_stems = proj / "deliverables" / "stems"
                mres = motion_render.render_storyboard(
                    sb, motion_out, audio_path=vo_wav, sfx_dir=proj / "assets" / "sfx",
                    words_json=words_file, timeline_out=m_timeline, stems_dir=m_stems,
                )
                self.assertEqual(mres["status"], "rendered")
                self.assertTrue(motion_out.exists())
                self.assertGreater(mres["media"]["duration"], 2.0)
                self.assertTrue(m_timeline.exists())
                self.assertTrue((m_stems / "stem_vo.wav").exists())
                tl_loaded = json.loads(m_timeline.read_text(encoding="utf-8"))
                self.assertGreaterEqual(len(tl_loaded["tracks"]["layers"]), 2)

                export_res = export_project.export_project_bundle(m_timeline, proj / "deliverables" / "project_files", proj)
                self.assertTrue(Path(export_res["after_effects_jsx"]).exists())
                self.assertTrue(Path(export_res["zero_credit_tweak_ui"]).exists())

    def test_silence_cut_trims_dead_air(self) -> None:
        ffmpeg, _ = _common.find_ffmpeg_pair()
        self.assertIsNotNone(ffmpeg)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            p_raw = tmp_path / "paused.mp4"
            p_trim = tmp_path / "trimmed.mp4"
            # 1s tone + 1.5s silence + 1s tone = 3.5s
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=#0F172A:s=640x360:d=3.5:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=1.5",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
                    "-filter_complex", "[1:a][2:a][3:a]concat=n=3:v=0:a=1[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p_raw),
                ],
                check=True,
            )
            res = silence_cut.cut_silences(p_raw, p_trim, noise_db=-35.0, min_silence_sec=0.4)
            self.assertEqual(res["status"], "trimmed")
            self.assertTrue(p_trim.exists())
            self.assertLess(res["trimmed_duration"], 2.7)
            self.assertGreater(res["removed_sec"], 0.8)

    def test_beat_sync_and_audio_master_stems(self) -> None:
        ffmpeg, _ = _common.find_ffmpeg_pair()
        self.assertIsNotNone(ffmpeg)
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            sr = 22050
            dur = 3.0
            samples = np.zeros(int(sr * dur), dtype=np.float32)
            for beat_sec in (0.25, 0.75, 1.25, 1.75, 2.25, 2.75):
                idx = int(beat_sec * sr)
                env = np.exp(-np.linspace(0, 12, 1200))
                t_arr = np.arange(1200) / sr
                samples[idx:idx + 1200] += (0.85 * env * np.sin(2 * np.pi * 140 * t_arr)).astype(np.float32)
            music_wav = td / "pulse.wav"
            with wave.open(str(music_wav), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sr)
                wf.writeframes((np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16).tobytes())

            beats = beat_sync.detect_beats(music_wav)
            self.assertGreater(beats["duration"], 2.5)
            self.assertGreaterEqual(beats["beat_count"], 3)

            sfx = sfx_forge.forge_all(td / "sfx")
            vo_wav = td / "vo.wav"
            vid_in = td / "silent.mp4"
            out_mp4 = td / "mastered.mp4"
            stems = td / "stems"
            subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=260:sample_rate=48000:duration=2.5", str(vo_wav)], check=True)
            subprocess.run([ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=#0B0D12:s=640x360:d=3.0:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(vid_in)], check=True)

            mres = audio_master.mix_and_master(
                vid_in, out_mp4, vo_wav=vo_wav, music_wav=music_wav,
                sfx_cues=[{"time_sec": 0.5, "path": str(sfx["sub_drop_deep"]), "gain": 0.4}],
                stems_dir=stems,
            )
            self.assertEqual(mres["status"], "mastered")
            self.assertTrue(out_mp4.exists())
            self.assertIsNotNone(mres["loudness"]["integrated_lufs"])
            for stem_name in ("stem_vo.wav", "stem_music.wav", "stem_sfx.wav"):
                self.assertTrue((stems / stem_name).exists())
                self.assertGreater((stems / stem_name).stat().st_size, 1000)

    def test_hinglish_transliteration(self) -> None:
        roman = transcribe.devanagari_to_roman("नमस्ते दोस्त EditBro")
        self.assertTrue(roman.isascii(), f"Expected ASCII Romanization, got: {roman!r}")
        self.assertIn("EditBro", roman)
        converted = transcribe.apply_hinglish_transliteration({
            "segments": [{"start": 0.0, "end": 1.0, "text": "बहुत बढ़िया वीडियो"}],
            "words": [{"word": "बहुत", "start": 0.0, "end": 0.4}],
        })
        self.assertTrue(converted["romanized_hinglish"])
        self.assertTrue(converted["segments"][0]["text"].isascii())
        self.assertTrue(converted["words"][0]["word"].isascii())

    def test_multinle_project_exporter_and_v2_manifest(self) -> None:
        self.assertEqual(_common.get_version(), "3.4.0")
        self.assertIn("engines", install_skill.COPY_ITEMS)
        self.assertIn("assets", install_skill.COPY_ITEMS)
        pkg = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
        self.assertIn("assets/", pkg["files"])
        self.assertTrue((REPO / "assets" / "sfx_cc0" / "LICENSES.md").exists())
        self.assertTrue((REPO / "engines" / "motion_core.js").exists())
        self.assertTrue((REPO / "engines" / "motion_components.js").exists())
        self.assertTrue((REPO / "engines" / "three_studio.js").exists())
        self.assertTrue((REPO / "engines" / "README.md").exists())
        self.assertTrue((REPO / "scripts" / "frame_render.mjs").exists())
        self.assertTrue((REPO / "scripts" / "stock_media.py").exists())
        self.assertTrue((REPO / "scripts" / "storyboard_studio.py").exists())
        self.assertTrue((REPO / "scripts" / "subject_matte.py").exists())
        self.assertTrue((REPO / "scripts" / "watch_video.py").exists())

        rep = doctor.collect_report()
        self.assertIn("hardware_h264_encoder", rep["tools"])
        self.assertIn("playwright_runtime", rep["tools"])
        self.assertIn("whisper_model_cached", rep)

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            proj = td / "export_demo"
            init_project.init_project(proj, "vox-editorial-paper", "Test Agency", "16:9", "en")
            tl_path = proj / "work" / "timeline.json"
            tl = {
                "project_name": "ExportDemo",
                "style_id": "vox-editorial-paper",
                "aspect_ratio": "16:9",
                "resolution": {"width": 1920, "height": 1080},
                "fps": 60,
                "duration_sec": 4.0,
                "vo": {"path": "", "offset_sec": 0.0},
                "params": {"palette": {"background": "#F4EFEA", "text": "#1A1A1A", "accent": "#C4943A"}, "scenes": [{"kicker": "BEAT 01", "headline": "Editable Everything", "duration": 4.0}]},
                "tracks": {
                    "cuts": [],
                    "broll": [],
                    "layers": [
                        {"id": "bg", "type": "solid", "name": "Paper BG", "color": "#F4EFEA", "in_sec": 0.0, "out_sec": 4.0},
                        {"id": "title_1", "type": "text", "name": "Main Headline", "text": "Editable Everything", "color": "#1A1A1A", "font_size": 84, "in_sec": 0.0, "out_sec": 3.8},
                    ],
                    "captions": [{"start": 0.2, "end": 1.5, "text": "Change any layer locally"}],
                    "sfx": [],
                    "music": [],
                },
            }
            tl_path.write_text(json.dumps(tl, indent=2), encoding="utf-8")
            out_dir = proj / "deliverables" / "project_files"
            res = export_project.export_project_bundle(tl_path, out_dir, proj)

            jsx_text = Path(res["after_effects_jsx"]).read_text(encoding="utf-8")
            self.assertIn("#target aftereffects", jsx_text)
            spec_line = next(line for line in jsx_text.splitlines() if line.strip().startswith("var SPEC = "))
            spec_json = json.loads(spec_line.strip()[len("var SPEC = "):-1])
            self.assertEqual(spec_json["name"], "ExportDemo")
            jsx_body = jsx_text.split(spec_line, 1)[1]
            self.assertNotIn("{{", jsx_body)
            self.assertNotIn("}}", jsx_body)

            xmeml_root = ET.fromstring(Path(res["premiere_resolve_xml"]).read_text(encoding="utf-8"))
            self.assertEqual(xmeml_root.tag, "xmeml")

            fcp_root = ET.fromstring(Path(res["final_cut_fcpxml"]).read_text(encoding="utf-8"))
            self.assertEqual(fcp_root.tag, "fcpxml")

            tweak_text = Path(res["zero_credit_tweak_ui"]).read_text(encoding="utf-8")
            self.assertIn("downloadMoodboardJson()", tweak_text)
            self.assertIn("renderAndDownloadVideo()", tweak_text)
            self.assertIn("capL.name = 'Sub_' + (c + 1)", jsx_text)
            for sub_dir_name in ("00_OPEN_PROJECT", "01_Footage", "02_Audio_Stems", "03_Motion_Layers", "04_Subtitles", "05_Fonts"):
                self.assertTrue((out_dir / sub_dir_name).exists(), f"Missing collected subdir: {sub_dir_name}")
            self.assertTrue((out_dir / "manifest.json").exists())
            self.assertTrue(Path(res["subtitles_srt"]).exists())
            # FCPXML contains native editable <title> node
            self.assertGreaterEqual(len(fcp_root.findall(".//title")), 1)

    def test_ffmpeg_only_probe_fallback(self) -> None:
        ffmpeg, _ = _common.find_ffmpeg_pair()
        self.assertIsNotNone(ffmpeg)
        with tempfile.TemporaryDirectory() as tmp:
            clip = Path(tmp) / "probe_test.mp4"
            subprocess.run(
                [
                    ffmpeg, "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=#111827:s=640x360:d=1.6:r=30",
                    "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=48000:duration=1.6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(clip),
                ],
                check=True,
            )
            with mock.patch.object(_common, "find_ffmpeg_pair", return_value=(ffmpeg, None)):
                meta = _common.probe_media(clip)
            self.assertEqual(meta["width"], 640)
            self.assertEqual(meta["height"], 360)
            self.assertGreater(meta["duration"], 1.4)
            self.assertEqual(meta["sample_rate"], 48000)

    def test_stock_media_offline_procedural_broll_and_offline_tts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            bdir = td / "broll"
            res = stock_media.acquire_broll("Clean Tech Grid", bdir, style_id="saas-launch-cinema", media_type="video", offline_only=True)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["count"], 1)
            out_mp4 = Path(res["items"][0]["path"])
            self.assertTrue(out_mp4.exists())
            self.assertEqual(_common.probe_media(out_mp4)["width"], 1280)
            self.assertTrue((bdir / "credits.json").exists())

            # Test offline WAV word timing estimation cleanly on all OSes + live Windows/macOS speech if available
            wav_p = td / "offline_vo.wav"
            srt_p = td / "offline_vo.srt"
            if sys.platform == "win32":
                engine = tts_free.synthesize_offline("EditBro works offline cleanly.", wav_p)
                self.assertEqual(engine, "windows_system_speech")
                self.assertTrue(wav_p.exists())
            else:
                with wave.open(str(wav_p), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(22050)
                    wf.writeframes((np.zeros(22050, dtype=np.int16)).tobytes())
            wdata = tts_free.estimate_words_json_from_wav("EditBro works offline cleanly.", wav_p, srt_p)
            self.assertEqual(len(wdata["words"]), 4)
            self.assertTrue(srt_p.exists())

    def test_seven_motion_archetypes_render_and_export(self) -> None:
        sb = {
            "style_id": "vox-editorial-paper",
            "aspect_ratio": "16:9",
            "fps": 30,
            "scenes": [
                {"type": "hero", "kicker": "01", "headline": "All Seven Archetypes", "duration": 1.0},
                {"type": "chart", "kicker": "02", "headline": "Retention Lift", "data": [{"label": "A", "value": 40}, {"label": "B", "value": 85}], "duration": 1.0},
                {"type": "quote_doc", "kicker": "03", "headline": "Archive Proof", "quote": "Deterministic motion eliminates shaky zoompan.", "highlight_text": "shaky zoompan", "duration": 1.0},
                {"type": "code", "kicker": "04", "headline": "CLI Pipeline", "code_lines": ["python scripts/doctor.py --auto-install"], "duration": 1.0},
                {"type": "browser_ui", "kicker": "05", "headline": "Offline Tweaker", "url": "local/tweak.html", "duration": 1.0},
                {"type": "math_plot", "kicker": "06", "headline": "Sigmoid Curve", "curve": "sigmoid", "duration": 1.0},
                {"type": "three_orbit", "kicker": "07", "headline": "3D Telemetry", "shape": "icosahedron", "duration": 1.0},
            ],
        }
        style = _common.load_style("vox-editorial-paper")
        doc, dur, layers = motion_render.build_animated_storyboard_html(sb, style, 1280, 720)
        self.assertGreaterEqual(dur, 7.0)
        self.assertIn("chart-card", doc)
        self.assertIn("doc-quote", doc)
        self.assertIn("code-card", doc)
        self.assertIn("browser-card", doc)
        self.assertIn("math-svg", doc)
        self.assertIn("three-cv", doc)
        self.assertGreater(len(layers), 15)

    def test_subtitle_688px_geometry_animations_and_privacy_cleanliness(self) -> None:
        s916 = _common.load_style("vox-editorial-paper")
        g916 = edit_pipeline.compute_subtitle_geometry(1080, 1920, s916)
        self.assertEqual(g916["aspect"], "9:16")
        self.assertEqual(g916["bottom_px"], 688)
        self.assertEqual(g916["strip_height_px"], 109)
        self.assertEqual(g916["font_size_px"], 77)
        self.assertEqual(g916["font_name"], "Poppins")
        self.assertEqual(g916["anim"], "strip_banner_90")

        s45 = _common.load_style("warm-paper-monograph")
        g45 = edit_pipeline.compute_subtitle_geometry(1080, 1350, s45)
        self.assertEqual(g45["aspect"], "4:5")
        self.assertEqual(g45["anim"], "pill_capsule")
        self.assertGreaterEqual(g45["bottom_px"], 180)

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            wdata = {"words": [{"word": "EditBro", "start": 0.1, "end": 0.6}, {"word": "Pro", "start": 0.7, "end": 1.2}]}
            for anim in edit_pipeline.SUB_ANIMATIONS:
                ass_p, _, spans = edit_pipeline.build_ass_subtitles(wdata, s916, 1080, 1920, td / f"{anim}.ass", sub_anim=anim)
                self.assertTrue(ass_p.exists())
                self.assertGreaterEqual(len(spans), 1)

        # Privacy & clean showcase regression guard
        forbidden = ("anytime astro", "punch time", "punchauto", "imagemint")
        for check_path in list((REPO / "styles").rglob("*")) + [REPO / "docs" / "index.html", REPO / "README.md", REPO / "SKILL.md"]:
            if check_path.is_file():
                low = check_path.read_text(encoding="utf-8", errors="ignore").lower()
                for term in forbidden:
                    self.assertNotIn(term, low, f"Private term {term!r} found in {check_path}")

    def test_twelve_parametric_components_and_watch_engine(self) -> None:
        self.assertEqual(len(motion_render.COMPONENT_TYPES), 12)
        sb = {
            "style_id": "saas-launch-cinema",
            "aspect_ratio": "4:5",
            "fps": 60,
            "scenes": [
                {"type": comp_id, "duration": 2.0, "props": {"letter": "E"}}
                for comp_id in motion_render.COMPONENT_TYPES
            ],
        }
        style = _common.load_style("saas-launch-cinema")
        doc, dur, layers = motion_render.build_animated_storyboard_html(sb, style, 1080, 1350)
        self.assertAlmostEqual(dur, 24.0, places=2)
        self.assertIn("motion_components.js", doc)
        for comp_id in motion_render.COMPONENT_TYPES:
            self.assertIn(comp_id, doc)
        self.assertGreaterEqual(len(layers), 25)

        # Verify karaoke_box subtitle preset renders cleanly
        self.assertIn("karaoke_box", edit_pipeline.SUB_ANIMATIONS)
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            ass_k, geom_k, spans_k = edit_pipeline.build_ass_subtitles(
                {"words": [{"word": "Changed", "start": 0.1, "end": 0.8}, {"word": "Everything", "start": 0.9, "end": 1.6}]},
                style, 1080, 1920, td / "karaoke.ass", sub_anim="karaoke_box"
            )
            self.assertEqual(geom_k["anim"], "karaoke_box")
            self.assertTrue(ass_k.exists())
            self.assertEqual(len(spans_k), 1)

            # Verify /watch pacing telemetry & scene-change report generation
            ffmpeg, _ = _common.find_ffmpeg_pair()
            self.assertIsNotNone(ffmpeg)
            clip = td / "watch_sample.mp4"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25:duration=2.4", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)],
                check=True,
            )
            w_res = watch_video.watch_video(str(clip), td / "watch_out", skip_transcribe=True)
            self.assertEqual(w_res["status"], "watched")
            self.assertTrue(Path(w_res["report_md"]).exists())
            self.assertIn("cuts_per_minute", w_res["pacing"])
            self.assertIn("hook_0_to_10s_cuts", w_res["pacing"])
            self.assertGreaterEqual(len(w_res["frames"]["scene_frames"]), 1)

            # Verify analyze_reference exposes v3.1 pacing fields + VIDEO.md 7-layer recipe
            a_res = analyze_reference.analyze(clip, td / "ref_out", summary_only=True)
            self.assertIn("cuts_first_10s", a_res["cut_cadence"])
            self.assertIn("pacing_profile", a_res["cut_cadence"])
            self.assertTrue(Path(a_res["video_md"]).exists())
            vmd_txt = Path(a_res["video_md"]).read_text(encoding="utf-8")
            self.assertIn("7. Story", vmd_txt)

            # Verify three_studio.js exports + music_video_prep + blender_outro CLI + reframe mobile cap
            ts_txt = (REPO / "engines" / "three_studio.js").read_text(encoding="utf-8")
            for sym in ("stretchCurve", "squishCurve", "gravityJump", "apartLayers", "cubicBezierCamera", "LOOK_PALETTES"):
                self.assertIn(sym, ts_txt)

            wav_mv = td / "song.wav"
            with wave.open(str(wav_mv), "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(22050)
                wf.writeframes((np.zeros(22050 * 4, dtype=np.int16)).tobytes())
            lyr = td / "lyrics.txt"
            lyr.write_text("First line glows\nSecond line flows\n", encoding="utf-8")
            mv = music_video_prep.build_music_video_plan(wav_mv, lyr, td / "mv_out", skip_transcribe=True)
            self.assertEqual(mv["status"], "planned")
            self.assertEqual(len(mv["clips"]), 2)
            self.assertTrue((td / "mv_out" / "mv_plan.json").exists())

            capped = td / "mobile_share.mp4"
            reframe_safe.compress_to_max_mb(clip, capped, 5.0)
            self.assertTrue(capped.exists())
            self.assertLess(capped.stat().st_size, 5 * 1024 * 1024)

    def test_extended_integrations_librosa_forma_manim_shotcraft_pixelfx_rapier(self) -> None:
        ffmpeg, _ = _common.find_ffmpeg_pair()
        self.assertIsNotNone(ffmpeg)
        rep = doctor.collect_report()
        self.assertIn("librosa", rep["python_modules"])
        self.assertIn("manim", rep["python_modules"])
        for key in (
            "forma_cli", "react_three_rapier", "pixelfx", "video_shotcraft_skill",
            "claude_video_effects_skill", "herk_edit_kit", "claude_animated_shorts_skill",
            "anything2explainer_skill", "video_talkcraft_skill",
            "line_art_animation", "gemini_mcp", "craft_anything_skill", "freevideo",
        ):
            self.assertIn(key, rep["tools"])
        self.assertIn("harness2", rep["python_modules"])
        la_js = (REPO / "engines" / "line_art_bridge.js").read_text(encoding="utf-8")
        self.assertIn("sampleDayNight", la_js)
        self.assertIn("computeWalkerPose", la_js)
        ext_rep = extended_tools_bridge.status_report()
        for sid in ("gemini-mcp", "craft-anything", "line-art-animation", "harness2", "FreeVideo"):
            self.assertIn(sid, ext_rep)

        # Verify companion suite auto-routing
        routed = motion_suites_bridge.route_suite_from_prompt("make a cartoon 3d story short with bean head characters")
        self.assertTrue(any(m["suite"] == "claude-animated-shorts" for m in routed["matches"]))
        suite_status = motion_suites_bridge.status_report()
        for sid in ("herk-edit-kit", "claude-animated-shorts", "anything2explainer", "video-talkcraft"):
            self.assertIn(sid, suite_status)

        # Verify effects_bridge natural-language zero-command matching & local repo detection
        matched = effects_bridge.match_effects_from_prompt("put a giant word behind my head with orbit and confetti")
        matched_ids = [m["fx"] for m in matched]
        self.assertIn("orbit", matched_ids)
        self.assertIn("backdrop-word", matched_ids)
        if effects_bridge.locate_effects_repo():
            fx_list = effects_bridge.list_effects()
            self.assertGreaterEqual(len(fx_list), 50)

        # Verify engine bridges exist with expected deterministic exports
        pfx_js = (REPO / "engines" / "pixelfx_bridge.js").read_text(encoding="utf-8")
        rap_js = (REPO / "engines" / "rapier_studio.js").read_text(encoding="utf-8")
        core_js = (REPO / "engines" / "motion_core.js").read_text(encoding="utf-8")
        self.assertIn("createDeterministicFxPlayer", pfx_js)
        self.assertIn("buildDeterministicPhysicsTimeline", rap_js)
        self.assertIn("dist/rapier.mjs", rap_js)
        for fn in ("zoomMatchCut", "matchCutPortal", "wordReveal", "microBreathe"):
            self.assertIn(fn, core_js)
        self.assertTrue((REPO / "modules" / "saas-explainer-and-scripts.md").exists())
        cat_ids = {c["id"] for c in doctor.COMPANION_CATALOG}
        for req_id in ("take-one", "pixelfx", "video-shotcraft", "herk-edit-kit", "line-art-animation", "FreeVideo", "forma"):
            self.assertIn(req_id, cat_ids)
        self.assertIn("take_one_skill", rep["tools"])
        self.assertIn("indic_parler_ready", rep)
        self.assertTrue((REPO / "LICENSES" / "voices.md").exists())
        t1_st = take_one_bridge.status_report()
        self.assertIn("license", t1_st)
        self.assertIn("LICENSES", install_skill.COPY_ITEMS)

        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            # Test built-in CC0 background music bed synthesizer
            bed_wav = music_bed.generate_cc0_music(td / "bed.wav", duration_sec=2.2, mood="tech_house_groove")
            self.assertTrue(bed_wav.exists())
            self.assertGreater(bed_wav.stat().st_size, 100000)

            # Test JianYing draft export in shotcraft_bridge
            tl_path = td / "timeline.json"
            clip = td / "shot.mp4"
            subprocess.run(
                [ffmpeg, "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=#111318:s=320x180:d=1.0:r=30", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip)],
                check=True,
            )
            tl_path.write_text(json.dumps({
                "project_name": "TestDraft",
                "duration_sec": 1.0,
                "fps": 30,
                "resolution": {"width": 1920, "height": 1080},
                "tracks": {
                    "cuts": [{"id": "c1", "path": str(clip), "in_sec": 0.0, "out_sec": 1.0, "duration_sec": 1.0}],
                    "music": [], "sfx": [],
                    "captions": [{"start": 0.1, "end": 0.9, "text": "Hello"}],
                },
            }), encoding="utf-8")
            draft = shotcraft_bridge.export_jianying_draft(tl_path, td / "jy_draft")
            self.assertTrue((draft / "draft_content.json").exists())
            self.assertTrue((draft / "Resources" / "shot.mp4").exists())

            # Test Forma CAD eval if installed on host
            if _common.find_forma_command():
                glb = td / "gear.glb"
                png = td / "gear.png"
                out_log = forma_cad.eval_forma('g = gear(12, module=0.2, h=0.4)', out_model=glb, render_png=png, size=256)
                self.assertIn("OK", out_log)
                self.assertTrue(glb.exists())
                self.assertTrue(png.exists())

    def test_personalized_onboarding_and_context_update_demo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            fake_profile = td / "profile.json"
            with mock.patch.object(_common, "USER_PROFILE_PATH", fake_profile):
                fresh = _common.check_onboarding_state()
                self.assertEqual(fresh["state"], "fresh_install")
                self.assertIn("Show me what is EditBro", fresh["suggested_prompts"])

                welcome = onboarding_demo.build_welcome_payload(
                    "Rohan", "Talking-Head Instagram Reels", "manual pause cutting and captions", lang="hinglish"
                )
                self.assertIn("Rohan", welcome["script"])
                self.assertEqual(welcome["niche_key"], "reels")

                # Render real personalized welcome MP4 using offline TTS + Chromium + audio_master
                out_mp4 = td / "rohan_welcome.mp4"
                render_res = onboarding_demo.render_personalized_demo(welcome, out_mp4, fps=2, offline_tts=True)
                self.assertTrue(out_mp4.exists())
                self.assertGreater(out_mp4.stat().st_size, 150000)
                meta = _common.probe_media(out_mp4)
                self.assertEqual(meta["width"], 1920)
                self.assertEqual(meta["height"], 1080)
                self.assertGreater(meta["duration"], 5.0)
                self.assertEqual(render_res["user"], "Rohan")

                # Simulate prior version installed -> check update state & changelog diff
                _common.save_user_profile({"last_seen_version": "3.2.0"})
                upd_state = _common.check_onboarding_state()
                self.assertEqual(upd_state["state"], "updated")
                self.assertIn("Show me what's changed", upd_state["suggested_prompts"])
                self.assertTrue(len(upd_state["changelog_highlights"]) >= 2)

                upd_payload = onboarding_demo.build_update_payload(
                    upd_state["profile"],
                    prev_version="3.2.0",
                    recent_context="those 2 Hinglish Creator Reels we edited yesterday",
                    lang="hinglish",
                )
                self.assertIn("Rohan", upd_payload["script"])
                self.assertIn("3.4.0", upd_payload["script"])
                self.assertIn("Hinglish Creator Reels", upd_payload["script"])

    def test_hindi_text_prep_and_voice_engine_fallback(self) -> None:
        raw_txt = "आज के 14.5 LUFS और -17 dB mix में, 3:30 बजे तक २ सौ क्लिप्स बहुत तेज़ी से एक्सपोर्ट होकर आपके चैनल को नया रूप देते हैं।"
        segs = hindi_text_prep.prepare_hindi_segments(raw_txt, max_words=15)
        self.assertTrue(len(segs) >= 2)
        for seg in segs:
            self.assertLessEqual(seg["word_count"], 15)
        joined = " ".join(s["text"] for s in segs)
        self.assertIn("चौदह दशमलव पाँच", joined)
        self.assertIn("माइनस सत्रह", joined)
        self.assertIn("साढ़े तीन", joined)
        self.assertIn("दो सौ", joined)
        self.assertIn("LUFS", joined)  # English preserved as-is by default
        self.assertTrue(any(s["pause_after_ms"] == 160 for s in segs))
        self.assertTrue(any(s["pause_after_ms"] in (280, 340) for s in segs))
        vo_segs = hindi_text_prep.prepare_hindi_segments("EditBro कमाल है।", vo_respell=True)
        self.assertIn("एडिट ब्रो", vo_segs[0]["text"])

        # Test unified voice_engine registry & mono 48 kHz WAV fallback when Indic engines are absent
        with tempfile.TemporaryDirectory() as tmp:
            td = Path(tmp)
            out_wav = td / "hi_out.wav"
            with (
                mock.patch.object(voice_engine, "is_indic_parler_installed", return_value=False),
                mock.patch.object(voice_engine, "is_indicf5_installed", return_value=False),
                mock.patch.dict(voice_engine.ENGINE_REGISTRY, {"edge-tts": mock.MagicMock(side_effect=RuntimeError("offline test"))}),
            ):
                res = voice_engine.synthesize("नमस्ते, EditBro 60 fps टेस्ट।", "Rohit", "calm cinematic", out_wav)
            self.assertEqual(res["status"], "ok")
            self.assertEqual(res["engine"], "offline")
            self.assertEqual(res["sample_rate"], 48000)
            self.assertEqual(res["channels"], 1)
            self.assertEqual([a["engine"] for a in res["attempts"]], ["indic_parler", "indicf5", "edge-tts", "offline"])
            self.assertTrue(out_wav.exists())
            meta = _common.probe_media(out_wav)
            self.assertEqual(meta["sample_rate"], 48000)
            self.assertEqual(meta["channels"], 1)

        cl_unrel = _common.parse_changelog_since("3.3.0")
        self.assertTrue(any("Hindi" in h for h in cl_unrel.get("highlights", [])))
        upd_hi = onboarding_demo.build_update_payload(
            {"name": "Rohan", "video_type": "Reels", "language": "en"},
            prev_version="3.3.0",
            recent_context="Hindi talking-head Reels",
        )
        self.assertTrue(any("Hindi" in h for h in upd_hi.get("highlights", [])))

    def test_expanded_companion_catalog_and_sfx_aliases(self) -> None:
        ids = {spec["id"]: spec for spec in doctor.COMPANION_CATALOG}
        expected = (
            "huashu-motion", "rossark-motion-skill", "reanimate", "argo",
            "explainroo", "video-director", "motion-design-skill", "papercraft",
            "mg-styles-15", "earshot", "humanizer", "i-have-adhd", "marketingskills",
            "gsap-skills", "emilkowalski-skills", "davinci-resolve-skills",
            "vladmdgolam-agent-skills", "atlas-agent-teams", "ecc-motion",
            "cut-video", "daymade-video-skills", "01coder-agent-skills",
            "alirezarezvani-video", "claude-code-video-toolkit", "motion-graphics-skills",
            "stageshow", "agent-reach", "cinematic-skill",
            "teardown", "cinetic", "huashu-art-motion",
        )
        for key in expected:
            self.assertIn(key, ids)
            self.assertEqual(ids[key]["tier"], "permissive")
            self.assertEqual(ids[key]["license"], "MIT")
        apache_expected = ("hyperframes", "motionmaxxing", "anidoodle")
        for key in apache_expected:
            self.assertIn(key, ids)
            self.assertEqual(ids[key]["tier"], "permissive")
            self.assertEqual(ids[key]["license"], "Apache-2.0")

        ext_rep = extended_tools_bridge.status_report()
        for key in (*expected, *apache_expected):
            self.assertIn(key, ext_rep)
            self.assertIn("installed", ext_rep[key])

        doc_rep = doctor.collect_report()
        self.assertIn("earshot", doc_rep["python_modules"])
        self.assertIn("earshot_skill", doc_rep["tools"])
        self.assertIn("huashu_motion_skill", doc_rep["tools"])
        self.assertIn("agent_reach_skill", doc_rep["tools"])
        self.assertIn("agent_reach_cli", doc_rep["tools"])

        with tempfile.TemporaryDirectory() as tmp:
            sfx_dir = Path(tmp) / "sfx"
            sfx_forge.forge_all(sfx_dir)
            tap_p = sfx_forge.pick_variation(sfx_dir, "ui_click", 0)
            self.assertNotEqual(tap_p.name, "whoosh_soft.wav")

    def test_reference_library_router_and_docs(self) -> None:
        self.assertEqual(
            set(reference_library.REFERENCE_LIBRARIES.keys()),
            {"promptmotion", "refs_video", "createmotion", "youmind", "motionvid", "moonshot_trending", "creativeedits_mov", "damnedits_looks"},
        )
        plan = reference_library.build_lookup_plan(
            "SaaS launch bento",
            category="product-launch",
            stack="remotion",
        )
        urls = {item["id"]: item["lookup_url"] for item in plan["targets"]}
        self.assertEqual(urls["refs_video"], "https://refs.video/archive?q=SaaS+launch+bento&ai=1")
        self.assertEqual(urls["promptmotion"], "https://promptmotion.org/prompts")
        self.assertEqual(urls["createmotion"], "https://createmotion.io/explore/remotion/")
        self.assertEqual(urls["youmind"], "https://youmind.com/en-US/prompts")
        self.assertEqual(urls["motionvid"], "https://motionvid.ai/discover")

        doc_text = (REPO / "modules" / "reference-and-prompt-libraries.md").read_text(encoding="utf-8")
        for domain in ("promptmotion.org", "refs.video", "createmotion.io", "youmind.com", "motionvid.ai"):
            self.assertIn(domain, doc_text)
        skill_text = (REPO / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("reference-and-prompt-libraries.md", skill_text)


        self.assertTrue((REPO / "modules" / "capability-suites.md").exists())
        self.assertTrue((REPO / "scripts" / "auto_classify_footage.py").exists())
        ms_style = json.loads((REPO / "styles" / "moonshot-shortform-pro" / "style.json").read_text(encoding="utf-8"))
        self.assertEqual(len(ms_style["archetypes"]), 8)

if __name__ == "__main__":
    unittest.main()
