"""Integration tests: full pipeline on a real generated video (TTS narration -> faster-whisper -> selection ->
render -> compose), audio preservation, A/V sync, overlay timing, and error handling.

Run:  python -m unittest tests.test_integration -v      (≈3–5 min, needs Windows SAPI or an existing sample)
Artifacts: tests/_out/integration/
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
OUT = ROOT / "tests" / "_out" / "integration"
EDITBRO = ROOT.parent.parent
PY = sys.executable


def sh(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def make_sample(path: Path, text: str, seconds_tail: float = 2.5) -> bool:
    """Create a 1080x1920 test clip with spoken narration (offline Windows SAPI; else espeak/say if present)."""
    wav = path.with_suffix(".wav")
    if os.name == "nt":
        ps = (f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.SetOutputToWaveFile('{wav}'); $s.Speak(\"{text}\"); $s.Dispose()")
        sh(["powershell", "-NoProfile", "-Command", ps])
    elif shutil.which("say"):
        sh(["say", "-o", wav.with_suffix(".aiff"), text]); sh(["ffmpeg", "-y", "-v", "error", "-i", wav.with_suffix(".aiff"), wav])
    elif shutil.which("espeak"):
        sh(["espeak", "-w", wav, text])
    if not wav.exists():
        return False
    r = sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x223344:s=1080x1920:r=30", "-i", wav,
            "-af", f"apad=pad_dur={seconds_tail}", "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", path])
    return r.returncode == 0


def mean_volume(path, start, dur):
    r = sh(["ffmpeg", "-v", "info", "-ss", str(start), "-t", str(dur), "-i", path, "-af", "volumedetect", "-f", "null", "-"])
    for line in r.stderr.splitlines():
        if "mean_volume" in line:
            return float(line.split("mean_volume:")[1].split("dB")[0])
    return None


def frame_mean(path, t):
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", "-vf", "scale=108:192,format=gray",
                        "-f", "rawvideo", "-"], capture_output=True)
    return sum(r.stdout) / max(1, len(r.stdout))


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if OUT.exists():
            shutil.rmtree(OUT)
        (OUT / "proj" / "raw").mkdir(parents=True)
        cls.video = OUT / "proj" / "raw" / "sample.mp4"
        ok = make_sample(cls.video, "Our sales grew by 45 percent last year. That was huge for our team. "
                                    "Tell me your favorite tool in the comments.")
        if not ok:
            raise unittest.SkipTest("no offline TTS available to build a sample video")

    def test_01_full_pipeline(self):
        r = sh([PY, SCRIPTS / "auto_animate.py", self.video, "--project", OUT / "proj", "--json"])
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        res = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(res["status"], "ok", res)
        anims = [a for a, _ in res["animations"]]
        self.assertIn("numero", anims)
        self.assertTrue(res["subtitles"])
        out = Path(res["output"])
        self.assertTrue(out.exists())
        qa = res["qa"]
        self.assertTrue(qa["duration_ok"], qa)
        self.assertTrue(qa["audio_ok"] and qa["audio_output"], qa)
        self.assertEqual(qa["resolution"], "1080x1920")
        # audio preserved: same loudness as the source in the speech region (re-encode tolerance)
        src, dst = mean_volume(self.video, 0.5, 3), mean_volume(out, 0.5, 3)
        self.assertIsNotNone(dst)
        self.assertLess(abs(src - dst), 1.5, f"audio level changed {src} -> {dst}")
        # A/V sync: the numero white card appears at its planned start, not before
        plan = json.loads((OUT / "proj" / "work" / "sam_villaz" / "plan.json").read_text(encoding="utf-8"))
        num = next(a for a in plan["animaciones"] if "numero" in a["archivo"])
        t0 = num["inicio"]
        before, during = frame_mean(out, max(0, t0 - 0.25)), frame_mean(out, t0 + 1.0)
        self.assertLess(before, 120, "card visible before its start")
        self.assertGreater(during, 200, "white numero card not visible at its start")
        # number on screen was really spoken
        words = json.loads((OUT / "proj" / "work" / "sam_villaz" / "palabras.json").read_text(encoding="utf-8"))
        spoken = " ".join(w["w"] for w in words)
        self.assertTrue("45" in spoken)
        self.assertTrue(any(abs(w["s"] - (t0 + 0.15)) < 0.6 for w in words if "45" in w["w"]))

    def test_02_validate_plan_cli(self):
        plan = OUT / "proj" / "work" / "sam_villaz" / "plan.json"
        if not plan.exists():
            self.skipTest("pipeline did not run")
        r = sh([PY, SCRIPTS / "validate_plan.py", plan, "--palabras", plan.with_name("palabras.json"), "--video", self.video])
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_03_invented_facts_rejected(self):
        bad = {"animaciones": [{"archivo": "animaciones/numero.html", "params": "numero=99%25&linea1=fake&linea2=stat", "inicio": 1.0},
                               {"archivo": "animaciones/ranking.html", "params": "titulo=x&subtitulo=y&logos=chatgpt%7Cmidjourney", "inicio": 1.5},
                               {"archivo": "animaciones/comentario.html", "params": "texto=hi", "inicio": 999}], "subtitulos": False}
        p = OUT / "bad_plan.json"
        p.write_text(json.dumps(bad), encoding="utf-8")
        pal = OUT / "proj" / "work" / "sam_villaz" / "palabras.json"
        r = sh([PY, SCRIPTS / "validate_plan.py", p, "--palabras", pal, "--duration", "12", "--json"])
        self.assertEqual(r.returncode, 1)
        errs = " ".join(json.loads(r.stdout)["errors"])
        self.assertIn("not spoken", errs)
        self.assertIn("unsupported logos", errs)
        self.assertIn("overlaps", errs)
        self.assertIn("after the video ends", errs)

    def test_04_missing_source_video(self):
        r = sh([PY, SCRIPTS / "auto_animate.py", OUT / "nope.mp4", "--project", OUT / "proj"])
        self.assertEqual(r.returncode, 2)
        r = sh(["node", SCRIPTS / "componer.mjs", OUT / "nope.mp4", OUT / "bad_plan.json", "--json"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not found", r.stdout + r.stderr)

    def test_05_failed_ffmpeg(self):
        p = OUT / "one_plan.json"
        p.write_text(json.dumps({"animaciones": [{"archivo": "animaciones/numero.html", "params": "numero=45%25", "inicio": 0.5}], "subtitulos": False}), encoding="utf-8")
        env = {**os.environ, "SAM_VILLAZ_FFMPEG": str(OUT / "no_such_ffmpeg.exe")}
        r = sh(["node", SCRIPTS / "componer.mjs", self.video, p, "--out", OUT / "x.mp4", "--out-dir", OUT, "--json"], env=env)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse((OUT / "x.mp4").exists())
        self.assertFalse(any(OUT.glob("temp_componer_*")), "temp folder must be cleaned on failure")
        corrupt = OUT / "corrupt.mp4"
        corrupt.write_bytes(b"not a video at all" * 100)
        r = sh(["node", SCRIPTS / "componer.mjs", corrupt, p, "--json"])
        self.assertNotEqual(r.returncode, 0)

    def test_06_incorrect_timestamps(self):
        bad = OUT / "bad_words.json"
        bad.write_text(json.dumps([{"w": "hi", "s": 2.0, "e": 1.0}, {"w": "there", "s": -1, "e": 0.5}]), encoding="utf-8")
        r = sh([PY, SCRIPTS / "select_animations.py", "--palabras", bad, "--out", OUT / "p.json"])
        self.assertEqual(r.returncode, 4, r.stderr)
        late = OUT / "late_words.json"
        late.write_text(json.dumps([{"w": "Sales", "s": 50.0, "e": 50.4}, {"w": "grew", "s": 50.5, "e": 50.9}]), encoding="utf-8")
        r = sh([PY, SCRIPTS / "select_animations.py", "--palabras", late, "--video", self.video, "--out", OUT / "p.json"])
        self.assertEqual(r.returncode, 4, "transcript longer than the video must be rejected")

    def test_07_missing_transcription(self):
        r = sh([PY, SCRIPTS / "select_animations.py", "--palabras", OUT / "missing.json", "--out", OUT / "p.json"])
        self.assertEqual(r.returncode, 2)
        p = OUT / "subs_plan.json"
        p.write_text(json.dumps({"animaciones": [], "subtitulos": True, "palabras": str(OUT / "nowhere.js")}), encoding="utf-8")
        r = sh(["node", SCRIPTS / "componer.mjs", self.video, p, "--json"])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("word timings", r.stdout + r.stderr)
        silent = OUT / "silent.mp4"
        sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:r=30:d=3", "-f", "lavfi", "-i",
            "anullsrc=r=48000:cl=stereo", "-t", "3", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", silent])
        r = sh([PY, SCRIPTS / "auto_animate.py", silent, "--project", OUT / "silent_proj", "--json"])
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertIn(json.loads(r.stdout.strip().splitlines()[-1])["status"], ("no_speech", "no_animation_needed"))

    def test_08_original_cli_compat(self):
        """Original kit usage: cwd with animaciones/ + palabras.js, node componer.mjs "<video>" plan.json; then --otra-vez."""
        kit = OUT / "kit"
        (kit / "animaciones").mkdir(parents=True, exist_ok=True)
        for f in (ROOT / "assets" / "animations").glob("*.html"):
            shutil.copy(f, kit / "animaciones" / f.name)
        words = OUT / "proj" / "work" / "sam_villaz" / "palabras.js"
        if not words.exists():
            self.skipTest("needs test_01 transcript")
        shutil.copy(words, kit / "palabras.js")
        (kit / "marca.json").write_text(json.dumps({"color": "#3B82F6"}), encoding="utf-8")
        (kit / "plan.json").write_text(json.dumps({"animaciones": [{"archivo": "animaciones/numero.html",
                                                                    "params": "numero=45%&linea1=Our sales&linea2=grew", "inicio": 1.0}],
                                                   "subtitulos": True}), encoding="utf-8")
        r = sh(["node", SCRIPTS / "componer.mjs", self.video, "plan.json"], cwd=kit)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        outs = list((kit / "MIS ANIMACIONES").glob("sample_completo*.mp4"))
        self.assertEqual(len(outs), 1)
        r = sh(["node", SCRIPTS / "componer.mjs", "--otra-vez"], cwd=kit)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertEqual(len(list((kit / "MIS ANIMACIONES").glob("sample_completo*.mp4"))), 2, "--otra-vez must create _v2, never overwrite")


class EditBroRegression(unittest.TestCase):
    def test_editbro_skill_md_routes_to_extension(self):
        txt = (EDITBRO / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("extensions/sam-villaz-animations/SKILL.md", txt)
        self.assertIn("Automatic Motion-Graphics Pass", txt)
        for cmd in ("/reel", "/edit", "/doc", "/captions", "/thumbnail", "/export-project", "/whatsapp"):
            self.assertIn(cmd, txt, f"existing route {cmd} must stay")

    def test_editbro_core_scripts_untouched_and_importable(self):
        r = sh([PY, "-c", "import sys; sys.path.insert(0, r'%s'); import _common, transcribe; print(_common.get_version())" % (EDITBRO / "scripts")])
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_skill_frontmatter(self):
        txt = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(txt.startswith("---\nname: sam-villaz-animations\n"))
        self.assertIn("description:", txt.split("---")[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
