"""Zeichnet eine Szene als animiertes Video. Gemini waehlt nur Ort, Figuren, Bewegung und Effekt."""
import array, math, random, subprocess
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from biber import biber

FPS = 30
BENNI = "🦫"  # wird als bewegliche Figur gezeichnet
ORTE = ["wiese", "wald", "fluss", "unterwasser", "nacht", "morgen", "weltraum", "zimmer", "hoehle",
        "strand", "schnee", "stadt"]
AKTIONEN = ["stehen", "laufen", "kommen", "huepfen", "schwimmen", "fliegen", "schlafen", "winken",
            "fallen", "tauchen", "schuetteln", "wachsen", "drehen"]
EFFEKTE = ["keine", "funkeln", "herzen", "sterne", "noten", "tropfen", "platsch", "denkblase"]


@lru_cache(maxsize=None)
def schriftdatei(name):
    return subprocess.check_output(["fc-match", "-f", "%{file}", name]).decode()


@lru_cache(maxsize=600)
def emoji(z, g):
    e = Image.new("RGBA", (160, 160))
    ImageDraw.Draw(e).text((80, 80), z, font=ImageFont.truetype(schriftdatei("Noto Color Emoji"), 109),
                           anchor="mm", embedded_color=True)
    return e.crop((8, 8, 152, 152)).resize((g, g), Image.BICUBIC)


def setze(bild, z, x, y, g, winkel=0, spiegel=False, sx=1.0, sy=1.0):
    """Figur mit Mittelpunkt (x, y)."""
    g = max(8, int(g) // 4 * 4)
    s = emoji(z, g)
    if spiegel:
        s = s.transpose(Image.FLIP_LEFT_RIGHT)
    if sx != 1 or sy != 1:
        s = s.resize((max(1, int(g * sx)), max(1, int(g * sy))), Image.BILINEAR)
    if winkel:
        s = s.rotate(winkel, Image.BILINEAR, expand=True)
    bild.paste(s, (int(x - s.width / 2), int(y - s.height / 2)), s)


def sanft(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def verlauf(b, h, oben, unten):
    a = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / (h - 1)
        a.putpixel((0, y), tuple(int(o + (u - o) * t) for o, u in zip(oben, unten)))
    return a.resize((b, h))


HIMMEL = {"wiese": ((105, 190, 240), (205, 238, 255)), "wald": ((120, 195, 235), (200, 235, 220)),
          "fluss": ((105, 190, 240), (205, 238, 255)), "unterwasser": ((60, 160, 215), (10, 40, 95)),
          "nacht": ((12, 18, 56), (50, 64, 120)), "morgen": ((255, 170, 110), (255, 228, 160)),
          "weltraum": ((6, 6, 28), (40, 20, 70)), "zimmer": ((255, 222, 180), (250, 205, 160)),
          "hoehle": ((88, 58, 34), (126, 86, 50)), "strand": ((100, 195, 245), (210, 242, 255)),
          "schnee": ((150, 195, 235), (225, 240, 255)), "stadt": ((130, 195, 240), (220, 240, 255))}


@lru_cache(maxsize=30)
def grund(ort, b, h):
    """Unbewegter Hintergrund."""
    bild = verlauf(b, h, *HIMMEL[ort])
    d = ImageDraw.Draw(bild)
    boden = int(h * 0.76)

    def huegel(f1, f2, f3):
        d.ellipse((-b * 0.2, boden - 250, b * 0.55, boden + 380), fill=f1)
        d.ellipse((b * 0.3, boden - 310, b * 0.9, boden + 420), fill=f2)
        d.ellipse((b * 0.65, boden - 230, b * 1.2, boden + 380), fill=f3)
        d.rectangle((0, boden + 60, b, h), fill=f2)

    if ort in ("wiese", "morgen", "fluss"):
        huegel((110, 180, 80), (88, 160, 66), (120, 188, 85))
    elif ort == "wald":
        huegel((70, 140, 70), (52, 118, 58), (80, 150, 74))
    elif ort == "nacht":
        huegel((30, 70, 66), (22, 54, 56), (36, 78, 70))
    elif ort == "schnee":
        huegel((232, 242, 252), (248, 251, 255), (222, 236, 250))
    elif ort == "unterwasser":
        d.ellipse((-200, h - 130, b * 0.5, h + 220), fill=(176, 148, 92))
        d.ellipse((b * 0.3, h - 100, b * 1.2, h + 250), fill=(196, 168, 108))
    elif ort == "strand":
        d.rectangle((0, boden - 130, b, h), fill=(40, 140, 200))
        d.rectangle((0, boden + 40, b, h), fill=(240, 212, 140))
    elif ort == "zimmer":
        d.rectangle((0, boden, b, h), fill=(166, 112, 70))
        for x in range(0, b, 160):
            d.line((x, boden, x - 60, h), fill=(140, 92, 56), width=5)
        d.rounded_rectangle((b * 0.7, h * 0.27, b * 0.93, h * 0.5), 30, fill=(150, 210, 250),
                            outline=(255, 255, 255), width=18)
        d.line((b * 0.815, h * 0.27, b * 0.815, h * 0.5), fill=(255, 255, 255), width=12)
    elif ort == "hoehle":
        d.ellipse((-b * 0.1, h * 0.14, b * 1.1, h * 1.3), fill=(150, 108, 68))
        d.rectangle((0, boden, b, h), fill=(104, 70, 42))
    elif ort == "stadt":
        r = random.Random(4)
        x = 0
        while x < b:
            breit, hoch = r.randint(150, 260), r.randint(180, 420)
            d.rectangle((x, boden - hoch, x + breit - 12, boden), fill=r.choice(
                [(214, 120, 100), (240, 190, 100), (130, 160, 200), (150, 190, 150)]))
            for wx in range(x + 25, x + breit - 50, 55):
                for wy in range(boden - hoch + 25, boden - 50, 70):
                    d.rectangle((wx, wy, wx + 30, wy + 40), fill=(255, 244, 190))
            x += breit
        d.rectangle((0, boden, b, h), fill=(130, 134, 140))
    return bild


def wellen(bild, t, y0, farbe, hub, versatz):
    b, h = bild.size
    p = [(x, y0 + hub * math.sin(x / 130 + t * 2.2 + versatz)) for x in range(0, b + 40, 40)]
    d = ImageDraw.Draw(bild)
    d.polygon(p + [(b, h), (0, h)], fill=farbe)
    d.line(p, fill=(220, 244, 255), width=6)


def flug(bild, z, t, v, y, g, phase, nach_rechts=False, flattern=0.0):
    b = bild.width
    x = (t * v + phase) % (b + 400) - 200
    if not nach_rechts:
        x = b - x
    setze(bild, z, x, y + 40 * math.sin(t * 2.4 + phase), g, 8 * math.sin(t * 5 + phase), nach_rechts,
          1 - flattern * abs(math.sin(t * 14 + phase)))


def umgebung(bild, ort, t, p, tiere):
    """Alles, was sich hinter den Figuren bewegt. tiere=False: keine Zusatztiere (z.B. beim Zaehlen)."""
    b, h = bild.size
    d = ImageDraw.Draw(bild)
    boden = int(h * 0.76)
    r = random.Random(11)
    if ort in ("wiese", "wald", "fluss", "morgen", "strand", "schnee", "stadt"):
        if ort == "morgen":
            setze(bild, "☀️", b * 0.8, boden - 130 - (boden - 560) * sanft(p * 1.3), 210, (t * 25) % 360)
        else:
            setze(bild, "☀️", b * 0.9, h * 0.29, 200, (t * 18) % 360)
            for k, (x, y, g) in enumerate([(0.08, 0.3, 260), (0.47, 0.27, 190), (0.78, 0.35, 230)]):
                setze(bild, "☁️", (x * b + t * (22 + 9 * k)) % (b + 300) - 150, y * h, g)
    if ort in ("nacht", "weltraum"):
        for k in range(45):
            x, y = r.uniform(0, b), r.uniform(0, h * (0.62 if ort == "nacht" else 1))
            rad = 3 + 3 * abs(math.sin(t * 2 + k))
            d.ellipse((x - rad, y - rad, x + rad, y + rad), fill=(255, 250, 205))
        if ort == "nacht":
            setze(bild, "🌙", b * 0.85, h * 0.29, 220, 6 * math.sin(t))
        else:
            setze(bild, "🪐", b * 0.14, h * 0.34 + 20 * math.sin(t), 260, 8 * math.sin(t * 0.7))
            setze(bild, "🌍", b * 0.86, h * 0.72 + 16 * math.sin(t + 2), 300, (t * 6) % 360)
    if ort in ("wiese", "wald", "morgen", "schnee"):
        baum = "🌲" if ort == "schnee" else "🌳"
        plaetze = [(0.06, 300), (0.93, 340)] + ([(0.22, 230), (0.77, 250)] if ort == "wald" else [])
        for k, (x, g) in enumerate(plaetze):
            setze(bild, baum, x * b, boden - g * 0.35, g, 2.5 * math.sin(t * 1.4 + k * 2))
    if ort == "fluss":
        wellen(bild, t, boden + 20, (52, 140, 205), 18, 2)
    if ort == "strand":
        wellen(bild, t, boden - 110, (52, 150, 210), 14, 0)
        d.rectangle((0, boden + 40, b, h), fill=(240, 212, 140))
        setze(bild, "🌴", b * 0.07, boden - 120, 420, 3 * math.sin(t * 1.3))
    if ort == "unterwasser":
        strahlen = Image.new("L", (b // 4, h // 4), 0)
        sd = ImageDraw.Draw(strahlen)
        for k in range(5):
            x = (b * (0.1 + 0.2 * k) + 90 * math.sin(t * 0.7 + k)) / 4
            sd.polygon([(x - 10, 0), (x + 15, 0), (x + 75, h // 5), (x + 25, h // 5)], fill=24)
        bild.paste((190, 235, 255), (0, 0), strahlen.resize((b, h), Image.BILINEAR))
        for k in range(20):
            x, v, f, g = r.uniform(0, b), r.uniform(0.12, 0.3), r.random(), r.randint(30, 70)
            setze(bild, "🫧", x + 25 * math.sin(t * 2 + k), h - ((t * v + f) % 1) * (h - 130), g)
        for k in range(b // 290 + 1):
            setze(bild, "🌿", 120 + k * 290, h - 110, 210 + (k % 3) * 40, 9 * math.sin(t * 1.8 + k))
        if tiere:
            flug(bild, "🐟", t, 95, h * 0.3, 120, 300, True)
            flug(bild, "🐟", t, 60, h * 0.72, 90, 900)
    if tiere and ort in ("wiese", "wald", "morgen", "fluss"):
        flug(bild, "🦋", t, 150, h * 0.52, 90, 200, True, 0.55)
        flug(bild, "🦋", t, 105, h * 0.63, 66, 1200, False, 0.55)
    if tiere and ort in ("wiese", "fluss", "strand", "stadt"):
        flug(bild, "🐦", t, 260, h * 0.25, 90, 700, False, 0.25)
    if ort in ("wiese", "morgen"):
        for k, x in enumerate([0.1, 0.22, 0.8, 0.9]):
            setze(bild, "🌷" if k % 2 else "🌼", x * b, h - 55, 100, 9 * math.sin(t * 2.2 + k))
    if ort in ("wald", "fluss"):
        for k in range(6):
            q = (t * (0.09 + 0.012 * k) + k * 0.173) % 1
            setze(bild, "🍃", (k * 340 + 260 * q + 60 * math.sin(t * 2 + k)) % b, h * 0.2 + h * 0.75 * q, 55,
                  (t * 90 + k * 60) % 360)
    if ort == "schnee":
        for k in range(80):
            x, v, f = r.uniform(0, b), r.uniform(0.07, 0.15), r.random()
            y, x = ((t * v + f) % 1) * h, x + 30 * math.sin(t + k)
            rad = 4 + k % 4
            d.ellipse((x - rad, y - rad, x + rad, y + rad), fill="white")


def plaetze(n, b, h, benni=False):
    """Je Figur: (x, y, Groesse)."""
    if benni and h <= b:
        return [(x * b, h * (0.69 if k == 0 else 0.73), 460 if k == 0 else 340)
                for k, x in enumerate([0.3, 0.64, 0.85][:n])]
    if h > b:
        if n == 1:
            return [(b * 0.5, h * 0.67, 640)]
        rest = [(b * 0.76, h * 0.86, 360)] if n == 2 else [(b * 0.27, h * 0.85, 360), (b * 0.73, h * 0.85, 360)]
        return [(b * 0.5, h * 0.65, 600)] + rest
    xs = {1: [0.5], 2: [0.33, 0.68], 3: [0.22, 0.52, 0.8]}[n]
    return [(x * b, h * (0.69 if k == 0 else 0.73), 460 if k == 0 else 340) for k, x in enumerate(xs)]


def figur(bild, z, aktion, x, y, g, t, zeit, dauer, k, mund=0.0, neu=False):
    b, h = bild.size
    atmen = 0.03 * math.sin(zeit * 5 + k * 2)
    winkel, sx, sy, spiegel = 2.5 * math.sin(zeit * 2.6 + k), 1 - atmen, 1 + atmen, False
    laeuft = False
    if neu and aktion not in ("laufen", "kommen", "fallen", "wachsen", "tauchen"):
        g *= 0.3 + 0.7 * sanft(t / 0.4)
    if aktion in ("laufen", "kommen"):
        start = -g if aktion == "laufen" else b + g
        w = sanft(t / min(dauer * 0.6, 3.0))
        x, spiegel = start + (x - start) * w, aktion == "laufen"
        laeuft = w < 1
        if laeuft:
            y -= abs(math.sin(t * 9)) * 45
            winkel = 7 * math.sin(t * 9)
    elif aktion == "huepfen":
        hoch = math.sin((zeit * 1.5 + k * 0.4) % 1 * math.pi)
        y -= 200 * hoch
        sx, sy = 1.12 - 0.12 * hoch, 0.9 + 0.12 * hoch
    elif aktion == "schwimmen":
        x += 170 * math.sin(zeit * 0.9 + k)
        y += 30 * math.sin(zeit * 3.5)
        winkel, spiegel = 9 * math.sin(zeit * 5), math.cos(zeit * 0.9 + k) > 0
    elif aktion == "fliegen":
        x += 220 * math.sin(zeit * 1.1 + k)
        y += -190 + 80 * math.sin(zeit * 2.3)
        winkel, spiegel = 8 * math.sin(zeit * 4), math.cos(zeit * 1.1 + k) > 0
    elif aktion == "schlafen":
        winkel, sy = -16, 1 + 0.045 * math.sin(zeit * 2.5)
    elif aktion == "fallen":
        q = min(1.0, max(0.0, (t - 0.3 - k * 0.35) / 0.7))
        y = -g + (y + g) * q * q
        winkel = 200 * (1 - q)
    elif aktion == "tauchen":
        q = sanft((t - 1.0) / 1.2)
        x += -300 + 600 * q
        y += -120 - (260 if b > h else 90) * math.sin(q * math.pi) + 200 * q
        winkel, spiegel = 45 - 90 * q if 0 < q < 1 else winkel, True
    elif aktion == "schuetteln" and t % 2 < 1.1:
        winkel = 11 * math.sin(t * 22)
    elif aktion == "wachsen":
        g *= 0.25 + 0.75 * sanft(t / min(dauer * 0.7, 3.0))
    elif aktion == "drehen":
        winkel = (t * 120) % 360
    if z == BENNI:
        art = ("schwimmen" if aktion in ("schwimmen", "tauchen") else "laufen" if laeuft
               else aktion if aktion in ("winken", "schlafen") else "stehen")
        puppe = biber(max(40, int(g * 1.6) // 4 * 4), zeit, art, mund)
        if not spiegel and (aktion in ("schwimmen", "fliegen") or laeuft):
            puppe = puppe.transpose(Image.FLIP_LEFT_RIGHT)
        if art == "schwimmen":
            winkel *= 0.4
        if winkel:
            puppe = puppe.rotate(winkel, Image.BILINEAR, expand=True)
        bild.paste(puppe, (int(x - puppe.width / 2), int(y + g * 0.1 - puppe.height / 2)), puppe)
    else:
        setze(bild, z, x, y, g, winkel, spiegel, sx, sy)
    if aktion == "winken" and z != BENNI:
        setze(bild, "👋", x + g * 0.48, y - g * 0.34, g * 0.36, 25 * math.sin(t * 9))
    if aktion == "schlafen":
        for n in range(3):
            q = (t * 0.6 + n / 3) % 1
            setze(bild, "💤", x + g * 0.35 + 150 * q, y - g * 0.3 - 240 * q, 70 + 80 * q)
    return x, y


def effekte(bild, art, denkbild, t, x, y, g):
    if art in ("funkeln", "sterne"):
        for k in range(8):
            q = (t * 0.7 + k / 8) % 1
            w = k * math.pi / 4 + t * 0.8
            setze(bild, "✨" if art == "funkeln" else "⭐", x + math.cos(w) * g * 0.75,
                  y + math.sin(w) * g * 0.62, 20 + 80 * math.sin(q * math.pi))
    elif art in ("herzen", "noten"):
        for k in range(4):
            q = (t * 0.5 + k / 4) % 1
            seite = -1 if k % 2 else 1
            setze(bild, "❤️" if art == "herzen" else "🎵", x + seite * (g * 0.45 + 80 * q),
                  y - 380 * q + 40 * math.sin(t * 4 + k), 60 + 70 * math.sin(q * math.pi))
    elif art == "tropfen":
        r = random.Random(7)
        for k in range(14):
            dx, v, f = r.uniform(-0.45, 0.45), r.uniform(0.6, 1.0), r.random()
            q = (t * v + f) % 1
            setze(bild, "💧", x + dx * g * (1 + q), y - g * 0.45 + g * q * q, 76)
    elif art == "platsch":
        q = (t - 1.6) % 2.2
        if t > 1.6 and q < 0.9:
            for k in range(9):
                w = math.pi * (k + 0.5) / 9
                setze(bild, "💦", x + math.cos(w) * 420 * q, y + g * 0.3 - math.sin(w) * 620 * q + 600 * q * q, 115)
    elif art == "denkblase" and denkbild and t > 0.8:
        d = ImageDraw.Draw(bild)
        w = sanft((t - 0.8) * 2)
        bx = x + g * 0.95 if x + g * 1.5 < bild.width else x - g * 0.95
        by = y - g * 0.75
        for q, rr in [(0.3, 24), (0.55, 42)]:
            cx, cy = x + (bx - x) * q, y - g * 0.3 + (by - y + g * 0.3) * q
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill="white")
        d.ellipse((bx - 210 * w, by - 150 * w, bx + 210 * w, by + 150 * w), fill="white")
        if w > 0.6:
            setze(bild, denkbild, bx, by + 10 * math.sin(t * 3), 220)


@lru_cache(maxsize=4)
def titelbild(text, b, h):
    ebene = Image.new("RGBA", (b, h))
    d = ImageDraw.Draw(ebene)
    f = ImageFont.truetype(schriftdatei("Comic Neue:bold"), 64 if b > h else 80)
    zeilen = [""]
    for w in text.split():
        probe = (zeilen[-1] + " " + w).strip()
        if d.textlength(probe, font=f) > b - 200:
            zeilen.append(w)
        else:
            zeilen[-1] = probe
    y, abstand = (90, 82) if b > h else (200, 105)
    for n, z in enumerate(zeilen):
        d.text((b / 2, y + n * abstand), z, font=f, anchor="mm", fill="white", stroke_width=6,
               stroke_fill=(20, 40, 70))
    kasten = ebene.getbbox()
    return ebene.crop(kasten), kasten[:2]


def kamera(bild, zeit):
    """Langsame Fahrt hinein und hinaus; laeuft ueber Szenengrenzen ohne Sprung weiter."""
    b, h = bild.size
    z = 1.0 + 0.04 * (1 - math.cos(zeit * math.tau / 16))
    bw, bh = b / z, h / z
    cx = b / 2 + (b - bw) / 2 * math.sin(zeit * math.tau / 23)
    cy = h - bh / 2 - (h - bh) * 0.3
    return bild.resize((b, h), Image.BILINEAR, box=(cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2))


def blende(bild, t, dauer, auf=True, zu=True):
    """Kreisblende, nur wenn sich der Ort aendert."""
    b, h = bild.size
    q = min(t / 0.35 if auf else 1.0, (dauer - t) / 0.25 if zu else 1.0, 1.0)
    if q >= 1:
        return bild
    r = max(0.0, q) ** 1.5 * math.hypot(b, h) / 2
    maske = Image.new("L", (b // 2, h // 2), 0)
    ImageDraw.Draw(maske).ellipse((b / 4 - r / 2, h / 4 - r / 2, b / 4 + r / 2, h / 4 + r / 2), fill=255)
    dunkel = Image.new("RGB", (b, h), (20, 30, 70))
    dunkel.paste(bild, (0, 0), maske.resize((b, h), Image.BILINEAR))
    return dunkel


def vorbereiten(szene):
    """Prueft die Angaben von Gemini und setzt bei Unsinn harmlose Standardwerte ein."""
    ort = szene.get("ort") if szene.get("ort") in ORTE else "wiese"
    figuren = []
    for f in (szene.get("figuren") or [])[:3]:
        z = str(f.get("emoji") or "").strip()
        if z and emoji(z, 64).getbbox():
            try:
                anzahl = max(1, min(10, int(f.get("anzahl") or 1)))
            except (TypeError, ValueError):
                anzahl = 1
            aktion = f.get("aktion") if f.get("aktion") in AKTIONEN else "stehen"
            if z == BENNI and aktion in ("drehen", "wachsen", "fliegen", "fallen"):
                aktion = "huepfen"
            figuren.append((z, aktion, anzahl))
    effekt = szene.get("effekt") if szene.get("effekt") in EFFEKTE else "keine"
    if ort == "unterwasser" and effekt in ("tropfen", "platsch"):
        effekt = "keine"
    denk = str(szene.get("denkbild") or "").strip()
    return ort, figuren or [("⭐", "drehen", 1)], effekt, denk if denk and emoji(denk, 64).getbbox() else ""


def bild_bei(szene, t, dauer, b, h, lage, mund=0.0):
    """lage: zeit = Sekunden seit Ortswechsel, auf/zu = Blende, bekannt = Figuren der Szene davor."""
    ort, figuren, effekt, denk = vorbereiten(szene)
    zeit, bekannt = lage["zeit"] + t, lage["bekannt"]
    bild = grund(ort, b, h).copy()
    zaehlen = any(n > 1 for _, _, n in figuren)
    tiere = not zaehlen and not any(z in "🦋🐟🐦🐠" for z, _, _ in figuren)
    umgebung(bild, ort, zeit, min(1.0, zeit / 20), tiere)
    haupt = (b / 2, h * 0.65, 400)
    if zaehlen:
        # Zum Mitzaehlen erscheinen die Dinge nacheinander
        alle = [(z, a) for z, a, n in figuren for _ in range(n)][:12]
        spalten = min(len(alle), 5 if b > h else 3)
        reihen = math.ceil(len(alle) / spalten)
        g = int(min(b * 0.85 / spalten, h * 0.5 / reihen, 380))
        for k, (z, a) in enumerate(alle):
            q = (t - 0.3 - k * min(0.45, dauer * 0.6 / len(alle))) / 0.3
            if q > 0:
                voll = k // spalten < reihen - 1
                in_reihe = spalten if voll else len(alle) - spalten * (reihen - 1)
                x = b / 2 + (k % spalten - (in_reihe - 1) / 2) * g * 1.08
                y = h * 0.62 + (k // spalten - (reihen - 1) / 2) * g * 1.05
                setze(bild, z, x, y - abs(math.sin(t * 3 + k)) * 18, g * (0.4 + 0.6 * sanft(q)),
                      4 * math.sin(t * 3 + k))
    else:
        benni = figuren[0][0] == BENNI
        schwimmt = ort == "fluss" and figuren[0][1] in ("schwimmen", "tauchen")
        if ort == "fluss" and not schwimmt:
            ImageDraw.Draw(bild).ellipse((-b * 0.2, h * 0.8, b * 1.2, h * 1.5), fill=(96, 150, 60),
                                         outline=(150, 120, 70), width=14)
        for k, ((z, a, _), (x, y, g)) in enumerate(zip(figuren, plaetze(len(figuren), b, h, benni))):
            if ort == "unterwasser" and a in ("stehen", "laufen"):
                a = "schwimmen"
            if z in bekannt and a in ("laufen", "kommen", "fallen", "wachsen"):
                a = "stehen"  # war schon da, kommt nicht noch einmal herein
            if schwimmt and k and h > b:
                y = h * 0.8  # hochkant: die anderen schwimmen weiter vorn
            pos = figur(bild, z, a, x, y, g, t, zeit, dauer, k, mund, bool(bekannt) and z not in bekannt)
            if k == 0:
                haupt = (*pos, g)
                if schwimmt:  # Wasser vor die Hauptfigur, sie ist zum Teil eingetaucht
                    wellen(bild, zeit, int(y + g * 0.13), (34, 112, 184), 22, 0)
    effekte(bild, effekt, denk, t, *haupt)
    bild = kamera(bild, zeit)
    titel, ecke = titelbild(szene["text"], b, h)
    bild.paste(titel, ecke, titel)
    return blende(bild, t, dauer, lage["auf"], lage["zu"])


def dauer_von(i):
    """Laenge der Szene in Sekunden, auf ganze Bilder gerundet."""
    d = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                       "-of", "csv=p=0", f"ton{i}.wav"])) + 0.5
    return round(d * FPS) / FPS


def lagen(szenen, wahl):
    """Aufeinanderfolgende Szenen am selben Ort bilden eine durchgehende Einstellung."""
    info = [vorbereiten(szenen[i]) for i in wahl]
    zeit, ergebnis = 0.0, []
    for n, i in enumerate(wahl):
        auf = n == 0 or info[n - 1][0] != info[n][0]
        zu = n == len(wahl) - 1 or info[n + 1][0] != info[n][0]
        zeit = 0.0 if auf else zeit
        bekannt = set() if auf else {z for z, _, _ in info[n - 1][1]}
        ergebnis.append({"zeit": zeit, "auf": auf, "zu": zu, "bekannt": bekannt})
        zeit += dauer_von(i)
    return ergebnis


def mundbewegung(i, fenster, bilder):
    """Mund nur offen, waehrend Benni selbst spricht (fenster = Beginn, Ende in ton{i}.wav)."""
    offen = [0.0] * bilder
    if fenster:
        roh = subprocess.check_output(["ffmpeg", "-v", "error", "-i", f"ton{i}.wav", "-f", "s16le", "-ac", "1",
                                       "-ar", "16000", "-"])
        x = array.array("h", roh)
        n = 16000 // FPS
        laut = [math.sqrt(sum(v * v for v in x[k:k + n]) / n) for k in range(0, len(x) - n, n)]
        spitze = sorted(laut)[int(len(laut) * 0.92)] or 1
        for k, l in enumerate(laut):
            ziel = k + round(0.2 * FPS)  # der Ton setzt 0,2 s spaeter ein
            if ziel < bilder and fenster[0] <= k / FPS <= fenster[1]:
                offen[ziel] = min(1.0, l / spitze)
    return offen


def szene_rendern(auftrag):
    """auftrag = (szene, i, quer, ziel, lage, fenster). Ton kommt aus ton{i}.wav. Gibt die Dauer zurueck."""
    szene, i, quer, ziel, lage, fenster = auftrag
    b, h = (1920, 1080) if quer else (1080, 1920)
    dauer = dauer_von(i)
    bilder = round(dauer * FPS)
    mund = mundbewegung(i, fenster, bilder)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{b}x{h}", "-r", str(FPS), "-i", "-", "-i", f"ton{i}.wav",
                          "-filter_complex", "[1]adelay=200:all=1,apad[a]", "-map", "0:v", "-map", "[a]",
                          "-t", f"{dauer:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26",
                          "-pix_fmt", "yuv420p", "-threads", "1", "-c:a", "aac", "-ar", "44100", "-ac", "2",
                          ziel], stdin=subprocess.PIPE)
    for n in range(bilder):
        p.stdin.write(bild_bei(szene, n / FPS, dauer, b, h, lage, mund[n]).tobytes())
    p.stdin.close()
    assert p.wait() == 0, f"ffmpeg-Fehler bei Szene {i}"
    return dauer
