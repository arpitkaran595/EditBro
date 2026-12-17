"""Rendering tests for the six templates (real Chrome + FFmpeg renders, real pixel/alpha inspection).

Run:  python -m unittest tests.test_animations -v      (≈2–3 min)
Artifacts: tests/_out/animations/ (previews, .mov, PNG frames, contact sheet)
"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "_out" / "animations"
RENDER = ROOT / "scripts" / "render.mjs"
INSPECT = ROOT / "scripts" / "dev" / "inspect_template.mjs"


def node(*args, env=None):
    return subprocess.run(["node", *map(str, args)], capture_output=True, text=True, encoding="utf-8", cwd=OUT, env=env)


def render(tpl, params, name, extra=()):
    r = node(RENDER, f"animaciones/{tpl}.html", params, "--out-dir", OUT, "--name", name, "--json", *extra)
    assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout.strip().splitlines()[-1])


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,pix_fmt,width,height,nb_frames:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(r.stdout)


def frame_rgba(mov, n):
    """Decode frame n of an alpha .mov to RGBA bytes (1080x1920)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(mov), "-vf", f"select=eq(n\\,{n}),format=rgba", "-frames:v", "1",
                        "-f", "rawvideo", "-"], capture_output=True)
    assert len(r.stdout) == 1080 * 1920 * 4, f"bad frame size {len(r.stdout)}"
    return r.stdout


def px(buf, x, y):
    i = (y * 1080 + x) * 4
    return tuple(buf[i:i + 4])


def alpha_stats(buf, y0=0, y1=1920):
    a = buf[3 + y0 * 1080 * 4: y1 * 1080 * 4: 4]
    return min(a), max(a), sum(1 for v in a if v > 0) / max(1, len(a))


class Animations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if OUT.exists():
            shutil.rmtree(OUT)
        OUT.mkdir(parents=True)

    # ---- each template renders with defaults; duration/frames match the registry
    def test_01_defaults_all_six(self):
        reg = json.loads((ROOT / "config" / "animations.json").read_text(encoding="utf-8"))
        for a in ["numero", "perfil", "orbita", "ranking", "comentario", "subtitulos"]:
            res = render(a, "", f"default_{a}")
            p = probe(res["mov"])
            v = p["streams"][0]
            self.assertIn(v["codec_name"], ("prores", "hevc"), a)
            self.assertTrue(v["pix_fmt"].startswith("yuva") or v["pix_fmt"] == "bgra", f"{a}: no alpha pix_fmt ({v['pix_fmt']})")
            self.assertEqual((v["width"], v["height"]), (1080, 1920))
            if isinstance(reg[a]["duration"], (int, float)):
                self.assertAlmostEqual(res["duration"], reg[a]["duration"], places=3)
                self.assertEqual(res["frames"], round(reg[a]["duration"] * 30))
            self.assertTrue(Path(res["preview"]).exists())

    # ---- real alpha: overlays are transparent outside their graphics, opaque on them
    def test_02_alpha_transparency(self):
        res = render("comentario", "texto=Your favorite tool?&idioma=en", "alpha_comentario")
        buf = frame_rgba(res["mov"], 75)
        mn, mx, cover = alpha_stats(buf, 0, 1200)        # above the comment bar: fully transparent
        self.assertEqual(mx, 0, "top area of comentario must be transparent")
        mn, mx, cover = alpha_stats(buf, 1350, 1500)     # inside the white card: opaque
        self.assertEqual(mx, 255)
        self.assertGreater(cover, 0.5)
        self.assertGreater(px(buf, 540, 1440)[0], 245)   # card is white, no colour shift
        res = render("numero", "numero=45%&linea1=Our sales&linea2=grew&fondo=transparente", "alpha_numero_transp")
        buf = frame_rgba(res["mov"], 60)
        self.assertEqual(alpha_stats(buf, 0, 400)[1], 0, "fondo=transparente must give a transparent background")
        res = render("ranking", "titulo=My AI Tools&subtitulo=Tools I use&logos=chatgpt|claude|gemini", "alpha_ranking")
        buf = frame_rgba(res["mov"], 80)
        self.assertEqual(alpha_stats(buf, 1400, 1920)[1], 0)
        self.assertEqual(alpha_stats(buf, 400, 480)[1], 255)

    # ---- white card has no unwanted tint; custom colours survive the BT.709 round-trip
    def test_03_colours(self):
        res = render("perfil", "seguidores=100&frase1=We reached&frase2=100 thousand&frase3=followers&color=#3B82F6&idioma=en&exacto=1&nombre=Arpit", "colour_perfil")
        buf = frame_rgba(res["mov"], 70)
        r, g, b, a = px(buf, 40, 1700)
        self.assertTrue(r > 250 and g > 250 and b > 250 and a == 255, f"white card shifted: {(r, g, b, a)}")
        r, g, b, a = px(buf, 255, 812)                    # avatar ring top = brand colour
        self.assertTrue(abs(r - 0x3B) < 14 and abs(g - 0x82) < 14 and abs(b - 0xF6) < 14, f"colour drift {(r, g, b)}")

    # ---- custom text in English, Hindi (Devanagari), Hinglish, emoji
    def test_04_text_languages_emoji(self):
        cases = [
            ("subtitulos", "texto=नमस्ते दोस्तों आज हम AI सीखेंगे", "hindi"),
            ("subtitulos", "texto=Aaj hum AI tools seekhenge bhai", "hinglish"),
            ("numero", "numero=40%&linea1=Is saal hamari sales&linea2=badh gayi", "hinglish_numero"),
            ("orbita", "titulo=AI helps with&centro=🤖&frases=Writing|Research|Design|Editing|Automation&emojis=✍️|🔎|🎨|🎬|⚙️", "emoji_orbita"),
            ("comentario", "texto=Tumhara favourite AI tool?&idioma=en", "hinglish_comment"),
        ]
        for tpl, params, name in cases:
            png = OUT / f"text_{name}.png"
            t = {"subtitulos": "1.6", "numero": "2.5", "orbita": "6.0", "comentario": "2.8"}[tpl]
            r = node(INSPECT, f"animaciones/{tpl}.html", params, t, png)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            info = json.loads(r.stdout.strip().splitlines()[-1])
            self.assertEqual(info["errors"], [], name)
            self.assertTrue(png.exists() and png.stat().st_size > 5000, f"{name}: empty frame")
        hindi = json.loads(node(INSPECT, "animaciones/subtitulos.html", "texto=नमस्ते दोस्तों आज", "1.6").stdout.strip().splitlines()[-1])
        self.assertIn("नमस्ते", hindi["text"])

    # ---- brand font: local file (offline) and a missing font both work
    def test_05_fonts(self):
        local = Path.home() / ".editbro" / "fonts" / "Poppins-Bold.ttf"
        marca = OUT / "marca.json"
        if local.exists():
            marca.write_text(json.dumps({"fuente": "Poppins"}), encoding="utf-8")
            info = json.loads(node(INSPECT, "animaciones/numero.html", "numero=3X&linea1=tu contenido&linea2=sin perder tiempo", "2.0",
                                   env={**os.environ, "SV_MARCA": str(marca)}).stdout.strip().splitlines()[-1])
            self.assertIn("archivo_fuente=file", info["query"], "local brand font should be used offline")
            self.assertTrue(info["fontLoaded"], info)
        marca.write_text(json.dumps({"fuente": "DefinitelyMissingFont123"}), encoding="utf-8")
        r = node(INSPECT, "animaciones/numero.html", "numero=10%", "2.0", env={**os.environ, "SV_MARCA": str(marca)})
        self.assertEqual(r.returncode, 0, "missing font must fall back, not crash")
        res = render("numero", "numero=10%&fuente=DefinitelyMissingFont123", "missing_font")
        self.assertEqual(res["status"], "ok")

    # ---- the adapted parameters keep the original by default
    def test_06_adaptations_default_to_original(self):
        info = json.loads(node(INSPECT, "animaciones/perfil.html", "", "2.0").stdout.strip().splitlines()[-1])
        self.assertIn("seguidores", info["text"])
        self.assertIn("Seguir", info["text"])
        info = json.loads(node(INSPECT, "animaciones/perfil.html", "idioma=en&seguidores=100&exacto=1", "2.79").stdout.strip().splitlines()[-1])
        self.assertIn("followers", info["text"])
        self.assertIn("100k", info["text"], "exacto=1 must land on the spoken value")
        info = json.loads(node(INSPECT, "animaciones/perfil.html", "seguidores=100", "2.79").stdout.strip().splitlines()[-1])
        self.assertNotIn("100k", info["text"], "original counter (no exacto) does not reach the value — unchanged")
        info = json.loads(node(INSPECT, "animaciones/comentario.html", "idioma=en", "0.5").stdout.strip().splitlines()[-1])
        self.assertIn("Post", info["text"])

    # ---- templates in assets/ equal the recovered originals except documented additions
    def test_07_templates_match_original(self):
        orig, mine = ROOT / "references" / "original", ROOT / "assets" / "animations"
        for n in ["numero", "orbita", "ranking", "subtitulos"]:
            self.assertEqual((orig / f"{n}.html").read_bytes(), (mine / f"{n}.html").read_bytes(), n)
        for n in ["perfil", "comentario"]:
            o = (orig / f"{n}.html").read_text(encoding="utf-8").splitlines()
            m = (mine / f"{n}.html").read_text(encoding="utf-8").splitlines()
            extra = [l for l in m if l not in o]
            self.assertLessEqual(len(extra), 6, f"{n}: unexpected changes {extra}")
            self.assertTrue(all("EditBro" in l or "IDI" in l or "exacto" in l for l in extra), extra)


if __name__ == "__main__":
    unittest.main(verbosity=2)
