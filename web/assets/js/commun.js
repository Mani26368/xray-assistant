/* Commun à toutes les pages : en-tête, pied de page, session, icônes, petits outils.
   Le texte venant de l'API est toujours inséré avec textContent, jamais comme du HTML. */
"use strict";

const API = "/api";

const $ = (id) => document.getElementById(id);

function el(balise, attributs = {}, ...enfants) {
  const noeud = document.createElement(balise);
  for (const [cle, valeur] of Object.entries(attributs)) {
    if (valeur == null || valeur === false) continue;
    if (cle === "class") noeud.className = valeur;
    else if (cle === "text") noeud.textContent = valeur;
    else noeud.setAttribute(cle, valeur === true ? "" : valeur);
  }
  for (const enfant of enfants) if (enfant != null) noeud.append(enfant);
  return noeud;
}

/* Icônes : dessins fixes écrits ici, jamais de texte venu de l'extérieur. Trait de 1,6, coins arrondis. */
const T = 'fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"';
const ICONES = {
  logo: '<svg viewBox="0 0 40 40" fill="none" aria-hidden="true"><rect width="40" height="40" rx="10" fill="#1d3437"/><path d="M9 15V11a2 2 0 0 1 2-2h4M25 9h4a2 2 0 0 1 2 2v4M31 25v4a2 2 0 0 1-2 2h-4M15 31h-4a2 2 0 0 1-2-2v-4" stroke="#5ccfc1" stroke-width="2" stroke-linecap="round"/><path d="M15 24l5-8 5 8M15 24h10" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/><circle cx="20" cy="16" r="2.4" fill="#fff"/><circle cx="15" cy="24" r="2.4" fill="#fff"/><circle cx="25" cy="24" r="2.4" fill="#5ccfc1"/></svg>',
  info: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M10 9v5M10 6.3v.1"/></svg>`,
  attention: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M10 3 2 17h16L10 3z"/><path d="M10 8.5v4M10 14.8v.1"/></svg>`,
  depot: `<svg viewBox="0 0 44 44" ${T} aria-hidden="true"><rect x="5" y="8" width="34" height="28" rx="6"/><path d="M22 28V16m0 0-5 5m5-5 5 5"/></svg>`,
  tableau: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><rect x="3" y="3" width="6" height="8" rx="1.5"/><rect x="11" y="3" width="6" height="5" rx="1.5"/><rect x="3" y="13" width="6" height="4" rx="1.5"/><rect x="11" y="10" width="6" height="7" rx="1.5"/></svg>`,
  analyser: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M3 7V4.5A1.5 1.5 0 0 1 4.5 3H7M13 3h2.5A1.5 1.5 0 0 1 17 4.5V7M17 13v2.5a1.5 1.5 0 0 1-1.5 1.5H13M7 17H4.5A1.5 1.5 0 0 1 3 15.5V13"/><circle cx="10" cy="10" r="3"/></svg>`,
  lot: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><rect x="5.5" y="5.5" width="11.5" height="11.5" rx="2.5"/><path d="M3 13V5a2 2 0 0 1 2-2h8"/></svg>`,
  historique: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="10" cy="10" r="7.25"/><path d="M10 6v4l3 2"/></svg>`,
  surveillance: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M3 16h14M5 13l3-4 3 2 4-6"/></svg>`,
  modeles: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="5" cy="10" r="2"/><circle cx="15" cy="5" r="2"/><circle cx="15" cy="15" r="2"/><path d="M7 9.2 13 5.8M7 10.8l6 3.4"/></svg>`,
  vide: `<svg viewBox="0 0 48 48" ${T} aria-hidden="true"><rect x="7" y="9" width="34" height="30" rx="6"/><path d="M7 31l10-9 8 7 6-5 10 8"/><circle cx="31" cy="18" r="3"/></svg>`,
  cadenas: `<svg viewBox="0 0 24 24" ${T} aria-hidden="true"><rect x="5" y="10" width="14" height="10" rx="2.5"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/></svg>`,
  lune: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M16.5 12.5A7 7 0 0 1 7.5 3.5a7 7 0 1 0 9 9z"/></svg>`,
  soleil: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="10" cy="10" r="3.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.3 4.3l1.4 1.4M14.3 14.3l1.4 1.4M4.3 15.7l1.4-1.4M14.3 5.7l1.4-1.4"/></svg>`,
  clavier: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><rect x="2" y="5" width="16" height="10" rx="2"/><path d="M5 8h1M8 8h1M11 8h1M14 8h1M6 12h8"/></svg>`,
  versions: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M4 6h12M4 10h12M4 14h7"/><circle cx="15" cy="14" r="2"/></svg>`,
  comptes: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="8" cy="7" r="3"/><path d="M2.5 17a5.5 5.5 0 0 1 11 0M14 5.5a2.5 2.5 0 0 1 0 5M15.5 13.5a4.5 4.5 0 0 1 2 3.5"/></svg>`,
  zoomPlus: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="9" cy="9" r="6"/><path d="M13.5 13.5 17 17M9 6.5v5M6.5 9h5"/></svg>`,
  zoomMoins: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="9" cy="9" r="6"/><path d="M13.5 13.5 17 17M6.5 9h5"/></svg>`,
  reinitialiser: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M4 10a6 6 0 1 0 2-4.5M4 3v3h3"/></svg>`,
  imprimer: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M6 8V3h8v5M6 14H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1h12a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1h-2"/><rect x="6" y="12" width="8" height="5" rx="1"/></svg>`,
  ok: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M4 10.5 8 14l8-8"/></svg>`,
  non: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M5 5l10 10M15 5 5 15"/></svg>`,
  contraste: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="10" cy="10" r="7"/><path d="M10 3v14" /><path d="M10 3a7 7 0 0 1 0 14z" fill="currentColor" stroke="none"/></svg>`,
  inverser: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><rect x="3" y="3" width="14" height="14" rx="3"/><path d="M3 17 17 3"/><path d="M3 17V3h14z" fill="currentColor" stroke="none" opacity=".35"/></svg>`,
  carte: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><circle cx="10" cy="10" r="7.5"/><circle cx="10" cy="10" r="4"/><circle cx="10" cy="10" r="1" fill="currentColor"/></svg>`,
  comparer: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><rect x="3" y="4" width="14" height="12" rx="2"/><path d="M10 2v16"/></svg>`,
  fleche: `<svg viewBox="0 0 20 20" ${T} aria-hidden="true"><path d="M4 10h12M11 5l5 5-5 5"/></svg>`,
};

function icone(nom) {
  const conteneur = document.createElement("span");
  conteneur.innerHTML = ICONES[nom];  // dessin fixe ci-dessus
  return conteneur.firstElementChild;
}

/* ---------- session ---------- */

async function lireSession() {
  try {
    const r = await fetch(`${API}/auth/moi`, { credentials: "same-origin", cache: "no-store" });
    if (r.ok) return await r.json();
  } catch { /* API injoignable : on reste déconnecté */ }
  return null;
}

async function seDeconnecter() {
  try { await fetch(`${API}/auth/deconnexion`, { method: "POST", credentials: "same-origin" }); } catch { /* rien */ }
  window.location.href = "/?sortie=1";
}

function initiales(nom) {
  const mots = (nom || "").replace(/^(dr|pr)\.?\s+/i, "").split(/\s+/).filter(Boolean);
  return ((mots[0]?.[0] ?? "") + (mots[1]?.[0] ?? "")).toUpperCase() || "?";
}

const NOM_ROLE = { medecin: "Radiologue", administrateur: "Administrateur" };

/* Réponses des modèles, écrites pour un médecin (les codes internes restent dans l'API et le journal). */
const LIBELLES = {
  normal: "normal", tuberculose: "tuberculose",
  fracture: "fracture", pas_de_fracture: "pas de fracture",
  kl_0_1: "KL 0-1 (pas ou peu d'arthrose)", kl_2: "KL 2 (arthrose débutante)", kl_3_4: "KL 3-4 (arthrose avancée)",
  spondylolisthesis: "spondylolisthésis", scoliose: "scoliose",
  carie: "carie", incluse: "dent incluse", infection: "infection", fracturee: "dent fracturée",
  couronne_racine_detruite: "couronne ou racine détruite", saine: "aucun problème",
};
const libelle = (code) => LIBELLES[code] ?? String(code ?? "").replaceAll("_", " ");

/* ---------- en-tête (pages internes : il faut être connecté) ---------- */

const PAGES = [
  ["/accueil.html", "Accueil", "accueil"],
  ["/a-propos.html", "À propos", "a-propos"],
];

function marque() {
  const nom = el("span", { class: "marque-nom", text: "Assistant radiographies" });
  nom.append(el("span", { text: "Service de radiologie" }));
  return el("a", { class: "marque", href: "/accueil.html", "aria-label": "Accueil du service" }, icone("logo"), nom);
}

function monterEntete() {
  const page = document.body.dataset.page;
  const nav = el("nav", { class: "navigation", id: "navigation", "aria-label": "Navigation principale" },
    ...PAGES.map(([lien, texte, cle]) => el("a", { href: lien, text: texte, "aria-current": cle === page ? "page" : null })));
  const menu = el("button", { class: "bouton-menu", type: "button", "aria-expanded": "false", "aria-controls": "navigation", text: "Menu" });
  menu.addEventListener("click", () => menu.setAttribute("aria-expanded", String(nav.classList.toggle("ouverte"))));
  const actions = el("div", { class: "entete-actions", id: "entete-actions" });
  const entete = el("header", { class: "entete" }, el("div", { class: "conteneur" }, marque(), nav, menu, actions));
  document.body.prepend(el("a", { class: "lien-evitement", href: "#contenu", text: "Aller au contenu" }), entete);
}

function majActions(session) {
  if (!session) return;
  const sortie = el("button", { class: "bouton secondaire petit", type: "button", text: "Se déconnecter" });
  sortie.addEventListener("click", seDeconnecter);
  $("entete-actions").replaceChildren(
    el("span", { class: "puce-utilisateur" }, el("span", { class: "initiales-mini", "aria-hidden": "true", text: initiales(session.nom) }),
      el("span", {}, el("strong", { text: session.nom }), el("span", { text: NOM_ROLE[session.role] ?? session.role }))),
    sortie);
}

/* ---------- pied de page ---------- */

function monterPied() {
  const colonne = (titre, liens) => el("div", {}, el("h2", { text: titre }),
    el("ul", {}, ...liens.map(([lien, texte]) => el("li", {}, el("a", { href: lien, text: texte })))));
  const pied = el("footer", { class: "pied" },
    el("div", { class: "conteneur pied-haut" },
      el("div", { class: "pied-presentation" }, marque(),
        el("p", { text: "Outil interne du service de radiologie. Un routeur reconnaît le type de radiographie, un modèle spécialisé l'analyse et une carte Grad-CAM montre où il a regardé. Le médecin garde toujours la décision." })),
      colonne("Le service", [["/accueil.html", "Accueil"], ["/accueil.html#modeles", "Modèles en service"], ["/accueil.html#pratiques", "Bonnes pratiques"]]),
      colonne("Le projet", [["/a-propos.html#equipe", "L'équipe"], ["/a-propos.html#donnees", "Données et confidentialité"], ["/a-propos.html#credits", "Crédits des images"]])),
    el("div", { class: "conteneur pied-bas" },
      el("div", { class: "universite" },
        el("strong", { text: "Université de Djibouti" }),
        el("span", { text: "Master 2 Intelligence artificielle et modélisation des données" }),
        el("span", { text: "Cours « Déploiement de modèles IA », 2026" })),
      el("div", { class: "pied-confidentialite" }, icone("cadenas"),
        el("div", {}, el("strong", { text: "Usage interne, données protégées" }),
          el("span", { text: "Aucune radiographie ni identité de patient n'est conservée sur le serveur. Démonstration technique, non clinique." })))));
  document.body.append(pied);
}

/* En-tête et pied tout de suite ; sans session valide, retour à la connexion (la porte d'entrée). */
async function monterPage({ pied = true, entete = true } = {}) {
  if (entete) monterEntete();
  if (pied) monterPied();
  const session = await lireSession();
  if (!session) {
    window.location.replace("/?expiree=1");
    return null;
  }
  if (entete) majActions(session);
  return session;
}

/* ---------- messages éphémères ---------- */

function toast(texte, type = "info") {
  let zone = $("toasts");
  if (!zone) {
    zone = el("div", { class: "toasts", id: "toasts", role: "status", "aria-live": "polite" });
    document.body.append(zone);
  }
  const message = el("div", { class: type === "erreur" ? "toast erreur" : "toast" }, icone(type === "erreur" ? "attention" : "info"), el("span", { text: texte }));
  zone.append(message);
  setTimeout(() => message.remove(), 4500);
}

/* ---------- réglages gardés dans ce navigateur (thème) ---------- */

function lireReglage(cle, defaut) {
  try { return window.localStorage.getItem(cle) ?? defaut; } catch { return defaut; }
}
function ecrireReglage(cle, valeur) {
  try { window.localStorage.setItem(cle, valeur); } catch { /* navigateur sans stockage : réglage non gardé */ }
}

/* ---------- vraies radiographies (scripts/images_site.py) ----------
   Si web/assets/radios/credits.json existe, chaque <img data-radio="role"> prend la vraie radiographie ;
   sinon le cadre affiche « Radiographie non installée ». */

let promesseRadios = null;
function chargerRadios() {
  promesseRadios ??= fetch("/assets/radios/credits.json", { cache: "no-store" })
    .then((r) => (r.ok ? r.json() : {}))
    .catch(() => ({}));
  return promesseRadios;
}

async function appliquerRadios(racine = document) {
  const credits = await chargerRadios();
  racine.querySelectorAll("img[data-radio]").forEach((img) => {
    const role = img.dataset.radio;
    const cadre = img.closest("[data-cadre-radio]") ?? img.parentElement;
    if (!credits[role]) return;  // pas d'image installée : le cadre affiche « Radiographie non installée »
    img.addEventListener("load", () => cadre.classList.add("avec-image"), { once: true });
    img.src = `/assets/radios/${role}.jpg`;
  });
  return credits;
}

async function afficherCredits(zone) {
  const credits = await chargerRadios();
  const entrees = Object.entries(credits);
  if (!entrees.length) {
    zone.replaceChildren(el("li", { text: "Aucune radiographie installée : lancer python scripts/images_site.py." }));
    return;
  }
  zone.replaceChildren(...entrees.map(([, c]) => el("li", {},
    el("a", { href: c.page, rel: "noopener", text: c.titre }), " ",
    el("span", { text: `${c.auteur}, licence ${c.licence}${c.source ? `, ${c.source}` : ", Wikimedia Commons"}.` }))));
}
