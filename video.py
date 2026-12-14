import base64, datetime, difflib, functools, json, os, re, subprocess, sys, time, urllib.request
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
    form = ('Antworte als JSON: {"thema": str, "titel": str (max 90 Zeichen), "short_ab": int, '
            '"szenen": [{"text": str, "emojis": [str], "farbe": str}]}. '
            '"farbe" ist die Hintergrundfarbe, eine von: ' + ", ".join(HINTERGRUND) + '. '
            "Nennt eine Szene eine Farbe oder einen Ort (Himmel, Wiese, Nacht), muss farbe genau dazu passen. "
            "emojis: 1 bis 3 Stück, das erste ist die Hauptfigur der Szene, alle zeigen genau das, was gesagt wird. "
            "Nenne bei Tieren und Dingen keine Farbe, die das Emoji nicht zeigt. "
            '"short_ab" ist der Index (ab 0) der Szene, ab der etwa 10 Szenen auch allein verständlich und spannend sind.')
    s = gemini(f"Schreibe eine deutsche Geschichte zum Lernen für Kinder von 3 bis 6 Jahren zur Kategorie {THEMEN[tag]}. "
               "Eine liebenswerte Hauptfigur (Tier oder Kind) erlebt ein kleines Abenteuer und lernt dabei etwas. "
               "Rund 5 Minuten: genau 42 bis 45 Szenen, je ein bis zwei kurze, einfache Sätze (zusammen max 18 Wörter). "
               "Klarer Anfang, ein kleines Problem, Mitmach-Fragen an die Kinder, gutes Ende. "
               f"Nur gesicherte Fakten, nichts Gruseliges. Nicht diese Themen wiederholen:\n{alt}\n{form}")
    p = gemini("Prüfe diese Kindergeschichte streng auf falsche Fakten, unpassende Inhalte, Logikfehler und unpassende "
               f"Emojis. Korrigiere alle Fehler, behalte die Länge. {form}\n{json.dumps(s, ensure_ascii=False)}")
    assert 30 <= len(p["szenen"]) <= 60, "Geschichte hat falsche Länge"
    return p

def schrift(groesse):
    f = subprocess.check_output(["fc-match", "-f", "%{file}", "Comic Neue:bold"]).decode()
    return ImageFont.truetype(f, groesse)

def figur(emoji, groesse, datei):
    e = Image.new("RGBA", (160, 160))
    f = subprocess.check_output(["fc-match", "-f", "%{file}", "Noto Color Emoji"]).decode()
    ImageDraw.Draw(e).text((80, 80), emoji, font=ImageFont.truetype(f, 109), anchor="mm", embedded_color=True)
    kreis = Image.new("RGBA", (groesse, groesse))
    ImageDraw.Draw(kreis).ellipse((0, 0, groesse - 1, groesse - 1), fill=(255, 255, 255, 235))
    m = groesse * 7 // 10
    kreis.alpha_composite(e.crop((8, 8, 152, 152)).resize((m, m), Image.LANCZOS), ((groesse - m) // 2,) * 2)
    kreis.save(datei)

def anordnung(n, quer):
    """Je Figur: (Durchmesser, x, y)."""
    if quer:
        d = [620, 560, 500][n - 1]
        luecke = (1920 - n * d) // (n + 1)
        return [(d, luecke + k * (d + luecke), 700 - d // 2) for k in range(n)]
    if n == 1:
        return [(760, 160, 700)]
    if n == 2:
        return [(680, 200, 620), (440, 320, 1360)]
    return [(680, 200, 620), (420, 80, 1370), (420, 580, 1370)]

def szene_rendern(szene, farbe, i, quer, ziel):
    b, h = (1920, 1080) if quer else (1080, 1920)
    bg = Image.new("RGB", (b, h), HINTERGRUND.get(szene.get("farbe"), farbe))
    d = ImageDraw.Draw(bg)
    f, zeilen = schrift(64 if quer else 80), [""]
    for wort in szene["text"].split():
        probe = (zeilen[-1] + " " + wort).strip()
        if d.textlength(probe, font=f) > b - 160:
            zeilen.append(wort)
        else:
            zeilen[-1] = probe
    y, abstand = (90, 82) if quer else (200, 105)
    for n, z in enumerate(zeilen):
        d.text((b / 2, y + n * abstand), z, font=f, fill="white", anchor="mm", stroke_width=6, stroke_fill="black")
    bg.save("bg.png")
    dauer = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                           "-of", "csv=p=0", f"ton{i}.wav"])) + 0.5
    emojis = (szene.get("emojis") or ["⭐"])[:3]
    args = ["-loop", "1", "-framerate", "30", "-i", "bg.png"]
    filt, vorher = [], "0"
    for k, (e, (g, x, y)) in enumerate(zip(emojis, anordnung(len(emojis), quer))):
        figur(e, g, f"em{k}.png")
        args += ["-loop", "1", "-framerate", "30", "-i", f"em{k}.png"]
        seite = -1 if k % 2 else 1
        # von der Seite hereinfliegen, danach sanft huepfen
        filt.append(f"[{vorher}][{k + 1}]overlay=x='{x}+{seite * b}*pow(max(0,1-t/0.6),2)':"
                    f"y='{y}+28*sin(3*t+{k * 2})'[v{k}]")
        vorher = f"v{k}"
    filt.append(f"[{vorher}]format=yuv420p[v]")
    filt.append(f"[{len(emojis) + 1}]adelay=200:all=1,apad[a]")
    ffmpeg(*args, "-i", f"ton{i}.wav", "-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]",
           "-t", f"{dauer:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-ar", "44100",
           "-ac", "2", ziel)
    return dauer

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
        gehoert = "".join(w.word for w in hoeren(f"ton{start + i}.wav")).strip()
        treffer = difflib.SequenceMatcher(None, norm(satz), norm(gehoert), autojunk=False).ratio()
        print(f"PRUEFUNG {start + i + 1}: {treffer:.0%} | Bild: {satz} | Ton: {gehoert}", flush=True)
        fehler += treffer < 0.7
    assert not fehler, f"{fehler} Szenen passen nicht zum Ton"

def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def zusammenfuegen(teile, ziel):
    open("liste.txt", "w").write("\n".join(f"file '{t}'" for t in teile))
    ffmpeg("-f", "concat", "-safe", "0", "-i", "liste.txt", "-c", "copy", ziel)

def video(s, tag):
    szenen = s["szenen"]
    for start in range(0, len(szenen), 15):
        sprechen([sz["text"] for sz in szenen[start:start + 15]], start)
    dauern = []
    for i, szene in enumerate(szenen):
        dauern.append(szene_rendern(szene, FARBEN[tag], i, True, f"lang{i}.mp4"))
    zusammenfuegen([f"lang{i}.mp4" for i in range(len(szenen))], "video.mp4")
    # Short: hochkant, ab der von Gemini gewaehlten Stelle, rund eine Minute
    ab = max(0, min(int(s.get("short_ab", 0)), len(szenen) - 10))
    teile, summe = [], 0
    for i in range(ab, len(szenen)):
        summe += szene_rendern(szenen[i], FARBEN[tag], i, False, f"kurz{i}.mp4")
        teile.append(f"kurz{i}.mp4")
        if summe >= 58:
            break
    zusammenfuegen(teile, "short.mp4")
    print(f"Lang: {sum(dauern):.0f} s, Short: {summe:.0f} s")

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
    video(s, tag)
    if os.environ.get("NUR_TEST") != "true" and os.environ.get("BUFFER_API_KEY"):
        hochladen(s)
        open("verlauf.txt", "a", encoding="utf-8").write(s["thema"] + "\n")
