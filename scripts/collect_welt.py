"""Weltkarte: Tötungsrate von Frauen pro 100'000 Frauen nach Land (UNODC-Daten über die Weltbank-API).

Hinweis: Das ist die Rate aller vorsätzlichen Tötungen von Frauen. Eine einheitliche weltweite
Femizid-Statistik nach Land gibt es nicht; die UNODC-Schätzungen zu Partner-/Familien-Femiziden
werden nur regional veröffentlicht. Die Seite weist darauf hin.
"""
from collections import defaultdict

from common import hole_json, jetzt_iso, sicher_ausfuehren, speichere

INDIKATOR = "VC.IHR.PSRC.FE.P5"


def sammeln():
    laender = hole_json("https://api.worldbank.org/v2/country?format=json&per_page=400")[1]
    echte = {l["id"]: l["name"] for l in laender if l.get("region", {}).get("value") != "Aggregates"}

    seite, alle = 1, []
    while True:
        meta, daten = hole_json(
            f"https://api.worldbank.org/v2/country/all/indicator/{INDIKATOR}"
            f"?format=json&per_page=10000&date=1990:2035&page={seite}", timeout=120)
        alle.extend(daten or [])
        if seite >= int(meta.get("pages", 1)):
            break
        seite += 1

    reihen = defaultdict(list)
    for e in alle:
        iso3 = e.get("countryiso3code")
        if iso3 in echte and e.get("value") is not None:
            reihen[iso3].append({"jahr": int(e["date"]), "rate": round(float(e["value"]), 2)})
    if len(reihen) < 50:
        raise RuntimeError("Zu wenige Länder mit Daten")

    ergebnis = {}
    for iso3, r in reihen.items():
        r.sort(key=lambda x: x["jahr"])
        ergebnis[iso3] = {"name": echte[iso3], "jahr": r[-1]["jahr"], "rate": r[-1]["rate"], "reihe": r}

    speichere("welt/frauen_toetungsrate.json", {
        "aktualisiert": jetzt_iso(),
        "quelle": "UNODC, via Weltbank-Indikator VC.IHR.PSRC.FE.P5 (CC BY 4.0)",
        "einheit": "Tötungen pro 100'000 Frauen",
        "laender": ergebnis,
    })


if __name__ == "__main__":
    sicher_ausfuehren("welt_femizide", sammeln, "UNODC / Weltbank")
