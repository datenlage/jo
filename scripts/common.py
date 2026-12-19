"""Gemeinsame Hilfsfunktionen für alle Sammelskripte (nur Python-Standardbibliothek)."""
import json
import os
import time
import traceback
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
USER_AGENT = "daten-website (GitHub Actions; private, nicht-kommerzielles Projekt)"


def jetzt_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def hole(url, timeout=60, versuche=3, header=None):
    """Lädt eine URL und gibt die Bytes zurück. Wiederholt bei Fehlern."""
    h = {"User-Agent": USER_AGENT, "Accept": "*/*"}
    if header:
        h.update(header)
    letzter = None
    for i in range(versuche):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            letzter = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"Abruf fehlgeschlagen: {url} ({letzter})")


def hole_json(url, **kw):
    return json.loads(hole(url, **kw).decode("utf-8"))


def lade(name, standard=None):
    p = DATA / name
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            pass
    return standard


def speichere(name, obj):
    p = DATA / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def status(schluessel, ok, fehler=None, quelle=None):
    """Schreibt den Zustand einer Datenquelle nach data/status.json (wird auf der Seite angezeigt)."""
    s = lade("status.json", {}) or {}
    eintrag = s.get(schluessel, {})
    eintrag["letzter_versuch"] = jetzt_iso()
    eintrag["ok"] = ok
    if ok:
        eintrag["letzter_erfolg"] = eintrag["letzter_versuch"]
        eintrag.pop("fehler", None)
    else:
        eintrag["fehler"] = str(fehler)[:300]
    if quelle:
        eintrag["quelle"] = quelle
    s[schluessel] = eintrag
    speichere("status.json", s)


def sicher_ausfuehren(schluessel, funktion, quelle=None):
    """Führt einen Sammler aus. Bei Fehlern bleiben die alten Daten erhalten."""
    try:
        funktion()
        status(schluessel, True, quelle=quelle)
        print(f"[ok] {schluessel}")
        return True
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        status(schluessel, False, fehler=e, quelle=quelle)
        print(f"[FEHLER] {schluessel}: {e}")
        return False
