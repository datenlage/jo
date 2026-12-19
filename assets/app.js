/* Datenlage – lädt die gesammelten JSON-Dateien und zeichnet die Seite. */
"use strict";

const CSS = getComputedStyle(document.documentElement);
const farbe = (n) => CSS.getPropertyValue(n).trim();
const F = {
  text: farbe("--text"), leise: farbe("--leise"), linie: farbe("--linie"),
  rot: farbe("--rot"), orange: farbe("--orange"), blau: farbe("--blau"), akzent: farbe("--akzent"), gruen: farbe("--gruen"),
};
const zahlFmt = new Intl.NumberFormat("de-CH");
const datumFmt = new Intl.DateTimeFormat("de-CH", { day: "numeric", month: "short", year: "numeric" });
const stundeFmt = new Intl.DateTimeFormat("de-CH", { weekday: "short", hour: "2-digit", minute: "2-digit" });
const zeitFmt = new Intl.DateTimeFormat("de-CH", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const sichereUrl = (u) => (/^https?:\/\//i.test(u || "") ? esc(u) : "#");

async function lade(pfad) {
  try {
    const r = await fetch(`data/${pfad}?v=${Math.floor(Date.now() / 600000)}`);
    if (!r.ok) return null;
    return await r.json();
  } catch { return null; }
}
function stand(schluessel, iso, praefix = "Stand") {
  document.querySelectorAll(`[data-stand="${schluessel}"]`).forEach((el) => {
    el.textContent = iso ? `${praefix}: ${zeitFmt.format(new Date(iso))}` : "Noch keine Daten";
  });
}

Chart.defaults.color = F.leise;
Chart.defaults.borderColor = F.linie;
Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
Chart.defaults.plugins.legend.display = false;
Chart.defaults.maintainAspectRatio = false;
Chart.defaults.animation = false;
const diagramme = {};
function diagramm(id, konfig) {
  if (diagramme[id]) diagramme[id].destroy();
  const el = document.getElementById(id);
  if (!el) return;
  diagramme[id] = new Chart(el, konfig);
}
const achsen = (yTitel, extra = {}) => ({
  x: { grid: { display: false }, ticks: { maxRotation: 0, autoSkip: true, maxTicksLimit: 8 } },
  y: { title: { display: !!yTitel, text: yTitel }, grid: { color: F.linie }, ...extra },
});

/* ============================== SUCHTRENDS ============================== */
async function suchtrends() {
  const d = await lade("trends.json");
  stand("trends", d?.aktualisiert);
  const liste = $("#trends-aktuell");
  if (!d?.aktuell?.length) { liste.innerHTML = `<li class="leer">Noch keine Daten – die erste Abfrage läuft innerhalb von zwei Stunden.</li>`; return; }
  liste.innerHTML = d.aktuell.slice(0, 20).map((e) => {
    const n = e.news?.[0];
    return `<li><span class="begriff">${esc(e.begriff)}</span>
      <span class="menge">${e.traffic ? zahlFmt.format(e.traffic) + "+" : esc(e.traffic_text)}</span>
      ${n ? `<a class="news" href="${sichereUrl(n.url)}" target="_blank" rel="noopener">${esc(n.quelle)}: ${esc(n.titel)}</a>` : ""}</li>`;
  }).join("");

  const zeichneRueckblick = () => {
    const tage = Number($("#trends-zeitraum").value);
    const alleTage = Object.keys(d.tage || {}).sort();
    const heute = alleTage[alleTage.length - 1];
    const auswahl = tage === 1 ? alleTage.slice(-2, -1) : alleTage.filter((t) => t !== heute).slice(-tage);
    const summe = {};
    for (const t of auswahl) {
      for (const [begriff, info] of Object.entries(d.tage[t])) {
        const s = (summe[begriff] ||= { begriff, traffic: 0, tage: 0, news: info.news?.[0] });
        s.traffic = Math.max(s.traffic, info.traffic || 0);
        s.tage += 1;
      }
    }
    const top = Object.values(summe).sort((a, b) => b.traffic - a.traffic || b.tage - a.tage).slice(0, 20);
    $("#trends-rueckblick").innerHTML = top.length
      ? top.map((s) => `<li><span class="begriff">${s.news ? `<a href="${sichereUrl(s.news.url)}" target="_blank" rel="noopener">${esc(s.begriff)}</a>` : esc(s.begriff)}</span>
          <span class="menge">${s.traffic ? zahlFmt.format(s.traffic) + "+" : ""}${s.tage > 1 ? ` · ${s.tage} Tage` : ""}</span></li>`).join("")
      : `<li class="leer">Für diesen Zeitraum gibt es noch keinen Verlauf – er baut sich mit jedem Tag auf.</li>`;
  };
  $("#trends-zeitraum").onchange = zeichneRueckblick;
  zeichneRueckblick();
}

/* ============================== FEMIZIDE SCHWEIZ ============================== */
let femKarte, femEbene;
async function femizideSchweiz() {
  const d = await lade("femizide/faelle.json");
  stand("femizide", d?.aktualisiert, "Zuletzt geändert");
  const faelle = d?.faelle || [];

  femKarte = L.map("fem-karte", { scrollWheelZoom: false }).setView([46.82, 8.23], 7);
  L.tileLayer("https://wmts.geo.admin.ch/1.0.0/ch.swisstopo.pixelkarte-grau/default/current/3857/{z}/{x}/{y}.jpeg", {
    maxZoom: 16, attribution: '&copy; <a href="https://www.swisstopo.admin.ch" target="_blank">swisstopo</a>',
  }).addTo(femKarte);
  femEbene = L.layerGroup().addTo(femKarte);

  const jahre = [...new Set(faelle.map((f) => f.datum.slice(0, 4)))].sort().reverse();
  const aktJahr = String(new Date().getFullYear());
  if (!jahre.includes(aktJahr)) jahre.unshift(aktJahr);
  $("#fem-jahr").innerHTML = `<option value="alle">Alle Jahre</option>` + jahre.map((j) => `<option ${j === aktJahr ? "selected" : ""}>${j}</option>`).join("");

  // Kennzahlen
  const vollendet = faelle.filter((f) => !f.versuch);
  const proJahr = (j) => vollendet.filter((f) => f.datum.startsWith(j)).length;
  const vorjahr = String(Number(aktJahr) - 1);
  const mitPartner = vollendet.filter((f) => /Partner|Ehemann/.test(f.beziehung)).length;
  $("#fem-kennzahlen").innerHTML = [
    [proJahr(aktJahr), `Femizide ${aktJahr}`],
    [proJahr(vorjahr), `Femizide ${vorjahr}`],
    [faelle.filter((f) => f.versuch && f.datum.startsWith(aktJahr)).length, `Versuchte Femizide ${aktJahr}`],
    [vollendet.length ? Math.round((100 * mitPartner) / vollendet.length) + " %" : "–", "durch (Ex-)Partner, alle erfassten Fälle"],
  ].map(([w, b]) => `<div class="kennzahl"><div class="wert">${w}</div><div class="bez">${esc(b)}</div></div>`).join("");

  const zeichne = () => {
    const jahr = $("#fem-jahr").value;
    const versuche = $("#fem-versuche").checked;
    const auswahl = faelle.filter((f) => (jahr === "alle" || f.datum.startsWith(jahr)) && (versuche || !f.versuch))
      .sort((a, b) => b.datum.localeCompare(a.datum));
    femEbene.clearLayers();
    for (const f of auswahl) {
      const c = f.versuch ? F.orange : F.rot;
      const nurKanton = f.ortsgenauigkeit === "kanton";
      L.circleMarker([f.lat, f.lon], {
        radius: 8, color: c, weight: 2, fillColor: c, fillOpacity: nurKanton ? 0.15 : 0.75,
      }).bindPopup(popup(f)).addTo(femEbene);
    }
    tabelle(auswahl);
  };
  $("#fem-jahr").onchange = zeichne;
  $("#fem-versuche").onchange = zeichne;
  zeichne();

  // Diagramm pro Jahr
  const alleJahre = [...new Set(faelle.map((f) => f.datum.slice(0, 4)))].sort();
  diagramm("fem-jahre", {
    type: "bar",
    data: { labels: alleJahre, datasets: [
      { label: "Femizide", data: alleJahre.map((j) => vollendet.filter((f) => f.datum.startsWith(j)).length), backgroundColor: F.rot, stack: "s" },
      { label: "Versuche", data: alleJahre.map((j) => faelle.filter((f) => f.versuch && f.datum.startsWith(j)).length), backgroundColor: F.orange, stack: "s" },
    ] },
    options: { plugins: { legend: { display: true, position: "bottom" } }, scales: { ...achsen(""), x: { stacked: true, grid: { display: false } }, y: { stacked: true, ticks: { precision: 0 }, grid: { color: F.linie } } } },
  });
  const bez = {};
  vollendet.forEach((f) => (bez[f.beziehung] = (bez[f.beziehung] || 0) + 1));
  const bezSort = Object.entries(bez).sort((a, b) => b[1] - a[1]);
  diagramm("fem-beziehung", {
    type: "bar",
    data: { labels: bezSort.map((b) => b[0]), datasets: [{ data: bezSort.map((b) => b[1]), backgroundColor: F.akzent }] },
    options: { indexAxis: "y", scales: { x: { ticks: { precision: 0 }, grid: { color: F.linie } }, y: { grid: { display: false } } } },
  });
}
function ortText(f) { return f.gemeinde ? `${esc(f.gemeinde)} (${esc(f.kanton)})` : `Kanton ${esc(f.kanton)}`; }
function alterText(a) { return a ? `${a} J.` : "–"; }
function berichteHtml(f) {
  return (f.berichte || []).map((u, i) => {
    let host = ""; try { host = new URL(u).hostname.replace(/^www\./, ""); } catch { host = `Bericht ${i + 1}`; }
    return `<a href="${sichereUrl(u)}" target="_blank" rel="noopener">${esc(host)}</a>`;
  }).join(", ");
}
function popup(f) {
  return `<strong>${f.versuch ? "Versuchter Femizid" : "Femizid"}</strong><br>
    ${datumFmt.format(new Date(f.datum))} · ${ortText(f)}<br>
    Opfer: ${alterText(f.alter_opfer)} · Täter: ${alterText(f.alter_taeter)}<br>
    Beziehung: ${esc(f.beziehung)}${f.tatwaffe ? `<br>Tatwaffe: ${esc(f.tatwaffe)}` : ""}
    ${f.weitere_opfer ? `<br>Weitere Opfer: ${esc(f.weitere_opfer)}` : ""}
    <br>Verfahren: ${esc(f.verfahren)}<br>Berichte: ${berichteHtml(f)}`;
}
function tabelle(auswahl) {
  $("#fem-leer").hidden = auswahl.length > 0;
  $("#fem-tabelle tbody").innerHTML = auswahl.map((f) => `<tr class="${f.versuch ? "versuch" : "vollendet"}">
    <td>${datumFmt.format(new Date(f.datum))}${f.versuch ? "<br><small>Versuch</small>" : ""}</td>
    <td>${ortText(f)}</td><td>${alterText(f.alter_opfer)}</td><td>${alterText(f.alter_taeter)}</td>
    <td>${esc(f.beziehung)}</td><td>${esc(f.tatwaffe || "–")}</td><td>${esc(f.verfahren)}</td><td>${berichteHtml(f)}</td></tr>`).join("");
}

/* ============================== FEMIZIDE WELT ============================== */
const STUFEN = [0.5, 1, 2, 3, 5, 8];
const STUFEN_FARBEN = ["#fde5d8", "#fbc3a6", "#f59a76", "#e5674e", "#c43a32", "#8f1d22", "#5c0f14"];
let weltListe = "";
const stufenFarbe = (r) => STUFEN_FARBEN[STUFEN.findIndex((s) => r < s) === -1 ? STUFEN.length : STUFEN.findIndex((s) => r < s)];

async function femizideWelt() {
  const [d, geo] = await Promise.all([
    lade("welt/frauen_toetungsrate.json"),
    fetch("https://cdn.jsdelivr.net/gh/nvkelso/natural-earth-vector@v5.1.2/geojson/ne_110m_admin_0_countries.geojson").then((r) => r.json()).catch(() => null),
  ]);
  stand("welt", d?.aktualisiert);
  const karte = L.map("welt-karte", { scrollWheelZoom: false, worldCopyJump: true, minZoom: 1 }).setView([25, 10], 2);
  if (!d) { $("#welt-detail").innerHTML = `<p class="leer">Noch keine Daten.</p>`; return; }
  const laender = d.laender;
  const iso = (p) => (p.ISO_A3 && p.ISO_A3 !== "-99" ? p.ISO_A3 : p.ADM0_A3);

  const ebene = geo && L.geoJSON(geo, {
    style: (f) => {
      const e = laender[iso(f.properties)];
      return { color: F.linie, weight: 0.6, fillOpacity: 1, fillColor: e ? stufenFarbe(e.rate) : farbe("--hg") };
    },
    onEachFeature: (f, l) => {
      const e = laender[iso(f.properties)];
      const name = f.properties.NAME_DE || f.properties.NAME;
      l.bindTooltip(`<strong>${esc(name)}</strong><br>${e ? `${e.rate.toFixed(2)} pro 100'000 Frauen (${e.jahr})` : "keine Daten"}`, { sticky: true });
      l.on("click", () => landDetail(name, e));
    },
  }).addTo(karte);


  $("#welt-legende").innerHTML = `pro 100'000 Frauen:
    <span class="skala">${STUFEN_FARBEN.map((c) => `<span style="background:${c}"></span>`).join("")}</span>
    0 – ${STUFEN.join(" – ")}+ · grau: keine Daten`;

  const top = Object.values(laender).sort((a, b) => b.rate - a.rate).slice(0, 15);
  const ch = laender.CHE;
  weltListe = `<ol class="trendliste kompakt">${top.map((e) => `<li><span class="begriff">${esc(e.name)}</span><span class="menge">${e.rate.toFixed(2)} (${e.jahr})</span></li>`).join("")}</ol>
    ${ch ? `<p class="quelle">Zum Vergleich Schweiz: ${ch.rate.toFixed(2)} pro 100'000 Frauen (${ch.jahr}).</p>` : ""}
    <p class="quelle">${esc(d.quelle)}</p>`;
  $("#welt-detail").innerHTML = weltListe;
}
function landDetail(name, e) {
  $("#welt-titel").textContent = name;
  if (!e) { $("#welt-detail").innerHTML = `<p class="leer">Für dieses Land gibt es keine Daten.</p>`; return; }
  $("#welt-detail").innerHTML = `<div class="grosszahl">${e.rate.toFixed(2)} <small>pro 100'000 Frauen (${e.jahr})</small></div>
    <div class="diagramm"><canvas id="welt-reihe"></canvas></div>
    <p class="quelle"><a href="#" id="welt-zurueck">← Höchste Raten anzeigen</a></p>`;
  diagramm("welt-reihe", {
    type: "line",
    data: { labels: e.reihe.map((r) => r.jahr), datasets: [{ data: e.reihe.map((r) => r.rate), borderColor: F.rot, pointRadius: 2, tension: 0.2 }] },
    options: { scales: achsen("pro 100'000 Frauen", { beginAtZero: true }) },
  });
  $("#welt-zurueck").onclick = (ev) => { ev.preventDefault(); $("#welt-titel").textContent = "Höchste Raten"; $("#welt-detail").innerHTML = weltListe; };
}

/* ============================== UMWELT ============================== */
async function umwelt() {
  const [co2, tg, tch, gl, strom] = await Promise.all([
    lade("umwelt/co2.json"), lade("umwelt/temperatur_global.json"), lade("umwelt/temperatur_schweiz.json"),
    lade("umwelt/gletscher.json"), lade("umwelt/strompreise.json"),
  ]);

  stand("co2", co2?.aktualisiert);
  if (co2?.werte?.length) {
    const w = co2.werte, letzt = w[w.length - 1];
    const vorjahr = w.find((x) => x.monat === `${Number(letzt.monat.slice(0, 4)) - 1}${letzt.monat.slice(4)}`);
    $("#co2-zahl").innerHTML = `${letzt.ppm.toFixed(1)} ppm <small>${letzt.monat}${vorjahr ? ` · ${letzt.ppm - vorjahr.ppm >= 0 ? "+" : ""}${(letzt.ppm - vorjahr.ppm).toFixed(1)} ppm zum Vorjahr` : ""}</small>`;
    diagramm("co2-diagramm", {
      type: "line",
      data: { labels: w.map((x) => x.monat.slice(0, 4)), datasets: [
        { data: w.map((x) => x.ppm), borderColor: F.blau, borderWidth: 1, pointRadius: 0 },
        { data: w.map((x) => x.trend), borderColor: F.text, borderWidth: 1.5, pointRadius: 0 },
      ] },
      options: { scales: achsen("ppm") },
    });
    $("#co2-quelle").textContent = co2.quelle;
  }

  stand("tglobal", tg?.aktualisiert);
  if (tg?.jahre?.length) {
    const j = tg.jahre, letzt = j[j.length - 1];
    $("#tglobal-zahl").innerHTML = `${letzt.abweichung >= 0 ? "+" : ""}${letzt.abweichung.toFixed(2)} °C <small>${letzt.jahr}, gegenüber 1951–1980</small>`;
    diagramm("tglobal-diagramm", {
      type: "bar",
      data: { labels: j.map((x) => x.jahr), datasets: [{ data: j.map((x) => x.abweichung), backgroundColor: j.map((x) => (x.abweichung >= 0 ? F.rot : F.blau)) }] },
      options: { scales: achsen("°C") },
    });
    $("#tglobal-quelle").textContent = tg.quelle;
  }

  stand("tch", tch?.aktualisiert);
  if (tch?.aktuell) {
    $("#tch-aktuell").innerHTML = tch.aktuell.map((o) => `<div><b>${o.temp != null ? o.temp.toFixed(1) + "°" : "–"}</b><span>${esc(o.ort)}</span></div>`).join("");
    const m = tch.zuerich_monate || [];
    diagramm("tch-diagramm", {
      type: "bar",
      data: { labels: m.map((x) => x.monat), datasets: [{ data: m.map((x) => x.abweichung), backgroundColor: m.map((x) => (x.abweichung >= 0 ? F.rot : F.blau)) }] },
      options: { scales: achsen("°C"), plugins: { tooltip: { callbacks: { label: (c) => `${m[c.dataIndex].temp.toFixed(1)} °C (${c.raw >= 0 ? "+" : ""}${c.raw.toFixed(1)} °C)` } } } },
    });
    $("#tch-quelle").textContent = tch.quelle;
  }

  stand("gletscher", gl?.aktualisiert);
  if (gl?.jahre?.length) {
    const j = gl.jahre, letzt = j[j.length - 1];
    $("#gletscher-zahl").innerHTML = `${zahlFmt.format(letzt.mittel_mm)} mm <small>Wasseräquivalent, Mittel ${letzt.anzahl} Gletscher, Messjahr ${letzt.jahr}</small>`;
    diagramm("gletscher-diagramm", {
      type: "bar",
      data: { labels: j.map((x) => x.jahr), datasets: [{ data: j.map((x) => x.mittel_mm), backgroundColor: j.map((x) => (x.mittel_mm >= 0 ? F.blau : F.rot)) }] },
      options: { scales: achsen("mm w.e. pro Jahr") },
    });
    $("#gletscher-liste").innerHTML = (gl.gletscher || []).map((g) => `<li>${esc(g.gletscher)}: ${zahlFmt.format(g.bilanz_mm)} mm</li>`).join("");
    $("#gletscher-quelle").innerHTML = `${esc(gl.quelle)} · Negative Werte: Der Gletscher hat Eis verloren.`;
  } else {
    $("#gletscher-quelle").innerHTML = `Daten von <a href="https://www.glamos.ch" target="_blank" rel="noopener">GLAMOS</a> noch nicht geladen.`;
  }

  stand("strom", strom?.aktualisiert);
  if (strom?.tage?.length) {
    const s = strom.stunden || [];
    diagramm("strom-stunden", {
      type: "line",
      data: { labels: s.map((x) => stundeFmt.format(new Date(x.zeit))), datasets: [{ data: s.map((x) => x.preis), borderColor: F.akzent, borderWidth: 1.5, pointRadius: 0, stepped: true }] },
      options: { scales: achsen(strom.einheit) },
    });
    const t = strom.tage.slice(-365);
    diagramm("strom-tage", {
      type: "line",
      data: { labels: t.map((x) => x.tag), datasets: [{ data: t.map((x) => x.mittel), borderColor: F.akzent, borderWidth: 1.2, pointRadius: 0 }] },
      options: { scales: achsen(strom.einheit) },
    });
    $("#strom-quelle").textContent = `${strom.quelle} · Grosshandelspreis an der Strombörse, nicht der Haushaltstarif.`;
  }

  // Live-Karten erst laden, wenn sie sichtbar werden (spart Ladezeit)
  const beobachter = new IntersectionObserver((eintraege) => {
    for (const e of eintraege) {
      if (e.isIntersecting && !e.target.dataset.geladen) {
        e.target.dataset.geladen = "1";
        e.target.innerHTML = `<iframe src="${esc(e.target.dataset.src)}" loading="lazy" title="Live-Karte"></iframe>`;
      }
    }
  }, { rootMargin: "200px" });
  document.querySelectorAll(".einbettung").forEach((el) => { el.textContent = "Live-Karte wird geladen …"; beobachter.observe(el); });
}

/* ============================== STATUS ============================== */
const STATUS_NAMEN = {
  suchtrends: "Suchtrends Schweiz", femizid_kandidaten: "Femizid-Suche (Medien)", welt_femizide: "Tötungsrate Frauen weltweit",
  co2: "CO₂-Konzentration", temperatur_global: "Globale Temperatur", temperatur_schweiz: "Temperatur Schweiz",
  strompreise: "Strompreise Schweiz", gletscher: "Gletscher Schweiz",
};
async function statusTabelle() {
  const s = (await lade("status.json")) || {};
  const zeilen = Object.entries(s).sort((a, b) => (STATUS_NAMEN[a[0]] || a[0]).localeCompare(STATUS_NAMEN[b[0]] || b[0]));
  $("#status-tabelle tbody").innerHTML = zeilen.length
    ? zeilen.map(([k, e]) => `<tr><td>${esc(STATUS_NAMEN[k] || k)}</td><td>${esc(e.quelle || "")}</td>
        <td>${e.letzter_erfolg ? zeitFmt.format(new Date(e.letzter_erfolg)) : "–"}</td>
        <td class="${e.ok ? "ok" : "fehler"}">${e.ok ? "in Ordnung" : `Fehler beim letzten Abruf${e.fehler ? `: ${esc(e.fehler).slice(0, 120)}` : ""}`}</td></tr>`).join("")
    : `<tr><td colspan="4" class="leer">Die Datensammlung ist noch nicht gelaufen.</td></tr>`;
}

/* ============================== START ============================== */
for (const [name, f] of Object.entries({ suchtrends, femizideSchweiz, femizideWelt, umwelt, statusTabelle })) {
  f().catch((e) => console.error(name, e));
}
