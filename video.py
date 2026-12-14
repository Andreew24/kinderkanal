import base64, datetime, difflib, functools, json, os, re, subprocess, sys, time, urllib.request
from multiprocessing import Pool
import animation
from zeichnungen import STORY_DINGE

THEMEN = ["Tiere", "Weltraum", "Wie funktioniert das?", "Zahlen und Zählen",
          "Länder der Welt", "Mein Körper", "Farben und Natur"]
def post(url, daten, kopf):
    r = urllib.request.Request(url, json.dumps(daten).encode(), {"Content-Type": "application/json", **kopf})
    with urllib.request.urlopen(r, timeout=600) as a:
        return json.load(a)

def gemini(auftrag):
    modell = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"
    for versuch in range(5):
        try:
            a = post(f"https://generativelanguage.googleapis.com/v1beta/models/{modell}:generateContent",
                     {"contents": [{"parts": [{"text": auftrag}]}],
                      "generationConfig": {"responseMimeType": "application/json"}},
                     {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            return json.loads(a["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            print("Gemini:", e); time.sleep(30)
    sys.exit("Gemini nicht erreichbar")

def skript(tag):
    alt = open("verlauf.txt", encoding="utf-8").read() if os.path.exists("verlauf.txt") else ""
    form = ('Antworte als JSON: {"thema": str, "titel": str (max 90 Zeichen), "short_ab": int, "szenen": [{"text": str, '
            '"ort": str, "figuren": [{"emoji": str, "aktion": str, "anzahl": int}], "effekt": str, "denkbild": str, '
            '"benni_sagt": str}]}. '
            'Die Hauptfigur jeder Geschichte ist Benni, ein Biber-Kind, mit dem Emoji 🦫. Kommt Benni in einer Szene vor, '
            'steht er an erster Stelle. "benni_sagt" enthält wörtlich nur die Worte, die Benni selbst in dieser Szene '
            'spricht (ohne "sagt Benni"), sonst ist es leer. Bleibe mehrere Szenen am selben Ort, wenn die Handlung dort spielt. '
            '"ort" ist genau eines von: ' + ", ".join(animation.ORTE) + '. Der Ort muss zum Text passen. '
            '"figuren": 1 bis 3, die erste ist die Hauptfigur der Szene. Alles ist gezeichnet: Erlaubt sind NUR diese '
            'Kürzel, als Tiere: ' + ", ".join(f"{k} {v}" for k, v in animation.FIGUREN.items()) + '; als Dinge: '
            + ", ".join(f"{k} {v}" for k, v in STORY_DINGE.items()) + '. Die Ente ist gelb, der Fisch blau, der Hase grau, der Fuchs orange. Die Geschichte darf nur von diesen Tieren und '
            'sichtbaren Dingen erzählen, denn anderes kann nicht gezeigt werden. "denkbild" auch nur daraus. '
            '"aktion" ist genau eine von: ' + ", ".join(animation.AKTIONEN) + ' und muss zeigen, was passiert. '
            '"anzahl" ist 1, nur wenn im Text etwas gezählt wird die genannte Zahl (höchstens 10). '
            '"effekt" ist genau einer von: ' + ", ".join(animation.EFFEKTE) + '. '
            '"denkbild" ist nur bei effekt denkblase ein Emoji, sonst leer. '
            "Die Emojis zeigen genau das, was gesagt wird. Nutze abwechslungsreiche Bewegungen und Effekte. "
            "Nenne bei Tieren und Dingen keine Farbe, die das Emoji nicht zeigt. "
            '"short_ab" ist der Index (ab 0) der Szene, ab der etwa 10 Szenen auch allein verständlich und spannend sind.')
    s = gemini(f"Schreibe eine deutsche Geschichte zum Lernen für Kinder von 3 bis 6 Jahren zur Kategorie {THEMEN[tag]}. "
               "Benni, das neugierige Biber-Kind, erlebt ein kleines Abenteuer und lernt dabei etwas. "
               "Rund 5 Minuten: genau 42 bis 45 Szenen, je ein bis zwei kurze, einfache Sätze (zusammen max 18 Wörter). "
               "Klarer Anfang, ein kleines Problem, Mitmach-Fragen an die Kinder, gutes Ende. "
               f"Nur gesicherte Fakten, nichts Gruseliges. Nicht diese Themen wiederholen:\n{alt}\n{form}")
    p = gemini("Prüfe diese Kindergeschichte streng auf falsche Fakten, unpassende Inhalte, Logikfehler und unpassende "
               f"Emojis, Orte und Bewegungen. Korrigiere alle Fehler, behalte die Länge. {form}\n{json.dumps(s, ensure_ascii=False)}")
    assert 30 <= len(p["szenen"]) <= 60, "Geschichte hat falsche Länge"
    return p

GEHOERT = {}  # je Szene die erkannten Woerter mit Zeiten

def sprechen(saetze, start):
    """Ein Aufruf je Abschnitt (Gratis-Limit), danach per Spracherkennung in Szenen teilen."""
    text = " <long pause> ".join(saetze)
    stil = ("Warm, fröhlich und natürlich, wie eine Erzieherin, die kleinen Kindern eine Geschichte vorliest. "
            "Lebendige Betonung, ruhiges Tempo, nach jedem Absatz eine deutliche Pause.")
    for versuch in range(3):
        time.sleep(25)  # Gratis-Stufe: hoechstens 3 Aufrufe pro Minute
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
            return schneiden(saetze, start)
        except Exception as e:
            print("Sprache:", e, flush=True)
    sys.exit("Sprachausgabe fehlgeschlagen")

def norm(t):
    return "".join(z for z in t.lower() if z.isalnum())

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
    assert all(gefunden), "Nicht jeder Satz wurde in der Aufnahme gefunden"
    return [(min(w.start for w in g), max(w.end for w in g)) for g in gefunden]

def schneiden(saetze, start):
    hoeren = spracherkennung()
    z = zeiten(saetze, hoeren("alles.wav"))
    ende = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", "alles.wav"]))
    grenzen = [0] + [(z[i][1] + z[i + 1][0]) / 2 for i in range(len(z) - 1)] + [ende]
    assert all(x < y for x, y in zip(grenzen, grenzen[1:])), "Saetze ueberschneiden sich"
    fehler = 0
    for i, satz in enumerate(saetze):
        ffmpeg("-i", "alles.wav", "-ss", f"{grenzen[i]:.3f}", "-to", f"{grenzen[i + 1]:.3f}", f"ton{start + i}.wav")
        GEHOERT[start + i] = hoeren(f"ton{start + i}.wav")
        gehoert = "".join(w.word for w in GEHOERT[start + i]).strip()
        treffer = difflib.SequenceMatcher(None, norm(satz), norm(gehoert), autojunk=False).ratio()
        print(f"PRUEFUNG {start + i + 1}: {treffer:.0%} | Bild: {satz} | Ton: {gehoert}", flush=True)
        fehler += treffer < 0.7
    assert not fehler, f"{fehler} Szenen passen nicht zum Ton"

def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def zusammenfuegen(teile, ziel):
    open("liste.txt", "w").write("\n".join(f"file '{t}'" for t in teile))
    ffmpeg("-f", "concat", "-safe", "0", "-i", "liste.txt", "-c", "copy", ziel)

def redefenster(szene, i):
    """Wann spricht Benni selbst? (Beginn, Ende) in Sekunden oder None."""
    rede = str(szene.get("benni_sagt") or "")
    if not norm(rede) or not GEHOERT.get(i):
        return None
    ist = "".join(norm(w.word) for w in GEHOERT[i])
    wort_von = [w for w in GEHOERT[i] for _ in norm(w.word)]
    treffer = [b for b in difflib.SequenceMatcher(None, norm(rede), ist, autojunk=False).get_matching_blocks()
               if b.size >= 3]
    if not treffer:
        return None
    return wort_von[treffer[0].b].start, wort_von[treffer[-1].b + treffer[-1].size - 1].end

def rendern(szenen, wahl, quer, name):
    auftraege = [(szenen[i], i, quer, f"{name}{i}.mp4", lage, redefenster(szenen[i], i))
                 for i, lage in zip(wahl, animation.lagen(szenen, wahl))]
    with Pool() as pool:
        dauern = pool.map(animation.szene_rendern, auftraege, 1)
    zusammenfuegen([f"{name}{i}.mp4" for i in wahl], "video.mp4" if quer else "short.mp4")
    return sum(dauern)

def video(s):
    szenen = s["szenen"]
    for start in range(0, len(szenen), 15):
        sprechen([sz["text"] for sz in szenen[start:start + 15]], start)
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

def buffer(frage, variablen=None):
    a = post("https://api.buffer.com", {"query": frage, "variables": variablen or {}},
             {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"]})
    if a.get("errors"):
        sys.exit(f"Buffer: {a['errors']}")
    return a["data"]

def hochladen(s):
    name = "video-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    subprocess.run(["gh", "release", "create", name, "video.mp4", "short.mp4", "--title", name,
                    "--notes", s["thema"]], check=True)
    basis = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{name}/"
    kanaele = {}
    for o in buffer("query { account { organizations { id } } }")["account"]["organizations"]:
        for k in buffer("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service } }",
                        {"o": o["id"]})["channels"]:
            if k["service"] in ("youtube", "tiktok"):
                kanaele[k["service"]] = k["id"]
    if not kanaele:
        sys.exit("Weder YouTube noch TikTok in Buffer verbunden")
    youtube = {"categoryId": "27", "madeForKids": True, "isAiGenerated": True, "privacy": "public"}
    posts = []
    if "youtube" in kanaele:
        posts.append(("youtube", "video.mp4", {**youtube, "title": s["titel"][:100], "type": "regularVideo"}))
        posts.append(("youtube", "short.mp4", {**youtube, "title": s["titel"][:90] + " #Shorts", "type": "short"}))
    if "tiktok" in kanaele:
        posts.append(("tiktok", "short.mp4", {"isAiGenerated": True}))
    fehler = []
    for dienst, datei, meta in posts:
        r = buffer("""mutation($i: CreatePostInput!) { createPost(input: $i) {
                      __typename ... on MutationError { message } } }""",
                   {"i": {"channelId": kanaele[dienst], "text": s["titel"] + " #Lernen #Kinder",
                          "schedulingType": "automatic", "mode": "shareNow",
                          "assets": [{"video": {"url": basis + datei}}],
                          "metadata": {dienst: meta}}})["createPost"]
        print(dienst, r, flush=True)
        if r["__typename"] != "PostActionSuccess":
            fehler.append(f"{dienst}: {r}")
    if len(fehler) == len(posts):
        sys.exit(f"Upload fehlgeschlagen: {fehler}")
    if fehler:
        print("::warning::Nur teilweise hochgeladen:", fehler)

if __name__ == "__main__":
    tag = datetime.date.today().weekday()
    s = skript(tag)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    video(s)
    if os.environ.get("NUR_TEST") != "true" and os.environ.get("BUFFER_API_KEY"):
        hochladen(s)
        open("verlauf.txt", "a", encoding="utf-8").write(s["thema"] + "\n")
