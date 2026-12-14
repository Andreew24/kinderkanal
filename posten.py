"""Arbeiter 4: Poster. Postet nur, was der Pruefer freigegeben hat, und nur genau diese Dateien.

    python posten.py ORDNER

Im ORDNER liegen video.mp4, short.mp4, befund.json (vom Pruefer) und geschichte.json (fuer Titel und Thema).
Das Hochladen selbst macht hochladen() aus video.py (Buffer), damit es nur einmal gebaut ist.
"""
import hashlib, json, os, sys
from video import hochladen

if __name__ == "__main__":
    ordner = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else ".")
    if os.environ.get("NUR_TEST") == "true":
        sys.exit("Nur Test: es wird nichts gepostet.")
    befund = json.load(open(os.path.join(ordner, "befund.json"), encoding="utf-8"))
    if not befund.get("freigegeben"):
        sys.exit("Der Pruefer hat nicht freigegeben. Es wird nichts gepostet.")
    for datei, summe in befund["pruefsummen"].items():
        if hashlib.sha256(open(os.path.join(ordner, datei), "rb").read()).hexdigest() != summe:
            sys.exit(f"{datei} ist nicht die Datei, die der Pruefer gesehen hat. Es wird nichts gepostet.")
    s = json.load(open(os.path.join(ordner, "geschichte.json"), encoding="utf-8"))
    verlauf = os.path.abspath("verlauf.txt")
    os.chdir(ordner)  # hochladen() erwartet video.mp4 und short.mp4 im aktuellen Ordner
    if hochladen(s) is False:  # kein BUFFER_API_KEY: nichts gepostet, Verlauf bleibt
        sys.exit(0)
    open(verlauf, "a", encoding="utf-8").write(s["thema"] + "\n")
