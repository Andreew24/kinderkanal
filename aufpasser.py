"""Der Aufpasser: schaut jeden Tag nach, ob alles geklappt hat, und hilft sich selbst.

    python aufpasser.py nachholen   # mittags: gibt es heute noch kein freigegebenes Video, einmal neu versuchen
    python aufpasser.py bericht     # abends: wurde heute gepostet? Wenn nicht, ein GitHub-Issue (kommt per Mail)

Braucht nur das GitHub-Token des Ablaufs (GH_TOKEN), kostet nichts und ruft Gemini nie auf.
"""
import datetime, json, os, subprocess, sys
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")
ERSTELLEN, POSTEN = "taeglich.yml", "posten.yml"
TITEL = "Aufpasser: Heute wurde nichts gepostet"
BOT = "github-actions[bot]"
LAEUFT = ("queued", "in_progress", "waiting", "pending", "requested")
FEHLER = ("failure", "timed_out", "startup_failure")


def repo():
    return os.environ["GITHUB_REPOSITORY"]


def api(pfad, *args):
    aus = subprocess.check_output(["gh", "api", pfad, *args], text=True)
    return json.loads(aus) if aus.strip() else None


def lokal(zeit):
    return datetime.datetime.fromisoformat(zeit.replace("Z", "+00:00")).astimezone(BERLIN)


def heute():
    return datetime.datetime.now(BERLIN).date()


def laeufe_heute(workflow):
    a = api(f"repos/{repo()}/actions/workflows/{workflow}/runs?per_page=50")
    return [l for l in a["workflow_runs"] if lokal(l["created_at"]).date() == heute()]


def automatisch(lauf):
    """Nur die Laeufe, die von selbst kommen (Zeitplan oder Aufpasser), nicht die Testlaeufe von Hand."""
    return lauf["event"] == "schedule" or (lauf["event"] == "workflow_dispatch"
                                          and (lauf.get("triggering_actor") or {}).get("login") == BOT)


def freigegeben_heute():
    a = api(f"repos/{repo()}/actions/artifacts?name=zum-posten&per_page=20")
    return any(not x["expired"] and lokal(x["created_at"]).date() == heute() for x in a["artifacts"])


def gepostet_heute():
    """Der Poster traegt jedes gepostete Video in gepostet.txt ein, auch beim Posten von Hand."""
    mitternacht = datetime.datetime.combine(heute(), datetime.time(), BERLIN).astimezone(datetime.timezone.utc)
    seit = mitternacht.strftime("%Y-%m-%dT%H:%M:%SZ")
    return bool(api(f"repos/{repo()}/commits?path=gepostet.txt&since={seit}&per_page=5"))


def nachholen():
    if freigegeben_heute():
        print("Heute ist schon ein Video freigegeben. Nichts zu tun.")
        return
    if gepostet_heute():
        print("Heute wurde schon gepostet. Nichts zu tun.")
        return
    alle = laeufe_heute(ERSTELLEN)
    if any(l["status"] in LAEUFT for l in alle):  # auch von Hand gestartete: sonst zwei Laeufe und doppelter Verbrauch
        print("Es läuft gerade ein Lauf. Nichts zu tun.")
        return
    laeufe = [l for l in alle if automatisch(l)]
    if any(l["event"] == "workflow_dispatch" for l in laeufe):
        print("Heute gab es schon einen Nachholversuch. Gratis-Kontingent schonen, nicht noch einmal.")
        return
    print("Heute gibt es noch kein freigegebenes Video. Starte einen Nachholversuch.")
    api(f"repos/{repo()}/actions/workflows/{ERSTELLEN}/dispatches", "-X", "POST",
        "-f", "ref=" + os.environ.get("GITHUB_REF_NAME", "main"), "-f", "inputs[nur_test]=false")
    zusammenfassung("## Aufpasser: Nachholversuch gestartet\n\nAm Morgen ist kein Video fertig geworden.")


def probleme_finden():
    """Liste von Saetzen, was heute schiefging. Leer heisst: alles gut."""
    if gepostet_heute():
        return []
    probleme = []
    erstellen = [l for l in laeufe_heute(ERSTELLEN) if automatisch(l)]
    posten = [l for l in laeufe_heute(POSTEN) if automatisch(l)]
    if freigegeben_heute():
        probleme.append("Ein Video war fertig und vom Prüfer freigegeben, wurde aber nicht gepostet.")
    elif not erstellen:
        probleme.append("Der tägliche Ablauf ist heute gar nicht gestartet.")
    else:
        probleme.append("Heute wurde kein Video freigegeben, auch nicht im Nachholversuch "
                        "(technischer Fehler oder der Prüfer hat dreimal abgelehnt).")
    if not posten:
        probleme.append("Der Poster ist heute nicht gelaufen.")
    for l in erstellen + posten:
        zeit = lokal(l["created_at"]).strftime("%H:%M")
        if l["conclusion"] in FEHLER:
            probleme.append(f"Fehlgeschlagen: [{l['name']} von {zeit} Uhr]({l['html_url']})")
        elif l["status"] in LAEUFT:
            probleme.append(f"Läuft noch: [{l['name']} von {zeit} Uhr]({l['html_url']})")
    return probleme


def offene_meldung():
    for i in api(f"repos/{repo()}/issues?state=open&creator={BOT.replace('[', '%5B').replace(']', '%5D')}&per_page=50"):
        if i["title"].startswith(TITEL) and "pull_request" not in i:
            return i
    return None


def bericht():
    probleme = probleme_finden()
    meldung = offene_meldung()
    datum = heute().strftime("%d.%m.%Y")
    if not probleme:
        print("Heute wurde gepostet. Alles in Ordnung.")
        zusammenfassung(f"## Aufpasser: {datum} alles in Ordnung ✅")
        if meldung:
            api(f"repos/{repo()}/issues/{meldung['number']}/comments", "-f",
                f"body=Am {datum} wurde wieder gepostet. Alles läuft, die Meldung ist erledigt.")
            api(f"repos/{repo()}/issues/{meldung['number']}", "-X", "PATCH", "-f", "state=closed")
        return
    text = f"**{datum}**\n\n" + "\n".join("- " + p for p in probleme)
    print(text)
    zusammenfassung("## Aufpasser: Problem ❌\n\n" + text)
    if meldung:
        api(f"repos/{repo()}/issues/{meldung['number']}/comments", "-f", "body=" + text)
    else:
        besitzer = os.environ.get("GITHUB_REPOSITORY_OWNER")
        api(f"repos/{repo()}/issues", "-f", "title=" + TITEL, "-f",
            "body=" + (f"@{besitzer} " if besitzer else "") + "Der Aufpasser meldet ein Problem.\n\n" + text +
            "\n\nDiese Meldung schließt sich von selbst, sobald wieder gepostet wurde.")


def zusammenfassung(text):
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8").write(text + "\n")


if __name__ == "__main__":
    aufgabe = sys.argv[1] if len(sys.argv) > 1 else ""
    if aufgabe == "nachholen":
        nachholen()
    elif aufgabe == "bericht":
        bericht()
    else:
        sys.exit(f"Unbekannte Aufgabe: {aufgabe!r} (nachholen oder bericht)")
