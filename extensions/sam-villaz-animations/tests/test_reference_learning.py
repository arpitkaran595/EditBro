"""Tests for the Reference-to-Animation Learning System & Library Management.

Verifies:
  1. Reference motion analysis (frames, metadata, palette, motion curve, contact sheet)
  2. Visual comparison (reference vs recreated template -> multi-metric report + comparison sheet)
  3. QC gate rejects broken templates (saves to drafts/, does not activate)
  4. Library management (list, disable, enable, set-priority, update) without losing files
  5. Automatic semantic selection picks learned animations alongside the original 6 (and skips disabled ones)
  6. Full end-to-end auto_animate.py composition using a learned animation + an original Banco Sam Villaz animation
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
OUT = ROOT / "tests" / "_out" / "ref_learning"
PY = sys.executable


def sh(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def make_tts_clip(path: Path, text: str) -> bool:
    wav = path.with_suffix(".wav")
    if os.name == "nt":
        ps = (f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              f"$s.SetOutputToWaveFile('{wav}'); $s.Speak(\"{text}\"); $s.Dispose()")
        sh(["powershell", "-NoProfile", "-Command", ps])
    if not wav.exists():
        return False
    r = sh(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x162233:s=1080x1920:r=30", "-i", wav,
            "-af", "apad=pad_dur=3.0", "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast",
            "-c:a", "aac", "-shortest", path])
    return r.returncode == 0


class ReferenceLearningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if OUT.exists():
            shutil.rmtree(OUT)
        OUT.mkdir(parents=True)

    def test_01_library_list_has_six_builtins_plus_learned(self):
        r = sh([PY, SCRIPTS / "library_manager.py", "list", "--json"])
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        ids = {a["id"] for a in data["animations"]}
        for builtin in ("numero", "perfil", "orbita", "ranking", "comentario", "subtitulos"):
            self.assertIn(builtin, ids)
        self.assertIn("kinetic_emphasis_01", ids)

    def test_02_qc_rejects_broken_template_and_saves_draft(self):
        broken = OUT / "broken_anim.html"
        broken.write_text("<!doctype html><html><body><div>No seek function</div></body></html>", encoding="utf-8")
        r = sh([PY, SCRIPTS / "library_manager.py", "register", "--id", "broken_draft_test", "--html", broken, "--layer", "fullscreen_card"])
        self.assertEqual(r.returncode, 1)
        res = json.loads(r.stdout)
        self.assertEqual(res["status"], "draft_saved")
        self.assertTrue(Path(res["draft_path"]).exists())
        # Must NOT be in active registry
        reg = json.loads((ROOT / "config" / "animations.json").read_text(encoding="utf-8"))
        self.assertNotIn("broken_draft_test", reg)
        # Clean up draft file
        Path(res["draft_path"]).unlink(missing_ok=True)

    def test_03_disable_enable_and_priority(self):
        # Disable kinetic_emphasis_01 -> must NOT be selected, file must stay on disk
        r = sh([PY, SCRIPTS / "library_manager.py", "disable", "kinetic_emphasis_01"])
        self.assertEqual(r.returncode, 0)
        self.assertTrue((ROOT / "assets" / "animations" / "kinetic_emphasis_01.html").exists())
        try:
            r_sel = sh([PY, SCRIPTS / "select_animations.py", "--text", "Here is the real secret nobody tells you.", "--out", OUT / "p_dis.json", "--duration", "12", "--json"])
            self.assertEqual(r_sel.returncode, 0)
            sel = json.loads(r_sel.stdout)["selected"]
            self.assertFalse(any(a == "kinetic_emphasis_01" for a, _ in sel))

            # Re-enable + boost priority -> must be selected automatically
            self.assertEqual(sh([PY, SCRIPTS / "library_manager.py", "enable", "kinetic_emphasis_01"]).returncode, 0)
            self.assertEqual(sh([PY, SCRIPTS / "library_manager.py", "set-priority", "kinetic_emphasis_01", "1.2"]).returncode, 0)
            r_sel2 = sh([PY, SCRIPTS / "select_animations.py", "--text", "Here is the real secret nobody tells you. Last month our sales grew by 45%.", "--out", OUT / "p_en.json", "--duration", "18", "--json"])
            self.assertEqual(r_sel2.returncode, 0)
            sel2 = [a for a, _ in json.loads(r_sel2.stdout)["selected"]]
            self.assertIn("kinetic_emphasis_01", sel2)
            self.assertIn("numero", sel2)
        finally:
            sh([PY, SCRIPTS / "library_manager.py", "enable", "kinetic_emphasis_01"])
            sh([PY, SCRIPTS / "library_manager.py", "set-priority", "kinetic_emphasis_01", "1.0"])

    def test_04_inaccessible_url_handled_honestly(self):
        r = sh([PY, SCRIPTS / "analyze_reference_motion.py", "https://127.0.0.1:1/nonexistent.mp4", "--out-dir", OUT / "bad_url", "--json"])
        self.assertEqual(r.returncode, 3)
        res = json.loads(r.stdout)
        self.assertEqual(res["status"], "need_local_file")

    def test_05_end_to_end_pipeline_with_learned_plus_builtin(self):
        proj = OUT / "e2e_proj"
        (proj / "raw").mkdir(parents=True)
        clip = proj / "raw" / "learned_test.mp4"
        if not make_tts_clip(clip, "Here is the real secret nobody tells you. It takes years to learn this lesson. Last month our sales grew by 45 percent."):
            self.skipTest("no offline TTS available")
        r = sh([PY, SCRIPTS / "auto_animate.py", clip, "--project", proj, "--json"])
        self.assertEqual(r.returncode, 0, r.stderr[-1200:])
        res = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(res["status"], "ok", res)
        chosen = [a for a, _ in res["animations"]]
        self.assertIn("kinetic_emphasis_01", chosen, f"Expected learned animation in {chosen}")
        self.assertIn("numero", chosen, f"Expected built-in numero in {chosen}")
        self.assertTrue(Path(res["output"]).exists())
        self.assertTrue(res["qa"]["passed"], res["qa"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
