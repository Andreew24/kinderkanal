import asyncio, datetime, json, os, subprocess, sys, time, urllib.request
from PIL import Image, ImageDraw, ImageFont

THEMEN = ["Tiere", "Weltraum", "Wie funktioniert das?", "Zahlen und Zählen",
          "Länder der Welt", "Mein Körper", "Farben und Natur"]
FARBEN = ["#1b6ca8", "#1d1b4c", "#a8561b", "#6b2d8f", "#1b7a5a", "#a83250", "#3d7a1b"]
W, H = 1080, 1920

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
            '"szenen": [{"text": str, "emoji": str}]}')
    s = gemini(f"Schreibe ein deutsches Lernvideo für Kinder von 3 bis 6 Jahren zur Kategorie {THEMEN[tag]}. "
               "Etwa 60 Sekunden: 10 bis 12 Szenen, je ein kurzer, einfacher Satz (max 12 Wörter), "
               "genau ein passendes Emoji je Szene. Freundliche Begrüßung, ein Mitmach-Quiz, Verabschiedung. "
               f"Nur gesicherte Fakten, nichts Gruseliges. Nicht diese Themen wiederholen:\n{alt}\n{form}")
    p = gemini("Prüfe dieses Kinder-Lernvideo streng auf falsche Fakten, unpassende Inhalte und unpassende "
               f"Emojis. Korrigiere alle Fehler. {form}\n{json.dumps(s, ensure_ascii=False)}")
    assert 8 <= len(p["szenen"]) <= 14, "Skript hat falsche Länge"
    return p

def schrift(groesse):
    f = subprocess.check_output(["fc-match", "-f", "%{file}", "Comic Neue:bold"]).decode()
    return ImageFont.truetype(f, groesse)

def bilder(szene, farbe, i):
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
    e.crop((8, 8, 152, 152)).resize((760, 760), Image.LANCZOS).save(f"em{i}.png")

async def sprechen(text, ziel):
    import edge_tts
    await edge_tts.Communicate(text, "de-DE-SeraphinaMultilingualNeural").save(ziel)

def ffmpeg(*a):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *a], check=True)

def video(s, tag):
    teile = []
    for i, szene in enumerate(s["szenen"]):
        bilder(szene, FARBEN[tag], i)
        asyncio.run(sprechen(szene["text"], f"ton{i}.mp3"))
        dauer = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                               "-of", "csv=p=0", f"ton{i}.mp3"])) + 1.8
        ffmpeg("-loop", "1", "-framerate", "30", "-i", f"bg{i}.png", "-loop", "1", "-framerate", "30", "-i", f"em{i}.png",
               "-i", f"ton{i}.mp3", "-filter_complex",
               "[0][1]overlay=x=(W-w)/2:y='700+35*sin(2.5*t)',format=yuv420p[v];[2]adelay=400:all=1,apad[a]",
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
    kanal = None
    for o in buffer("query { account { organizations { id } } }")["account"]["organizations"]:
        for k in buffer("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id service } }",
                        {"o": o["id"]})["channels"]:
            if k["service"] == "youtube":
                kanal = k["id"]
    if not kanal:
        sys.exit("Kein YouTube-Kanal in Buffer verbunden")
    r = buffer("""mutation($i: CreatePostInput!) { createPost(input: $i) {
                  __typename ... on MutationError { message } } }""",
               {"i": {"channelId": kanal, "text": s["titel"] + " #Shorts #Lernen",
                      "schedulingType": "automatic", "mode": "shareNow",
                      "assets": [{"video": {"url": url}}],
                      "metadata": {"youtube": {"title": s["titel"][:100], "categoryId": "27", "type": "short",
                                               "madeForKids": True, "isAiGenerated": True, "privacy": "public"}}}})
    if r["createPost"]["__typename"] != "PostActionSuccess":
        sys.exit(f"Upload fehlgeschlagen: {r}")

if __name__ == "__main__":
    tag = datetime.date.today().weekday()
    s = skript(tag)
    print(json.dumps(s, ensure_ascii=False, indent=1))
    video(s, tag)
    if os.environ.get("NUR_TEST") != "true" and os.environ.get("BUFFER_API_KEY"):
        hochladen(s)
        open("verlauf.txt", "a", encoding="utf-8").write(s["thema"] + "\n")
