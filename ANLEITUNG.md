# Einmalige Einrichtung

1. YouTube-Kanal erstellen und in YouTube Studio auf "Speziell für Kinder" stellen.
2. buffer.com: kostenloses Konto, YouTube-Kanal verbinden, unter publish.buffer.com/settings/api einen API-Key erstellen.
3. aistudio.google.com: kostenlosen Gemini-API-Key erstellen.
4. github.com: ein ÖFFENTLICHES Repository anlegen und diese Dateien hochladen (Ordnerstruktur beibehalten).
5. Im Repository: Settings > Secrets and variables > Actions > GEMINI_API_KEY und BUFFER_API_KEY anlegen.
6. Actions > "Tägliches Lernvideo" > Run workflow (Haken "nur testen" lassen). Video unter "Artifacts" ansehen.
7. Passt alles, noch einmal ohne Haken starten. Danach läuft es täglich von selbst.

Die Keys nie in eine Datei oder in einen Chat schreiben. Videos sind im öffentlichen Repository für jeden sichtbar.
