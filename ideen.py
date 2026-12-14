"""Arbeiter 1: Ideen. Denkt sich Thema und Geschichte aus und schreibt sie nach geschichte.json.
Sieht nie ein Bild oder Video."""
import datetime, json
from video import skript

if __name__ == "__main__":
    s = skript(datetime.date.today().weekday())
    json.dump(s, open("geschichte.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(s, ensure_ascii=False, indent=1))
