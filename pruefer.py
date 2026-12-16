"""Arbeiter 3: Pruefer. Unabhaengig vom Ersteller.

    python pruefer.py ORDNER

Im ORDNER liegen nur video.mp4, short.mp4 und texte.json (der gesprochene Text je Szene).
Der Pruefer kennt weder Figuren, Orte noch Bewegungen aus der Geschichte. Er hoert sich den Ton
selbst an (Spracherkennung), holt sich selbst Standbilder aus dem fertigen Video und laesst
Gemini vergleichen: Passt das Bild zum Satz? Bewegt Benni den Mund nur, wenn er selbst spricht?
Ergebnis: befund.json. Freigegeben wird, wenn jeder Satz zu hoeren ist und kein grober Bildfehler gefunden wurde
(Mund, kleine Bewegungen und Verzierungen sind nur Hinweise).
"""
import difflib, hashlib, io, json, os, re, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont
from video import gemini, norm, spracherkennung  # nur Werkzeuge, keine Daten des Erstellers

FILME = {"lang": "video.mp4", "kurz": "short.mp4"}
JE_AUFRUF = {"lang": 15, "kurz": 15}  # Szenen pro Gemini-Aufruf (Gratis-Grenze: wenige Aufrufe am Tag)
ERSATZMODELL = "gemini-flash-lite-latest"


def zeitplan(saetze, woerter):
    """Ordnet die gehoerten Woerter den Saetzen zu. Je Satz: (Woerter, Anteil verstanden)."""
    soll = "".join(norm(x) for x in saetze)
    satz_von = [i for i, x in enumerate(saetze) for _ in norm(x)]
    ist = "".join(norm(w.word) for w in woerter)
    wort_von = [w for w in woerter for _ in norm(w.word)]
    gefunden = [[] for _ in saetze]
    zeichen = [0] * len(saetze)
    for a, b, n in difflib.SequenceMatcher(None, soll, ist, autojunk=False).get_matching_blocks():
        if n >= 3:
            for k in range(n):
                zeichen[satz_von[a + k]] += 1
                if wort_von[b + k] not in gefunden[satz_von[a + k]]:
                    gefunden[satz_von[a + k]].append(wort_von[b + k])
    return [(g, z / max(1, len(norm(s)))) for g, z, s in zip(gefunden, zeichen, saetze)]


def standbild(datei, t):
    return Image.open(io.BytesIO(subprocess.check_output(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", datei, "-frames:v", "1", "-f", "image2pipe",
         "-vcodec", "png", "-"]))).convert("RGB")


def beschriften(bild, text):
    bild.thumbnail((768, 768))
    try:
        schrift = ImageFont.truetype("DejaVuSans.ttf", 18)
    except OSError:
        schrift = ImageFont.load_default(size=18)
    neu = Image.new("RGB", (bild.width, bild.height + 52), "black")
    neu.paste(bild, (0, 52))
    d = ImageDraw.Draw(neu)
    zeilen, zeile = [], ""
    for wort in text.split():
        if d.textlength(zeile + " " + wort, font=schrift) > bild.width - 12:
            zeilen.append(zeile)
            zeile = wort
        else:
            zeile = (zeile + " " + wort).strip()
    zeilen.append(zeile)
    for k, z in enumerate(zeilen[:2]):
        d.text((6, 4 + 23 * k), z, fill="white", font=schrift)
    puffer = io.BytesIO()
    neu.save(puffer, "JPEG", quality=85)
    return puffer.getvalue()


def gehoert_um(woerter, t):
    nah = [w.word.strip() for w in woerter if w.start - 0.35 <= t <= w.end + 0.35]
    return "«" + " ".join(nah) + "»" if nah else "(Stille, niemand spricht)"


def fragen(auftrag, bilder):
    """Gemini fragen; ist das Tageskontingent aufgebraucht, das kleinere Modell nehmen."""
    try:
        return gemini(auftrag, bilder)
    except SystemExit:
        os.environ["GEMINI_MODEL"] = ERSATZMODELL
        print(f"::warning::Pruefer weicht auf {ERSATZMODELL} aus", flush=True)
        return gemini(auftrag, bilder)


def film_pruefen(film, liste):
    datei = FILME[film]
    saetze = [x["text"] for x in liste]
    woerter = spracherkennung()(datei)
    plan = zeitplan(saetze, woerter)
    ende = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", datei]))
    maengel, sichtbar = [], []
    for k, ((ws, anteil), x) in enumerate(zip(plan, liste)):
        print(f"TON {film} {k + 1}: {anteil:.0%} | {x['text']}", flush=True)
        if anteil < 0.7 or not ws:
            maengel.append({"nr": x["nr"], "film": film, "art": "ton", "satz": x["text"],
                            "problem": "Der Satz ist im Video nicht deutlich zu hören."})
        if ws:
            sichtbar.append(k)
    # Zeitfenster je Szene aus dem eigenen Hoeren
    beginn = {k: min(w.start for w in plan[k][0]) for k in sichtbar}
    schluss = {k: max(w.end for w in plan[k][0]) for k in sichtbar}
    for gruppe in [sichtbar[a:a + JE_AUFRUF[film]] for a in range(0, len(sichtbar), JE_AUFRUF[film])]:
        bilder = []
        for k in gruppe:
            naechster = min([beginn[j] for j in sichtbar if j > k] or [ende])
            dauer = schluss[k] - beginn[k]
            zeiten = [beginn[k] + 0.25 * dauer, beginn[k] + 0.6 * dauer,
                      min(max(beginn[k] + 0.7 * dauer, schluss[k] - 0.6), naechster - 1.0)]  # Satzende, sicher vor Blende und naechster Szene
            zeiten = [max(beginn[k], min(z, naechster - 1.0)) for z in zeiten]  # Spracherkennung ist ungenau: nie in die Folgeszene
            for n, t in enumerate(zeiten):
                t = min(t, ende - 0.05)
                bilder.append(beschriften(standbild(datei, t),
                                          f"Szene {k + 1}, Bild {n + 1}/3. Man hört gerade: {gehoert_um(woerter, t)}"))
        text = {k + 1: liste[k]["text"] for k in gruppe}
        print(f"Pruefer: {film}, Szenen {gruppe[0] + 1}-{gruppe[-1] + 1}, {len(bilder)} Bilder", flush=True)
        antwort = fragen(
            "Du bist ein unabhängiger, strenger Prüfer für ein Lernvideo für Kinder von 3 bis 6 Jahren. Die Kinder "
            "können nicht lesen, sie hören nur zu und schauen. Du siehst Standbilder aus dem FERTIGEN Video: je Szene "
            "drei Bilder in zeitlicher Reihenfolge. Über jedem Bild steht die Szene und welche Worte man in genau "
            "diesem Moment hört. Hier ist der gesprochene Satz jeder Szene:\n"
            f"{json.dumps(text, ensure_ascii=False)}\n"
            "Prüfe jede Szene einzeln:\n"
            "1. Alles, was der Satz sagt, ist spätestens im dritten Bild der Szene zu sehen: wer, wie viele, wo, "
            "worauf, welche Farbe und vor allem die Handlung. Beispiel: Sagt der Satz, dass die Ente taucht, muss die "
            "Ente im dritten Bild wirklich unter Wasser sein. Sagt er, dass jemand auf einem Stein sitzt, sitzt er "
            "sichtbar auf einem Stein.\n"
            "2. Nichts im Bild widerspricht dem Satz (falsches Tier, falscher Ort, falsche Anzahl).\n"
            "Wichtig: Die Schrift oben im Bild ist nur ein Untertitel, beachte sie nicht. Herzen, Sterne, Noten, Funkeln "
            "und Tropfen sind erlaubte Verzierungen.\n"
            "3. Benni ist der braune Biber. Er hat IMMER zwei weiße Biberzähne, die man auch bei geschlossenem Mund "
            "sieht; das ist kein offener Mund. Offen ist der Mund nur, wenn um die Zähne eine rosa oder dunkle "
            "Mundöffnung zu sehen ist. Sein Mund darf nur offen sein, während man Bennis EIGENE Worte hört "
            "(wörtliche Rede von Benni). Erzählt die Erzählerin, spricht ein anderes Tier oder ist Stille, muss Bennis "
            "Mund geschlossen sein. Spricht Benni selbst und sein Mund ist in allen Bildern dieser Worte zu, ist das "
            "auch ein Fehler.\n"
            "4. Nichts schwebt: Jedes Tier und Ding steht am Boden, sitzt auf etwas oder ist im Wasser. In der Luft darf nur "
            "sein, was fliegen kann und laut Satz fliegt, oder was gerade springt oder fällt. Ein Biber oder Fisch in der "
            "Luft ist immer ein Fehler.\n"
            "Melde nur echte, deutlich sichtbare Fehler. Beschreibe jedes Problem kurz und so, dass ein Zeichner "
            'weiß, was er ändern muss. Markiere jeden Fehler mit "grob": true nur, wenn ein Kind etwas Falsches lernen '
            'oder nichts erkennen würde: falsches Tier oder Ding, falsche Anzahl, falscher Ort, die genannte Figur fehlt, '
            'Bild leer oder kaputt, etwas Gruseliges. Mund, nicht deutlich sichtbare Bewegungen, Schweben, Haltung und '
            'Verzierungen sind "grob": false. Antworte als JSON: {"fehler": [{"szene": int, "problem": str, "grob": bool}]}, '
            'ohne Fehler: {"fehler": []}.', bilder)
        for f in antwort.get("fehler") or []:
            k = f.get("szene")
            if isinstance(k, int) and k - 1 in gruppe and f.get("problem"):
                x = liste[k - 1]
                print(f"MANGEL {film} {k}: {f['problem']} | {x['text']}", flush=True)
                maengel.append({"nr": x["nr"], "film": film, "art": "bild", "satz": x["text"],
                                "problem": str(f["problem"]), "grob": ist_grob(f["problem"], f.get("grob"))})
        time.sleep(15)  # Gratis-Grenze: wenige Aufrufe pro Minute
    return maengel


GROB = re.compile(r"anzahl|falsche[sn]? (tier|ding|ort)|anderes tier|kein biber|ohne benni|"
                  r"benni (ist )?(komplett |ganz )?verschwunden|\bleer\b|dunkel bzw|fehlerhaft gerendert|kaputt|"
                  r"untertitel|gruselig|(sind|zeigt|sieht man) (zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn) ", re.I)


def ist_grob(problem, urteil=None):
    """Nur grobe Fehler stoppen das Posten. Bennis Mund ist nie grob (der Pruefer widerspricht sich dabei oft)."""
    text = str(problem)
    if re.search(r"\bmund", text, re.I):
        return False
    # Wie vom Nutzer entschieden: nur falsches Tier, falsche Anzahl, Gruseliges oder ein kaputtes/leeres Bild stoppen.
    # Fehlende Nebensachen oder nicht sichtbare Bewegungen sind Hinweise, auch wenn Gemini sie "grob" nennt.
    return bool(GROB.search(text))


def freigabe(maengel):
    """Freigegeben, wenn jeder Satz zu hoeren ist und kein grober Bildfehler gefunden wurde."""
    return not any(m.get("art") == "ton" or m.get("grob", True) for m in maengel)


def pruefsumme(datei):
    return hashlib.sha256(open(datei, "rb").read()).hexdigest()


def melden(befund):
    json.dump(befund, open("befund.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = "true" if befund["freigegeben"] else "false"
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"ok={ok}\n")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        zeilen = ["## Prüfer: " + ("✅ freigegeben" if befund["freigegeben"] else "❌ zurück an den Ersteller"), ""]
        if befund["maengel"]:
            zeilen += ["| Film | Szene | Satz | Problem |", "|---|---|---|---|"]
            zeilen += [f"| {m['film']} | {m['nr'] + 1} | {m['satz']} | {m['problem']} |" for m in befund["maengel"]]
        if befund.get("hinweis"):
            zeilen.append(befund["hinweis"])
        open(os.environ["GITHUB_STEP_SUMMARY"], "a").write("\n".join(zeilen) + "\n")


if __name__ == "__main__":
    os.chdir(sys.argv[1] if len(sys.argv) > 1 else ".")
    texte = json.load(open("texte.json", encoding="utf-8"))
    summen = {d: pruefsumme(d) for d in FILME.values()}
    try:
        maengel = film_pruefen("lang", texte["lang"]) + film_pruefen("kurz", texte["kurz"])
    except SystemExit as e:
        melden({"freigegeben": False, "maengel": [], "pruefsummen": summen,
                "hinweis": f"Prüfung nicht möglich: {e}. Nichts wird gepostet."})
        sys.exit(f"Pruefung nicht moeglich: {e}")
    if summen != {d: pruefsumme(d) for d in FILME.values()}:
        sys.exit("Videos haben sich waehrend der Pruefung veraendert")
    ok = freigabe(maengel)
    melden({"freigegeben": ok, "maengel": maengel, "pruefsummen": summen,
            "hinweis": f"{len(maengel)} kleine Hinweise, keine groben Fehler." if ok and maengel else ""})
    print("FREIGEGEBEN" + (f" mit {len(maengel)} kleinen Hinweisen" if maengel else "") if ok
          else f"{sum(m.get('grob', True) for m in maengel)} grobe Maengel, zurueck an den Ersteller", flush=True)
