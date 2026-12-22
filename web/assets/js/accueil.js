/* Accueil interne du service : bonjour, état du système, activité du jour, modèles en service. */
"use strict";

const NOMS_TYPES = { thorax: "Thorax", os: "Os", genou: "Genou", colonne: "Colonne", dents: "Dents" };
const pct = (x) => (x == null ? "–" : `${Math.round(x * 100)} %`);
const libelle = (l) => (Array.isArray(l) ? (l.length ? l.join(", ") : "aucune anomalie") : (l ?? "–"));

async function lireLignesJournal() {
  const r = await fetch("/journal/predictions.jsonl", { credentials: "same-origin", cache: "no-store" });
  if (!r.ok) return [];
  return (await r.text()).split("\n").filter(Boolean).flatMap((ligne) => {
    try { return [JSON.parse(ligne)]; } catch { return []; }
  });
}

async function etatSysteme() {
  try {
    const sante = await fetch(`${API}/health`, { cache: "no-store" });
    const r = await fetch(`${API}/modules`, { credentials: "same-origin", cache: "no-store" });
    if (!sante.ok || !r.ok) throw new Error();
    const m = await r.json();
    $("point-api").className = "point ok";
    $("etat-api").textContent = "En service";
    $("etat-routeur").textContent = m.router?.version ?? "version inconnue";
    $("etat-seuil").textContent = pct(m.router?.threshold);
    $("etat-modeles").textContent = `${Object.keys(m.modules ?? {}).length} en service`;
    for (const carte of document.querySelectorAll("#cartes-modeles [data-type]")) {
      const c = m.modules?.[carte.dataset.type];
      if (!c) continue;
      carte.querySelector("[data-version]").textContent = `${c.version ?? "version ?"} · seuil ${pct(c.threshold)}`;
      carte.querySelector("[data-classes]").textContent = (c.labels ?? []).join(" · ");
    }
  } catch {
    $("point-api").className = "point ko";
    $("etat-api").textContent = "Injoignable";
  }
}

function activiteDuJour(journal, session) {
  const debut = new Date();
  debut.setHours(0, 0, 0, 0);
  const jour = journal.filter((l) => new Date(l.time) >= debut);
  const miennes = jour.filter((l) => l.utilisateur === session.identifiant);
  const reponses = jour.filter((l) => l.status === "ok");
  const tuiles = [
    ["Analyses du service", jour.length],
    ["Mes analyses", miennes.length],
    ["À vérifier (sous le seuil)", reponses.filter((l) => l.uncertain).length],
    ["Refus", jour.length - reponses.length],
  ];
  $("tuiles-jour").replaceChildren(...tuiles.map(([texte, valeur]) =>
    el("div", { class: "tuile" }, el("div", { class: "valeur", text: String(valeur) }), el("div", { class: "libelle", text: texte }))));

  const dernieres = journal.filter((l) => l.utilisateur === session.identifiant).slice(-5).reverse();
  const corps = $("table-miennes").tBodies[0];
  corps.replaceChildren(...(dernieres.length ? dernieres.map((l) => el("tr", {},
    el("td", { class: "tabulaire", text: new Date(l.time).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) }),
    el("td", { text: NOMS_TYPES[l.radio_type] ?? "–" }),
    el("td", {}, l.status === "ok" ? libelle(l.label) : el("span", { class: "etiquette refus", text: l.status === "uniform_image" ? "Image uniforme" : "Type inconnu" }),
      l.uncertain ? el("span", { class: "etiquette incertain", text: "à vérifier" }) : null),
    el("td", { class: "nombre", text: pct(l.confidence) }),
  )) : [el("tr", {}, el("td", { colspan: "4", class: "discret", text: "Aucune analyse à votre nom pour l'instant. Commencez par « Nouvelle analyse »." }))]));
}

async function demarrer() {
  const session = await monterPage();
  if (!session) return;
  $("bonjour").textContent = `Bonjour, ${session.nom}.`;
  $("date-du-jour").textContent = `Service de radiologie · ${new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" })}`;
  appliquerRadios();
  etatSysteme();
  activiteDuJour(await lireLignesJournal(), session);
  if (window.location.hash) document.querySelector(window.location.hash)?.scrollIntoView();
}

demarrer();
