"""Sammelt die aktuellen Google-Suchtrends für die Schweiz (RSS-Feed von Google Trends).

Speichert in data/trends.json:
  aktuell: die Begriffe des letzten Abrufs
  tage:    pro Tag alle Begriffe, die an diesem Tag im Trend waren (90 Tage Verlauf)
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

from common import hole, jetzt_iso, lade, sicher_ausfuehren, speichere

FEED = "https://trends.google.com/trending/rss?geo=CH"
NS = {"ht": "https://trends.google.com/trending/rss"}
TAGE_BEHALTEN = 90


def zahl(text):
    """'2000+' -> 2000, '10K+' -> 10000"""
    if not text:
        return None
    t = text.strip().upper().replace("'", "").replace(",", "").replace("+", "")
    faktor = 1
    if t.endswith("K"):
        faktor, t = 1000, t[:-1]
    elif t.endswith("M"):
        faktor, t = 1_000_000, t[:-1]
    try:
        return int(float(t) * faktor)
    except ValueError:
        return None


def finde(el, name):
    """Sucht ein ht:-Element unabhängig vom genauen Namespace."""
    for kind in el:
        if kind.tag.split("}")[-1] == name:
            return kind
    return None


def alle(el, name):
    return [k for k in el if k.tag.split("}")[-1] == name]


def sammeln():
    xml = hole(FEED)
    wurzel = ET.fromstring(xml)
    eintraege = []
    for item in wurzel.iter("item"):
        titel = (item.findtext("title") or "").strip()
        if not titel:
            continue
        traffic_el = finde(item, "approx_traffic")
        news = []
        for n in alle(item, "news_item"):
            nt = finde(n, "news_item_title")
            nu = finde(n, "news_item_url")
            ns = finde(n, "news_item_source")
            if nu is not None and nu.text:
                news.append({
                    "titel": re.sub(r"\s+", " ", (nt.text if nt is not None else "") or "").strip(),
                    "url": nu.text.strip(),
                    "quelle": (ns.text if ns is not None else "") or "",
                })
        eintraege.append({
            "begriff": titel,
            "traffic": zahl(traffic_el.text if traffic_el is not None else None),
            "traffic_text": (traffic_el.text if traffic_el is not None else "") or "",
            "seit": item.findtext("pubDate") or "",
            "news": news[:3],
        })
    if not eintraege:
        raise RuntimeError("Feed enthielt keine Einträge")

    daten = lade("trends.json", {}) or {}
    tage = daten.get("tage", {})
    heute = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d")
    tag = tage.setdefault(heute, {})
    for e in eintraege:
        bisher = tag.get(e["begriff"], {"traffic": 0, "gesehen": 0})
        tag[e["begriff"]] = {
            "traffic": max(bisher.get("traffic") or 0, e["traffic"] or 0),
            "gesehen": bisher.get("gesehen", 0) + 1,
            "news": e["news"][:1] or bisher.get("news", []),
        }
    grenze = (datetime.now(timezone.utc) - timedelta(days=TAGE_BEHALTEN)).strftime("%Y-%m-%d")
    tage = {k: v for k, v in sorted(tage.items()) if k >= grenze}

    speichere("trends.json", {"aktualisiert": jetzt_iso(), "aktuell": eintraege, "tage": tage})


if __name__ == "__main__":
    sicher_ausfuehren("suchtrends", sammeln, quelle="Google Trends (trends.google.com)")
