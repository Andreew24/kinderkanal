"""Zeichnet eine Szene als animiertes Video. Gemini waehlt nur Ort, Figuren, Bewegung und Effekt."""
import array, math, random, re, subprocess
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from zeichnungen import TIERE, FIGUREN, DINGE, MASS, tier, ding

FPS = 30
BENNI = "🦫"  # wird als bewegliche Figur gezeichnet
ORTE = ["wiese", "wald", "ufer", "fluss", "unterwasser", "nacht", "morgen", "weltraum", "zimmer", "hoehle",
        "strand", "schnee", "stadt"]
AKTIONEN = ["stehen", "laufen", "huepfen", "schwimmen", "fliegen", "schlafen", "winken", "fallen",
            "tauchen", "schuetteln"]
EFFEKTE = ["keine", "funkeln", "herzen", "sterne", "noten", "tropfen", "platsch", "denkblase"]


@lru_cache(maxsize=None)
def schriftdatei(name):
    return subprocess.check_output(["fc-match", "-f", "%{file}", name]).decode()


@lru_cache(maxsize=600)
def emoji(z, g):
    """Selbst gezeichnetes Bild zum Kuerzel z (Kantenlaenge g)."""
    if z in TIERE or z == BENNI:
        puppe = tier(z, g, 0.5)
        bild = Image.new("RGBA", (g, g))
        bild.paste(puppe, (0, (g - puppe.height) // 2))
        return bild
    return ding(z).resize((g, g), Image.LANCZOS)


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


SICHTBAR = {"🦫": 0.64, "🦆": 0.76, "🐸": 0.66, "🐇": 0.62, "🦊": 0.62}  # Anteil ueber Wasser
HIMMEL = {"wiese": ((105, 190, 240), (205, 238, 255)), "ufer": ((105, 190, 240), (205, 238, 255)), "wald": ((120, 195, 235), (200, 235, 220)),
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

    if ort in ("wiese", "morgen", "fluss", "ufer"):
        huegel((110, 180, 80), (88, 160, 66), (120, 188, 85))
        if ort == "ufer":  # Fluss hinten, davor die Wiese, auf der alle stehen
            y = int(h * (0.68 if b > h else 0.66))
            d.rectangle((0, y - 55, b, y + 25), fill=(52, 140, 205))
            d.line((0, y - 55, b, y - 55), fill=(220, 244, 255), width=6)
            d.rectangle((0, y + 25, b, h), fill=(96, 164, 62))
            d.line((0, y + 25, b, y + 25), fill=(150, 120, 70), width=14)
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
    if ort in ("wiese", "wald", "ufer", "fluss", "morgen", "strand", "schnee", "stadt"):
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
        wellen(bild, t, boden - 40, (52, 140, 205), 12, 2)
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
    if tiere and ort in ("wiese", "wald", "morgen", "ufer"):
        flug(bild, "🦋", t, 150, h * 0.52, 90, 200, True, 0.55)
        flug(bild, "🦋", t, 105, h * 0.63, 66, 1200, False, 0.55)
    if tiere and ort in ("wiese", "ufer", "fluss", "strand", "stadt"):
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


def sprung(zeit):
    """Ein Sprung mit Ausholen, Flug und Landung. Gibt (Hoehe 0..1, Stauchung) zurueck."""
    q = (zeit % 1.8) / 1.8
    if q < 0.16:                      # in die Hocke gehen
        return 0.0, 1 - 0.13 * math.sin(q / 0.16 * math.pi / 2)
    if q < 0.55:                      # Flugbahn wie beim echten Wurf
        u = (q - 0.16) / 0.39
        return 4 * u * (1 - u), 1 + 0.08 * abs(1 - 2 * u) * min(1.0, u * 8, (1 - u) * 8)
    if q < 0.75:                      # weich landen und wieder aufrichten
        u = (q - 0.55) / 0.2
        return 0.0, 1 - 0.14 * math.sin(u * math.pi) * (1 - u * 0.4)
    return 0.0, 1.0


def anlauf(u):
    """Gleichmaessig gehen, am Ende sanft abbremsen. Gibt (Anteil des Weges, Tempo 0..1) zurueck."""
    u = max(0.0, min(1.0, u))
    if u < 0.7:
        return u / 0.85, 1.0
    r = u - 0.7
    return (0.7 + r - r * r / 0.6) / 0.85, 1 - r / 0.3


def wasserlinie(k, b, h):
    """Quer liegen alle auf einer Linie, hochkant schwimmen die anderen weiter vorn."""
    return h * 0.76 if b > h else h * (0.66 if k == 0 else 0.84)


def wasserplaetze(figuren, stellen, b, h):
    """Setzt jedes Tier gleich tief ins Wasser."""
    neu = []
    for k, ((z, _, _), (x, y, g)) in enumerate(zip(figuren, stellen)):
        linie = wasserlinie(k, b, h)
        if z in SICHTBAR:
            mass, fuss = MASS[z]
            hoehe = g * 1.6 * mass * 8 / 11
            y = linie - 0.48 * g + (fuss - SICHTBAR[z]) * hoehe
        elif z == "🐟":
            y = linie + g * 0.2  # der Fisch bleibt unter der Oberflaeche
        else:
            y = linie - g * 0.3   # Dinge treiben auf dem Wasser
        neu.append((x, y, g))
    return neu


def figur(bild, z, aktion, x, y, g, t, zeit, dauer, k, mund=0.0, neu=False):
    b, h = bild.size
    atmen = 0.01 * math.sin(zeit * 2.4 + k * 2)
    winkel, sx, sy, hoch, art, gang = 0.0, 1 - atmen, 1 + atmen, 0.0, "stehen", 0.0
    stark = sanft(t / 0.6)            # jede Bewegung setzt weich ein
    links = k > 0                     # die anderen schauen zur Hauptfigur
    puppe_da = z == BENNI or z in TIERE
    if neu and aktion not in ("laufen", "fallen"):
        g *= 0.85 + 0.15 * sanft(t / 0.6)
    if aktion == "laufen" and k < 0:  # Bilderbuch-Stil: niemand laeuft durchs Bild
        start = -g * 0.8 if k == 0 else b + g * 0.8
        weg = abs(x - start)
        schrittlaenge = g * 0.42      # ein voller Schritt: passt zur Beinbewegung, nichts rutscht
        zeitbedarf = max(1.6, weg / (schrittlaenge * 1.5) / 0.85)
        anteil, tempo = anlauf(t / zeitbedarf)
        gang = weg * anteil / schrittlaenge * math.tau
        x = start + (x - start) * anteil
        if anteil < 0.999:
            art, stark = "laufen", min(1.0, 0.25 + tempo)
    elif aktion == "huepfen":
        hoehe, sy = sprung((zeit + k * 1.3) * 1.5)  # ohne Pause und deutlich hoch: in jedem Standbild gut zu erkennen
        sy = 1 - (1 - sy) * 0.5
        sx = 1 + (1 - sy) * 0.6
        art, y = "huepfen", y - g * 0.55 * hoehe
        hoch = 0.6 * hoehe
    elif aktion == "schwimmen":
        art = "schwimmen"
        x += 14 * math.sin(zeit * 0.4 + k)
        y += 7 * math.sin(zeit * 1.3 + k)
        winkel = 1.0 * math.sin(zeit * 1.3 + k + 1.3)
    elif aktion == "fliegen":
        art = "fliegen"
        x += 90 * math.sin(zeit * 0.6 + k)
        y += stark * (-170 + 28 * math.sin(zeit * 1.6))
    elif aktion == "schlafen":
        art, winkel, sy = "schlafen", 6 if links else -6, 1 + 0.025 * math.sin(zeit * 1.4)
    elif aktion == "winken":
        art = "winken"
    elif aktion == "fallen":
        q = min(1.0, max(0.0, (t - 0.3 - k * 0.35) / 0.9))
        y = -g + (y + g) * q * q
        if q >= 1:                    # kurz nachfedern
            r = t - 1.2 - k * 0.35
            sy = 1 - 0.12 * math.exp(-5 * r) * math.cos(14 * r)
            sx = 2 - sy
    elif aktion == "tauchen":
        q = sanft((t - 0.8) / 2.2)
        art = "schwimmen"
        x += -220 + 220 * q
        y += -200 * (1 - q) - 100 * math.sin(q * math.pi)
        winkel = -20 * math.sin(q * math.pi)
    elif aktion == "schuetteln" and t % 2.4 < 1.0:
        winkel = 4 * math.sin(t * 16) * math.sin((t % 2.4) * math.pi)
    if puppe_da:
        mass, fuss = MASS[z]
        puppe = tier(z, max(40, int(g * 1.6 * mass) // 4 * 4), zeit + k * 0.7, art,
                     mund if z == BENNI else 0.0, hoch, gang, stark)
        if links:
            puppe = puppe.transpose(Image.FLIP_LEFT_RIGHT)
        boden = y + g * 0.48
        unten = fuss * puppe.height
        if abs(sx - 1) > 0.004 or abs(sy - 1) > 0.004:  # stauchen und strecken, Fuesse bleiben stehen
            puppe = puppe.resize((max(1, int(puppe.width * sx)), max(1, int(puppe.height * sy))), Image.BILINEAR)
            unten = fuss * puppe.height
        oben = boden - unten
        if winkel:
            mitte = oben + puppe.height / 2
            puppe = puppe.rotate(winkel, Image.BILINEAR, expand=True)
            oben = mitte - puppe.height / 2
        bild.paste(puppe, (int(x - puppe.width / 2), int(oben)), puppe)
    else:
        setze(bild, z, x, y + g / 2 * (1 - sy), g, winkel, False, sx, sy)
    if aktion == "schlafen":
        for n in range(3):
            q = (t * 0.35 + n / 3) % 1
            setze(bild, "💤", x + g * 0.35 + 150 * q, y - g * 0.3 - 240 * q, 60 + 60 * q)
    return x, y


TAUCHTIEFE = 0.45  # Anteil der Strecke nach unten; 1.0 waere ganz verschwunden


def tauchbeginn(wann, dauer):
    """Beim gesprochenen Wort, aber so frueh, dass man das Auftauchen noch sieht."""
    return max(0.2, min(0.8 if wann is None else wann, dauer - 2.5))


def untertauchen(bild, z, x, y, g, t, zeit, dauer, k, mund, wann, linie):
    """Kopf voran ins Wasser, nur Ruecken und Schwanz schauen noch heraus, dann wieder hoch.
    Ganz weg ist Benni nie: sonst sieht ein Standbild wie ein leerer Fluss aus."""
    s = t - tauchbeginn(wann, dauer)
    kipp = sanft(s / 0.45) if s < 1.5 else 1 - sanft((s - 1.5) / 0.45)
    weg = TAUCHTIEFE * (sanft((s - 0.45) / 0.3) if s < 1.5 else 1 - sanft((s - 1.5) / 0.45))
    if s < 0 or s > 1.95:
        return figur(bild, z, "schwimmen", x, y, g, t, zeit, dauer, k, mund)
    ebene = Image.new("RGBA", bild.size)
    figur(ebene, z, "schwimmen", x, y, g, t, zeit, dauer, k, mund)
    richtung = 1 if k > 0 else -1          # zum Kopf hin abkippen
    ebene = ebene.rotate(65 * kipp * richtung, Image.BILINEAR, center=(x, linie - g * 0.15))
    bild.paste(ebene, (0, int(g * 1.3 * weg)), ebene)
    return x, y


def ringe(bild, x, linie, g, t, wann, dauer):
    """Wellenringe und Blasen dort, wo jemand abgetaucht ist."""
    s = t - tauchbeginn(wann, dauer) - 0.3
    if not 0 < s < 2.0:
        return
    d = ImageDraw.Draw(bild)
    for n in range(3):
        q = s * 0.9 - n * 0.28
        if 0 < q < 1:
            r = g * (0.15 + 0.6 * q)
            d.ellipse((x - r, linie + 14 - r * 0.22, x + r, linie + 14 + r * 0.22), outline=(215, 240, 255),
                      width=max(2, int(10 * (1 - q))))
    if s < 1.2:
        for n in range(4):
            q = (s * 1.6 + n / 4) % 1
            setze(bild, "💧", x + (n - 1.5) * g * 0.16, linie - g * 0.28 * math.sin(q * math.pi), 34)


def sitz_zeichnen(bild, z, x, boden, g):
    """Zeichnet Stein, Ast oder Bett und gibt die Hoehe der Sitzflaeche zurueck."""
    breit, hoch, oben = SITZE[z]
    bw, bh = int(g * breit), int(g * hoch)
    s = ding(z)
    s = s.crop(s.getbbox()).resize((bw, bh), Image.LANCZOS)
    bild.paste(s, (int(x - bw / 2), int(boden - bh)), s)
    return boden - bh + bh * oben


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


# Worauf man sitzen kann: (Breite, Hoehe) je Figurengroesse und wo oben ist (Anteil von oben)
SITZE = {"🪨": (1.3, 0.5, 0.3), "🪵": (1.3, 0.42, 0.52), "🛏️": (1.5, 0.65, 0.36)}
SITZWORT = {"🪨": r"(auf|von) \w+ (\w+ )?stein", "🪵": r"(auf|von) \w+ (\w+ )?(ast|baumstamm)",
            "🛏️": r"\b(im|in \w+|auf \w+) (\w+ )?bett"}
NAMEN = {BENNI: r"benni|biber", "🦆": r"ente", "🐸": r"frosch", "🐟": r"fisch", "🐇": r"hase", "🦊": r"fuchs",
         "🐦": r"vogel|vögel", "🦋": r"schmetterling", "🐝": r"biene", "🦉": r"eule", "🐿️": r"eichhörnchen",
         "🦔": r"igel", "🐭": r"maus", "🐻": r"\bbär", "🐌": r"schnecke"}
TAUCHT = r"\btauch(t|en)\b"
WEG = r"(spring|h\u00fcpf)\w*[^.!?]*\b(weit|herunter|hinunter|runter|davon|weg|los)\b|\b(weit|herunter|hinunter|runter|davon|weg)\w*[^.!?]*(spring|h\u00fcpf)"


VORBEI = r"\b(flitz|saus|huscht|rast\b)|(flitz|saus|schwimm|flieg|flatter|h\u00fcpf|l\u00e4uf|zieh)\w*[^.!?]*\bvorbei\b"


def durchflitzen(bild, z, t, beginn, y, g, zeit, k):
    """Von links nach rechts quer durchs Bild, mit bewegten Flossen, Fluegeln oder Beinen."""
    q = (t - beginn) / 3.2
    if not 0 < q < 1:
        return
    x = -g * 0.7 + q * (bild.width + g * 1.4)
    y += 26 * math.sin(q * math.pi * 3 + k)
    if z in TIERE or z == BENNI:
        art = "fliegen" if z == "🦆" else "schwimmen"
        puppe = tier(z, int(g * 1.4) // 4 * 4, zeit * 2 + k, art)
        bild.paste(puppe, (int(x - puppe.width / 2), int(y - puppe.height / 2)), puppe)
    else:
        setze(bild, z, x, y, g)


def genannt(text, figuren):
    """Welche Figur ist zuletzt vor dieser Stelle mit Namen genannt?"""
    treffer = [(m.start(), z) for z, _, _ in figuren if z in NAMEN for m in re.finditer(NAMEN[z], text)]
    return max(treffer)[1] if treffer else figuren[0][0]


def aus_dem_text(text, figuren, ort):
    """Sicherung: Was der Satz sagt, muss zu sehen sein, auch wenn Gemini es im Bild vergisst."""
    text = text.lower()
    sitz = {}
    for ding_, muster in SITZWORT.items():
        m = re.search(muster, text)
        if m and not re.match("von", m.group()):
            sitz[genannt(text[:m.start()], figuren)] = ding_
    m = re.search(TAUCHT, text)
    if m and ort in ("fluss", "unterwasser") and not any(a == "tauchen" for _, a, _ in figuren):
        wer = genannt(text[:m.start()], figuren)
        figuren = [(z, "tauchen" if z == wer else a, n) for z, a, n in figuren]
    return figuren, sitz


def vorbereiten(szene):
    """Prueft die Angaben von Gemini und setzt bei Unsinn harmlose Standardwerte ein."""
    ort = szene.get("ort") if szene.get("ort") in ORTE else "wiese"
    figuren, sitz = [], {}
    for f in (szene.get("figuren") or [])[:3]:
        z = str(f.get("emoji") or "").strip()
        z = "🐇" if z == "🐰" else z
        if z == BENNI or z in TIERE or z in DINGE:
            try:
                anzahl = max(1, min(10, int(f.get("anzahl") or 1)))
            except (TypeError, ValueError):
                anzahl = 1
            aktion = f.get("aktion") if f.get("aktion") in AKTIONEN else "stehen"
            if (z == BENNI or z in TIERE) and aktion in ("fallen", "fliegen") and z != "🦆":
                aktion = "huepfen"
            if f.get("auf") in SITZE and (z == BENNI or z in TIERE):
                sitz[z] = f["auf"]
            if ort == "fluss" and z in TIERE.keys() | {BENNI} and aktion != "tauchen" and (z, aktion) != ("🦆", "fliegen"):
                aktion = "schwimmen"
            elif ort not in ("fluss", "unterwasser") and aktion in ("schwimmen", "tauchen"):
                aktion = "stehen"
            figuren.append((z, aktion, anzahl))
    effekt = szene.get("effekt") if szene.get("effekt") in EFFEKTE else "keine"
    if ort == "unterwasser" and effekt in ("tropfen", "platsch"):
        effekt = "keine"
    denk = str(szene.get("denkbild") or "").strip()
    figuren, aus_text = aus_dem_text(str(szene.get("text") or ""), figuren or [(BENNI, "stehen", 1)], ort)
    sitz.update(aus_text)
    if sitz:  # der Sitz wird unter die Figur gezeichnet, nicht noch einmal daneben
        figuren = [f for f in figuren if f[0] not in sitz.values()] or figuren
        figuren = [(z, "stehen" if z in sitz and a in ("schwimmen", "laufen", "tauchen") else a, n)
                   for z, a, n in figuren]
    return ort, figuren, effekt, denk if denk in DINGE or denk in TIERE else "", sitz


AM_HIMMEL_SCHON = {("🌙", "nacht")} | {("☀️", o) for o in ("wiese", "wald", "ufer", "fluss", "morgen", "strand", "schnee", "stadt")}
HIMMELSDINGE = {"🌙", "☀️", "⭐", "☁️"}


def zaehlbild(bild, figuren, ort, t, zeit, dauer, mund):
    """Zum Mitzaehlen erscheinen die Dinge nacheinander: im Wasser, am Boden oder am Himmel, nie in der Luft."""
    b, h = bild.size
    quer = b > h
    alle = [(z, a) for z, a, n in figuren if n > 1 for _ in range(n)][:10]
    dabei = [(z, a) for z, a, n in figuren if n == 1][:2]
    schwebt = ort in ("unterwasser", "weltraum") or all(z in HIMMELSDINGE for z, _ in alle)
    spalten = min(len(alle), 5 if quer else 3)
    reihen = math.ceil(len(alle) / spalten)
    breite = b * (0.52 if quer and dabei else 0.9)
    g = int(min(breite / spalten, h * (0.36 if quer else 0.22) / reihen, 330))
    linie = wasserlinie(0, b, h) if quer else h * 0.66
    # Wer nicht mitgezaehlt wird, steht oder schwimmt am Rand
    for k, (z, a) in enumerate(dabei):
        x, gg = b * ((0.13, 0.87)[k] if quer else (0.3, 0.72)[k]), 330 if quer else 420
        y = linie if quer else h * 0.62
        if ort == "fluss":
            stelle = wasserplaetze([(z, a, 1)], [(x, y, gg)], b, h)[0]
            if not quer:
                stelle = (x, stelle[1] - linie + h * 0.66, gg)
            figur(bild, z, "schwimmen", *stelle, t, zeit, dauer, k, mund)
        else:
            figur(bild, z, a if schwebt else "stehen", x, h * 0.69, gg, t, zeit, dauer, k, mund)
    if ort == "fluss":
        wellen(bild, zeit, int(linie), (34, 112, 184), 10, 0)
    for k, (z, _) in enumerate(alle):
        q = (t - 0.3 - k * min(0.45, dauer * 0.6 / len(alle))) / 0.3
        if q <= 0:
            continue
        reihe = k // spalten
        in_reihe = spalten if reihe < reihen - 1 else len(alle) - spalten * (reihen - 1)
        x = b / 2 + (k % spalten - (in_reihe - 1) / 2) * g * 1.08
        gg = g * (0.4 + 0.6 * sanft(q))
        wippen = math.sin(t * 2.2 + k)
        if ort == "fluss":
            unter = z == "🐟"
            y = (linie if quer else h * 0.74) + (g * 0.32 if unter else -g * 0.22) + reihe * g * 0.95 + 8 * wippen
        elif schwebt:
            y = h * (0.62 if ort == "unterwasser" else 0.34) + (reihe - (reihen - 1) / 2) * g * 1.05 + 14 * wippen
        else:
            y = h * (0.8 if quer else 0.9) - g * 0.5 - (reihen - 1 - reihe) * g * 0.85 - abs(wippen) * 6
        setze(bild, z, x, y, gg, 3 * wippen)


def bild_bei(szene, t, dauer, b, h, lage, mund=0.0):
    """lage: zeit = Sekunden seit Ortswechsel, auf/zu = Blende, bekannt = Figuren der Szene davor."""
    ort, figuren, effekt, denk, _ = vorbereiten(szene)
    sitze = lage.get("sitze", {})
    zeit, bekannt = lage["zeit"] + t, lage["bekannt"]
    bild = grund(ort, b, h).copy()
    zaehlen = any(n > 1 for _, _, n in figuren)
    tiere = not zaehlen and not any(z in "🦋🐟🐦🐠" for z, _, _ in figuren)
    umgebung(bild, ort, zeit, min(1.0, zeit / 20), tiere)
    haupt = (b / 2, h * 0.65, 400)
    flitzt = re.search(VORBEI, szene.get("text", "").lower())
    if zaehlen and flitzt:
        # Zum Mitzaehlen flitzt eines nach dem anderen vorbei, moeglichst beim gesprochenen Zahlwort
        alle = [z for z, _, n in figuren for _ in range(n)][:10]
        zahl = lage.get("zahlzeiten") or []
        abstand = max(0.5, min(1.5, (dauer - 4.0) / max(1, len(alle) - 1)))
        for k, z in enumerate(alle):
            beginn = zahl[k] - 0.5 if k < len(zahl) else 0.4 + k * abstand
            durchflitzen(bild, z, t, beginn, h * (0.55 + 0.12 * (k % 3)), 260, zeit, k)
    elif zaehlen:
        zaehlbild(bild, figuren, ort, t, zeit, dauer, mund)
    else:
        benni = figuren[0][0] == BENNI
        stellen = plaetze(len(figuren), b, h, benni)
        if ort == "fluss":
            stellen = wasserplaetze(figuren, stellen, b, h)
        quer = b > h
        erste = [(m.start(), z) for z, _, _ in figuren if z in NAMEN
                 for m in [re.search(NAMEN[z], szene.get("text", "").lower())] if m]
        ziel = figuren[0][0]
        if effekt in ("tropfen", "platsch"):  # Wasser spritzt bei dem, der sich schuettelt oder taucht
            wer = [f["emoji"] for f in szene.get("figuren", [])  # im Original, denn im Fluss wird daraus "schwimmen"
                   if f.get("aktion") in ("schuetteln", "tauchen")]
            ziel = wer[-1] if wer and wer[-1] in [z for z, _, _ in figuren] else (min(erste)[1] if erste else ziel)
        flitzer = genannt(flitzt.string[:flitzt.end()], figuren) if flitzt else None
        for k, ((z, a, _), (x, y, g)) in enumerate(zip(figuren, stellen)):
            if z == flitzer and ort not in ("fluss",):
                durchflitzen(bild, z, t, lage.get("wann") or 0.6, y, g, zeit, k)
                continue
            if ort == "unterwasser" and a in ("stehen", "laufen"):
                a = "schwimmen"
            if z in bekannt and a in ("laufen", "fallen"):
                a = "stehen"  # war schon da, kommt nicht noch einmal herein
            if (z, ort) in AM_HIMMEL_SCHON:
                continue  # Sonne oder Mond sind im Hintergrund schon zu sehen, nicht doppelt
            if ort == "fluss" and a == "fliegen":  # deutlich ueber das Wasser
                y -= 60 if quer else h * 0.34
            if z in HIMMELSDINGE:
                x, y, g = x, h * (0.3 if quer else 0.36), g * 0.7
            if z in sitze:
                ding_, zustand = sitze[z]
                boden = wasserlinie(k, b, h) + 30 if ort == "fluss" else y + g * 0.48 + 8
                oben = sitz_zeichnen(bild, ding_, x, boden, g)
                a = "stehen" if a in ("schwimmen", "laufen", "tauchen") else a
                unten = boden - 8 - g * 0.48 if ort != "fluss" else wasserlinie(k, b, h) - g * 0.3
                weit = g * 0.95
                if zustand == "drauf":
                    y = oben - g * 0.48 + 6
                elif zustand == "absprung":    # ein grosser Satz vom Sitz herunter
                    q = min(1.0, max(0.0, (t - lage.get("wann", 0.8)) / 0.9))
                    x += weit * q
                    y = (oben - g * 0.48 + 6) * (1 - q) + unten * q - 260 * 4 * q * (1 - q)
                    a = "stehen"
                else:                          # ist schon heruntergesprungen
                    x, y = x + weit, unten
            if a == "tauchen" and ort == "fluss":
                pos = untertauchen(bild, z, x, y, g, t, zeit, dauer, k, mund, lage.get("wann"),
                                   wasserlinie(k, b, h))
            else:
                pos = figur(bild, z, a, x, y, g, t, zeit, dauer, k, mund, bool(bekannt) and z not in bekannt)
            if z == ziel:
                haupt = (*pos, g)
            # Wasser vor die Figuren, sobald alle einer Reihe gezeichnet sind
            if ort == "fluss" and (k == len(figuren) - 1 or wasserlinie(k + 1, b, h) != wasserlinie(k, b, h)):
                wellen(bild, zeit, int(wasserlinie(k, b, h)), (34, 112, 184), 10, k)
                for m, (mz, ma, _) in enumerate(figuren[:k + 1]):
                    if ma == "tauchen" and wasserlinie(m, b, h) == wasserlinie(k, b, h):
                        ringe(bild, stellen[m][0], wasserlinie(m, b, h), stellen[m][2], t, lage.get("wann"), dauer)
                for m in range(k + 1):
                    if figuren[m][0] == "🐟" and wasserlinie(m, b, h) == wasserlinie(k, b, h):
                        fx, fy, fg = stellen[m]
                        figur(bild, "🐟", "schwimmen", fx, fy, fg, t, zeit, dauer, m)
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


def sitze_weiter(vorher, info, text):
    """Sitzen gilt nur fuer die Szene, die es sagt. Ausnahme: der Sprung vom Sitz in der Szene danach."""
    _, figuren, _, _, neu = info
    jetzt = {z: (d, "drauf") for z, d in neu.items()}
    if re.search(WEG, text.lower()):
        wer = genannt(text.lower()[:re.search(r"(spring|h\u00fcpf)", text.lower()).start()], figuren)
        if vorher.get(wer, ("", ""))[1] == "drauf":
            jetzt[wer] = (vorher[wer][0], "absprung")
    return jetzt


def lagen(szenen, wahl, dauer=None):
    """Aufeinanderfolgende Szenen am selben Ort bilden eine durchgehende Einstellung."""
    info = [vorbereiten(szenen[i]) for i in wahl]
    zeit, ergebnis, sitze = 0.0, [], {}
    for n, i in enumerate(wahl):
        auf = n == 0 or info[n - 1][0] != info[n][0]
        zu = n == len(wahl) - 1 or info[n + 1][0] != info[n][0]
        zeit = 0.0 if auf else zeit
        bekannt = set() if auf else {z for z, _, _ in info[n - 1][1]}
        sitze = sitze_weiter(sitze if not auf else {}, info[n], str(szenen[i].get("text") or ""))
        ergebnis.append({"zeit": zeit, "auf": auf, "zu": zu, "bekannt": bekannt, "sitze": sitze})
        zeit += (dauer or dauer_von)(i)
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
                offen[ziel] = min(1.0, 0.45 + 0.55 * l / spitze)  # waehrend Benni spricht immer sichtbar offen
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
