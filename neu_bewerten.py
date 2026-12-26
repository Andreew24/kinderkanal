"""Einen alten Befund nach der milderen Regel neu bewerten (ohne Gemini, kostet nichts).

    python neu_bewerten.py ORDNER

Im ORDNER liegt befund.json vom Pruefer. Grobe Fehler stoppen weiter, Mund und kleine Bewegungen nicht.
Die Pruefsummen bleiben, der Poster postet also nur genau die Dateien, die der Pruefer gesehen hat.
"""
import json, os, sys
from pruefer import freigabe, ist_grob

if __name__ == "__main__":
    datei = os.path.join(sys.argv[1] if len(sys.argv) > 1 else ".", "befund.json")
    befund = json.load(open(datei, encoding="utf-8"))
    for m in befund["maengel"]:
        if m.get("art") == "bild":
            m["grob"] = ist_grob(m["problem"], m.get("grob"))
        print(("GROB   " if m.get("art") == "ton" or m.get("grob") else "Hinweis") + f" {m['film']} {m['nr'] + 1}: {m['problem']}")
    befund["freigegeben"] = bool(befund["maengel"]) and freigabe(befund["maengel"]) or befund["freigegeben"]
    if befund.get("hinweis", "").startswith("Prüfung nicht möglich"):
        befund["freigegeben"] = False
    befund["hinweis"] = "Nach der milderen Regel neu bewertet."
    json.dump(befund, open(datei, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("FREIGEGEBEN" if befund["freigegeben"] else "Weiter nicht freigegeben (grobe Fehler)")
    if os.environ.get("GITHUB_OUTPUT"):
        open(os.environ["GITHUB_OUTPUT"], "a").write(f"ok={'true' if befund['freigegeben'] else 'false'}\n")
