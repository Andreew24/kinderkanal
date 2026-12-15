"""Benni als Gliederpuppe: Schwanz, Beine, Schwimmfuesse, Augen und Mund bewegen sich einzeln."""
import math
from PIL import Image, ImageDraw

FELL, DUNKEL, HELL = (150, 94, 52), (112, 68, 38), (222, 184, 135)
HAUT, HAUT_HINTEN, KELLE, RAND = (92, 58, 42), (68, 42, 32), (84, 56, 46), (60, 36, 22)
CW, CH = 1100, 800  # Zeichenflaeche, Benni schaut nach rechts


def drehe(punkte, mitte, winkel):
    w = math.radians(winkel)
    c, s = math.cos(w), math.sin(w)
    return [(mitte[0] + x * c - y * s, mitte[1] + x * s + y * c) for x, y in punkte]


def oval(d, mitte, rx, ry, farbe, winkel=0, rand=RAND):
    p = [(rx * math.cos(k / 48 * math.tau), ry * math.sin(k / 48 * math.tau)) for k in range(48)]
    p = drehe(p, mitte, winkel)
    d.polygon(p, fill=farbe)
    if rand:
        d.line(p + p[:2], fill=rand, width=7, joint="curve")


def glied(d, huefte, winkel, laenge, dicke, farbe):
    """Bein vom Gelenk aus; gibt die Fussposition zurueck. 0 Grad = nach unten."""
    fuss = drehe([(0, laenge)], huefte, winkel)[0]
    d.line([huefte, fuss], fill=RAND, width=dicke + 14)
    for p in (huefte, fuss):
        d.ellipse((p[0] - dicke / 2 - 7, p[1] - dicke / 2 - 7, p[0] + dicke / 2 + 7, p[1] + dicke / 2 + 7), fill=RAND)
    d.line([huefte, fuss], fill=farbe, width=dicke)
    for p in (huefte, fuss):
        d.ellipse((p[0] - dicke / 2, p[1] - dicke / 2, p[0] + dicke / 2, p[1] + dicke / 2), fill=farbe)
    return fuss


def schwimmfuss(d, gelenk, winkel, spreizung, farbe):
    """Drei Zehen mit Schwimmhaut; spreizung 0..1 (beim Schub weit offen)."""
    offen = 18 + 30 * spreizung
    zehen = [drehe([(0, 145)], gelenk, winkel + a)[0] for a in (-offen, 0, offen)]
    zwischen = [drehe([(0, 105)], gelenk, winkel + a)[0] for a in (-offen / 2, offen / 2)]
    haut = [gelenk, zehen[0], zwischen[0], zehen[1], zwischen[1], zehen[2]]
    d.polygon(haut, fill=farbe)
    d.line(haut + haut[:2], fill=RAND, width=7, joint="curve")
    for z in zehen:
        d.line([gelenk, z], fill=RAND, width=10)
        d.ellipse((z[0] - 11, z[1] - 11, z[0] + 11, z[1] + 11), fill=RAND)


def weich(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def schritt(phase):
    """Ein Schritt: erst bleibt der Fuss am Boden und schiebt, dann schwingt er angehoben nach vorn.
    Gibt (Winkel, Hub) zurueck."""
    p = (phase / math.tau) % 1
    if p < 0.6:
        return -30 + 60 * p / 0.6, 0.0
    u = (p - 0.6) / 0.4
    return 30 - 60 * weich(u), 34 * math.sin(math.pi * u)


def bodenlaenge(hoehe, winkel, hub=0.0):
    """Beinlaenge, mit der der Fuss genau am Boden bleibt."""
    return hoehe / math.cos(math.radians(winkel)) - hub


def paddeln(t, versatz, tempo=0.9):
    """Kraeftiger Zug nach hinten, langsames Zurueckholen."""
    w = t * math.tau * tempo + versatz
    return w + 0.55 * math.sin(w)


def bein_hinten(d, t, art, x, versatz, farbe, fussfarbe, gang=0.0, stark=1.0, dy=0.0):
    huefte = (x, 500 + dy)
    if art == "schwimmen":
        w = paddeln(t, versatz)
        winkel = 52 + 38 * math.sin(w)
        fuss = glied(d, huefte, winkel, 110, 62, farbe)
        schwimmfuss(d, fuss, winkel + 12 + 24 * math.cos(w), max(0.0, math.cos(w)), fussfarbe)
        return
    winkel, hub = schritt(gang + versatz) if art == "laufen" else (0.0, 0.0)
    winkel, hub = winkel * stark, hub * stark
    fuss = glied(d, huefte, winkel, bodenlaenge(130 - dy, winkel, hub), 70, farbe)
    oval(d, (fuss[0] + 42, fuss[1] + 14), 72, 27, fussfarbe)


def pfote(d, t, art, x, versatz, farbe, gang=0.0, stark=1.0, dy=0.0):
    laenge = 125 - dy
    if art == "schwimmen":
        winkel = -25 + 22 * math.sin(paddeln(t, versatz))
    elif art == "laufen":
        winkel, hub = schritt(gang + versatz)
        winkel *= 0.8 * stark
        laenge = bodenlaenge(laenge, winkel, hub * stark)
    elif art == "winken" and versatz == 0:
        winkel = -8 + stark * (-160 + 16 * math.sin(t * 7))  # Arm hebt sich weich nach oben, Schnauze bleibt frei
        laenge += stark * 110
        x, dy = x - stark * 70, dy - stark * 45
    else:
        winkel = -8 + 2 * math.sin(t * 1.6 + versatz)
    fuss = glied(d, (x, 505 + dy), winkel, laenge, 50, farbe)
    oval(d, (fuss[0] + 8, fuss[1] + 6), 36, 28, HAUT)


def biber(breite, t, art="stehen", mund=0.0, gang=0.0, stark=1.0):
    """Bild von Benni (RGBA), breite in Pixel. mund 0..1 = wie weit offen."""
    bild = Image.new("RGBA", (CW, CH))
    d = ImageDraw.Draw(bild)
    atmen = math.sin(t * 2.4)
    w = paddeln(t, 0)
    dy = -8 * stark * abs(math.sin(gang)) if art == "laufen" else 0.0  # Koerper wippt beim Gehen

    # hintere (ferne) Beine
    bein_hinten(d, t, art, 420, math.pi, DUNKEL, HAUT_HINTEN, gang, stark, dy)
    pfote(d, t, art, 670, 0.3 if art == "laufen" else math.pi, DUNKEL, gang, stark, dy)

    # Kelle (Schwanz) schlaegt auf und ab
    ansatz = (320, 460 + dy)
    schlag = 13 * math.sin(w - 1.1) if art == "schwimmen" else 4 * math.sin(t * 1.3)
    if art == "laufen":
        schlag = 6 * stark * math.sin(gang - 0.9)  # Schwanz schwingt dem Schritt nach
    if art == "stehen" and t % 6 > 5.2:
        schlag = 14 * math.sin((t % 6 - 5.2) / 0.8 * math.pi)
    oval(d, drehe([(-150, 0)], ansatz, schlag)[0], 172, 70, KELLE, schlag)
    for k in range(-3, 4):
        x0 = -150 + k * 40
        for schraeg in (38, -38):
            d.line(drehe([(x0 - schraeg, -44), (x0 + schraeg, 44)], ansatz, schlag), fill=(120, 86, 70), width=5)

    # Koerper und Bauch
    oval(d, (505, 440 + dy), 235, 150 + 3 * atmen, FELL, -6)
    oval(d, (545, 488 + dy), 160, 84 + 2 * atmen, HELL, -8, None)

    # vordere Beine
    bein_hinten(d, t, art, 400, 0, FELL, HAUT, gang, stark, dy)

    # Kopf nickt leicht
    kx = 740 + 5 * math.sin(t * 0.7)  # schaut ein wenig umher
    ky = 300 + 4 * math.sin(t * 2.4 - 0.6) + dy * 0.6
    oval(d, (kx - 78, ky - 122), 44, 46, FELL)
    oval(d, (kx - 78, ky - 120), 23, 25, HELL, rand=None)
    oval(d, (kx, ky), 158, 142, FELL)
    oval(d, (kx + 82, ky + 48), 100, 70, HELL)

    # Augen mit Lidschlag
    for ax in (kx + 8, kx + 98):
        if art == "schlafen" or t % 3.1 > 2.95:
            d.arc((ax - 30, ky - 60, ax + 30, ky - 20), 0, 180, fill=RAND, width=10)
        else:
            oval(d, (ax, ky - 42), 31, 38, (255, 255, 255))
            d.ellipse((ax - 9, ky - 62, ax + 29, ky - 22), fill=(40, 25, 20))
            d.ellipse((ax + 11, ky - 56, ax + 23, ky - 44), fill="white")
    oval(d, (kx - 25, ky + 30), 30, 19, (236, 150, 130), rand=None)

    # Schnauze: Nase, Mund und Biberzaehne
    if mund > 0.05:  # offen: grosse dunkle Mundoeffnung mit Zunge, auch klein im Video gut zu sehen
        hoch = 30 + 80 * mund
        d.ellipse((kx + 52, ky + 58, kx + 160, ky + 72 + hoch), fill=(110, 40, 45), outline=RAND, width=6)
        d.ellipse((kx + 76, ky + 44 + hoch, kx + 136, ky + 68 + hoch), fill=(232, 120, 130))
    else:  # zu: nur eine Lippenlinie, keine dunkle Flaeche
        d.arc((kx + 62, ky + 40, kx + 150, ky + 74), 20, 160, fill=RAND, width=6)
    for zx in (kx + 80, kx + 106):
        d.rounded_rectangle((zx, ky + 66, zx + 26, ky + 110), 7, fill=(255, 252, 235), outline=RAND, width=5)
    oval(d, (kx + 112, ky + 22), 38, 27, (60, 35, 30))
    d.ellipse((kx + 96, ky + 8, kx + 112, ky + 18), fill=(150, 120, 110))
    for haar, neigung in [(36, -18), (56, 4), (76, 24)]:
        d.line([(kx + 140, ky + haar), (kx + 232, ky + haar + neigung)], fill=(90, 60, 45), width=4)

    pfote(d, t, art, 650, math.pi + 0.3 if art == "laufen" else 0, FELL, gang, stark, dy)
    return bild.resize((breite, breite * CH // CW), Image.LANCZOS, reducing_gap=2.0)
