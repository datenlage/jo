"""Sucht täglich in Schweizer Medien nach möglichen Femiziden und legt sie dir als GitHub-Issue zur Prüfung vor.

Es wird NICHTS automatisch veröffentlicht. Ein Fall erscheint erst auf der Website, wenn du ihn
über das Formular erfasst und mit dem Label «bestätigt» freigibst.
"""
import json
import os
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime

from common import hole, lade, sicher_ausfuehren, speichere

SUCHEN = [
    # (Suchbegriff, Sprache, Edition)
    ('"Frau getötet"', "de", "CH:de"),
    ('"Frau tot aufgefunden"', "de", "CH:de"),
    ("Tötungsdelikt Frau", "de", "CH:de"),
    ("Femizid", "de", "CH:de"),
    ("Ehefrau getötet", "de", "CH:de"),
    ('"femme tuée"', "fr", "CH:fr"),
    ("féminicide", "fr", "CH:fr"),
    ("homicide femme", "fr", "CH:fr"),
    ('"donna uccisa"', "it", "CH:it"),
    ("femminicidio Ticino", "it", "CH:it"),
]
SCHWEIZ_WOERTER = re.compile(
    r"schweiz|suisse|svizzera|kanton|canton|kapo|kantonspolizei|police cantonale|polizia cantonale|"
    r"zürich|bern|basel|luzern|aargau|st\.? ?gallen|thurgau|graubünden|wallis|valais|vaud|waadt|"
    r"genève|genf|fribourg|freiburg|neuchâtel|neuenburg|jura|ticino|tessin|lugano|solothurn|schwyz|"
    r"zug|glarus|uri|obwalden|nidwalden|appenzell|schaffhausen|winterthur|lausanne|biel|bienne",
    re.I)


def ist_schweizerisch(titel, quelle_url):
    host = urllib.parse.urlparse(quelle_url or "").netloc.lower()
    return host.endswith(".ch") or bool(SCHWEIZ_WOERTER.search(titel))


def suchen():
    treffer = []
    for begriff, sprache, edition in SUCHEN:
        q = urllib.parse.quote(f"{begriff} when:2d")
        url = f"https://news.google.com/rss/search?q={q}&hl={sprache}&gl=CH&ceid={edition}"
        try:
            wurzel = ET.fromstring(hole(url, versuche=2))
        except Exception as e:  # noqa: BLE001
            print("Suche fehlgeschlagen:", begriff, e)
            continue
        for item in wurzel.iter("item"):
            titel = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            quelle_el = item.find("source")
            quelle = quelle_el.text if quelle_el is not None else ""
            quelle_url = quelle_el.get("url") if quelle_el is not None else ""
            try:
                datum = parsedate_to_datetime(item.findtext("pubDate")).date().isoformat()
            except Exception:  # noqa: BLE001
                datum = datetime.now().date().isoformat()
            if titel and link and ist_schweizerisch(titel, quelle_url):
                treffer.append({"titel": titel, "link": link, "quelle": quelle, "datum": datum})
    return treffer


def schluessel(t):
    titel = re.sub(r"\s+-\s+[^-]+$", "", t["titel"]).lower()
    return re.sub(r"[^a-zäöüéèàç0-9]", "", titel)[:80]


def issue_erstellen(repo, token, titel, text):
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues",
        data=json.dumps({"title": titel, "body": text, "labels": ["femizid-kandidaten"]}).encode(),
        headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "User-Agent": "daten-website"},
        method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())["html_url"]


def sammeln():
    gesehen = lade("intern/femizid_gesehen.json", []) or []
    bekannt = set(gesehen)
    neu, schon = [], set()
    for t in suchen():
        k = schluessel(t)
        if k in bekannt or k in schon:
            continue
        schon.add(k)
        neu.append(t)
    if not neu:
        print("Keine neuen Kandidaten.")
        return

    repo = os.environ.get("GITHUB_REPOSITORY", "BENUTZER/REPO")
    neu.sort(key=lambda t: t["datum"], reverse=True)
    zeilen = [
        "Diese Meldungen hat die automatische Suche gefunden. **Nichts davon ist veröffentlicht.**",
        "",
        "Wenn eine Meldung ein Femizid ist: auf «➕ als Fall erfassen» klicken, Formular ausfüllen, "
        "speichern und dem neuen Issue das Label **bestätigt** geben. Mehrere Artikel zum selben Fall "
        "gehören in dasselbe Formular (Feld «Berichte»).",
        "",
        "Dieses Sammel-Issue danach einfach schliessen.",
        "",
    ]
    for t in neu:
        param = urllib.parse.urlencode({
            "template": "femizid-fall.yml",
            "title": f"Fall: {t['datum']}",
            "datum": t["datum"],
            "berichte": t["link"],
        })
        zeilen.append(f"- [ ] **{t['titel']}** ({t['quelle']}, {t['datum']}) – "
                      f"[Artikel]({t['link']}) · [➕ als Fall erfassen](https://github.com/{repo}/issues/new?{param})")
    text = "\n".join(zeilen)

    token = os.environ.get("GITHUB_TOKEN")
    if token:
        url = issue_erstellen(repo, token, f"Femizid-Kandidaten {datetime.now().date().isoformat()} ({len(neu)})", text)
        print("Issue erstellt:", url)
    else:
        print(text)

    gesehen.extend(schluessel(t) for t in neu)
    speichere("intern/femizid_gesehen.json", gesehen[-3000:])


if __name__ == "__main__":
    sicher_ausfuehren("femizid_kandidaten", sammeln, "Google News (Schweizer Medien)")
