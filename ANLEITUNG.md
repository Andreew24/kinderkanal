# Kinderkanal: Anleitung

## Ziel

Ein deutscher Lernkanal für Kinder von 3 bis 6 Jahren, der von selbst läuft. Jeden Tag entsteht eine neue Geschichte mit Benni, dem Biber-Kind:

- ein langes Video (ca. 5 Minuten, quer) für YouTube
- ein Short (ca. 1 Minute, hochkant) für YouTube Shorts und TikTok

Alles ist gezeichnet und kostenlos. Niemand muss etwas von Hand machen.

## So läuft ein Video ab

1. **Geschichte:** Gemini schreibt eine Geschichte (42 bis 45 Szenen) zum Thema des Wochentags. Themen aus `verlauf.txt` werden nicht wiederholt.
2. **Prüfung:** Gemini prüft die Geschichte noch einmal auf falsche Fakten und Fehler.
3. **Bildkontrolle:** Gemini sieht sich Standbilder jeder Szene an und bessert aus, was nicht zum Satz passt (bis zu 3 Runden).
4. **Sprache:** Eine kostenlose Microsoft-Stimme („Katja“, ohne Tageslimit) liest die ganze Geschichte vor. Ein Video hat immer durchgehend eine Stimme. Wer lieber die Gemini-Stimme „Leda“ möchte, legt unter Settings → Secrets and variables → Actions → Variables die Variable `STIMME` mit dem Wert `gemini` an; fällt Gemini mittendrin aus, wird das ganze Video mit Katja neu vertont. Eine Spracherkennung prüft danach, ob jeder Satz zum Bild passt.
5. **Zeichnen:** `animation.py`, `zeichnungen.py` und `biber.py` zeichnen jede Szene. Benni bewegt den Mund nur, wenn er selbst spricht.
6. **Veröffentlichen:** Die Videos kommen als Release ins GitHub-Projekt. Buffer holt sie dort ab und stellt sie auf YouTube und TikTok.

Die Dateien:

| Datei | Aufgabe |
|---|---|
| `video.py` | Geschichte, Prüfung, Bildkontrolle, Sprache, Upload |
| `animation.py` | Orte, Bewegungen, Effekte, Video einer Szene |
| `zeichnungen.py` | Tiere und Dinge |
| `biber.py` | Benni Biber |
| `.github/workflows/taeglich.yml` | Der tägliche Ablauf |

## Wann es läuft

- **Automatisch:** Jeden Tag um 09:37 Uhr (Berliner Zeit) entsteht das Video und wird geprüft. Um 16:00 Uhr (sonst zur nächsten vollen Stunde bis 21:00 Uhr) postet der Poster es, aber nur, wenn der Prüfer es freigegeben hat. Langes Video und Short gehen auf YouTube und TikTok. Die Uhrzeit zum Posten steht in `.github/workflows/posten.yml`.
  - Warum 09:37 Uhr: Die Gratis-Grenzen von Gemini werden jeden Tag um 09:00 Uhr deutscher Zeit zurückgesetzt.
- **Von Hand:** im GitHub-Projekt unter *Actions > Tägliches Lernvideo > Run workflow*.
  - Haken **nur_test** gesetzt (Standard): Das Video wird nur erstellt und geprüft, nicht gepostet.
  - Haken weg: Das Video wird wie beim automatischen Lauf für den Poster bereitgelegt.

Nach jedem Lauf liegen `video.mp4` und `short.mp4` unter *Artifacts* zum Ansehen bereit.

## Geheime Schlüssel (Secrets)

Im GitHub-Projekt unter *Settings > Secrets and variables > Actions* anlegen:

| Name | Woher | Wofür |
|---|---|---|
| `GEMINI_API_KEY` | [aistudio.google.com](https://aistudio.google.com), kostenlos | Geschichte, Prüfung, Sprache |
| `BUFFER_API_KEY` | [publish.buffer.com/settings/api](https://publish.buffer.com/settings/api) | Upload zu YouTube und TikTok |
| `MISTRAL_API_KEY` | [console.mistral.ai](https://console.mistral.ai), Plan „Experiment“, kostenlos (Handynummer nötig) | Ersatz, wenn Gemini leer ist (1. Wahl) |
| `GROQ_API_KEY` | [console.groq.com](https://console.groq.com), kostenlos | Ersatz (2. Wahl) |
| `OPENROUTER_API_KEY` | [openrouter.ai](https://openrouter.ai), kostenlos (50 Anfragen am Tag) | Ersatz (3. Wahl) |
| `CLOUDFLARE_API_TOKEN` und `CLOUDFLARE_ACCOUNT_ID` | [dash.cloudflare.com](https://dash.cloudflare.com) > Workers AI, kostenlos | Ersatz (4. Wahl) |

Die vier Ersatz-Anbieter sind freiwillig. Jeder hinterlegte Schlüssel macht den Kanal zuverlässiger.

Fehlt `BUFFER_API_KEY`, wird nur das Video erstellt und nichts veröffentlicht.

**Schlüssel nie in eine Datei, in einen Chat oder in eine Nachricht schreiben.** Nur als Secret hinterlegen.

## Gemini: Modelle und Gratis-Grenzen

| Modell | Wofür | Aufrufe je Video |
|---|---|---|
| `gemini-flash-latest` | Geschichte, Prüfung, Bildkontrolle | 3 bis 5 |
| `gemini-3.8-flash-tts` | Sprache | 3 |

- Die Sprache ist die engste Grenze: in der Gratis-Stufe ca. 10 Aufrufe pro Tag und höchstens 3 pro Minute. Ein Video braucht 3. Also gehen etwa 3 Videos pro Tag, Tests eingerechnet.
- Das Tageskontingent wird gegen 9 Uhr (deutsche Zeit) zurückgesetzt.
- Meldet Gemini „zu viele Anfragen“ oder „nicht erreichbar“, ist meist das Kontingent aufgebraucht. Dann am nächsten Tag nach 9 Uhr neu starten.
- Die genauen Grenzen ändert Google ab und zu. Aktueller Stand: [ai.google.dev/gemini-api/docs/rate-limits](https://ai.google.dev/gemini-api/docs/rate-limits) und in AI Studio unter *Usage*.
- Ein anderes Modell für die Geschichte geht über die Umgebungsvariable `GEMINI_MODEL`.

## Automatischer Wechsel zu anderen kostenlosen Anbietern

- **Text und Bildprüfung:** Erst alle Gemini-Modelle, dann Mistral, Groq, OpenRouter, Cloudflare (nur die mit Schlüssel). Im Log steht „KI-Antwort kam von …“, wenn ein Ersatz geholfen hat. Reihenfolge änderbar mit `KI_REIHENFOLGE`.
- **Sprache:** Erst Gemini, dann die Microsoft-Stimme Katja (edge-tts, ohne Konto), zuletzt Piper (läuft direkt bei GitHub, ohne Konto und ohne Limit). Ein Video behält immer dieselbe Stimme; wechselt sie mittendrin, wird das ganze Video neu gesprochen.

## Buffer einrichten (einmalig)

1. **YouTube:** Kanal erstellen. In YouTube Studio unter *Einstellungen > Kanal > Erweiterte Einstellungen* auf **„Ja, als speziell für Kinder festlegen“** stellen.
2. **TikTok:** Konto erstellen.
3. **Buffer:** kostenloses Konto auf [buffer.com](https://buffer.com) anlegen und YouTube und TikTok verbinden.
4. **Schlüssel:** auf [publish.buffer.com/settings/api](https://publish.buffer.com/settings/api) einen API-Schlüssel erstellen und im GitHub-Projekt als Secret `BUFFER_API_KEY` speichern.
5. **Test:** einen Lauf von Hand mit Haken *nur_test* starten und das Video unter *Artifacts* ansehen.
6. Passt alles, einen Lauf ohne Haken starten und auf YouTube und TikTok nachsehen. Danach veröffentlicht der tägliche Lauf von selbst.

Was beim Upload passiert:

- YouTube: langes Video und Short, öffentlich, „Speziell für Kinder“, als KI-erstellt markiert, Kategorie Bildung.
- TikTok: der Short, als KI-erstellt markiert.
- Ist nur einer der beiden Dienste verbunden, wird nur dorthin hochgeladen.
- Nach dem Upload wird das Thema in `verlauf.txt` gespeichert.

## Gut zu wissen

- Das GitHub-Projekt muss **öffentlich** sein, damit Buffer die Videos abholen kann. Damit sind auch die Videos im Projekt für jeden sichtbar.
- Der Upload über Buffer wurde noch nie mit einem echten Konto getestet. Den ersten echten Lauf also gut beobachten.

## Wenn etwas schiefgeht (der Aufpasser)

Der Ablauf hilft sich weitgehend selbst:

- **Gemini überlastet oder Minutenlimit:** Er wartet so lange, wie Gemini es verlangt, und versucht es erneut.
- **Tageskontingent leer oder Gemini hakt dreimal:** Er weicht auf `gemini-flash-lite-latest` aus (größeres Gratis-Kontingent).
- **Prüfer lehnt ab:** Der Ersteller bessert zweimal nach. Danach startet sofort ein neuer Versuch mit neuer Geschichte, und so weiter, bis der Prüfer freigibt. Erst wenn das Gratis-Kontingent von Gemini für den Tag leer ist, ist Schluss; am nächsten Tag geht es von selbst weiter. Nach einem technischen Fehler wartet er vorher 20 Minuten.
- **Morgens kein Video fertig:** Der Aufpasser (`.github/workflows/aufpasser.yml`) startet um 12:00 Uhr einmal einen Nachholversuch. Gepostet wird trotzdem um 16:00 Uhr.
- **Heute nichts gepostet:** Um 21:30 Uhr öffnet der Aufpasser ein GitHub-Issue „Aufpasser: Heute wurde nichts gepostet“. Das kommt als Mail und in der GitHub-App. Sobald wieder gepostet wurde, schließt er es von selbst.

Was er nicht allein lösen kann: ein ungültiger Schlüssel, ein getrennter YouTube- oder TikTok-Kanal in Buffer und Fehler im Programm selbst. Dafür ist das Issue da.
