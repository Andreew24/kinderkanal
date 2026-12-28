import base64, datetime, difflib, functools, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request
from multiprocessing import Pool
from PIL import Image, ImageDraw
import animation, ki
from zeichnungen import STORY_DINGE

THEMEN = ["Tiere", "Weltraum", "Wie funktioniert das?", "Zahlen und Zählen",
          "Länder der Welt", "Mein Körper", "Farben und Natur"]
def post(url, daten, kopf):
    r = urllib.request.Request(url, json.dumps(daten).encode(), {"Content-Type": "application/json", **kopf})
    with urllib.request.urlopen(r, timeout=600) as a:
        return json.load(a)

ERSATZMODELL = os.environ.get("GEMINI_ERSATZMODELL") or "gemini-flash-lite-latest"
# Weitere kostenlose Modelle, falls die ersten ueberlastet oder leer sind (eigenes Kontingent je Modell).
# Ohne Vorgabe fragt das Programm Google, welche Flash-Modelle es gerade gibt.
WEITERE_MODELLE = [m for m in (os.environ.get("GEMINI_WEITERE_MODELLE") or "").split(",") if m]

@functools.lru_cache(maxsize=1)
def flash_modelle():
    """Alle Text-Flash-Modelle, die Google gerade anbietet, kleine (lite) zuerst."""
    if WEITERE_MODELLE:
        return tuple(WEITERE_MODELLE)
    try:
        r = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                                   headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
        with urllib.request.urlopen(r, timeout=60) as a:
            liste = json.load(a).get("models") or []
    except Exception as e:
        print("Gemini-Modellliste:", e, flush=True)
        return ()
    namen = [m["name"].split("/")[-1] for m in liste
             if "generateContent" in (m.get("supportedGenerationMethods") or [])
             and "flash" in m["name"]
             and not any(w in m["name"] for w in ("tts", "image", "live", "audio", "embed", "thinking"))]
    namen.sort(key=lambda n: ("lite" not in n, "preview" in n or "exp" in n, n))
    print("Gemini-Modelle zum Ausweichen:", ", ".join(namen), flush=True)
    return tuple(namen)

def gemini_fehler(e):
    """(HTTP-Code, Tageskontingent leer?, empfohlene Wartezeit in s) aus einem Fehler von Gemini."""
    if not isinstance(e, urllib.error.HTTPError):
        return None, False, None
    try:
        details = json.loads(e.read().decode("utf-8", "replace"))["error"].get("details") or []
        tag = any("PerDay" in str(v.get("quotaId", "")) for d in details for v in d.get("violations") or [])
        warten = next((float(str(d["retryDelay"]).rstrip("s")) for d in details if d.get("retryDelay")), None)
        return e.code, tag, warten
    except Exception:
        return e.code, False, None

GEMINI_LEER = False  # alle Gemini-Modelle heute leer, aber ein anderer Anbieter hilft aus

def gemini(auftrag, bilder=()):
    """Gemini fragen und sich selbst helfen: bei Ueberlastung laenger warten; bei leerem Tageskontingent,
    unbekanntem Modell oder wiederholten Fehlern das naechste kostenlose Modell nehmen."""
    global GEMINI_LEER
    if GEMINI_LEER:  # heute schon alles leer: gleich die anderen kostenlosen Anbieter fragen
        antwort = ki.frage(auftrag, bilder)
        if antwort is not None:
            return antwort
        print("::error::" + "Gemini: Tageskontingent aufgebraucht (wird gegen 9 Uhr zurückgesetzt)", flush=True)
        sys.exit("Gemini: Tageskontingent aufgebraucht (wird gegen 9 Uhr zurückgesetzt)")
    erstes = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"
    modelle = list(dict.fromkeys([erstes, ERSATZMODELL]))
    leer, anderes = 0, 0
    k = 0
    while k < len(modelle):
        modell = modelle[k]
        k += 1
        if k == min(2, len(modelle)):  # erst wenn die ersten nicht gehen, nach weiteren Modellen fragen
            modelle += [m for m in flash_modelle() if m not in modelle]
        pause = 20
        for versuch in range(3):
            try:
                a = post(f"https://generativelanguage.googleapis.com/v1beta/models/{modell}:generateContent",
                         {"contents": [{"parts": [{"text": auftrag}] + [
                             {"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}}
                             for b in bilder]}],
                          "generationConfig": {"responseMimeType": "application/json"}},
                         {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
                return json.loads(a["candidates"][0]["content"]["parts"][0]["text"])
            except Exception as e:
                code, tageslimit, warten = gemini_fehler(e)
                print(f"Gemini ({modell}, Versuch {versuch + 1}):", e, flush=True)
                if code in (401, 403):
                    sys.exit("Gemini: Schlüssel ungültig oder ohne Rechte (Secret GEMINI_API_KEY prüfen)")
                if tageslimit or code == 404:
                    leer += bool(tageslimit)
                    break
                anderes += versuch == 2
                if versuch < 2:
                    time.sleep(min(max(warten or 0, pause), 300))
                    pause *= 2
        if k < len(modelle) or k == 1:
            print(f"::warning::Gemini: {modell} geht gerade nicht, nehme das nächste Modell", flush=True)
            time.sleep(5)
    # Kein Gemini-Modell ging: weitere kostenlose Anbieter fragen (Mistral, Groq, OpenRouter, Cloudflare)
    antwort = ki.frage(auftrag, bilder)
    if antwort is not None:
        GEMINI_LEER = leer and not anderes
        return antwort
    if leer and not anderes:  # alle Modelle leer: heute hilft kein weiterer Versuch
        print("::error::" + "Gemini: Tageskontingent aufgebraucht (wird gegen 9 Uhr zurückgesetzt)", flush=True)  # steht so im Log, auch wenn jemand den Abbruch abfaengt
        sys.exit("Gemini: Tageskontingent aufgebraucht (wird gegen 9 Uhr zurückgesetzt)")
    sys.exit("Gemini nicht erreichbar")

def formvorgabe():
    form = ('Antworte als JSON: {"thema": str, "titel": str (max 90 Zeichen), "short_ab": int, "szenen": [{"text": str, '
            '"ort": str, "figuren": [{"emoji": str, "aktion": str, "anzahl": int, "auf": str}], "effekt": str, "denkbild": str, '
            '"benni_sagt": str}]}. '
            'Die Hauptfigur jeder Geschichte ist Benni, ein Biber-Kind, mit dem Emoji 🦫. Kommt Benni in einer Szene vor, '
            'steht er an erster Stelle. "benni_sagt" enthält wörtlich nur die Worte, die Benni selbst in dieser Szene '
            'spricht (ohne "sagt Benni"), sonst ist es leer. Bleibe mehrere Szenen am selben Ort, wenn die Handlung dort spielt. '
            '"ort" ist genau eines von: ' + ", ".join(animation.ORTE) + '. Der Ort muss zum Text passen. '
            '"fluss" heißt: alle Figuren sind IM Wasser. "ufer" heißt: alle stehen an Land neben dem Fluss. Wechsle '
            'zwischen beiden nur, wenn der Text sagt, dass jemand hinein- oder herausgeht. '
            '"figuren": 1 bis 3, die erste ist die Hauptfigur der Szene. Alles ist gezeichnet: Erlaubt sind NUR diese '
            'Kürzel, als Tiere: ' + ", ".join(f"{k} {v}" for k, v in animation.FIGUREN.items()) + '; als Dinge: '
            + ", ".join(f"{k} {v}" for k, v in STORY_DINGE.items()) + '. Die Ente ist gelb, der Fisch blau, der Hase grau, der Fuchs orange. Die Geschichte darf nur von diesen Tieren und '
            'sichtbaren Dingen erzählen, denn anderes kann nicht gezeigt werden. "denkbild" auch nur daraus. '
            '"aktion" ist genau eine von: ' + ", ".join(a for a in animation.AKTIONEN if a != "laufen") + ' und muss zeigen, was passiert. '
            'Alles, was der Text sagt, muss im Bild zu sehen sein. Sitzt oder steht jemand laut Text auf einem Stein, '
            'Ast oder im Bett, steht in seinem "auf" das Kürzel 🪨, 🪵 oder 🛏️, sonst ist "auf" leer. '
            'Sagt der Text "taucht", hat diese Figur die aktion "tauchen" (nur bei fluss oder unterwasser). '
            'Der Text darf keine Handlung beschreiben, die keine aktion zeigen kann (zum Beispiel essen, tragen, '
            'geben, klettern, bauen, laufen, rennen, gehen). '
            'Bleibt jemand sitzen, steht sein "auf" auch in den folgenden Szenen; sonst ist es wieder leer. '
            '"anzahl" ist 1, nur wenn im Text etwas gezählt wird die genannte Zahl (höchstens 10). '
            '"effekt" ist genau einer von: ' + ", ".join(animation.EFFEKTE) + '. '
            '"denkbild" ist nur bei effekt denkblase ein Emoji, sonst leer. '
            "Die Emojis zeigen genau das, was gesagt wird. Nutze abwechslungsreiche Bewegungen und Effekte. "
            "Nenne bei Tieren und Dingen keine Farbe, die das Emoji nicht zeigt. "
            '"short_ab" ist der Index (ab 0) der Szene, ab der etwa 10 Szenen auch allein verständlich und spannend sind.')
    return form

def laenge_ok(g):
    return isinstance(g, dict) and isinstance(g.get("szenen"), list) and 30 <= len(g["szenen"]) <= 60

def skript(tag):
    """Geschichte schreiben und pruefen lassen; hat sie die falsche Laenge (kleine Modelle), neu versuchen."""
    for runde in range(3):
        p = skript_einmal(tag)
        if p:
            return p
        print(f"::warning::Geschichte hatte die falsche Länge, neuer Versuch ({runde + 2}/3)", flush=True)
    sys.exit("Geschichte hat falsche Länge")

def skript_einmal(tag):
    form = formvorgabe()
    alt = open("verlauf.txt", encoding="utf-8").read() if os.path.exists("verlauf.txt") else ""
    s = gemini(f"Schreibe eine deutsche Geschichte zum Lernen für Kinder von 3 bis 6 Jahren zur Kategorie {THEMEN[tag]}. "
               "Benni, das neugierige Biber-Kind, erlebt ein kleines Abenteuer und lernt dabei etwas. "
               "Rund 5 Minuten: genau 42 bis 45 Szenen, je ein bis zwei kurze, einfache Sätze (zusammen max 18 Wörter). "
               "Klarer Anfang, ein kleines Problem, Mitmach-Fragen an die Kinder, gutes Ende. "
               f"Erzähle wie in einem Bilderbuch, nicht wie eine Bildbeschreibung: Fange NICHT jeden Satz mit 'Benni' an, wiederhole nie 'Benni steht am Ufer' oder 'steht da', nenne den Ort nur, wenn er wechselt. Wechsle die Satzanfänge, nutze 'er', Ausrufe, Fragen und wörtliche Rede. Sage nur, was Neues passiert. "
               f"Nur gesicherte Fakten, nichts Gruseliges. Nicht diese Themen wiederholen:\n{alt}\n{form}")
    if not laenge_ok(s):
        return None
    p = gemini("Prüfe diese Kindergeschichte streng auf falsche Fakten, unpassende Inhalte, Logikfehler und unpassende "
               f"Emojis, Orte und Bewegungen. Gehe jede Szene einzeln durch: Jedes genannte Tier, Ding und jede Handlung muss im Bild vorkommen, sonst ändere den Text passend zum Bild. Korrigiere alle Fehler, behalte die Länge. Schreibe eintönige Sätze wie 'Benni steht da' in lebendige Erzählsätze um. {form}\n{json.dumps(s, ensure_ascii=False)}")
    if laenge_ok(p):
        return p
    return s if laenge_ok(s) else None  # Pruefung hat die Geschichte kaputt gemacht: dann die ungepruefte nehmen

GEHOERT = {}  # je Szene die erkannten Woerter mit Zeiten

def kontrollbogen(szenen, nummern):
    """Je Szene eine Zeile mit drei Standbildern (Anfang, Mitte, Ende)."""
    bogen = Image.new("RGB", (1152, 216 * len(nummern)))
    lagen = dict(zip(range(len(szenen)), animation.lagen(szenen, range(len(szenen)), lambda i: 6.0)))
    for zeile, i in enumerate(nummern):
        for spalte, t in enumerate((1.2, 2.6, 5.0)):
            bild = animation.bild_bei(szenen[i], t, 6.0, 1920, 1080, lagen[i]).resize((384, 216))
            bogen.paste(bild, (384 * spalte, 216 * zeile))
        d = ImageDraw.Draw(bogen)
        d.rectangle((0, 216 * zeile, 46, 216 * zeile + 22), fill="black")
        d.text((6, 216 * zeile + 5), f"Nr {i}", fill="white")
        d.line((0, 216 * zeile, 1152, 216 * zeile), fill="red", width=4)
    puffer = io.BytesIO()
    bogen.save(puffer, "JPEG", quality=85)
    return puffer.getvalue()

def bildpruefung(s):
    """Die KI sieht sich vor dem Vertonen jede Szene an und bessert aus, was nicht zum Satz passt."""
    szenen = s["szenen"]
    offen = list(range(len(szenen)))
    for runde in range(3):
        boegen = [kontrollbogen(szenen, offen[k:k + 8]) for k in range(0, len(offen), 8)]
        liste = json.dumps({i: szenen[i] for i in offen}, ensure_ascii=False)
        try:
            antwort = gemini(
                "Du kontrollierst ein Kindervideo. Jede Bildzeile zeigt eine Szene (Nr) zu drei Zeitpunkten, oben steht "
                "der Satz, den das Kind HÖRT. Kinder können nicht lesen: Alles Gesagte muss zu sehen sein (wer, wie viele, "
                "wo, worauf, welche Handlung, welche Farbe). Sei streng und prüfe jede Zeile einzeln. Melde nur Szenen, "
                'die wirklich nicht passen, als JSON: {"fehler": [{"nr": int, "problem": str, "szene": {vollständige korrigierte '
                'Szene}}]}. Ändere zuerst ort, figuren, aktion oder auf, damit das Bild zum Satz passt. Den Satz änderst du nur, '
                'wenn das Bild es wirklich nicht zeigen kann; er muss natürlich klingen und zur Geschichte passen. Für die Felder der Szene gilt diese Vorgabe: '
                f"{formvorgabe()}\nSzenen:\n{liste}", boegen)
        except SystemExit:
            print("::warning::Bildkontrolle nicht möglich, Geschichte bleibt wie sie ist", flush=True)
            return
        offen = []
        for f in antwort.get("fehler") or []:
            nr, neu = f.get("nr"), f.get("szene")
            if isinstance(nr, int) and 0 <= nr < len(szenen) and isinstance(neu, dict) and neu.get("text") \
                    and isinstance(neu.get("figuren"), list) and neu != szenen[nr]:
                print(f"BILDKONTROLLE {nr + 1}: {f.get('problem')} -> {neu['text']}", flush=True)
                szenen[nr] = neu
                offen.append(nr)
        print(f"Bildkontrolle Runde {runde + 1}: {len(offen)} Szenen ausgebessert", flush=True)
        if not offen:
            return

ERSATZSTIMME = os.environ.get("ERSATZSTIMME") or "de-DE-KatjaNeural"

# Welche Stimme das Video spricht: "microsoft" (edge-tts, kostenlos ohne Tageslimit) oder "gemini".
# Ein Video hat immer durchgehend eine Stimme (gemerkt in werkstatt/stimme.txt, auch fuers Nachbessern).
STIMME = (os.environ.get("STIMME") or "microsoft").strip().lower()

def stimme_merken(name):
    """Welche Stimme dieses Video hat (liegt in der Werkstatt), damit Nachbesserungen gleich klingen."""
    with open("stimme.txt", "w") as f:
        f.write(name)
    return name

def stimme():
    if not os.path.exists("stimme.txt"):
        return ""
    with open("stimme.txt") as f:
        return f.read().strip()

def sprechen_ersatz(saetze, start):
    """Kostenlose Microsoft-Stimme (edge-tts): Standard, und Ersatz, wenn Gemini nicht spricht.
    Geht auch die nicht, spricht Piper direkt auf dem GitHub-Rechner (ohne Konto, ohne Limit)."""
    # Jeder Satz einzeln: dann muss die Spracherkennung nichts zerschneiden, und aehnliche
    # Saetze hintereinander ("Benni taucht ...") koennen nicht verrutschen.
    def fertig_machen(i, roh):
        ffmpeg("-i", roh, "-af", "adelay=150,apad=pad_dur=0.45", "-ar", "24000", "-ac", "1", f"ton{start + i}.wav")
        os.remove(roh)
    if stimme() != "piper":
        import asyncio, edge_tts
        print(f"Stimme: {ERSATZSTIMME}", flush=True)
        async def alle():
            for i, satz in enumerate(saetze):
                await edge_tts.Communicate(satz, ERSATZSTIMME, rate="-10%").save(f"satz{start + i}.mp3")
        for versuch in range(3):
            try:
                asyncio.run(alle())
                for i in range(len(saetze)):
                    fertig_machen(i, f"satz{start + i}.mp3")
            except Exception as e:
                print(f"edge-tts (Versuch {versuch + 1}):", repr(e), flush=True)
                time.sleep(30)
                continue
            pruefen(saetze, start)
            return stimme_merken("microsoft")
    for i, satz in enumerate(saetze):
        ki.piper(satz, f"satz{start + i}.wav")
        fertig_machen(i, f"satz{start + i}.wav")
    pruefen(saetze, start)
    return stimme_merken("piper")

def sprechen(saetze, start, ersatz=None):
    """Ein Aufruf je Abschnitt (Gratis-Limit), danach per Spracherkennung in Szenen teilen."""
    text = " <long pause> ".join(saetze)
    stil = ("Warm, fröhlich und natürlich, wie eine Erzieherin, die kleinen Kindern eine Geschichte vorliest. "
            "Lebendige Betonung, ruhiges Tempo, nach jedem Absatz eine deutliche Pause.")
    pause = 25  # Gratis-Stufe: hoechstens 3 Aufrufe pro Minute
    for versuch in range(4):
        time.sleep(pause)
        try:
            a = post("https://generativelanguage.googleapis.com/v1beta/interactions",
                     {"model": "gemini-3.8-flash-tts",
                      "input": [{"type": "user_input", "content": [{"type": "text", "text": text,
                                 "annotations": [{"type": "speech_metadata", "style": stil}]}]}],
                      "response_format": {"type": "audio"},
                      "generation_config": {"speech_config": [{"voice": "Leda"}]}},
                     {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            daten = [c["data"] for st in a["steps"] if st.get("type") == "model_output"
                     for c in st["content"] if c.get("type") == "audio"][-1]
            open("alles.wav", "wb").write(base64.b64decode(daten))
            schneiden(saetze, start)
            return stimme_merken("gemini")
        except Exception as e:
            code, tageslimit, warten = gemini_fehler(e)
            print(f"Sprache (Versuch {versuch + 1}):", e, flush=True)
            if code in (401, 403):
                sys.exit("Sprachausgabe: Schlüssel ungültig oder ohne Rechte (Secret GEMINI_API_KEY prüfen)")
            if tageslimit:  # Warten hilft heute nicht mehr: Ersatzstimme
                return (ersatz or sprechen_ersatz)(saetze, start)
            pause = min(max(warten or 0, pause * 2), 300)
    return (ersatz or sprechen_ersatz)(saetze, start)

ZAHLEN_ALS_WORT = {str(n): w for n, w in enumerate(
    ["null", "eins", "zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
     "elf", "zwölf"])}

def norm(t):
    """Nur Buchstaben und Ziffern, klein. Die Spracherkennung schreibt "1, 2, 3", die Geschichte
    "Eins, zwei, drei": einzelne Zahlen werden darum als Wort verglichen."""
    t = re.sub(r"\b\d{1,2}\b", lambda m: ZAHLEN_ALS_WORT.get(m.group(), m.group()), t.lower())
    return "".join(z for z in t if z.isalnum())

@functools.lru_cache
def spracherkennung():
    try:
        import faster_whisper
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "faster-whisper"], check=True)
        import faster_whisper
    modell = faster_whisper.WhisperModel("small", compute_type="int8")
    import numpy
    def hoeren(datei):
        # Ton selbst mit ffmpeg einlesen: faster-whisper vertraegt sich nicht mit neuem PyAV
        roh = subprocess.check_output(["ffmpeg", "-loglevel", "error", "-i", datei,
                                       "-f", "f32le", "-ac", "1", "-ar", "16000", "-"])
        teile, _ = modell.transcribe(numpy.frombuffer(roh, numpy.float32), language="de", word_timestamps=True,
                                     condition_on_previous_text=False)
        return [w for t in teile for w in t.words]
    return hoeren

def zeiten(saetze, woerter):
    """Ordnet die gehoerten Woerter den Saetzen zu: (Beginn, Ende) je Satz."""
    soll = "".join(norm(x) for x in saetze)
    satz_von = [i for i, x in enumerate(saetze) for _ in norm(x)]
    ist = "".join(norm(w.word) for w in woerter)
    wort_von = [w for w in woerter for _ in norm(w.word)]
    gefunden = [[] for _ in saetze]
    for a, b, n in difflib.SequenceMatcher(None, soll, ist, autojunk=False).get_matching_blocks():
        if n >= 3:
            for k in range(n):
                gefunden[satz_von[a + k]].append(wort_von[b + k])
    assert any(gefunden), "Kein Satz wurde in der Aufnahme gefunden"
    zeit = [(min(w.start for w in g), max(w.end for w in g)) if g else None for g in gefunden]
    # Kurze Ausrufe ("Platsch!") ueberhoert die Spracherkennung manchmal: dann liegt der Satz
    # einfach in der Luecke zwischen seinen Nachbarn.
    i = 0
    while i < len(zeit):
        if zeit[i] is not None:
            i += 1
            continue
        j = i
        while j < len(zeit) and zeit[j] is None:
            j += 1
        links = zeit[i - 1][1] if i else 0.0
        rechts = zeit[j][0] if j < len(zeit) else links + 1.5 * (j - i)
        schritt = max(rechts - links, 0.3 * (j - i)) / (j - i)
        for k in range(i, j):
            zeit[k] = (links + (k - i) * schritt, links + (k - i + 1) * schritt)
        print(f"::warning::Spracherkennung hat Satz {i + 1}-{j} nicht gehört, Zeit aus den Nachbarn geschätzt",
              flush=True)
        i = j
    return zeit

def schneiden(saetze, start):
    hoeren = spracherkennung()
    z = zeiten(saetze, hoeren("alles.wav"))
    ende = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", "alles.wav"]))
    grenzen = [0] + [(z[i][1] + z[i + 1][0]) / 2 for i in range(len(z) - 1)] + [ende]
    assert all(x < y for x, y in zip(grenzen, grenzen[1:])), "Saetze ueberschneiden sich"
    for i in range(len(saetze)):
        ffmpeg("-i", "alles.wav", "-ss", f"{grenzen[i]:.3f}", "-to", f"{grenzen[i + 1]:.3f}", f"ton{start + i}.wav")
    pruefen(saetze, start)

def pruefen(saetze, start):
    """Hoert jede Szene ab: passt der Ton zum Satz?"""
    hoeren = spracherkennung()
    fehler = 0
    for i, satz in enumerate(saetze):
        GEHOERT[start + i] = hoeren(f"ton{start + i}.wav")
        gehoert = "".join(w.word for w in GEHOERT[start + i]).strip()
        treffer = difflib.SequenceMatcher(None, norm(satz), norm(gehoert), autojunk=False).ratio()
        print(f"PRUEFUNG {start + i + 1}: {treffer:.0%} | Bild: {satz} | Ton: {gehoert}", flush=True)
        fehler += treffer < 0.7 and len(norm(satz)) >= 10  # kurze Ausrufe erkennt Whisper oft nicht
    assert not fehler, f"{fehler} Szenen passen nicht zum Ton"

def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def zusammenfuegen(teile, ziel):
    open("liste.txt", "w").write("\n".join(f"file '{t}'" for t in teile))
    ffmpeg("-f", "concat", "-safe", "0", "-i", "liste.txt", "-c", "copy", ziel)

ANDERE = re.compile(r"\b(hase|vogel|fisch|frosch|eule|fuchs|igel|maus|ente|reh|b\u00e4r|katze|hund|kuh|schwein|"
                    r"schaf|pferd|eichh\u00f6rnchen|schnecke|biene|marienk\u00e4fer|schmetterling|mama|papa|stern|mond|sonne)\b")

def benni_rede(szene):
    """Bennis eigene Worte. Nur woertliche Rede in Anfuehrungszeichen zaehlt; fehlt benni_sagt, obwohl Benni
    laut Text spricht, wird es aus dem Text genommen. Ohne woertliche Rede bleibt der Mund zu."""
    text = str(szene.get("text") or "")
    rede = str(szene.get("benni_sagt") or "")
    zitate = [z for a, b in (("\u201e", "\u201c\u201d"), ("\u201c", "\u201d"), ("\"", "\""), ("\u00bb", "\u00ab"),
                             ("\u00ab", "\u00bb"), ("\u201a", "\u2018\u2019"), ("\u2039", "\u203a"), ("'", "'"))
              for z in re.findall(f"[{a}]([^{b}{a}]{{3,}})[{b}]", text)]
    if not zitate:
        # ganzer Satz ist Bennis Rede (ohne Anfuehrungszeichen)?
        # ganzer Satz oder Teil nach einem Doppelpunkt ist woertlich Bennis Rede ("Benni ruft: Wo ist ...?")
        return rede if norm(rede) and norm(rede) in norm(text) else ""
    if norm(rede):
        return rede
    rest = text
    for z in zitate:
        rest = rest.replace(z, " ")
    rest = rest.lower()
    # Wer spricht? "ruft er", "fragt Benni" -> Benni; "ruft der Hase" -> jemand anderes
    sprecher = re.search(r"\b(ruft|rief|fragt|sagt|jubelt|fl\u00fcstert|lacht|staunt|meint|antwortet|murmelt|"
                         r"schreit|singt|kichert|seufzt|z\u00e4hlt|erkl\u00e4rt|wundert sich)\s+(\w+)", rest)
    if sprecher:
        return " ".join(zitate) if sprecher.group(2) in ("er", "benni") else ""
    if "benni" in rest or re.search(r"\ber\b", rest) and not ANDERE.search(rest):
        return " ".join(zitate)
    return ""

def redefenster(szene, i):
    """Wann spricht Benni selbst? (Beginn, Ende) in Sekunden oder None."""
    rede = benni_rede(szene)
    if not norm(rede) or not GEHOERT.get(i):
        return None
    ist = "".join(norm(w.word) for w in GEHOERT[i])
    wort_von = [w for w in GEHOERT[i] for _ in norm(w.word)]
    treffer = [b for b in difflib.SequenceMatcher(None, norm(rede), ist, autojunk=False).get_matching_blocks()
               if b.size >= 3]
    if not treffer:
        return None
    return wort_von[treffer[0].b].start, wort_von[treffer[-1].b + treffer[-1].size - 1].end

def stichwort(i):
    """Wann wird getaucht oder gesprungen gesagt? Sekunden im Szenenvideo oder None."""
    for w in GEHOERT.get(i) or []:
        if norm(w.word).startswith(("tauch", "spring", "h\u00fcpf", "flitz", "saus")):
            return w.start + 0.2
    return None

ZAHLWOERTER = ["eins", "zwei", "drei", "vier", "f\u00fcnf", "sechs", "sieben", "acht", "neun", "zehn"]

def zahlzeiten(i):
    """Wann wird der Reihe nach eins, zwei, drei ... gesagt?"""
    zeiten = []
    for w in GEHOERT.get(i) or []:
        if len(zeiten) < 10 and norm(w.word) in (ZAHLWOERTER[len(zeiten)], str(len(zeiten) + 1)):
            zeiten.append(w.start + 0.2)
    return zeiten

def rendern(szenen, wahl, quer, name):
    auftraege = [(szenen[i], i, quer, f"{name}{i}.mp4", {**lage, "wann": stichwort(i), "zahlzeiten": zahlzeiten(i)}, redefenster(szenen[i], i))
                 for i, lage in zip(wahl, animation.lagen(szenen, wahl))]
    with Pool() as pool:
        dauern = pool.map(animation.szene_rendern, auftraege, 1)
    zusammenfuegen([f"{name}{i}.mp4" for i in wahl], "video.mp4" if quer else "short.mp4")
    return sum(dauern)

def vertonen(szenen):
    """Vertont alle Szenen in Abschnitten zu 15 mit derselben Stimme.
    Faellt Gemini mittendrin aus, wird das ganze Video mit der Microsoft-Stimme neu vertont."""
    abschnitte = [([sz["text"] for sz in szenen[a:a + 15]], a) for a in range(0, len(szenen), 15)]
    if STIMME == "gemini":
        def abbrechen(*_):
            raise StimmeGewechselt
        try:
            for saetze, start in abschnitte:
                sprechen(saetze, start, ersatz=abbrechen)
            return "gemini"
        except StimmeGewechselt:
            print("::warning::Gemini-Stimme fiel aus, ganzes Video bekommt die Microsoft-Stimme", flush=True)
    stimmen = [sprechen_ersatz(saetze, start) for saetze, start in abschnitte]
    if len(set(stimmen)) > 1:  # Microsoft fiel mittendrin aus: alles mit Piper, damit es gleich klingt
        print("::warning::Microsoft-Stimme fiel aus, ganzes Video bekommt die Piper-Stimme", flush=True)
        stimmen = [sprechen_ersatz(saetze, start) for saetze, start in abschnitte]
    return stimmen[-1]

class StimmeGewechselt(Exception):
    pass

def video(s):
    bildpruefung(s)
    szenen = s["szenen"]
    vertonen(szenen)
    lang = rendern(szenen, list(range(len(szenen))), True, "lang")
    # Short: hochkant, ab der von Gemini gewaehlten Stelle, rund eine Minute
    ab = max(0, min(int(s.get("short_ab", 0)), len(szenen) - 10))
    wahl, summe = [], 0
    for i in range(ab, len(szenen)):
        wahl.append(i)
        summe += animation.dauer_von(i)
        if summe >= 58:
            break
    kurz = rendern(szenen, wahl, False, "kurz")
    print(f"Lang: {lang:.0f} s, Short: {kurz:.0f} s")

BUFFER_URL = "https://api.buffer.com"

def buffer(frage, variablen=None):
    """Eine GraphQL-Anfrage an Buffer (https://developers.buffer.com)."""
    try:
        a = post(BUFFER_URL, {"query": frage, "variables": variablen or {}},
                 {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"]})
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")[:500]
        if e.code in (401, 403):
            sys.exit(f"Buffer: Schlüssel ungültig oder ohne Rechte (HTTP {e.code})")
        sys.exit(f"Buffer: HTTP {e.code} {text}")
    if a.get("errors"):
        sys.exit(f"Buffer: {[f.get('message', f) for f in a['errors']]}")
    return a["data"]

def kanaele_suchen():
    """Erster nutzbarer YouTube- und TikTok-Kanal (nicht getrennt, nicht gesperrt)."""
    kanaele = {}
    for o in buffer("query { account { organizations { id } } }")["account"]["organizations"]:
        for k in buffer("query($o: OrganizationId!) { channels(input: {organizationId: $o}) "
                        "{ id service isDisconnected isLocked } }", {"o": o["id"]})["channels"]:
            if k["service"] not in ("youtube", "tiktok") or k["service"] in kanaele:
                continue
            if k.get("isDisconnected") or k.get("isLocked"):
                print(f"::warning::Buffer: {k['service']}-Kanal ist getrennt oder gesperrt", flush=True)
                continue
            kanaele[k["service"]] = k["id"]
    return kanaele

def yt_titel(t, max_len=100):
    # YouTube erlaubt hoechstens 100 Zeichen und keine spitzen Klammern
    return re.sub(r"\s+", " ", t.replace("<", "").replace(">", "")).strip()[:max_len].strip()

def beitraege(s, kanaele, basis):
    """Die Buffer-Posts: langes Video quer + Short hochkant, als Kinderinhalt gekennzeichnet."""
    youtube = {"categoryId": "27", "madeForKids": True, "isAiGenerated": True, "privacy": "public"}
    text = s["titel"] + " #Lernen #Kinder"
    posts = []
    if "youtube" in kanaele:
        posts.append(("youtube", "video.mp4", {**youtube, "title": yt_titel(s["titel"]), "type": "regularVideo"}))
        posts.append(("youtube", "short.mp4", {**youtube, "title": yt_titel(s["titel"], 90) + " #Shorts",
                                               "type": "short"}))
    if "tiktok" in kanaele:  # beides: langes Video und Short
        for datei in ("video.mp4", "short.mp4"):
            posts.append(("tiktok", datei, {"isAiGenerated": True, "isBrandedContent": False,
                                            "isBrandOrganic": False}))
    return [{"channelId": kanaele[dienst], "text": text, "schedulingType": "automatic", "mode": "shareNow",
             "aiAssisted": True, "assets": [{"video": {"url": basis + datei}}], "metadata": {dienst: meta}}
            for dienst, datei, meta in posts]

def hochladen(s):
    if not os.environ.get("BUFFER_API_KEY"):
        print("::notice::BUFFER_API_KEY fehlt, Upload übersprungen", flush=True)
        return False
    # Erst Buffer pruefen, damit bei Fehlern kein verwaister Release entsteht
    kanaele = kanaele_suchen()
    if not kanaele:
        sys.exit("Weder YouTube noch TikTok in Buffer nutzbar verbunden")
    name = "video-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    subprocess.run(["gh", "release", "create", name, "video.mp4", "short.mp4", "--title", name,
                    "--notes", s["thema"]], check=True)
    basis = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{name}/"
    fehler, posts = [], beitraege(s, kanaele, basis)
    for eingabe in posts:
        dienst = next(iter(eingabe["metadata"]))
        r = buffer("""mutation($i: CreatePostInput!) { createPost(input: $i) {
                      __typename ... on PostActionSuccess { post { id } } ... on MutationError { message } } }""",
                   {"i": eingabe})["createPost"]
        print(dienst, r, flush=True)
        if r["__typename"] != "PostActionSuccess":
            fehler.append(f"{dienst}: {r.get('message', r['__typename'])}")
    if len(fehler) == len(posts):
        sys.exit(f"Upload fehlgeschlagen: {fehler}")
    if fehler:
        print("::warning::Nur teilweise hochgeladen:", fehler, flush=True)
    return True

if __name__ == "__main__":
    tag = datetime.date.today().weekday()
    s = skript(tag)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    video(s)
    if os.environ.get("NUR_TEST") == "true":
        print("Nur Test: kein Upload")
    elif hochladen(s):
        open("verlauf.txt", "a", encoding="utf-8").write(s["thema"] + "\n")
