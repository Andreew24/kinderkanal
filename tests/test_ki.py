"""Tests für den Wechsel zu weiteren kostenlosen KI-Anbietern (ki.py), mit gemockten Antworten. Nichts geht ins Netz."""
import io, json, os, sys, tempfile, unittest, urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
import ersteller, ki, video

TAG = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
OHNE_SCHLUESSEL = {k: "" for k in ("MISTRAL_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
                                   "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID", "KI_REIHENFOLGE")}


def fehler(code, text=""):
    return urllib.error.HTTPError("https://x", code, "fehler", {}, io.BytesIO(text.encode()))


def gemini_leer():
    body = json.dumps({"error": {"details": [{"violations": [{"quotaId": TAG}]}]}}).encode()
    return urllib.error.HTTPError("https://x", 429, "fehler", {}, io.BytesIO(body))


def antwort(inhalt):
    a = mock.MagicMock()
    a.__enter__.return_value = io.BytesIO(json.dumps({"choices": [{"message": {"content": inhalt}}]}).encode())
    return a


class Grundlage(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(os.environ, {**OHNE_SCHLUESSEL, "GEMINI_API_KEY": "k",
                                               "GEMINI_MODEL": "gemini-flash-latest"}),
                  mock.patch.object(video, "flash_modelle", lambda: ()),
                  mock.patch.object(video.time, "sleep"), mock.patch.object(ki.time, "sleep"),
                  mock.patch.object(video, "GEMINI_LEER", False), mock.patch.object(ki, "LEER", set())):
            p.start(); self.addCleanup(p.stop)
        self.anfragen = []

    def anbieter(self, *folge):
        def urlopen(r, timeout=None):
            self.anfragen.append((r.full_url, json.loads(r.data)))
            x = folge[len(self.anfragen) - 1]
            if isinstance(x, Exception):
                raise x
            return x
        p = mock.patch.object(ki.urllib.request, "urlopen", urlopen); p.start(); self.addCleanup(p.stop)


class KiTest(Grundlage):
    def test_ohne_schluessel_kein_ersatz(self):
        self.assertIsNone(ki.frage("x"))

    def test_gemini_leer_dann_mistral_und_danach_gleich_mistral(self):
        os.environ["MISTRAL_API_KEY"] = "m"
        gemini_urls = []
        def post(url, daten, kopf):
            gemini_urls.append(url)
            raise gemini_leer()
        self.anbieter(antwort('{"ok": 1}'), antwort('```json\n{"ok": 2}\n```'))
        with mock.patch.object(video, "post", post):
            self.assertEqual(video.gemini("x"), {"ok": 1})
            self.assertEqual(video.gemini("y"), {"ok": 2})
        self.assertEqual(len(gemini_urls), 2)  # beim zweiten Mal Gemini gar nicht mehr gefragt
        self.assertIn("mistral.ai", self.anfragen[0][0])

    def test_alles_leer_meldet_tageskontingent(self):
        with mock.patch.object(video, "post", side_effect=lambda *a: (_ for _ in ()).throw(gemini_leer())):
            with self.assertRaises(SystemExit) as e:
                video.gemini("x")
        self.assertIn("Tageskontingent aufgebraucht", str(e.exception))

    def test_tageslimit_naechster_anbieter(self):
        os.environ.update(MISTRAL_API_KEY="m", GROQ_API_KEY="g")
        self.anbieter(fehler(429, "Rate limit reached on tokens per day (TPD)"), antwort('{"ok": true}'))
        self.assertEqual(ki.frage("x"), {"ok": True})
        self.assertIn("groq.com", self.anfragen[1][0])
        self.assertIn("mistral", ki.LEER)

    def test_minutenlimit_wartet_und_bleibt(self):
        os.environ.update(MISTRAL_API_KEY="m")
        self.anbieter(fehler(429, "Requests rate limit exceeded"), antwort('{"ok": true}'))
        self.assertEqual(ki.frage("x"), {"ok": True})
        self.assertNotIn("mistral", ki.LEER)

    def test_ohne_json_schalter_nochmal(self):
        os.environ.update(OPENROUTER_API_KEY="o")
        self.anbieter(fehler(400, "response_format not supported"), antwort('<think>hm</think>{"ok": true}'))
        self.assertEqual(ki.frage("x"), {"ok": True})
        self.assertIn("response_format", self.anfragen[0][1])
        self.assertNotIn("response_format", self.anfragen[1][1])

    def test_cloudflare_braucht_konto(self):
        os.environ.update(CLOUDFLARE_API_TOKEN="c")
        self.assertEqual(ki.reihenfolge(), [])
        os.environ.update(CLOUDFLARE_ACCOUNT_ID="123")
        self.assertEqual(ki.reihenfolge(), ["cloudflare"])

    def test_zu_viele_bilder_werden_zusammengelegt(self):
        os.environ.update(GROQ_API_KEY="g")
        puffer = io.BytesIO()
        Image.new("RGB", (384, 216), "red").save(puffer, "JPEG")
        self.anbieter(antwort('{"ok": true}'))
        ki.frage("x", [puffer.getvalue()] * 45)
        bilder = [t for t in self.anfragen[0][1]["messages"][1]["content"] if t["type"] == "image_url"]
        self.assertEqual(len(bilder), 3)


class StimmeTest(Grundlage):
    def setUp(self):
        super().setUp()
        alt = os.getcwd()
        ordner = tempfile.mkdtemp()
        os.chdir(ordner)
        self.addCleanup(os.chdir, alt)

    def test_ersatzstimme_bleibt_fuer_das_ganze_video(self):
        video.stimme_merken("microsoft")
        with mock.patch.object(video, "STIMME", "gemini"), mock.patch.object(video, "post") as post, \
                mock.patch.object(video, "sprechen_ersatz", return_value="microsoft") as ersatz:
            self.assertEqual(video.abschnitt_sprechen(["Hallo"], 0), "microsoft")
        post.assert_not_called()
        ersatz.assert_called_once()

    def test_edge_kaputt_dann_piper(self):
        with mock.patch.dict(sys.modules, {"edge_tts": mock.MagicMock()}), \
                mock.patch("asyncio.run", side_effect=RuntimeError("weg")), \
                mock.patch.object(ki, "piper") as piper, mock.patch.object(video, "schneiden"):
            self.assertEqual(video.sprechen_ersatz(["Hallo"], 0), "piper")
        piper.assert_called_once()
        self.assertEqual(video.stimme(), "piper")

    def test_microsoft_faellt_mittendrin_aus_dann_alles_mit_piper(self):
        szenen = [{"text": f"Satz {i}"} for i in range(30)]
        with mock.patch.object(video, "STIMME", "microsoft"), \
                mock.patch.object(video, "sprechen_ersatz", side_effect=["microsoft", "piper", "piper", "piper"]) as ms:
            self.assertEqual(video.vertonen(szenen), "piper")
        self.assertEqual([c.args[1] for c in ms.call_args_list], [0, 15, 0, 15])

    def test_nachbessern_mit_anderer_stimme_vertont_alles_neu(self):
        video.stimme_merken("gemini")
        s = {"szenen": [{"text": f"Satz {i}"} for i in range(20)]}
        with mock.patch.object(video, "abschnitt_sprechen", return_value="microsoft"), \
                mock.patch.object(video, "vertonen", return_value="microsoft") as alles:
            ersteller.neu_sprechen(s, [3])
        alles.assert_called_once()

if __name__ == "__main__":
    unittest.main()
