"""Tests für den Aufpasser und das Selbsthelfen bei Gemini, mit gemockten Antworten. Es wird nichts gestartet."""
import datetime, io, json, os, sys, unittest, urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import aufpasser, ersteller, video

JETZT = "2026-12-14T11:00:00Z"   # 12:00 Uhr in Berlin
GESTERN = "2026-12-13T11:00:00Z"


def lauf(event="schedule", status="completed", conclusion="success", wer="github-actions[bot]", zeit=JETZT):
    return {"event": event, "status": status, "conclusion": conclusion, "created_at": zeit, "name": "Lauf",
            "html_url": "https://example.invalid/lauf", "triggering_actor": {"login": wer}}


class FalschesGitHub:
    def __init__(self, laeufe=(), posten=(), artefakte=(), commits=(), issues=()):
        self.daten = {"laeufe": list(laeufe), "posten": list(posten), "artefakte": list(artefakte),
                      "commits": list(commits), "issues": list(issues)}
        self.schreiben = []

    def __call__(self, pfad, *args):
        if args:
            self.schreiben.append((pfad, args))
            return {}
        if "taeglich.yml/runs" in pfad:
            return {"workflow_runs": self.daten["laeufe"]}
        if "posten.yml/runs" in pfad:
            return {"workflow_runs": self.daten["posten"]}
        if "artifacts" in pfad:
            return {"artifacts": self.daten["artefakte"]}
        if "commits" in pfad:
            return self.daten["commits"]
        if "issues" in pfad:
            return self.daten["issues"]
        raise AssertionError(pfad)


class AufpasserTest(unittest.TestCase):
    def setUp(self):
        heute = datetime.date(2026, 12, 14)
        for ziel, wert in [("heute", lambda: heute)]:
            p = mock.patch.object(aufpasser, ziel, wert); p.start(); self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "beispiel/kinderkanal", "GITHUB_REPOSITORY_OWNER": "beispiel"})
        p.start(); self.addCleanup(p.stop)

    def mit(self, gh):
        p = mock.patch.object(aufpasser, "api", gh); p.start(); self.addCleanup(p.stop)
        return gh

    def test_nachholen_startet_wenn_morgens_nichts_fertig(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(conclusion="failure")]))
        aufpasser.nachholen()
        self.assertEqual(len(gh.schreiben), 1)
        self.assertIn("dispatches", gh.schreiben[0][0])
        self.assertIn("inputs[nur_test]=false", gh.schreiben[0][1])

    def test_nachholen_nicht_wenn_video_fertig(self):
        gh = self.mit(FalschesGitHub(artefakte=[{"expired": False, "created_at": JETZT}]))
        aufpasser.nachholen()
        self.assertEqual(gh.schreiben, [])

    def test_nachholen_altes_video_zaehlt_nicht(self):
        gh = self.mit(FalschesGitHub(artefakte=[{"expired": False, "created_at": GESTERN}]))
        aufpasser.nachholen()
        self.assertEqual(len(gh.schreiben), 1)

    def test_nachholen_nur_einmal_am_tag(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(conclusion="failure"),
                                             lauf(event="workflow_dispatch", conclusion="failure")]))
        aufpasser.nachholen()
        self.assertEqual(gh.schreiben, [])

    def test_nachholen_nicht_waehrend_lauf(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(status="in_progress", conclusion=None)]))
        aufpasser.nachholen()
        self.assertEqual(gh.schreiben, [])

    def test_kein_zweiter_lauf_neben_lauf_von_hand(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(event="workflow_dispatch", wer="Andreew24", status="in_progress")]))
        aufpasser.nachholen()
        self.assertEqual(gh.schreiben, [])

    def test_fertiger_lauf_von_hand_blockiert_nicht(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(event="workflow_dispatch", wer="Andreew24", conclusion="failure")]))
        aufpasser.nachholen()
        self.assertEqual(len(gh.schreiben), 1)

    def test_bericht_alles_gut_schliesst_meldung(self):
        gh = self.mit(FalschesGitHub(commits=[{"sha": "1"}],
                                     issues=[{"number": 7, "title": aufpasser.TITEL}]))
        aufpasser.bericht()
        self.assertEqual([p for p, _ in gh.schreiben],
                         ["repos/beispiel/kinderkanal/issues/7/comments", "repos/beispiel/kinderkanal/issues/7"])

    def test_bericht_problem_oeffnet_meldung(self):
        gh = self.mit(FalschesGitHub(laeufe=[lauf(conclusion="failure")], posten=[lauf()]))
        aufpasser.bericht()
        self.assertEqual(len(gh.schreiben), 1)
        pfad, args = gh.schreiben[0]
        self.assertEqual(pfad, "repos/beispiel/kinderkanal/issues")
        body = next(a for a in args if a.startswith("body="))
        self.assertIn("kein Video freigegeben", body)
        self.assertIn("Fehlgeschlagen", body)
        self.assertIn("@beispiel", body)

    def test_bericht_problem_kommentiert_offene_meldung(self):
        gh = self.mit(FalschesGitHub(artefakte=[{"expired": False, "created_at": JETZT}],
                                     issues=[{"number": 7, "title": aufpasser.TITEL}]))
        aufpasser.bericht()
        self.assertEqual(gh.schreiben[0][0], "repos/beispiel/kinderkanal/issues/7/comments")
        self.assertIn("nicht gepostet", gh.schreiben[0][1][1])


def http_fehler(code, quota_id=None, retry=None):
    details = []
    if quota_id:
        details.append({"@type": "type.googleapis.com/google.rpc.QuotaFailure", "violations": [{"quotaId": quota_id}]})
    if retry:
        details.append({"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": retry})
    body = json.dumps({"error": {"code": code, "details": details}}).encode()
    return urllib.error.HTTPError("https://x", code, "fehler", {}, io.BytesIO(body))


ANTWORT = {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]}


class GeminiTest(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(os.environ, {"GEMINI_API_KEY": "k", "GEMINI_MODEL": "gemini-flash-latest"}),
                  mock.patch.object(video, "flash_modelle", lambda: ()),
                  mock.patch.object(video.time, "sleep")):
            self.schlaf = p.start(); self.addCleanup(p.stop)

    def antworten(self, *folge):
        urls = []
        def post(url, daten, kopf):
            urls.append(url)
            x = folge[len(urls) - 1]
            if isinstance(x, Exception):
                raise x
            return x
        p = mock.patch.object(video, "post", post); p.start(); self.addCleanup(p.stop)
        return urls

    def test_tageskontingent_weicht_sofort_aus(self):
        urls = self.antworten(http_fehler(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier"), ANTWORT)
        self.assertEqual(video.gemini("x"), {"ok": True})
        self.assertIn("gemini-flash-lite-latest", urls[1])

    def test_minutenlimit_wartet_laut_gemini(self):
        urls = self.antworten(http_fehler(429, "GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "45s"), ANTWORT)
        self.assertEqual(video.gemini("x"), {"ok": True})
        self.assertIn("gemini-flash-latest", urls[1])
        self.schlaf.assert_called_with(45.0)

    def test_ueberlastung_weicht_nach_drei_versuchen_aus(self):
        urls = self.antworten(http_fehler(503), http_fehler(503), http_fehler(503), ANTWORT)
        self.assertEqual(video.gemini("x"), {"ok": True})
        self.assertIn("gemini-flash-lite-latest", urls[3])

    def test_falscher_schluessel_bricht_ab(self):
        urls = self.antworten(http_fehler(403))
        with self.assertRaises(SystemExit):
            video.gemini("x")
        self.assertEqual(len(urls), 1)

    @mock.patch.object(video, "flash_modelle", lambda: ("gemini-9-flash-lite", "gemini-9-flash"))
    def test_naechstes_modell_wenn_ersatz_ueberlastet(self):
        tag = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
        urls = self.antworten(http_fehler(429, tag), http_fehler(503), http_fehler(503), http_fehler(503),
                              http_fehler(404), ANTWORT)
        self.assertEqual(video.gemini("x"), {"ok": True})
        self.assertIn("gemini-9-flash", urls[5])

    @mock.patch.object(video, "flash_modelle", lambda: ("gemini-9-flash-lite",))
    def test_ueberlastet_ist_nicht_kontingent_leer(self):
        tag = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
        self.antworten(http_fehler(429, tag), *[http_fehler(503)] * 9)
        with self.assertRaises(SystemExit) as e:
            video.gemini("x")
        self.assertIn("nicht erreichbar", str(e.exception))

    @mock.patch.object(video, "flash_modelle", lambda: ())
    def test_ersatzmodell_auch_leer_bricht_ab(self):
        tag = "GenerateRequestsPerDayPerProjectPerModel-FreeTier"
        urls = self.antworten(http_fehler(429, tag), http_fehler(429, tag))
        with self.assertRaises(SystemExit):
            video.gemini("x")
        self.assertEqual(len(urls), 2)

    def test_sprache_tageskontingent_nimmt_sofort_ersatzstimme(self):
        urls = self.antworten(http_fehler(429, "GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
        with mock.patch.object(video, "sprechen_ersatz", return_value="ersatz") as ersatz:
            self.assertEqual(video.sprechen(["Hallo"], 0), "ersatz")
        ersatz.assert_called_once_with(["Hallo"], 0)
        self.assertEqual(len(urls), 1)


if __name__ == "__main__":
    unittest.main()


class StimmeTest(unittest.TestCase):
    """Ein Video hat immer durchgehend eine Stimme."""
    szenen = [{"text": f"Satz {i}."} for i in range(40)]

    def test_standard_ist_microsoft_fuer_alle_abschnitte(self):
        with mock.patch.object(video, "STIMME", "microsoft"), \
             mock.patch.object(video, "sprechen") as gemini, \
             mock.patch.object(video, "sprechen_ersatz", return_value="microsoft") as ms:
            self.assertEqual(video.vertonen(self.szenen), "microsoft")
        gemini.assert_not_called()
        self.assertEqual([c.args[1] for c in ms.call_args_list], [0, 15, 30])

    def test_gemini_faellt_mittendrin_aus_dann_ganzes_video_neu(self):
        def gemini(saetze, start, ersatz=None):
            if start == 15:
                ersatz(saetze, start)
        with mock.patch.object(video, "STIMME", "gemini"), \
             mock.patch.object(video, "sprechen", side_effect=gemini), \
             mock.patch.object(video, "sprechen_ersatz", return_value="microsoft") as ms:
            self.assertEqual(video.vertonen(self.szenen), "microsoft")
        self.assertEqual([c.args[1] for c in ms.call_args_list], [0, 15, 30])

    def test_gemini_ganz_durch(self):
        with mock.patch.object(video, "STIMME", "gemini"), \
             mock.patch.object(video, "sprechen") as gemini, \
             mock.patch.object(video, "sprechen_ersatz", return_value="microsoft") as ms:
            self.assertEqual(video.vertonen(self.szenen), "gemini")
        self.assertEqual(gemini.call_count, 3)
        ms.assert_not_called()


class ErstellerStimmeTest(unittest.TestCase):
    """Auch beim Nachbessern bleibt es bei einer Stimme."""
    def test_nachbessern_mit_microsoft_nur_die_szenen(self):
        s = {"stimme": "microsoft", "szenen": [{"text": f"Satz {i}."} for i in range(5)]}
        with mock.patch.object(video, "sprechen_ersatz", return_value="microsoft") as ms, \
             mock.patch.object(video, "sprechen") as gemini, mock.patch.object(video, "stimme_merken"), \
             mock.patch.object(ersteller.os, "replace"), mock.patch.dict(video.GEHOERT, {1000: [], 1001: []}):
            ersteller.neu_sprechen(s, [1, 3])
        ms.assert_called_once_with(["Satz 1.", "Satz 3."], 1000)
        gemini.assert_not_called()

    def test_nachbessern_mit_gemini_vertont_alles_neu(self):
        s = {"stimme": "gemini", "szenen": [{"text": f"Satz {i}."} for i in range(5)]}
        with mock.patch.object(video, "vertonen", return_value="microsoft") as alles:
            ersteller.neu_sprechen(s, [1])
        alles.assert_called_once()
        self.assertEqual(s["stimme"], "microsoft")


class ZeitenTest(unittest.TestCase):
    def test_ueberhoerter_ausruf_liegt_zwischen_den_nachbarn(self):
        import types
        w = lambda x, a, b: types.SimpleNamespace(word=x, start=a, end=b)
        z = video.zeiten(["Benni schwimmt.", "Platsch!", "Der Ast fällt."],
                         [w("Benni", 0, 0.5), w("schwimmt", 0.5, 1), w("Der", 2, 2.2), w("Ast", 2.2, 2.5), w("fällt", 2.5, 3)])
        self.assertEqual(z, [(0, 1), (1.0, 2.0), (2, 3)])


class ZahlenTest(unittest.TestCase):
    def test_ziffern_der_spracherkennung_passen_zu_zahlwoertern(self):
        self.assertEqual(video.norm("1, 2, 3, 4, 5 Blumen!"), video.norm("Eins, zwei, drei, vier, fünf Blumen!"))
        self.assertEqual(video.norm("2026"), "2026")


class BenniRedeTest(unittest.TestCase):
    def test_nur_woertliche_rede_oeffnet_den_mund(self):
        f = video.benni_rede
        self.assertEqual(f({"text": "Benni ruft: „Tschüss Sterne!“", "benni_sagt": ""}), "Tschüss Sterne!")
        self.assertEqual(f({"text": "Benni fragt sich, ob der Baum hoch genug ist.", "benni_sagt": "Ist er hoch?"}), "")
        self.assertEqual(f({"text": "„Hallo!“, ruft der Hase.", "benni_sagt": ""}), "")
        self.assertEqual(f({"text": "Hallo Kinder!", "benni_sagt": "Hallo Kinder!"}), "Hallo Kinder!")

    def test_einfache_anfuehrungszeichen(self):
        self.assertEqual(video.benni_rede({"text": "'Hallo Ente!', ruft Benni und winkt.", "benni_sagt": "Hallo Ente!"}),
                         "Hallo Ente!")
        self.assertEqual(video.benni_rede({"text": "'Kommst du mit?', fragt er die Ente.", "benni_sagt": ""}),
                         "Kommst du mit?")
        self.assertEqual(video.benni_rede({"text": "Benni ruft: «Wie toll!»", "benni_sagt": ""}), "Wie toll!")

    def test_rede_nach_doppelpunkt(self):
        self.assertEqual(video.benni_rede({"text": "Benni schwimmt im Kreis: Wo ist der Stein?",
                                           "benni_sagt": "Wo ist der Stein?"}), "Wo ist der Stein?")
