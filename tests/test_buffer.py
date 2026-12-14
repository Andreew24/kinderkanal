"""Tests für den Buffer-Upload mit gemockten Antworten. Es wird nichts veröffentlicht."""
import io, json, os, sys, unittest, urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import video

GESCHICHTE = {"thema": "Wie der Biber baut", "titel": "Benni baut einen Damm <neu>", "szenen": []}
UMGEBUNG = {"BUFFER_API_KEY": "test-schluessel", "GITHUB_REPOSITORY": "beispiel/kinderkanal"}


class FalscheBuffer:
    """Ahmt api.buffer.com nach und merkt sich alle Anfragen."""

    def __init__(self, kanaele, post_fehler=()):
        self.kanaele, self.post_fehler, self.anfragen = kanaele, set(post_fehler), []

    def __call__(self, url, daten, kopf):
        assert url == "https://api.buffer.com"
        assert kopf == {"Authorization": "Bearer test-schluessel"}
        self.anfragen.append(daten)
        q = daten["query"]
        if "organizations" in q:
            return {"data": {"account": {"organizations": [{"id": "org1"}]}}}
        if "channels" in q:
            return {"data": {"channels": self.kanaele}}
        if "createPost" in q:
            dienst = next(iter(daten["variables"]["i"]["metadata"]))
            if dienst in self.post_fehler:
                return {"data": {"createPost": {"__typename": "InvalidInputError", "message": "kaputt"}}}
            return {"data": {"createPost": {"__typename": "PostActionSuccess", "post": {"id": "p1"}}}}
        raise AssertionError(q)

    def posts(self):
        return [a["variables"]["i"] for a in self.anfragen if "createPost" in a["query"]]


BEIDE = [{"id": "yt1", "service": "youtube", "isDisconnected": False, "isLocked": False},
         {"id": "tt1", "service": "tiktok", "isDisconnected": False, "isLocked": False},
         {"id": "fb1", "service": "facebook", "isDisconnected": False, "isLocked": False}]


@mock.patch.dict(os.environ, UMGEBUNG)
@mock.patch("video.subprocess.run")
class Hochladen(unittest.TestCase):
    def lauf(self, kanaele, post_fehler=()):
        buffer = FalscheBuffer(kanaele, post_fehler)
        with mock.patch("video.post", buffer):
            ergebnis = video.hochladen(GESCHICHTE)
        return buffer, ergebnis

    def test_youtube_lang_quer_und_short_hochkant(self, run):
        buffer, ergebnis = self.lauf(BEIDE)
        self.assertTrue(ergebnis)
        yt = [p for p in buffer.posts() if "youtube" in p["metadata"]]
        self.assertEqual(len(yt), 2)
        lang, kurz = yt
        basis = "https://github.com/beispiel/kinderkanal/releases/download/"
        self.assertTrue(lang["assets"][0]["video"]["url"].startswith(basis))
        self.assertTrue(lang["assets"][0]["video"]["url"].endswith("/video.mp4"))
        self.assertTrue(kurz["assets"][0]["video"]["url"].endswith("/short.mp4"))
        self.assertEqual(lang["metadata"]["youtube"]["type"], "regularVideo")
        self.assertEqual(kurz["metadata"]["youtube"]["type"], "short")
        self.assertTrue(kurz["metadata"]["youtube"]["title"].endswith("#Shorts"))
        for p in yt:
            self.assertEqual(p["channelId"], "yt1")
            self.assertEqual(p["schedulingType"], "automatic")
            self.assertEqual(p["mode"], "shareNow")

    def test_kinder_kennzeichnung(self, run):
        buffer, _ = self.lauf(BEIDE)
        for p in buffer.posts():
            meta = p["metadata"]
            if "youtube" in meta:
                y = meta["youtube"]
                self.assertIs(y["madeForKids"], True)
                self.assertEqual(y["categoryId"], "27")  # Bildung
                self.assertIs(y["isAiGenerated"], True)
                self.assertNotIn("<", y["title"])
                self.assertLessEqual(len(y["title"]), 100)
            else:
                self.assertIs(meta["tiktok"]["isAiGenerated"], True)

    def test_tiktok_bekommt_beide_videos(self, run):
        buffer, _ = self.lauf(BEIDE)
        tt = [p for p in buffer.posts() if "tiktok" in p["metadata"]]
        self.assertEqual([p["channelId"] for p in tt], ["tt1", "tt1"])
        self.assertEqual([p["assets"][0]["video"]["url"].rsplit("/", 1)[1] for p in tt], ["video.mp4", "short.mp4"])
        self.assertEqual(len(buffer.posts()), 4)  # Facebook wird ignoriert

    def test_release_erst_nach_kanalpruefung(self, run):
        with self.assertRaises(SystemExit):
            self.lauf([{"id": "fb1", "service": "facebook", "isDisconnected": False, "isLocked": False}])
        run.assert_not_called()

    def test_getrennter_kanal_wird_uebersprungen(self, run):
        kanaele = [{"id": "yt1", "service": "youtube", "isDisconnected": True, "isLocked": False},
                   {"id": "tt1", "service": "tiktok", "isDisconnected": False, "isLocked": False}]
        buffer, _ = self.lauf(kanaele)
        self.assertEqual([next(iter(p["metadata"])) for p in buffer.posts()], ["tiktok", "tiktok"])

    def test_teilweiser_fehler_bricht_nicht_ab(self, run):
        buffer, ergebnis = self.lauf(BEIDE, post_fehler={"tiktok"})
        self.assertTrue(ergebnis)

    def test_alle_fehlgeschlagen_bricht_ab(self, run):
        with self.assertRaises(SystemExit):
            self.lauf(BEIDE, post_fehler={"youtube", "tiktok"})

    def test_graphql_fehler(self, run):
        with mock.patch("video.post", return_value={"errors": [{"message": "UNAUTHORIZED"}]}):
            with self.assertRaises(SystemExit) as e:
                video.hochladen(GESCHICHTE)
        self.assertIn("UNAUTHORIZED", str(e.exception))
        run.assert_not_called()

    def test_http_401(self, run):
        fehler = urllib.error.HTTPError("https://api.buffer.com", 401, "Unauthorized", {}, io.BytesIO(b"{}"))
        with mock.patch("video.post", side_effect=fehler):
            with self.assertRaises(SystemExit) as e:
                video.hochladen(GESCHICHTE)
        self.assertIn("ungültig", str(e.exception))
        self.assertNotIn("test-schluessel", str(e.exception))


class OhneSchluessel(unittest.TestCase):
    def test_fehlender_schluessel_wird_uebersprungen(self):
        umgebung = {k: v for k, v in os.environ.items() if k != "BUFFER_API_KEY"}
        with mock.patch.dict(os.environ, umgebung, clear=True), \
                mock.patch("video.post") as post, mock.patch("video.subprocess.run") as run:
            self.assertFalse(video.hochladen(GESCHICHTE))
        post.assert_not_called()
        run.assert_not_called()

    def test_leerer_schluessel_wird_uebersprungen(self):
        with mock.patch.dict(os.environ, {"BUFFER_API_KEY": ""}), \
                mock.patch("video.post") as post, mock.patch("video.subprocess.run") as run:
            self.assertFalse(video.hochladen(GESCHICHTE))
        post.assert_not_called()
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
