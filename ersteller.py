"""Arbeiter 2: Ersteller. Macht aus geschichte.json Zeichnungen, Animation, Sprache und Video.

    python ersteller.py erstellen geschichte.json
    python ersteller.py nachbessern befund.json

Eigene Zwischendateien (Ton, Zeiten, aktuelle Geschichte) liegen in werkstatt/.
Dem Pruefer gibt er nur fertig/ weiter: video.mp4, short.mp4 und den gesprochenen Text (texte.json).
"""
import glob, json, os, shutil, sys, types
import animation, video

WERKSTATT = os.path.abspath("werkstatt")
FERTIG = os.path.abspath("fertig")


def zustand_speichern(s):
    json.dump(s, open("geschichte.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({i: [[w.word, w.start, w.end] for w in ws] for i, ws in video.GEHOERT.items()},
              open("gehoert.json", "w", encoding="utf-8"), ensure_ascii=False)


def zustand_laden():
    s = json.load(open("geschichte.json", encoding="utf-8"))
    for i, ws in json.load(open("gehoert.json", encoding="utf-8")).items():
        video.GEHOERT[int(i)] = [types.SimpleNamespace(word=a, start=b, end=c) for a, b, c in ws]
    return s


def fertigstellen(s):
    """Langes Video und Short rendern und mit dem gesprochenen Text nach fertig/ legen."""
    szenen = s["szenen"]
    lang = video.rendern(szenen, list(range(len(szenen))), True, "lang")
    ab = max(0, min(int(s.get("short_ab", 0)), len(szenen) - 10))
    wahl, summe = [], 0
    for i in range(ab, len(szenen)):
        wahl.append(i)
        summe += animation.dauer_von(i)
        if summe >= 58:
            break
    kurz = video.rendern(szenen, wahl, False, "kurz")
    print(f"Lang: {lang:.0f} s, Short: {kurz:.0f} s", flush=True)
    for f in glob.glob("lang*.mp4") + glob.glob("kurz*.mp4"):
        os.remove(f)
    shutil.rmtree(FERTIG, ignore_errors=True)
    os.makedirs(FERTIG)
    shutil.move("video.mp4", FERTIG)
    shutil.move("short.mp4", FERTIG)
    texte = {"titel": s["titel"],
             "lang": [{"nr": i, "text": sz["text"]} for i, sz in enumerate(szenen)],
             "kurz": [{"nr": i, "text": szenen[i]["text"]} for i in wahl]}
    json.dump(texte, open(os.path.join(FERTIG, "texte.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    zustand_speichern(s)


def erstellen(s):
    video.bildpruefung(s)  # eigene Vorab-Kontrolle am Storyboard
    alles_sprechen(s)
    fertigstellen(s)


def alles_sprechen(s):
    szenen = s["szenen"]
    stimmen = [video.sprechen([sz["text"] for sz in szenen[start:start + 15]], start)
               for start in range(0, len(szenen), 15)]  # ein Sprachaufruf je 15 Szenen (Gratis-Grenze)
    if len(set(stimmen)) > 1:  # mitten im Video auf eine Ersatzstimme gewechselt: alles mit derselben Stimme
        print(f"::warning::Stimme gewechselt ({', '.join(stimmen)}), spreche alles mit {stimmen[-1]} neu", flush=True)
        for start in range(0, len(szenen), 15):
            video.sprechen([sz["text"] for sz in szenen[start:start + 15]], start)


def neu_sprechen(s, nummern):
    """Nur die genannten Szenen neu vertonen, alle in EINEM Sprachaufruf."""
    tmp = 1000
    vorher = video.stimme()
    if video.sprechen([s["szenen"][i]["text"] for i in nummern], tmp) != vorher and vorher:
        print("::warning::Andere Stimme als im Video, spreche alles neu", flush=True)
        for k in range(len(nummern)):
            video.GEHOERT.pop(tmp + k, None)
            if os.path.exists(f"ton{tmp + k}.wav"):
                os.remove(f"ton{tmp + k}.wav")
        alles_sprechen(s)
        return
    for k, i in enumerate(nummern):
        os.replace(f"ton{tmp + k}.wav", f"ton{i}.wav")
        video.GEHOERT[i] = video.GEHOERT.pop(tmp + k)


def nachbessern(s, befund):
    """Behebt, was der Pruefer gemeldet hat. Bleibt nichts zu tun, endet der Ablauf hier."""
    szenen = s["szenen"]
    maengel = [m for m in befund.get("maengel") or [] if isinstance(m.get("nr"), int) and 0 <= m["nr"] < len(szenen)]
    if not maengel:
        sys.exit("Der Pruefer hat nicht freigegeben, aber keine behebbaren Maengel genannt")
    bild, antwort = {}, None
    for m in maengel:
        if m.get("art") != "ton":
            bild.setdefault(m["nr"], []).append(m["problem"])
    neu_ton = {m["nr"] for m in maengel if m.get("art") == "ton"}
    geaendert = set(neu_ton)
    if bild:
        auftrag = {nr: {"szene": szenen[nr], "probleme": p} for nr, p in bild.items()}
        try:
            antwort = video.gemini(
                "Ein unabhängiger Prüfer hat sich das fertige Kindervideo angesehen und meldet bei diesen Szenen, dass "
                "Bild und gesprochener Satz nicht zusammenpassen. Korrigiere jede gemeldete Szene so, dass das Problem "
                "verschwindet. Ändere zuerst ort, figuren, aktion, auf, effekt oder benni_sagt. Den Satz (text) änderst "
                "du nur, wenn das Bild es wirklich nicht zeigen kann; er muss natürlich klingen und zur Geschichte passen. "
                "Benni bewegt den Mund nur bei den Worten in benni_sagt: Spricht er laut Text nicht selbst, ist "
                'benni_sagt leer. Antworte als JSON: {"szenen": [{"nr": int, "szene": {vollständige korrigierte Szene}}]}. '
                f"Für die Felder der Szene gilt diese Vorgabe: {video.formvorgabe()}\n"
                f"Gemeldete Szenen:\n{json.dumps(auftrag, ensure_ascii=False)}")
        except SystemExit:
            sys.exit("Nachbessern nicht moeglich (Gemini nicht erreichbar)")
        eintraege = antwort.get("szenen") if isinstance(antwort, dict) else antwort
        if isinstance(eintraege, dict):  # {"3": {...}} statt Liste
            eintraege = [{"nr": k, "szene": v} for k, v in eintraege.items()]
        eintraege = [e for e in eintraege or [] if isinstance(e, dict)]
        ohne_nr = not any("nr" in e for e in eintraege)
        if ohne_nr and len(eintraege) == len(szenen):  # ganze Geschichte zurueck: Reihenfolge = Nummer
            eintraege = [{"nr": i, "szene": e} for i, e in enumerate(eintraege)]
        elif ohne_nr and len(eintraege) == len(bild):  # nur die gemeldeten Szenen, in derselben Reihenfolge
            eintraege = [{"nr": i, "szene": e} for i, e in zip(sorted(bild), eintraege)]
        for e in eintraege:
            nr, neu = e.get("nr"), e.get("szene") or {k: v for k, v in e.items() if k != "nr"}
            try:
                nr = int(nr)
            except (TypeError, ValueError):
                continue
            if nr in bild and isinstance(neu, dict) and neu.get("text") and isinstance(neu.get("figuren"), list) \
                    and neu != szenen[nr]:
                if neu["text"] != szenen[nr]["text"]:
                    neu_ton.add(nr)
                print(f"NACHGEBESSERT {nr + 1}: {'; '.join(bild[nr])} -> {neu['text']}", flush=True)
                szenen[nr] = neu
                geaendert.add(nr)
    if not geaendert:
        print("Antwort von Gemini:", json.dumps(antwort, ensure_ascii=False)[:3000], flush=True)
        sys.exit("Nichts nachgebessert")
    if neu_ton:
        neu_sprechen(s, sorted(neu_ton))
    fertigstellen(s)


if __name__ == "__main__":
    was, datei = sys.argv[1], os.path.abspath(sys.argv[2])
    os.makedirs(WERKSTATT, exist_ok=True)
    os.chdir(WERKSTATT)
    if was == "erstellen":
        erstellen(json.load(open(datei, encoding="utf-8")))
    elif was == "nachbessern":
        nachbessern(zustand_laden(), json.load(open(datei, encoding="utf-8")))
    else:
        sys.exit(f"Unbekannt: {was}")
