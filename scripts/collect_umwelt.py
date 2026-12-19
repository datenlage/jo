"""Sammelt Umweltdaten: CO2, Temperatur (global + Schweiz), Strompreise Schweiz, Gletscher Schweiz.

Jede Quelle läuft für sich: Fällt eine aus, bleiben ihre alten Daten stehen und die anderen laufen weiter.
"""
import csv
import io
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from common import hole, hole_json, jetzt_iso, lade, sicher_ausfuehren, speichere

ZH = ZoneInfo("Europe/Zurich")


# --------------------------------------------------------------------------- CO2
def co2():
    """NOAA Mauna Loa, Monatsmittel seit 1958 (ppm)."""
    text = hole("https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv").decode("utf-8")
    zeilen = [z for z in text.splitlines() if z and not z.startswith("#")]
    leser = csv.DictReader(zeilen)
    werte = []
    for r in leser:
        try:
            v = float(r["average"])
            if v < 0:
                continue
            werte.append({"monat": f"{int(r['year'])}-{int(r['month']):02d}", "ppm": round(v, 2),
                          "trend": round(float(r.get("deseasonalized") or v), 2)})
        except (KeyError, ValueError):
            continue
    if len(werte) < 100:
        raise RuntimeError("Zu wenige CO2-Werte gelesen")
    speichere("umwelt/co2.json", {
        "aktualisiert": jetzt_iso(),
        "quelle": "NOAA Global Monitoring Laboratory, Mauna Loa (gml.noaa.gov)",
        "werte": werte,
    })


# --------------------------------------------------------------------------- Temperatur
def temperatur_global():
    """NASA GISTEMP v4: globale Jahresabweichung gegenüber 1951-1980 (°C)."""
    text = hole("https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv").decode("utf-8")
    zeilen = text.splitlines()
    start = next(i for i, z in enumerate(zeilen) if z.startswith("Year"))
    leser = csv.DictReader(zeilen[start:])
    jahre, monate = [], []
    namen = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    for r in leser:
        try:
            j = int(r["Year"])
        except (KeyError, ValueError):
            continue
        jd = r.get("J-D", "").strip()
        if jd and "*" not in jd:
            jahre.append({"jahr": j, "abweichung": float(jd)})
        for i, n in enumerate(namen):
            v = (r.get(n) or "").strip()
            if v and "*" not in v:
                monate.append({"monat": f"{j}-{i + 1:02d}", "abweichung": float(v)})
    if len(jahre) < 100:
        raise RuntimeError("Zu wenige GISTEMP-Werte gelesen")
    speichere("umwelt/temperatur_global.json", {
        "aktualisiert": jetzt_iso(),
        "quelle": "NASA GISS Surface Temperature Analysis (GISTEMP v4), Referenz 1951-1980",
        "jahre": jahre,
        "monate": monate[-36:],
    })


ORTE = [
    {"name": "Zürich", "lat": 47.377, "lon": 8.540},
    {"name": "Bern", "lat": 46.948, "lon": 7.447},
    {"name": "Genf", "lat": 46.204, "lon": 6.143},
    {"name": "Lugano", "lat": 46.004, "lon": 8.951},
    {"name": "Davos", "lat": 46.802, "lon": 9.836},
    {"name": "Jungfraujoch", "lat": 46.547, "lon": 7.985},
]


def temperatur_schweiz():
    """Open-Meteo: aktuelle Temperaturen + Monatsabweichung Zürich gegenüber 1991-2020."""
    lat = ",".join(str(o["lat"]) for o in ORTE)
    lon = ",".join(str(o["lon"]) for o in ORTE)
    jetzt = hole_json(
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m&timezone=Europe%2FZurich")
    if isinstance(jetzt, dict):
        jetzt = [jetzt]
    aktuell = []
    for o, d in zip(ORTE, jetzt):
        aktuell.append({"ort": o["name"], "temp": d.get("current", {}).get("temperature_2m"),
                        "zeit": d.get("current", {}).get("time")})

    ende = date.today() - timedelta(days=6)  # Archiv hat einige Tage Verzug
    arch = hole_json(
        "https://archive-api.open-meteo.com/v1/archive?latitude=47.377&longitude=8.540"
        f"&start_date=1991-01-01&end_date={ende.isoformat()}"
        "&daily=temperature_2m_mean&timezone=Europe%2FZurich", timeout=120)
    tage = arch["daily"]["time"]
    werte = arch["daily"]["temperature_2m_mean"]
    pro_monat = defaultdict(list)
    for t, v in zip(tage, werte):
        if v is not None:
            pro_monat[t[:7]].append(v)
    mittel = {m: sum(v) / len(v) for m, v in pro_monat.items() if len(v) >= 20}
    normal = defaultdict(list)
    for m, v in mittel.items():
        if "1991" <= m[:4] <= "2020":
            normal[m[5:]].append(v)
    normal = {k: sum(v) / len(v) for k, v in normal.items()}
    jahresmittel = defaultdict(list)
    for m, v in mittel.items():
        jahresmittel[m[:4]].append(v)
    jahre = [{"jahr": int(j), "temp": round(sum(v) / 12, 2)}
             for j, v in sorted(jahresmittel.items()) if len(v) == 12]
    monate = [{"monat": m, "temp": round(v, 2), "abweichung": round(v - normal[m[5:]], 2)}
              for m, v in sorted(mittel.items())][-36:]
    speichere("umwelt/temperatur_schweiz.json", {
        "aktualisiert": jetzt_iso(),
        "quelle": "Open-Meteo (open-meteo.com), Modelldaten ERA5; Normwert 1991-2020",
        "aktuell": aktuell,
        "zuerich_monate": monate,
        "zuerich_jahre": jahre,
    })


# --------------------------------------------------------------------------- Strompreise
def strompreise():
    """Day-Ahead-Börsenpreis Schweiz (EUR/MWh) von Energy-Charts / Fraunhofer ISE."""
    alt = lade("umwelt/strompreise.json", {}) or {}
    verlauf = {e["tag"]: e for e in alt.get("tage", [])}
    heute = datetime.now(ZH).date()
    start = heute - (timedelta(days=365) if len(verlauf) < 30 else timedelta(days=7))
    ende = heute + timedelta(days=1)
    d = hole_json(f"https://api.energy-charts.info/price?bzn=CH&start={start}&end={ende}", timeout=120)
    zeiten, preise = d.get("unix_seconds") or [], d.get("price") or []
    if not zeiten:
        raise RuntimeError("Keine Preisdaten erhalten")
    pro_tag = defaultdict(list)
    stunden = []
    grenze = datetime.now(timezone.utc) - timedelta(hours=48)
    for ts, p in zip(zeiten, preise):
        if p is None:
            continue
        zeit = datetime.fromtimestamp(ts, tz=timezone.utc)
        lokal = zeit.astimezone(ZH)
        pro_tag[lokal.date().isoformat()].append(p)
        if zeit >= grenze:
            stunden.append({"zeit": lokal.isoformat(), "preis": round(p, 2)})
    for tag, ps in pro_tag.items():
        verlauf[tag] = {"tag": tag, "mittel": round(sum(ps) / len(ps), 2),
                        "min": round(min(ps), 2), "max": round(max(ps), 2)}
    tage = sorted(verlauf.values(), key=lambda e: e["tag"])[-730:]
    speichere("umwelt/strompreise.json", {
        "aktualisiert": jetzt_iso(),
        "quelle": d.get("license_info") or "Energy-Charts.info (Fraunhofer ISE), CC BY 4.0",
        "einheit": d.get("unit") or "EUR/MWh",
        "stunden": stunden,
        "tage": tage,
    })


# --------------------------------------------------------------------------- Gletscher
def _spalte(kopf, *woerter, ohne=()):
    for i, k in enumerate(kopf):
        kl = k.lower()
        if all(w in kl for w in woerter) and not any(o in kl for o in ohne):
            return i
    return None


def gletscher():
    """GLAMOS: jährliche Massenbilanz der gemessenen Schweizer Gletscher (mm Wasseräquivalent)."""
    inhalt, release = None, None
    for j in range(date.today().year, date.today().year - 4, -1):
        try:
            inhalt = hole(f"https://doi.glamos.ch/data/massbalance/massbalance_{j}_r{j}.zip",
                          timeout=180, versuche=1)
            release = j
            break
        except RuntimeError:
            continue
    if inhalt is None:
        raise RuntimeError("Kein GLAMOS-Massenbilanz-Release gefunden")

    zf = zipfile.ZipFile(io.BytesIO(inhalt))
    csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    # Bevorzugt: ganze Gletscher (keine Höhenstufen), hydrologisches Jahr (fixdate)
    csvs.sort(key=lambda n: (("bin" in n.lower() or "elevation" in n.lower()),
                             "fix" not in n.lower()))
    for name in csvs:
        text = zf.read(name).decode("utf-8", errors="replace")
        zeilen = text.splitlines()
        trenn = ";" if sum(z.count(";") for z in zeilen[:50]) > sum(z.count(",") for z in zeilen[:50]) else ","
        rows = list(csv.reader(zeilen, delimiter=trenn))
        for i, kopf in enumerate(rows[:60]):
            kopf = [k.strip() for k in kopf]
            i_name = _spalte(kopf, "name")
            i_ende = _spalte(kopf, "end", ohne=("trend",))
            i_jahr = _spalte(kopf, "annual", ohne=("unc", "err", "sigma"))
            if i_name is None or i_jahr is None or i_ende is None:
                continue
            pro_gletscher, pro_jahr = {}, defaultdict(list)
            for r in rows[i + 1:]:
                if len(r) <= max(i_name, i_jahr, i_ende):
                    continue
                try:
                    wert = float(r[i_jahr])
                    jahr = int(r[i_ende].strip()[:4])
                except ValueError:
                    continue
                if abs(wert) > 20000:  # Fehlwert-Kennungen
                    continue
                g = r[i_name].strip()
                pro_jahr[jahr].append(wert)
                if g not in pro_gletscher or pro_gletscher[g]["jahr"] < jahr:
                    pro_gletscher[g] = {"gletscher": g, "jahr": jahr, "bilanz_mm": round(wert)}
            if len(pro_jahr) < 10:
                continue
            jahre = [{"jahr": j, "mittel_mm": round(sum(v) / len(v)), "anzahl": len(v)}
                     for j, v in sorted(pro_jahr.items()) if j >= 1950]
            neuestes = max(pro_jahr)
            speichere("umwelt/gletscher.json", {
                "aktualisiert": jetzt_iso(),
                "quelle": f"GLAMOS – Glacier Monitoring Switzerland, Massenbilanz Release {release} (CC BY 4.0)",
                "jahre": jahre,
                "neuestes_jahr": neuestes,
                "gletscher": sorted([g for g in pro_gletscher.values() if g["jahr"] == neuestes],
                                    key=lambda g: g["bilanz_mm"]),
            })
            return
    raise RuntimeError("GLAMOS-Datei hatte ein unerwartetes Format")


if __name__ == "__main__":
    sicher_ausfuehren("co2", co2, "NOAA Mauna Loa")
    sicher_ausfuehren("temperatur_global", temperatur_global, "NASA GISTEMP")
    sicher_ausfuehren("temperatur_schweiz", temperatur_schweiz, "Open-Meteo")
    sicher_ausfuehren("strompreise", strompreise, "Energy-Charts / Fraunhofer ISE")
    sicher_ausfuehren("gletscher", gletscher, "GLAMOS")
