"""Weitere kostenlose KI-Anbieter, falls alle Gemini-Modelle leer oder ueberlastet sind.

Jeder Anbieter ist nur dabei, wenn sein Schluessel als GitHub-Secret hinterlegt ist. Fehlt einer, wird er
einfach uebersprungen. Reihenfolge (aenderbar mit der Umgebungsvariable KI_REIHENFOLGE):

  mistral     MISTRAL_API_KEY       console.mistral.ai, Gratis-Plan "Experiment", kann Bilder ansehen
  groq        GROQ_API_KEY          console.groq.com, gratis, kann Bilder ansehen (hoechstens 3 je Anfrage)
  openrouter  OPENROUTER_API_KEY    openrouter.ai, gratis-Modelle (":free"), 50 Anfragen am Tag
  cloudflare  CLOUDFLARE_API_TOKEN  dash.cloudflare.com, Workers AI, 10.000 "Neurons" am Tag
              + CLOUDFLARE_ACCOUNT_ID

Alle sprechen dieselbe Sprache (OpenAI-Format), darum reicht eine Funktion fuer alle.
Sprache: piper() ist die letzte Ersatzstimme. Sie laeuft auf dem Rechner von GitHub selbst und hat kein Limit.
"""
import base64, io, json, os, re, subprocess, sys, time, urllib.error, urllib.request

ANBIETER = {
    "mistral": {"url": "https://api.mistral.ai/v1/chat/completions", "schluessel": "MISTRAL_API_KEY",
                "modell": os.environ.get("MISTRAL_MODEL") or "mistral-small-latest", "bilder": 8},
    "groq": {"url": "https://api.groq.com/openai/v1/chat/completions", "schluessel": "GROQ_API_KEY",
             "modell": os.environ.get("GROQ_MODEL") or "qwen/qwen3.8-27b", "bilder": 3},
    "openrouter": {"url": "https://openrouter.ai/api/v1/chat/completions", "schluessel": "OPENROUTER_API_KEY",
                   "modell": os.environ.get("OPENROUTER_MODEL") or "openrouter/free", "bilder": 4},
    "cloudflare": {"url": "https://api.cloudflare.com/client/v4/accounts/{konto}/ai/v1/chat/completions",
                   "schluessel": "CLOUDFLARE_API_TOKEN",
                   "modell": os.environ.get("CLOUDFLARE_MODEL") or "@cf/meta/llama-4-scout-17b-16e-instruct",
                   "bilder": 1},
}
STANDARD = "mistral,groq,openrouter,cloudflare"
LEER = set()  # Anbieter, die heute nicht mehr gehen (Tageslimit, falscher Schluessel, Modell weg)


def reihenfolge():
    namen = [n.strip() for n in (os.environ.get("KI_REIHENFOLGE") or STANDARD).split(",") if n.strip() in ANBIETER]
    return [n for n in namen if os.environ.get(ANBIETER[n]["schluessel"])
            and (n != "cloudflare" or os.environ.get("CLOUDFLARE_ACCOUNT_ID"))]


def zusammenlegen(bilder, hoechstens):
    """Zu viele Bilder fuer einen Anbieter? Dann je mehrere untereinander auf ein Bild kleben."""
    if len(bilder) <= hoechstens:
        return list(bilder)
    from PIL import Image
    je = -(-len(bilder) // hoechstens)
    neu = []
    for a in range(0, len(bilder), je):
        teile = [Image.open(io.BytesIO(b)).convert("RGB") for b in bilder[a:a + je]]
        spalten = 3 if all(t.width <= 800 for t in teile) else 1  # Standbilder des Pruefers: 3 je Szene nebeneinander
        breite, hoehe = max(t.width for t in teile), max(t.height for t in teile)
        zeilen = -(-len(teile) // spalten)
        bogen = Image.new("RGB", (breite * spalten, hoehe * zeilen), "white")
        for k, t in enumerate(teile):
            bogen.paste(t, ((k % spalten) * breite, (k // spalten) * hoehe))
        bogen.thumbnail((3000, 3000))  # Groq nimmt hoechstens 4 MB je Anfrage
        puffer = io.BytesIO()
        bogen.save(puffer, "JPEG", quality=80)
        neu.append(puffer.getvalue())
    return neu


def json_aus(text):
    """JSON aus der Antwort holen, auch wenn das Modell ```json ... ``` oder Gedanken davor schreibt."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except ValueError:
        a, b = text.find("{"), text.rfind("}")
        return json.loads(text[a:b + 1])


def anfrage(name, auftrag, bilder, mit_format=True):
    a = ANBIETER[name]
    inhalt = [{"type": "text", "text": auftrag}] + [
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode()}}
        for b in zusammenlegen(bilder, a["bilder"])]
    daten = {"model": a["modell"], "temperature": 0.7,
             "messages": [{"role": "system", "content": "Antworte ausschließlich mit gültigem JSON, ohne weiteren Text."},
                          {"role": "user", "content": inhalt if bilder else auftrag}]}
    if mit_format:
        daten["response_format"] = {"type": "json_object"}
    r = urllib.request.Request(a["url"].format(konto=os.environ.get("CLOUDFLARE_ACCOUNT_ID", "")),
                               json.dumps(daten).encode(),
                               {"Content-Type": "application/json", "User-Agent": "kinderkanal",
                                "Authorization": "Bearer " + os.environ[a["schluessel"]]})
    with urllib.request.urlopen(r, timeout=600) as antwort:
        return json_aus(json.load(antwort)["choices"][0]["message"]["content"])


def frage(auftrag, bilder=()):
    """Die weiteren Anbieter der Reihe nach fragen. Gibt die JSON-Antwort zurueck oder None, wenn keiner ging."""
    for name in reihenfolge():
        if name in LEER:
            continue
        mit_format = True
        for versuch in range(3):
            try:
                ergebnis = anfrage(name, auftrag, bilder, mit_format)
                print(f"::notice::KI-Antwort kam von {name} ({ANBIETER[name]['modell']})", flush=True)
                return ergebnis
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", "replace")[:500]
                print(f"{name} (Versuch {versuch + 1}): HTTP {e.code} {text}", flush=True)
                if e.code in (401, 402, 403, 404):  # Schluessel falsch, Guthaben noetig oder Modell weg
                    print(f"::warning::{name}: Schlüssel oder Modell prüfen (HTTP {e.code})", flush=True)
                    LEER.add(name)
                    break
                if e.code == 400 and mit_format:  # manches Modell kennt den JSON-Schalter nicht
                    mit_format = False
                    continue
                if e.code == 429 and re.search(r"per.day|daily|RPD|TPD", text, re.I):
                    LEER.add(name)  # heute leer
                    break
                if e.code in (400, 413):  # Anfrage zu gross fuer diesen Anbieter
                    break
                warten = e.headers.get("retry-after") if e.headers else None
                time.sleep(min(float(warten) if warten and warten.replace(".", "").isdigit() else 20 * (versuch + 1), 90))
            except Exception as e:  # Zeitueberschreitung, Netz, kaputtes JSON
                print(f"{name} (Versuch {versuch + 1}): {e!r}", flush=True)
                time.sleep(10)
        print(f"::warning::{name} geht gerade nicht, nehme den nächsten Anbieter", flush=True)
    return None


PIPER_STIMME = os.environ.get("PIPER_STIMME") or "de_DE-thorsten-medium"


def piper(text, ziel):
    """Letzte Ersatzstimme: Piper laeuft direkt auf dem GitHub-Rechner, ohne Konto und ohne Limit."""
    print(f"::warning::Nehme die lokale Ersatzstimme Piper ({PIPER_STIMME})", flush=True)
    ordner = os.path.expanduser("~/.cache/piper")
    os.makedirs(ordner, exist_ok=True)
    try:
        import piper  # noqa: F401
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "piper-tts"], check=True)
    if not os.path.exists(os.path.join(ordner, PIPER_STIMME + ".onnx")):
        subprocess.run([sys.executable, "-m", "piper.download_voices", PIPER_STIMME, "--data-dir", ordner], check=True)
    subprocess.run([sys.executable, "-m", "piper", "-m", PIPER_STIMME, "--data-dir", ordner, "-f", ziel,
                    "--sentence-silence", "0.8", "--length-scale", "1.1"], input=text.encode(), check=True)
