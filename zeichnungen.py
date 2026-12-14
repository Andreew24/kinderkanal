"""Alles ist selbst gezeichnet: Tiere als bewegliche Figuren, Dinge und Landschaft. Keine Emojis."""
import math
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFilter
from biber import CW, CH, RAND, biber, drehe, oval, glied, schwimmfuss, schritt, bodenlaenge, paddeln

W = (255, 255, 255)


def auge(d, x, y, r, t, zu=False):
    if zu or t % 3.4 > 3.25:
        d.arc((x - r, y - r, x + r, y + r), 0, 180, fill=RAND, width=10)
        return
    oval(d, (x, y), r, r * 1.18, W)
    p = r * 0.62
    d.ellipse((x - p + r * 0.3, y - p, x + p + r * 0.3, y + p), fill=(35, 25, 20))
    d.ellipse((x + r * 0.35, y - p * 0.75, x + r * 0.35 + p * 0.55, y - p * 0.2), fill=W)


def vieleck(d, punkte, farbe, rand=RAND):
    d.polygon(punkte, fill=farbe)
    d.line(punkte + punkte[:2], fill=rand, width=7, joint="curve")


def mundoval(d, x, y, breit, mund):
    d.ellipse((x - breit / 2, y, x + breit / 2, y + 12 + 55 * mund), fill=(120, 45, 50), outline=RAND, width=6)


# ---------- Tiere (alle schauen nach rechts) ----------

def ente(d, t, art, mund, hoch, gang=0.0, stark=1.0):
    gelb, dunkel, orange = (255, 212, 60), (232, 180, 35), (245, 140, 30)
    for x, v in ((470, math.pi), (580, 0)):
        winkel, laenge, offen = 0.0, 85, 0.5
        if art == "schwimmen":
            w = paddeln(t, v, 0.8)
            winkel, offen = 28 * math.sin(w), max(0.0, math.cos(w))
        elif art == "laufen":
            winkel, hub = schritt(gang + v)
            winkel *= stark
            laenge = bodenlaenge(85, winkel, hub * stark)
        fuss = glied(d, (x, 560), winkel, laenge, 28, orange)
        schwimmfuss(d, fuss, winkel - 62, offen, orange)
    vieleck(d, [(300, 420), (170, 320 + 12 * math.sin(t * 3)), (260, 500)], gelb)
    oval(d, (480, 470), 240, 160, gelb)
    if art in ("winken", "fliegen", "huepfen"):
        fluegel = -12 * stark + 26 * stark * math.sin(t * 7)
    else:
        fluegel = 3 * math.sin(t * 1.8)
    oval(d, drehe([(-120, 20)], (540, 430), fluegel)[0], 135, 72, dunkel, fluegel)
    kx, ky = 690, 270 + 8 * math.sin(t * 2.6)
    oval(d, (kx, ky), 140, 132, gelb)
    vieleck(d, [(kx + 110, ky + 2), (kx + 260, ky + 28), (kx + 112, ky + 46)], orange)
    vieleck(d, [(kx + 112, ky + 46), (kx + 225, ky + 52 + 55 * mund), (kx + 105, ky + 75 + 20 * mund)], orange)
    auge(d, kx + 45, ky - 25, 34, t, art == "schlafen")
    oval(d, (kx + 40, ky + 45), 26, 17, (255, 160, 130), rand=None)


def frosch(d, t, art, mund, hoch, gang=0.0, stark=1.0):
    gruen, dunkel, hell = (105, 190, 70), (70, 150, 50), (205, 235, 140)
    for x, farbe, v in ((390, dunkel, 1), (450, gruen, 0)):
        oben = 80 - 60 * hoch  # beim Sprung strecken sich die Hinterbeine
        knie = glied(d, (x, 520), oben, 130, 62, farbe)
        fuss = glied(d, knie, -70 + 45 * hoch, 120, 44, farbe)
        schwimmfuss(d, fuss, -80 + 50 * hoch, 0.5, farbe)
    oval(d, (540, 480), 225, 165, gruen, -12)
    oval(d, (585, 525), 150, 92, hell, -12, None)
    kx, ky = 650, 340 + 6 * math.sin(t * 2.4)
    oval(d, (kx, ky), 175, 130, gruen)
    for ax in (kx - 60, kx + 75):
        oval(d, (ax, ky - 112), 70, 68, gruen)
        auge(d, ax + 5, ky - 115, 44, t + ax * 0.001, art == "schlafen")
    if mund > 0.1:
        mundoval(d, kx + 55, ky + 20, 150, mund)
    else:
        d.arc((kx - 40, ky - 50, kx + 150, ky + 60), 25, 140, fill=RAND, width=10)
    for x in (kx - 45, kx + 135):
        oval(d, (x, ky + 20), 28, 18, (245, 150, 130), rand=None)
    arm = -18 + stark * (-92 + 20 * math.sin(t * 7)) if art == "winken" else -18 - 45 * hoch
    hand = glied(d, (640, 500), arm, 140, 40, gruen)
    schwimmfuss(d, hand, arm - 20, 0.6, gruen)


def fisch(d, t, art, mund, hoch, gang=0.0, stark=1.0):
    blau, dunkel, hell = (70, 160, 225), (45, 120, 190), (160, 215, 250)
    schlag = math.sin(t * 3.6)
    vieleck(d, [(300, 420), (130 + 30 * abs(schlag), 280 + 35 * schlag), (200, 420), (130 + 30 * abs(schlag), 560 + 35 * schlag)], dunkel)
    vieleck(d, [(430, 300), (560, 180), (640, 290)], dunkel)
    oval(d, (550, 420), 290, 175, blau)
    oval(d, (590, 485), 190, 80, hell, 0, None)
    for k in range(3):
        d.arc((360 + k * 80, 350, 450 + k * 80, 480), -60, 60, fill=dunkel, width=9)
    oval(d, drehe([(-70, 0)], (560, 450), 14 * math.sin(t * 3.6 - 1.2))[0], 85, 42, dunkel, 14 * math.sin(t * 3.6 - 1.2))
    auge(d, 710, 365, 48, t)
    mundoval(d, 790, 450, 60, mund)


def hase(d, t, art, mund, hoch, gang=0.0, stark=1.0):
    fell, dunkel, hell = (205, 190, 180), (172, 155, 145), (245, 238, 232)
    for x, farbe in ((430, dunkel), (470, fell)):
        fuss = glied(d, (x, 520), 25 + 40 * hoch, 110, 70, farbe)
        oval(d, (fuss[0] + 55, fuss[1] + 14), 92, 32, farbe)
    oval(d, (280, 430), 68, 68, hell)
    oval(d, (490, 465), 215, 165, fell, -14)
    oval(d, (545, 510), 130, 90, hell, -14, None)
    kx, ky = 700, 320 + 6 * math.sin(t * 3)
    for dx, v, farbe in ((-75, 0, dunkel), (15, 1.4, fell)):
        neig = -12 + dx * 0.1 + 7 * math.sin(t * 2.2 + v) - 20 * hoch
        mitte = drehe([(0, -132)], (kx + dx, ky - 70), neig)[0]
        oval(d, mitte, 46, 112, farbe, neig)
        oval(d, mitte, 21, 80, (245, 175, 185), neig, None)
    oval(d, (kx, ky), 140, 128, fell)
    oval(d, (kx + 75, ky + 45), 82, 58, hell)
    auge(d, kx + 35, ky - 30, 34, t, art == "schlafen")
    oval(d, (kx + 132, ky + 22), 24, 18, (235, 130, 150))
    mundoval(d, kx + 90, ky + 68, 55, mund)
    for dy in (38, 58):
        d.line([(kx + 110, ky + dy), (kx + 225, ky + dy - 6)], fill=(110, 95, 90), width=4)
    arm = -10 + stark * (-105 + 20 * math.sin(t * 7)) if art == "winken" else -10 - 40 * hoch
    if art == "laufen":
        arm = -10 + 24 * stark * math.sin(gang)
    hand = glied(d, (640, 500), arm, 130, 48, fell)
    oval(d, (hand[0] + 8, hand[1] + 6), 34, 27, hell)


def fuchs(d, t, art, mund, hoch, gang=0.0, stark=1.0):
    fell, dunkel, hell, socke = (235, 115, 35), (195, 90, 25), (255, 245, 230), (90, 50, 35)
    def bein(x, v, farbe):
        winkel, hub = schritt(gang + v) if art == "laufen" else (0.0, 0.0)
        winkel *= stark * 0.85
        fuss = glied(d, (x, 510), winkel, bodenlaenge(150, winkel, hub * stark), 55, farbe)
        oval(d, (fuss[0] + 18, fuss[1] + 10), 46, 24, socke)

    bein(430, math.pi, dunkel)
    bein(640, 0.3, dunkel)
    sw = 30 + 9 * math.sin(t * 2.6)
    oval(d, drehe([(-160, 0)], (340, 450), sw)[0], 190, 92, fell, sw)
    oval(d, drehe([(-290, 0)], (340, 450), sw)[0], 72, 56, hell, sw)
    oval(d, (500, 445), 225, 135, fell, -6)
    oval(d, (545, 495), 150, 72, hell, -8, None)
    bein(395, 0, fell)
    bein(605, math.pi + 0.3, fell)
    kx, ky = 720, 300 + 6 * math.sin(t * 3)
    for dx in (-95, 25):
        vieleck(d, [(kx + dx - 45, ky - 75), (kx + dx - 10, ky - 235), (kx + dx + 75, ky - 100)], fell)
        d.polygon([(kx + dx - 18, ky - 100), (kx + dx - 6, ky - 185), (kx + dx + 40, ky - 110)], fill=socke)
    oval(d, (kx, ky), 145, 128, fell)
    vieleck(d, [(kx - 30, ky + 20), (kx + 235, ky + 38), (kx + 60, ky + 110)], hell)
    auge(d, kx + 40, ky - 30, 33, t, art == "schlafen")
    oval(d, (kx + 222, ky + 34), 28, 23, (50, 30, 30))
    mundoval(d, kx + 110, ky + 68, 62, mund)


# Groesse neben Benni und Lage der Fuesse (Anteil der Bildhoehe), damit alle auf demselben Boden stehen
MASS = {"🦫": (1.0, 0.84), "🦆": (1.05, 0.96), "🐸": (1.02, 0.95), "🐟": (1.0, 0.74), "🐇": (1.1, 0.92), "🦊": (1.2, 0.93)}
TIERE = {"🦆": ente, "🐸": frosch, "🐟": fisch, "🐇": hase, "🦊": fuchs}
FIGUREN = {"🦫": "Biber Benni", "🦆": "Ente", "🐸": "Frosch", "🐟": "Fisch", "🐇": "Hase", "🦊": "Fuchs"}


def tier(z, breite, t, art="stehen", mund=0.0, hoch=0.0, gang=0.0, stark=1.0):
    if z == "🦫":
        return biber(breite, t, art, mund, gang, stark)
    bild = Image.new("RGBA", (CW, CH))
    TIERE[z](ImageDraw.Draw(bild), t, art, mund, hoch, gang, stark)
    return bild.resize((breite, breite * CH // CW), Image.LANCZOS, reducing_gap=2.0)


# ---------- Dinge und Landschaft, Zeichenflaeche 400 x 400 ----------

def _stern(d, x, y, r, farbe, rand=None):
    p = [(x + (r if k % 2 == 0 else r * 0.45) * math.sin(k * math.pi / 5),
          y - (r if k % 2 == 0 else r * 0.45) * math.cos(k * math.pi / 5)) for k in range(10)]
    d.polygon(p, fill=farbe)
    if rand:
        d.line(p + p[:2], fill=rand, width=8, joint="curve")


def _wolken(d, teile, farbe, rand):
    for x, y, r in teile:
        d.ellipse((x - r - 8, y - r - 8, x + r + 8, y + r + 8), fill=rand)
    for x, y, r in teile:
        d.ellipse((x - r, y - r, x + r, y + r), fill=farbe)


def sonne(d):
    for k in range(12):
        a = k * math.tau / 12
        d.line([(200 + 130 * math.cos(a), 200 + 130 * math.sin(a)), (200 + 185 * math.cos(a), 200 + 185 * math.sin(a))],
               fill=(255, 190, 40), width=22)
    oval(d, (200, 200), 110, 110, (255, 214, 60), rand=(235, 160, 30))


def wolke(d):
    _wolken(d, [(105, 235, 68), (200, 185, 95), (295, 235, 70), (195, 255, 72)], W, (205, 222, 240))


def laubbaum(d):
    d.rounded_rectangle((170, 220, 230, 395), 18, fill=(140, 92, 52), outline=RAND, width=8)
    _wolken(d, [(125, 190, 78), (200, 110, 98), (280, 190, 80), (200, 205, 78)], (75, 165, 70), (45, 110, 45))


def tanne(d):
    d.rectangle((175, 320, 225, 395), fill=(120, 80, 45))
    for y, b in ((330, 150), (240, 125), (155, 95)):
        vieleck(d, [(200 - b, y), (200, y - 140), (200 + b, y)], (50, 130, 80), (30, 85, 50))


def palme(d):
    d.line([(190, 395), (215, 260), (205, 130)], fill=(160, 110, 60), width=38, joint="curve")
    for a in (-160, -120, -60, -20, 20, 180):
        oval(d, drehe([(85, 0)], (205, 125), a)[0], 100, 32, (65, 160, 70), a, (40, 110, 45))


def blase(d):
    d.ellipse((60, 60, 340, 340), outline=(220, 245, 255, 220), width=18)
    d.ellipse((120, 110, 180, 170), fill=(255, 255, 255, 220))


def pflanze(d):
    for x, neig in ((140, -16), (200, 0), (262, 16)):
        oval(d, drehe([(0, -150)], (x, 390), neig)[0], 34, 160, (80, 170, 90), neig, (45, 115, 60))


def schmetterling(d):
    for x, y, rx, ry in ((125, 150, 90, 85), (275, 150, 90, 85), (140, 265, 68, 62), (260, 265, 68, 62)):
        oval(d, (x, y), rx, ry, (255, 150, 45))
        d.ellipse((x - 25, y - 25, x + 25, y + 25), fill=(255, 225, 90))
    oval(d, (200, 205), 22, 120, (80, 55, 40))


def vogel(d):
    oval(d, (185, 225), 120, 95, (80, 170, 235))
    oval(d, (270, 160), 78, 75, (80, 170, 235))
    oval(d, (165, 215), 80, 45, (45, 125, 195), -25)
    vieleck(d, [(338, 150), (392, 172), (338, 192)], (250, 160, 35))
    auge(d, 290, 145, 22, 0)
    vieleck(d, [(80, 210), (15, 150), (90, 265)], (45, 125, 195))


def _blume(d, blatt, mitte):
    d.line([(200, 210), (200, 395)], fill=(60, 140, 60), width=20)
    oval(d, (245, 320), 50, 22, (80, 165, 70), -30)
    for k in range(6):
        oval(d, drehe([(78, 0)], (200, 160), k * 60)[0], 70, 48, blatt, k * 60)
    oval(d, (200, 160), 52, 52, mitte)


def blume(d):
    _blume(d, W, (255, 200, 40))


def tulpe(d):
    _blume(d, (240, 100, 140), (255, 215, 80))


def laub(d):
    vieleck(d, [(60, 200), (140, 110), (260, 105), (350, 200), (260, 290), (140, 290)], (120, 185, 60), (75, 125, 35))
    d.line([(40, 200), (320, 200)], fill=(75, 125, 35), width=10)


def hand(d):
    oval(d, (200, 250), 85, 95, (150, 94, 52))
    for x, y in ((125, 140), (180, 105), (240, 115), (295, 170)):
        oval(d, (x, y), 34, 52, (150, 94, 52))


def schlaf(d):
    for x, y, g in ((50, 250, 120), (190, 140, 95), (290, 60, 70)):
        d.line([(x, y), (x + g, y), (x, y + g), (x + g, y + g)], fill=(110, 140, 255), width=26, joint="curve")


def funke(d):
    p = [(200 + (180 if k % 2 == 0 else 40) * math.sin(k * math.pi / 4),
          200 - (180 if k % 2 == 0 else 40) * math.cos(k * math.pi / 4)) for k in range(8)]
    vieleck(d, p, (255, 240, 120), (240, 180, 40))


def stern(d):
    _stern(d, 200, 210, 185, (255, 215, 55), (225, 160, 25))


def herz(d):
    p = [(200 + 11 * 16 * math.sin(a) ** 3,
          185 - 11 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))
         for a in (k / 60 * math.tau for k in range(60))]
    vieleck(d, p, (235, 60, 85), (170, 30, 55))


def note(d):
    d.line([(235, 310), (235, 70), (320, 130)], fill=(95, 60, 170), width=28, joint="curve")
    oval(d, (180, 315), 68, 52, (95, 60, 170), -20)


def tropfen(d):
    vieleck(d, [(200, 30), (100, 230), (300, 230)], (85, 185, 245), (40, 130, 200))
    oval(d, (200, 260), 105, 105, (85, 185, 245), rand=(40, 130, 200))
    d.polygon([(200, 45), (108, 228), (292, 228)], fill=(85, 185, 245))
    d.ellipse((140, 225, 180, 285), fill=(210, 240, 255))


def spritzer(d):
    for x, y, g in ((110, 130, 55), (250, 90, 70), (290, 260, 50), (150, 290, 60)):
        d.ellipse((x - g, y - g, x + g, y + g), fill=(120, 200, 250), outline=(50, 140, 210), width=8)


def ast(d):
    d.rounded_rectangle((35, 165, 320, 275), 30, fill=(150, 98, 55), outline=RAND, width=9)
    oval(d, (322, 220), 40, 55, (222, 184, 135))
    d.arc((304, 193, 340, 247), 0, 360, fill=(170, 120, 75), width=6)
    d.line([(150, 170), (200, 85)], fill=(150, 98, 55), width=30)
    oval(d, (222, 75), 45, 24, (110, 180, 60), -35)


def apfel(d):
    for x in (155, 245):
        oval(d, (x, 235), 100, 125, (220, 50, 50), rand=(150, 25, 30))
    d.ellipse((130, 130, 270, 340), fill=(220, 50, 50))
    d.line([(200, 130), (212, 55)], fill=(110, 70, 40), width=18)
    oval(d, (260, 75), 52, 25, (90, 170, 60), -25)


def erdbeere(d):
    vieleck(d, [(70, 140), (200, 100), (330, 140), (290, 270), (200, 375), (110, 270)], (225, 45, 65), (150, 20, 40))
    for x, y in ((140, 180), (210, 170), (275, 185), (165, 245), (245, 250), (205, 305)):
        d.ellipse((x - 9, y - 12, x + 9, y + 12), fill=(255, 225, 110))
    for a in (-150, -110, -70, -30):
        oval(d, drehe([(55, 0)], (200, 130), a)[0], 62, 24, (80, 160, 60), a)


def moehre(d):
    vieleck(d, [(140, 130), (265, 135), (195, 385)], (245, 135, 30), (175, 85, 15))
    for y in (190, 250):
        d.line([(170, y), (215, y + 6)], fill=(175, 85, 15), width=8)
    for a in (-125, -90, -55):
        oval(d, drehe([(62, 0)], (200, 130), a)[0], 68, 22, (85, 165, 60), a)


def stein(d):
    vieleck(d, [(40, 330), (80, 200), (170, 130), (280, 150), (360, 260), (355, 330)], (150, 160, 172), (95, 102, 115))
    d.line([(120, 220), (185, 170)], fill=(200, 208, 218), width=18)


def bett(d):
    d.rounded_rectangle((40, 130, 75, 340), 14, fill=(150, 100, 60), outline=RAND, width=8)
    d.rounded_rectangle((60, 230, 370, 300), 18, fill=(150, 100, 60), outline=RAND, width=8)
    d.rounded_rectangle((75, 180, 355, 250), 30, fill=(110, 170, 235), outline=RAND, width=8)
    d.rounded_rectangle((85, 160, 175, 215), 25, fill=W, outline=RAND, width=8)


def haus(d):
    d.rectangle((90, 190, 310, 370), fill=(255, 225, 160), outline=RAND, width=9)
    vieleck(d, [(50, 200), (200, 60), (350, 200)], (210, 80, 60))
    d.rounded_rectangle((170, 265, 235, 370), 20, fill=(140, 92, 52), outline=RAND, width=7)
    d.rectangle((110, 230, 155, 275), fill=(150, 210, 250), outline=RAND, width=7)


def ball(d):
    oval(d, (200, 215), 160, 160, W)
    for a in (0, 120, 240):
        d.pieslice((45, 60, 355, 370), a, a + 55, fill=(230, 60, 70))
    oval(d, (200, 215), 45, 45, (255, 205, 50))


def pilz(d):
    d.rounded_rectangle((155, 215, 245, 380), 35, fill=(250, 238, 215), outline=RAND, width=8)
    d.pieslice((45, 70, 355, 350), 180, 360, fill=(220, 55, 55), outline=RAND, width=9)
    for x, y, r in ((130, 150, 24), (215, 118, 30), (285, 170, 20)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=W)


def mond(d):
    oval(d, (200, 200), 150, 150, (255, 235, 150), rand=(225, 195, 95))
    for x, y, r in ((150, 150, 30), (250, 240, 42), (135, 260, 20)):
        d.ellipse((x - r, y - r, x + r, y + r), fill=(240, 214, 125))


def planet(d):
    oval(d, (200, 200), 115, 115, (230, 160, 90))
    d.arc((25, 140, 375, 260), -15, 195, fill=(255, 225, 160), width=24)


def erde(d):
    oval(d, (200, 200), 160, 160, (70, 150, 225))
    for x, y, rx, ry, a in ((140, 140, 75, 50, -30), (255, 235, 60, 85, 20), (130, 275, 40, 28, 0)):
        oval(d, (x, y), rx, ry, (95, 180, 90), a, None)


DINGE = {"☀️": sonne, "☁️": wolke, "🌳": laubbaum, "🌲": tanne, "🌴": palme, "🫧": blase, "🌿": pflanze,
         "🦋": schmetterling, "🐦": vogel, "🌼": blume, "🌷": tulpe, "🍃": laub, "👋": hand, "💤": schlaf,
         "✨": funke, "⭐": stern, "❤️": herz, "🎵": note, "💧": tropfen, "💦": spritzer, "🪵": ast, "🍎": apfel,
         "🍓": erdbeere, "🥕": moehre, "🪨": stein, "🛏️": bett, "🏠": haus, "⚽": ball, "🍄": pilz, "🌙": mond,
         "🪐": planet, "🌍": erde}
# Dinge, die Gemini in Geschichten verwenden darf
STORY_DINGE = {"🪵": "Ast", "🍎": "Apfel", "🍓": "Erdbeere", "🥕": "Möhre", "🪨": "Stein", "🛏️": "Bett",
               "🏠": "Haus", "⚽": "Ball", "🍄": "Pilz", "🌼": "Blume", "🌳": "Baum", "⭐": "Stern", "❤️": "Herz",
               "🌙": "Mond", "☀️": "Sonne", "🦋": "Schmetterling", "🐦": "Vogel"}


@lru_cache(maxsize=None)
def ding(z):
    bild = Image.new("RGBA", (400, 400))
    DINGE[z](ImageDraw.Draw(bild))
    if z == "🫧":
        return bild
    # gleicher dunkler Rand wie bei den Tieren
    rand = Image.new("RGBA", bild.size, RAND + (0,))
    rand.putalpha(bild.getchannel("A").filter(ImageFilter.MaxFilter(9)))
    rand.alpha_composite(bild)
    return rand
