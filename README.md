# Datenlage – Schweiz & Welt

Öffentliche Website, die automatisch Daten sammelt und darstellt:

| Bereich | Quelle | Aktualisierung |
|---|---|---|
| Suchtrends Schweiz | Google Trends (RSS) | alle 2 Stunden |
| Femizide Schweiz | von dir geprüfte Fälle (Vorschläge aus Schweizer Medien) | sobald du einen Fall bestätigst |
| Tötungen von Frauen weltweit | UNODC über die Weltbank-API | täglich |
| CO₂ | NOAA Mauna Loa | täglich |
| Temperatur global | NASA GISTEMP | täglich |
| Temperatur Schweiz | Open-Meteo | täglich |
| Gletscher Schweiz | GLAMOS | täglich (neue Messwerte 1× pro Jahr) |
| Strompreis Schweiz | Energy-Charts (Fraunhofer ISE) | täglich |
| Wind- und Meeresströmungen | Windy.com (live eingebettet) | live |

Alles läuft kostenlos auf GitHub: **GitHub Pages** zeigt die Website, **GitHub Actions** sammelt die Daten.

---

## Einrichten (einmalig, ca. 15 Minuten)

### 1. Repository erstellen
1. Auf github.com oben rechts **+ → New repository**.
2. Name z. B. `datenlage`, **Public** wählen, nichts weiter ankreuzen → **Create repository**.

### 2. Dateien hochladen
1. ZIP-Datei entpacken.
2. **Wichtig:** Die Ordner `.github` und die Datei `.nojekyll` sind versteckt.
   - Mac: Im Finder **Cmd + Shift + .** drücken, dann werden sie sichtbar.
   - Windows: Im Explorer **Ansicht → Ausgeblendete Elemente** anhaken.
3. Im neuen Repository auf **uploading an existing file** klicken und **den ganzen Inhalt** des entpackten Ordners (nicht den Ordner selbst) ins Fenster ziehen – inklusive `.github` und `.nojekyll`.
4. Unten **Commit changes**.
5. Kontrolle: Im Repository muss der Ordner `.github` zu sehen sein. Fehlt er, Schritt 2–4 für diesen Ordner wiederholen.

### 3. Schreibrechte für die Datensammlung
**Settings → Actions → General → Workflow permissions →** «Read and write permissions» wählen → **Save**.

### 4. Website einschalten
**Settings → Pages →** bei «Source» **Deploy from a branch**, Branch **main**, Ordner **/ (root)** → **Save**.
Nach 1–2 Minuten ist die Seite unter `https://DEIN-BENUTZERNAME.github.io/datenlage/` erreichbar.

### 5. Labels anlegen
**Issues → Labels → New label** – drei Labels erstellen (Namen genau so):
- `bestätigt`
- `femizid-fall`
- `femizid-kandidaten`

### 6. Erste Datensammlung starten
**Actions** → links «Tägliche Daten sammeln» → **Run workflow**. Danach dasselbe mit «Suchtrends sammeln».
Ab dann läuft alles automatisch. Unten auf der Website unter «Quellen & Datenstand» siehst du, ob jede Quelle funktioniert.

---

## Femizid-Fälle erfassen

Die Website veröffentlicht **nie automatisch** einen Fall.

1. **Vorschläge:** Jeden Morgen durchsucht ein Skript Schweizer Medien (DE/FR/IT) nach Meldungen wie «Frau getötet». Neue Treffer bekommst du als Issue «Femizid-Kandidaten …» (GitHub schickt dir eine E-Mail bzw. Push-Nachricht in der GitHub-App).
2. **Prüfen:** Artikel lesen. Ist es ein Femizid, auf **➕ als Fall erfassen** klicken. Das Formular ist mit Datum und Link vorausgefüllt.
3. **Ausfüllen:** Kanton, Gemeinde, Alter, Beziehung, Tatwaffe, Stand des Verfahrens, weitere Berichte (ein Link pro Zeile). **Keine Namen.**
4. **Freigeben:** Das neue Issue speichern und rechts unter «Labels» **bestätigt** setzen. Nach 1–2 Minuten ist der Fall auf der Karte; das Issue wird mit einer Bestätigung geschlossen.
5. **Ändern:** Issue öffnen → oben rechts «…» → **Edit** → speichern. Die Website wird nachgeführt (z. B. wenn ein Urteil fällt).
6. **Entfernen:** Label **bestätigt** wieder entfernen.

Fälle, die vor dem Start passiert sind (z. B. seit 2020), erfasst du einfach direkt über **Issues → New issue → Femizid-Fall erfassen**.

Nur deine eigenen Aktionen werden übernommen. Wenn jemand anderes ein Issue erstellt oder Labels setzt, passiert nichts.

**Gemeinde nicht gefunden?** Im Formular unter «Koordinaten» z. B. `47.37, 8.54` eintragen (in map.geo.admin.ch Rechtsklick auf den Ort → Koordinaten kopieren, Format WGS 84).

---

## Später erweitern

Jedes Thema besteht aus drei Teilen:
- einem Sammelskript in `scripts/` (schreibt eine JSON-Datei nach `data/`)
- einem Aufruf in `.github/workflows/taegliche-daten.yml`
- einem Abschnitt in `index.html` und einer Funktion in `assets/app.js`

Neue Ideen am besten einfach Claude geben, zusammen mit diesem Projekt.

## Gut zu wissen
- **Google Trends** zeigt Begriffe mit stark steigendem Suchvolumen, nicht die absolut häufigsten Suchanfragen. Der RSS-Feed ist keine offizielle Schnittstelle und könnte sich ändern – dann zeigt die Statustabelle einen Fehler.
- **Weltkarte:** Eine einheitliche Femizid-Statistik nach Land gibt es nicht. Die Karte zeigt deshalb alle Tötungen von Frauen pro 100'000 Frauen (UNODC). Das ist auf der Seite erklärt.
- **Lizenzen:** Die Daten stehen unter offenen Lizenzen (meist CC BY 4.0). Die Quellen sind auf der Seite genannt, so wie es die Lizenzen verlangen.
- **Fällt eine Quelle aus,** bleiben ihre letzten Daten stehen, und die anderen laufen weiter.
