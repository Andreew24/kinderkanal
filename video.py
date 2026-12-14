import base64, datetime, difflib, json, os, re, subprocess, sys, time, urllib.request
from PIL import Image, ImageDraw, ImageFont

THEMEN = ["Tiere", "Weltraum", "Wie funktioniert das?", "Zahlen und Zählen",
          "Länder der Welt", "Mein Körper", "Farben und Natur"]
FARBEN = ["#1b6ca8", "#1d1b4c", "#a8561b", "#6b2d8f", "#1b7a5a", "#a83250", "#3d7a1b"]
W, H = 1080, 1920
HINTERGRUND = {"himmelblau": "#4aa8e0", "blau": "#1f5fbf", "dunkelblau": "#14204a", "gruen": "#3d8b37",
               "gelb": "#e0a800", "orange": "#d9701e", "rot": "#c0392b", "rosa": "#d9668a",
               "lila": "#6b3fa0", "braun": "#7a4f2a", "grau": "#6c7a89"}

def post(url, daten, kopf):
    r = urllib.request.Request(url, json.dumps(daten).encode(), {"Content-Type": "application/json", **kopf})
    with urllib.request.urlopen(r, timeout=120) as a:
        return json.load(a)

def gemini(auftrag):
    modell = os.environ.get("GEMINI_MODEL") or "gemini-flash-latest"
    for versuch in range(3):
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
    form = ('Antworte als JSON: {"thema": str, "titel": str (max 90 Zeichen), '
            '"szenen": [{"text": str, "emoji": str, "farbe": str}]}. '
            '"farbe" ist die Hintergrundfarbe, eine von: ' + ", ".join(HINTERGRUND) + '. '
            "Nennt der Satz eine Farbe oder einen Ort (Himmel, Wiese, Nacht), muss farbe genau dazu passen. "
            "Das Emoji muss genau das zeigen, was der Satz nennt. Verwende nur Dinge, für die es ein passendes Emoji gibt. Nenne bei Tieren und Dingen keine Farbe, die das Emoji nicht zeigt (die Katze 🐈 ist zum Beispiel orange).")
    s = gemini(f"Schreibe ein deutsches Lernvideo für Kinder von 3 bis 6 Jahren zur Kategorie {THEMEN[tag]}. "
               "Etwa 60 Sekunden: genau 13 bis 14 Szenen, je ein kurzer, einfacher Satz (max 12 Wörter), "
               "genau ein passendes Emoji je Szene. Freundliche Begrüßung, ein Mitmach-Quiz, Verabschiedung. "
               f"Nur gesicherte Fakten, nichts Gruseliges. Nicht diese Themen wiederholen:\n{alt}\n{form}")
    p = gemini("Prüfe dieses Kinder-Lernvideo streng auf falsche Fakten, unpassende Inhalte und unpassende "
               f"Emojis. Korrigiere alle Fehler. {form}\n{json.dumps(s, ensure_ascii=False)}")
    assert 10 <= len(p["szenen"]) <= 18, "Skript hat falsche Länge"
    return p

def schrift(groesse):
    f = subprocess.check_output(["fc-match", "-f", "%{file}", "Comic Neue:bold"]).decode()
    return ImageFont.truetype(f, groesse)

def bilder(szene, farbe, i):
    farbe = HINTERGRUND.get(szene.get("farbe"), farbe)
    bg = Image.new("RGB", (W, H), farbe)
    d = ImageDraw.Draw(bg)
    f, zeilen = schrift(80), [""]
    for wort in szene["text"].split():
        probe = (zeilen[-1] + " " + wort).strip()
        if d.textlength(probe, font=f) > 940:
            zeilen.append(wort)
        else:
            zeilen[-1] = probe
    for n, z in enumerate(zeilen):
        d.text((W / 2, 330 + n * 105), z, font=f, fill="white", anchor="mm", stroke_width=6, stroke_fill="black")
    bg.save(f"bg{i}.png")
    e = Image.new("RGBA", (160, 160))
    datei = subprocess.check_output(["fc-match", "-f", "%{file}", "Noto Color Emoji"]).decode()
    ImageDraw.Draw(e).text((80, 80), szene["emoji"], font=ImageFont.truetype(datei, 109),
                           anchor="mm", embedded_color=True)
    kreis = Image.new("RGBA", (760, 760))
    ImageDraw.Draw(kreis).ellipse((0, 0, 759, 759), fill=(255, 255, 255, 235))
    motiv = e.crop((8, 8, 152, 152)).resize((540, 540), Image.LANCZOS)
    kreis.alpha_composite(motiv, (110, 110))
    kreis.save(f"em{i}.png")

def sprechen(saetze):
    """Ein einziger Aufruf (Gratis-Limit), danach per Spracherkennung in Saetze teilen."""
    text = " <long pause> ".join(saetze)
    stil = ("Warm, fröhlich und natürlich, wie eine Erzieherin, die kleinen Kindern etwas erzählt. "
            "Lebendige Betonung, ruhiges Tempo, nach jedem Satz eine deutliche Pause.")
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
    schneiden(saetze)

def norm(t):
    return "".join(z for z in t.lower() if z.isalnum())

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

def schneiden(saetze):
    hoeren = spracherkennung()
    z = zeiten(saetze, hoeren("alles.wav"))
    ende = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                          "-of", "csv=p=0", "alles.wav"]))
    grenzen = [0] + [(z[i][1] + z[i + 1][0]) / 2 for i in range(len(z) - 1)] + [ende]
    assert all(x < y for x, y in zip(grenzen, grenzen[1:])), "Saetze ueberschneiden sich"
    fehler = 0
    for i, satz in enumerate(saetze):
        ffmpeg("-i", "alles.wav", "-ss", f"{grenzen[i]:.3f}", "-to", f"{grenzen[i + 1]:.3f}", f"ton{i}.wav")
        gehoert = "".join(w.word for w in hoeren(f"ton{i}.wav")).strip()
        treffer = difflib.SequenceMatcher(None, norm(satz), norm(gehoert), autojunk=False).ratio()
        print(f"PRUEFUNG {i + 1}: {treffer:.0%} | Bild: {satz} | Ton: {gehoert}", flush=True)
        fehler += treffer < 0.75
    assert not fehler, f"{fehler} Szenen passen nicht zum Ton"

def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def video(s, tag):
    teile = []
    sprechen([sz["text"] for sz in s["szenen"]])
    for i, szene in enumerate(s["szenen"]):
        bilder(szene, FARBEN[tag], i)
        dauer = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                               "-of", "csv=p=0", f"ton{i}.wav"])) + 0.5
        ffmpeg("-loop", "1", "-framerate", "30", "-i", f"bg{i}.png", "-loop", "1", "-framerate", "30", "-i", f"em{i}.png",
               "-i", f"ton{i}.wav", "-filter_complex",
               "[0][1]overlay=x=(W-w)/2:y='700+35*sin(2.5*t)',format=yuv420p[v];[2]adelay=200:all=1,apad[a]",
               "-map", "[v]", "-map", "[a]", "-t", f"{dauer:.2f}", "-c:v", "libx264", "-preset", "veryfast",
               "-c:a", "aac", "-ar", "44100", "-ac", "2", f"teil{i}.mp4")
        teile.append(f"file 'teil{i}.mp4'")
    open("liste.txt", "w").write("\n".join(teile))
    ffmpeg("-f", "concat", "-safe", "0", "-i", "liste.txt", "-c", "copy", "video.mp4")

def buffer(frage, variablen=None):
    a = post("https://api.buffer.com", {"query": frage, "variables": variablen or {}},
             {"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"]})
    if a.get("errors"):
        sys.exit(f"Buffer: {a['errors']}")
    return a["data"]

def hochladen(s):
    name = "video-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    subprocess.run(["gh", "release", "create", name, "video.mp4", "--title", name, "--notes", s["thema"]], check=True)
    url = f"https://github.com/{os.environ['GITHUB_REPOSITORY']}/releases/download/{name}/video.mp4"
    kanaele = {}
    for o in buffer("query { account { organizations { id } } }")["account"]["organizations"]:
        for k in buffer("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service } }",
                        {"o": o["id"]})["channels"]:
            if k["service"] in ("youtube", "tiktok"):
                kanaele[k["service"]] = k["id"]
    if not kanaele:
        sys.exit("Weder YouTube noch TikTok in Buffer verbunden")
    extra = {"youtube": {"title": s["titel"][:100], "categoryId": "27", "type": "short",
                         "madeForKids": True, "isAiGenerated": True, "privacy": "public"},
             "tiktok": {"isAiGenerated": True}}
    fehler = []
    for dienst, kanal in kanaele.items():
        r = buffer("""mutation($i: CreatePostInput!) { createPost(input: $i) {
                      __typename ... on MutationError { message } } }""",
                   {"i": {"channelId": kanal, "text": s["titel"] + " #Lernen #Kinder",
                          "schedulingType": "automatic", "mode": "shareNow",
                          "assets": [{"video": {"url": url}}],
                          "metadata": {dienst: extra[dienst]}}})["createPost"]
        print(dienst, r, flush=True)
        if r["__typename"] != "PostActionSuccess":
            fehler.append(f"{dienst}: {r}")
    if len(fehler) == len(kanaele):
        sys.exit(f"Upload fehlgeschlagen: {fehler}")
    if fehler:
        print("::warning::Nur teilweise hochgeladen:", fehler)

if __name__ == "__main__":
    tag = datetime.date.today().weekday()
    s = skript(tag)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    video(s, tag)
    if os.environ.get("NUR_TEST") != "true" and os.environ.get("BUFFER_API_KEY"):
        hochladen(s)
        open("verlauf.txt", "a", encoding="utf-8").write(s["thema"] + "\n")
