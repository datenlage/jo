"""Übernimmt einen bestätigten Fall aus einem GitHub-Issue (Formular «Femizid-Fall erfassen») in die Website-Daten.

Wird vom Workflow femizid-bestaetigen.yml ausgelöst, wenn
  - das Label «bestätigt» gesetzt wird  -> Fall wird aufgenommen / aktualisiert
  - ein bestätigtes Issue bearbeitet wird -> Fall wird aktualisiert
  - das Label «bestätigt» entfernt wird   -> Fall wird von der Website entfernt
Nur Aktionen des Repository-Besitzers werden berücksichtigt.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

from common import hole_json, jetzt_iso, lade, speichere

LABEL = "bestätigt"
DATEI = "femizide/faelle.json"

FELDER = {
    "Datum der Tat": "datum",
    "Art": "art",
    "Gemeinde": "gemeinde",
    "Kanton": "kanton",
    "Alter Opfer": "alter_opfer",
    "Alter Täter": "alter_taeter",
    "Beziehung Täter zum Opfer": "beziehung",
    "Tatwaffe / Tathergang": "tatwaffe",
    "Stand des Verfahrens": "verfahren",
    "Weitere Opfer": "weitere_opfer",
    "Berichte": "berichte",
    "Koordinaten (optional)": "koordinaten",
}

KANTONE = {
    "AG": (47.41, 8.15), "AI": (47.32, 9.42), "AR": (47.37, 9.30), "BE": (46.82, 7.62),
    "BL": (47.45, 7.70), "BS": (47.56, 7.60), "FR": (46.72, 7.07), "GE": (46.21, 6.12),
    "GL": (46.98, 9.07), "GR": (46.66, 9.63), "JU": (47.35, 7.15), "LU": (47.07, 8.11),
    "NE": (46.99, 6.78), "NW": (46.93, 8.40), "OW": (46.85, 8.25), "SG": (47.23, 9.27),
    "SH": (47.71, 8.60), "SO": (47.30, 7.64), "SZ": (47.06, 8.75), "TG": (47.57, 9.10),
    "TI": (46.30, 8.80), "UR": (46.77, 8.63), "VD": (46.57, 6.65), "VS": (46.21, 7.60),
    "ZG": (47.16, 8.54), "ZH": (47.41, 8.65),
}


def formular_lesen(text):
    """Liest den Text eines Issue-Formulars ('### Feld' + Wert) in ein Dictionary."""
    werte, aktuell, puffer = {}, None, []
    for zeile in (text or "").splitlines() + ["### __ende__"]:
        if zeile.startswith("### "):
            if aktuell in FELDER:
                wert = "\n".join(puffer).strip()
                werte[FELDER[aktuell]] = "" if wert == "_No response_" else wert
            aktuell, puffer = zeile[4:].strip(), []
        else:
            puffer.append(zeile)
    return werte


def zahl(s):
    m = re.search(r"\d{1,3}", s or "")
    return int(m.group()) if m else None


def geocode(gemeinde, kanton):
    if gemeinde:
        q = urllib.parse.quote(f"{gemeinde}, {kanton}, Schweiz")
        try:
            r = hole_json(f"https://nominatim.openstreetmap.org/search?format=json&limit=1&countrycodes=ch&q={q}",
                          versuche=2)
            time.sleep(1)
            if r:
                return float(r[0]["lat"]), float(r[0]["lon"]), "gemeinde"
        except Exception as e:  # noqa: BLE001
            print("Geocoding fehlgeschlagen:", e)
    lat, lon = KANTONE.get(kanton, (46.8, 8.2))
    return lat, lon, "kanton"


def fall_bauen(issue):
    f = formular_lesen(issue.get("body"))
    datum = f.get("datum", "").strip()
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", datum):
        raise ValueError(f"Datum «{datum}» hat nicht das Format JJJJ-MM-TT")
    kanton = f.get("kanton", "").strip().upper()
    if kanton not in KANTONE:
        raise ValueError(f"Unbekannter Kanton «{kanton}»")
    links = [l.strip(" -*<>") for l in f.get("berichte", "").splitlines()]
    links = [l for l in links if l.startswith("http")]
    if not links:
        raise ValueError("Mindestens ein Link unter «Berichte» nötig")

    koord = re.findall(r"-?\d+(?:\.\d+)?", f.get("koordinaten", ""))
    if len(koord) >= 2:
        lat, lon, genauigkeit = float(koord[0]), float(koord[1]), "manuell"
    else:
        lat, lon, genauigkeit = geocode(f.get("gemeinde", "").strip(), kanton)

    return {
        "id": issue["number"],
        "datum": datum,
        "versuch": f.get("art", "").startswith("Versuch"),
        "gemeinde": f.get("gemeinde", "").strip() or None,
        "kanton": kanton,
        "lat": round(lat, 4),
        "lon": round(lon, 4),
        "ortsgenauigkeit": genauigkeit,
        "alter_opfer": zahl(f.get("alter_opfer")),
        "alter_taeter": zahl(f.get("alter_taeter")),
        "beziehung": f.get("beziehung") or "unklar",
        "tatwaffe": f.get("tatwaffe") or None,
        "verfahren": f.get("verfahren") or "unbekannt",
        "weitere_opfer": f.get("weitere_opfer") or None,
        "berichte": links,
        "aktualisiert": jetzt_iso(),
    }


def kommentar(repo, nummer, text, schliessen=False):
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("Kommentar:", text)
        return
    h = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
         "Content-Type": "application/json", "User-Agent": "daten-website"}
    basis = f"https://api.github.com/repos/{repo}/issues/{nummer}"
    urllib.request.urlopen(urllib.request.Request(
        basis + "/comments", data=json.dumps({"body": text}).encode(), headers=h, method="POST"), timeout=60)
    if schliessen:
        urllib.request.urlopen(urllib.request.Request(
            basis, data=json.dumps({"state": "closed"}).encode(), headers=h, method="PATCH"), timeout=60)


def main():
    ereignis = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
    repo = os.environ["GITHUB_REPOSITORY"]
    besitzer = os.environ.get("GITHUB_REPOSITORY_OWNER", repo.split("/")[0])
    if ereignis.get("sender", {}).get("login") != besitzer:
        print("Nicht vom Besitzer ausgelöst – ignoriert.")
        return
    issue = ereignis["issue"]
    labels = {l["name"] for l in issue.get("labels", [])}
    aktion = ereignis.get("action")

    nachricht = None  # (text, schliessen) – wird erst nach dem Speichern gesendet
    daten = lade(DATEI, {"faelle": []}) or {"faelle": []}
    faelle = {f["id"]: f for f in daten["faelle"]}

    if aktion == "unlabeled" and ereignis.get("label", {}).get("name") == LABEL:
        if faelle.pop(issue["number"], None):
            nachricht = ("🗑️ Fall wurde von der Website entfernt.", False)
    elif LABEL in labels and (aktion == "edited" or ereignis.get("label", {}).get("name") == LABEL):
        try:
            fall = fall_bauen(issue)
        except ValueError as e:
            kommentar(repo, issue["number"], f"⚠️ Konnte den Fall nicht übernehmen: {e}\n\nBitte Issue bearbeiten.")
            sys.exit(0)
        neu = fall["id"] not in faelle
        faelle[fall["id"]] = fall
        ort = fall["gemeinde"] or f"Kanton {fall['kanton']}"
        nachricht = (f"✅ Fall {'aufgenommen' if neu else 'aktualisiert'}: {fall['datum']}, {ort} "
                     f"(Ort auf Karte: {fall['ortsgenauigkeit']}). Die Website ist in 1–2 Minuten nachgeführt.", neu)
    else:
        print("Kein bestätigtes Issue – nichts zu tun.")
        return

    daten["faelle"] = sorted(faelle.values(), key=lambda f: f["datum"], reverse=True)
    daten["aktualisiert"] = jetzt_iso()
    speichere(DATEI, daten)
    if nachricht:
        try:
            kommentar(repo, issue["number"], nachricht[0], schliessen=nachricht[1])
        except Exception as e:  # noqa: BLE001
            print("Kommentar konnte nicht gesendet werden:", e)


if __name__ == "__main__":
    main()
