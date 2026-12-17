"""Selection tests: the six spec examples + negation, unsupported logos, Hindi/Hinglish, hypotheticals."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import sv_semantic as sem  # noqa: E402
from select_animations import schedule  # noqa: E402


def pick(text, duration=14.0):
    words = sem.words_from_text(text)
    sents = sem.segment_sentences(words)
    acc, rej = schedule(sem.analyze(sents), duration, [], 3, 1.0, 0.45)
    return acc, rej


class SpecExamples(unittest.TestCase):
    def test1_numero(self):
        acc, _ = pick("Our sales grew by 45%.")
        self.assertEqual([a["animation"] for a in acc], ["numero"])
        self.assertEqual(acc[0]["params"]["numero"], "45%")
        self.assertEqual(acc[0]["params"]["linea1"], "Our sales")
        self.assertEqual(acc[0]["params"]["linea2"], "grew")

    def test2_perfil(self):
        acc, _ = pick("We reached 100 thousand followers.")
        self.assertEqual([a["animation"] for a in acc], ["perfil"])
        p = acc[0]["params"]
        self.assertEqual(p["seguidores"], "100")
        self.assertEqual(p["exacto"], "1")
        self.assertIn("followers", p["frase3"])

    def test3_orbita(self):
        acc, _ = pick("AI helps with writing, research, design, editing, and automation.")
        self.assertEqual([a["animation"] for a in acc], ["orbita"])
        p = acc[0]["params"]
        self.assertEqual(p["frases"], "Writing|Research|Design|Editing|Automation")
        self.assertEqual(p["titulo"], "AI helps with")
        self.assertEqual(p["centro"], "🤖")
        self.assertEqual(len(p["emojis"].split("|")), 5)

    def test4_ranking(self):
        acc, _ = pick("I use ChatGPT, Claude, and Gemini.")
        self.assertEqual([a["animation"] for a in acc], ["ranking"])
        self.assertEqual(acc[0]["params"]["logos"], "chatgpt|claude|gemini")
        self.assertEqual(acc[0]["params"]["titulo"], "My AI Tools")

    def test5_comentario(self):
        acc, _ = pick("Tell me your favorite tool in the comments.")
        self.assertEqual([a["animation"] for a in acc], ["comentario"])
        self.assertEqual(acc[0]["params"]["texto"], "Your favorite tool?")

    def test6_plain_talking_head(self):
        acc, _ = pick("Hi guys, today I want to talk about my morning routine. I wake up, drink some water and go for a walk. "
                      "It keeps my mind calm and I feel ready for the day.", duration=20)
        self.assertEqual(acc, [])


class FactSafety(unittest.TestCase):
    def test_negated_followers(self):
        acc, rej = pick("I don't have 100 followers.")
        self.assertEqual(acc, [])

    def test_negated_followers_large(self):
        acc, rej = pick("I don't have 100 thousand followers yet.")
        self.assertEqual(acc, [])
        self.assertTrue(any("negated" in r["why"] for r in rej))

    def test_negated_favorite(self):
        acc, _ = pick("ChatGPT is not my favorite tool.")
        self.assertEqual(acc, [])

    def test_negated_growth(self):
        acc, _ = pick("Our sales didn't grow 45% this year.")
        self.assertEqual(acc, [])

    def test_negated_tool_excluded(self):
        acc, _ = pick("I use Claude and Gemini, not ChatGPT.")
        self.assertEqual(acc[0]["params"]["logos"], "claude|gemini")

    def test_unsupported_logo_not_invented(self):
        acc, rej = pick("I use ChatGPT, Midjourney and Claude.")
        self.assertEqual(acc[0]["params"]["logos"], "chatgpt|claude")
        acc, rej = pick("I use Midjourney and Grok every day.")
        self.assertEqual(acc, [])

    def test_hypothetical(self):
        acc, _ = pick("If we grow 50% next year, that would be amazing.")
        self.assertEqual(acc, [])

    def test_years_and_durations_are_not_stats(self):
        acc, _ = pick("In 2024 I spent 30 days in Goa with my family.")
        self.assertEqual(acc, [])

    def test_explicit_ranking_order(self):
        acc, _ = pick("Number one is Claude, number two is ChatGPT and number three is Gemini.")
        self.assertEqual(acc[0]["params"]["logos"], "claude|chatgpt|gemini")

    def test_followers_not_representable(self):
        acc, rej = pick("We just crossed 2 million followers.")
        self.assertFalse(any(a["animation"] == "perfil" for a in acc))

    def test_too_wide_number(self):
        acc, rej = pick("Our conversion rate went up by 100%.")
        self.assertFalse(any(a["animation"] == "numero" for a in acc))
        self.assertTrue(any("too wide" in r["why"] for r in rej))

    def test_dont_forget_to_comment_is_positive(self):
        acc, _ = pick("Don't forget to comment your favourite tool below.")
        self.assertEqual([a["animation"] for a in acc], ["comentario"])


class HindiHinglish(unittest.TestCase):
    def test_hinglish_numero_sov(self):
        acc, _ = pick("Is saal hamari sales 40 percent badh gayi.")
        p = acc[0]["params"]
        self.assertEqual((acc[0]["animation"], p["numero"]), ("numero", "40%"))
        self.assertEqual(p["linea1"], "Is saal hamari sales")
        self.assertEqual(p["linea2"], "badh gayi")

    def test_hinglish_negation(self):
        acc, _ = pick("Mere 100 thousand followers nahi hai abhi.")
        self.assertEqual(acc, [])

    def test_hinglish_lakh_followers(self):
        acc, _ = pick("Mere 1 lakh followers ho gaye.")
        self.assertEqual(acc[0]["animation"], "perfil")
        self.assertEqual(acc[0]["params"]["seguidores"], "100")

    def test_hinglish_comment(self):
        acc, _ = pick("Comments mein batao tumhara favourite AI tool kaunsa hai.")
        self.assertEqual(acc[0]["animation"], "comentario")
        self.assertEqual(acc[0]["params"]["texto"], "Tumhara favourite AI tool?")

    def test_hinglish_list(self):
        acc, _ = pick("AI ke fayde hain writing, editing, research, design, aur automation.")
        self.assertEqual(acc[0]["animation"], "orbita")
        self.assertEqual(acc[0]["params"]["frases"].split("|")[-1], "Automation")

    def test_devanagari_negation(self):
        acc, _ = pick("मेरे 100 thousand followers नहीं हैं।")
        self.assertEqual(acc, [])


class Timeline(unittest.TestCase):
    def test_no_overlap_and_real_times(self):
        text = ("Our sales grew by 45%. That was a big moment for the whole team and we celebrated it together. "
                "I use ChatGPT, Claude, and Gemini every single day for my work. They save me a lot of time on boring tasks. "
                "We reached 100 thousand followers last month. Honestly it still feels unreal to me when I think about it. "
                "Tell me your favorite tool in the comments.")
        words = sem.words_from_text(text)
        acc, _ = schedule(sem.analyze(sem.segment_sentences(words)), words[-1].e + 6, [], 5, 1.0, 0.6)
        self.assertGreaterEqual(len(acc), 3)
        for a, b in zip(acc, acc[1:]):
            self.assertLessEqual(a["fin"] + 1.0, b["inicio"] + 1e-6)
        starts = {round(w.s, 3) for w in words}
        for a in acc:  # every start is within 1.2 s of a real spoken word of its sentence
            self.assertTrue(any(abs(a["anchor"] - s) < 1e-6 for s in starts))
            self.assertLessEqual(abs(a["inicio"] - a["anchor"]), 1.6)

    def test_skip_when_no_room_at_end(self):
        text = "Tell me your favorite tool in the comments."
        words = sem.words_from_text(text)
        acc, rej = schedule(sem.analyze(sem.segment_sentences(words)), words[-1].e + 0.3, [], 3, 1.0, 0.45)
        self.assertEqual(acc, [])
        self.assertTrue(any("fit" in r["why"] for r in rej))


if __name__ == "__main__":
    unittest.main(verbosity=2)
