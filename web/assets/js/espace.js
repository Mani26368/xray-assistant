/* Espace médecin : analyse d'une radio, analyse par lot, historique, surveillance, modèles.
   Toutes les requêtes passent par appel() : une session expirée renvoie vers la page de connexion. */
"use strict";

const JOURNAL = `${API}/journal`;  // un médecin ne reçoit que ses analyses ; un administrateur, tout
const TYPES = ["thorax", "os", "genou", "colonne", "dents"];
const NOM_TYPE = { thorax: "Thorax", os: "Os", genou: "Genou", colonne: "Colonne", dents: "Dents" };
const LIBELLE_DECISION = { ok: "Réponse donnée", unknown_type: "Type non reconnu", uniform_image: "Image uniforme" };
const REFUS = new Set(["unknown_type", "uniform_image"]);
const SEUIL_ROUTEUR_DEFAUT = 0.6;

let utilisateur = null;
let seuils = { routeur: SEUIL_ROUTEUR_DEFAUT, modules: {} };
let etiquettes = {};          // réponses possibles de chaque type, lues dans /modules
let visionneuseActive = null; // pour les raccourcis de zoom

/* ---------- outils ---------- */

// Les dents sont multi-étiquettes : le modèle peut renvoyer une liste.
const texteLabel = (l) => (Array.isArray(l) ? (l.length ? l.map(libelle).join(", ") : "aucun problème") : (l == null ? "" : libelle(l)));
const pourcent = (x) => (x == null ? "–" : `${Math.round(x * 100)} %`);
const nombre = (x, d = 0) => (x == null ? "–" : x.toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: d }));
const dateLisible = (iso) => new Date(iso).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" });
const dateCourte = (iso) => new Date(iso).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
const taille = (octets) => (octets < 1024 ? `${octets} octets` : octets < 1024 * 1024 ? `${nombre(octets / 1024, 0)} Ko` : `${nombre(octets / 1024 / 1024, 1)} Mo`);

function mediane(valeurs) {
  if (!valeurs.length) return null;
  const triees = [...valeurs].sort((a, b) => a - b);
  const m = Math.floor(triees.length / 2);
  return triees.length % 2 ? triees[m] : (triees[m - 1] + triees[m]) / 2;
}

class SessionTerminee extends Error {}

async function appel(adresse, options = {}) {
  const r = await fetch(adresse, { credentials: "same-origin", cache: "no-store", ...options });
  if (r.status === 401) {
    window.location.replace("/?expiree=1");
    throw new SessionTerminee("Session terminée.");
  }
  return r;
}

async function lireJson(reponse) {
  try { return await reponse.json(); } catch { return {}; }
}

function message(classe, texte) {
  return el("div", { class: `message ${classe}`, role: classe === "erreur" ? "alert" : "status", text: texte });
}

function jauge(valeur, repere) {
  const remplissage = el("span");
  remplissage.style.width = `${Math.round((valeur ?? 0) * 100)}%`;
  const barre = el("span", { class: "jauge-barre" }, remplissage);
  if (repere != null) {
    const trait = el("i", { class: "repere", title: `Seuil : ${pourcent(repere)}` });
    trait.style.left = `${repere * 100}%`;
    barre.append(trait);
  }
  return el("dd", { class: "jauge" }, barre, el("span", { class: "jauge-valeur", text: pourcent(valeur) }));
}

function champ(titre, valeur) {
  return el("div", {}, el("dt", { text: titre }), valeur instanceof Node ? valeur : el("dd", { text: valeur }));
}

/* ---------- onglets ---------- */

const tousLesOnglets = [...document.querySelectorAll('[role="tab"]')];
let onglets = tousLesOnglets;  // les onglets marqués data-admin ne sont gardés que pour les administrateurs
const CHARGEMENTS = { "vue-historique": () => chargerHistorique(), "vue-surveillance": () => chargerSurveillance(),
  "vue-qualite": () => chargerQualite(), "vue-modeles": () => { chargerModeles(); chargerVersions(); }, "vue-comptes": () => chargerComptes() };

function ouvrir(onglet, focus = false) {
  $("vue-diagnostic").hidden = true;
  $("vue-rapport").hidden = true;
  history.replaceState(null, "", `#${onglet.id.replace("onglet-", "")}`);
  for (const o of onglets) {
    const actif = o === onglet;
    o.setAttribute("aria-selected", String(actif));
    o.tabIndex = actif ? 0 : -1;
    $(o.getAttribute("aria-controls")).hidden = !actif;
  }
  if (focus) onglet.focus();
  CHARGEMENTS[onglet.getAttribute("aria-controls")]?.();
}

tousLesOnglets.forEach((o) => {
  o.prepend(icone(o.dataset.icone));
  o.addEventListener("click", () => ouvrir(o));
  o.addEventListener("keydown", (e) => {
    const pas = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[e.key];
    const i = onglets.indexOf(o);
    if (pas) { e.preventDefault(); ouvrir(onglets[(i + pas + onglets.length) % onglets.length], true); }
  });
});

/* ---------- état du système ---------- */

async function verifierSysteme() {
  try {
    const sante = await fetch(`${API}/health`, { cache: "no-store" });
    if (!sante.ok) throw new Error();
    const r = await appel(`${API}/modules`);
    const m = await lireJson(r);
    seuils = { routeur: m.router?.threshold ?? SEUIL_ROUTEUR_DEFAUT,
      modules: Object.fromEntries(Object.entries(m.modules ?? {}).map(([n, c]) => [n, c.threshold])) };
    etiquettes = Object.fromEntries(Object.entries(m.modules ?? {}).map(([n, c]) => [n, c.labels ?? []]));
    $("point-api").className = "point ok";
    $("etat-api").textContent = "API en service";
    $("etat-routeur").textContent = `Routeur ${m.router?.version ?? "version inconnue"}`;
  } catch (erreur) {
    if (erreur instanceof SessionTerminee) return;
    $("point-api").className = "point ko";
    $("etat-api").textContent = "API injoignable";
  }
}

/* ---------- prédiction ---------- */

async function predire(fichier) {
  const formulaire = new FormData();
  formulaire.append("file", fichier, fichier.name);
  const r = await appel(`${API}/predict`, { method: "POST", body: formulaire });
  const contenu = await lireJson(r);
  // Image noire, blanche ou d'un seul gris : l'API la refuse avant le routeur (erreur 400).
  if (r.status === 400 && /uniforme/i.test(contenu.detail ?? "")) return { status: "uniform_image", message: contenu.detail };
  if (!r.ok) throw new Error(contenu.detail || `L'analyse a échoué (erreur ${r.status}).`);
  return contenu;
}

/* ---------- ANALYSER : une radio ---------- */

let fichierUn = null;
let urlApercu = null;
let derniereAnalyse = null;  // { res, nomFichier, v, carte } : ce que la page Diagnostic reprend

/* Le parcours d'un examen, étape par étape : 1 déposer, 2 analyser, 3 lire l'image, 4 diagnostic, 5 rapport. */
function etape(n) {
  document.querySelectorAll(".etapes-parcours li").forEach((li) => {
    const k = Number(li.dataset.etape);
    li.classList.toggle("fait", k < n);
    if (k === n) li.setAttribute("aria-current", "step"); else li.removeAttribute("aria-current");
  });
}
// Le même repère d'étapes en haut des pages Diagnostic et Rapport.
["vue-diagnostic", "vue-rapport"].forEach((id) => $(id).querySelector(".vue-tete").after($("etapes-parcours").cloneNode(true)));
document.querySelectorAll(".etapes-parcours").forEach((ol, i) => { if (i) ol.removeAttribute("id"); });

function choisirFichier(fichier) {
  if (!fichier) return;
  if (!["image/png", "image/jpeg"].includes(fichier.type)) {
    $("resultat").replaceChildren(message("erreur", "Ce fichier n'est pas une image PNG ou JPG. Choisir une radiographie dans l'un de ces formats."));
    return;
  }
  fichierUn = fichier;
  if (urlApercu) URL.revokeObjectURL(urlApercu);
  urlApercu = URL.createObjectURL(fichier);
  const image = $("apercu-image");
  image.addEventListener("load", () => { $("apercu-dimensions").textContent = `${image.naturalWidth} × ${image.naturalHeight} px`; }, { once: true });
  image.src = urlApercu;
  $("apercu-nom").textContent = fichier.name;
  $("apercu-taille").textContent = taille(fichier.size);
  $("apercu-dimensions").textContent = "…";
  $("resultat").replaceChildren();
  $("zone-depot").hidden = true;
  $("zone-apercu").hidden = false;
  etape(2);
  $("bouton-analyser").focus();
}

$("bouton-analyser").addEventListener("click", async () => {
  const bouton = $("bouton-analyser");
  bouton.disabled = true;
  bouton.replaceChildren(el("span", { class: "chargement", "aria-hidden": "true" }), " Analyse en cours…");
  try {
    afficherCompteRendu(await predire(fichierUn), fichierUn.name);
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("resultat").replaceChildren(message("erreur", erreur.message));
  } finally {
    bouton.disabled = false;
    bouton.textContent = "Analyser la radiographie";
  }
});

$("bouton-changer-image").addEventListener("click", () => {
  $("zone-apercu").hidden = true;
  $("zone-depot").hidden = false;
  $("fichier-une").value = "";
  $("resultat").replaceChildren();
  etape(1);
});

$("fichier-une").addEventListener("change", (e) => choisirFichier(e.target.files[0]));
const depot = $("depot-une");
["dragenter", "dragover"].forEach((ev) => depot.addEventListener(ev, (e) => { e.preventDefault(); depot.classList.add("survol"); }));
["dragleave", "drop"].forEach((ev) => depot.addEventListener(ev, (e) => { e.preventDefault(); depot.classList.remove("survol"); }));
depot.addEventListener("drop", (e) => choisirFichier(e.dataTransfer.files[0]));

/* Visionneuse de poste de lecture : zoom (molette, boutons, touches + − 0), déplacement (glisser),
   comparaison radio / Grad-CAM, opacité de la carte, contraste, luminosité, inversion.
   Tout se passe dans le navigateur : rien n'est envoyé au serveur. */
function creerVisionneuse(src, srcChaleur, textes = {}) {
  const image = el("img", { src, alt: "Radiographie envoyée" });
  const calque = el("div", { class: "calque" }, image);
  const chaleur = srcChaleur ? el("img", { class: "chaleur", src: srcChaleur, alt: "Carte Grad-CAM superposée à la radiographie" }) : null;
  if (chaleur) calque.append(chaleur);
  const indicateur = el("span", { class: "texte-coin bas-droite", text: "Échelle 100 %" });
  const dimensions = el("span");
  const cadre = el("div", { class: "cadre-image", tabindex: "0", "aria-label": "Radiographie : molette pour zoomer, glisser pour déplacer, double-clic pour revenir à l'image entière" },
    calque,
    el("span", { class: "texte-coin haut-gauche" }, textes.fichier ?? "", el("br"), dimensions),
    el("span", { class: "texte-coin haut-droite" }, (textes.type ?? "").toUpperCase(), el("br"), textes.date ?? ""),
    el("span", { class: "texte-coin bas-gauche", text: textes.mention ?? "" }),
    indicateur);
  const ligne = chaleur ? el("span", { class: "ligne-coupe" }) : null;
  if (ligne) cadre.append(ligne);
  image.addEventListener("load", () => { dimensions.textContent = `${image.naturalWidth} × ${image.naturalHeight}`; }, { once: true });

  const etat = { echelle: 1, x: 0, y: 0, contraste: 100, luminosite: 100, inverse: false, coupe: 0, opacite: 100, carte: Boolean(chaleur) };
  const appliquer = () => {
    const { width: l, height: h } = cadre.getBoundingClientRect();
    etat.x = Math.min(0, Math.max(l * (1 - etat.echelle), etat.x));
    etat.y = Math.min(0, Math.max(h * (1 - etat.echelle), etat.y));
    calque.style.transform = `translate(${etat.x}px, ${etat.y}px) scale(${etat.echelle})`;
    calque.style.filter = `contrast(${etat.contraste}%) brightness(${etat.luminosite}%)${etat.inverse ? " invert(1)" : ""}`;
    if (chaleur) {
      chaleur.hidden = !etat.carte;
      chaleur.style.opacity = etat.opacite / 100;
      cadre.style.setProperty("--coupe", `${etat.coupe}%`);
      ligne.hidden = !etat.carte || etat.coupe === 0;
    }
    indicateur.textContent = `Échelle ${Math.round(etat.echelle * 100)} %`;
    rappels.forEach((f) => f(etat));
  };
  const rappels = [];
  const zoomer = (facteur, cx, cy) => {
    const boite = cadre.getBoundingClientRect();
    const px = cx ?? boite.width / 2, py = cy ?? boite.height / 2;
    const nouvelle = Math.min(8, Math.max(1, etat.echelle * facteur));
    etat.x = px - (px - etat.x) * (nouvelle / etat.echelle);
    etat.y = py - (py - etat.y) * (nouvelle / etat.echelle);
    etat.echelle = nouvelle;
    appliquer();
  };
  const reinitialiser = () => { Object.assign(etat, { echelle: 1, x: 0, y: 0 }); appliquer(); };
  const regler = (changements) => { Object.assign(etat, changements); appliquer(); };

  cadre.addEventListener("wheel", (e) => {
    e.preventDefault();
    const boite = cadre.getBoundingClientRect();
    zoomer(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - boite.left, e.clientY - boite.top);
  }, { passive: false });
  let depart = null;
  cadre.addEventListener("pointerdown", (e) => {
    if (etat.echelle === 1) return;
    depart = { x: e.clientX - etat.x, y: e.clientY - etat.y };
    cadre.setPointerCapture(e.pointerId);
    cadre.classList.add("deplacement");
  });
  cadre.addEventListener("pointermove", (e) => {
    if (!depart) return;
    etat.x = e.clientX - depart.x;
    etat.y = e.clientY - depart.y;
    appliquer();
  });
  const finir = () => { depart = null; cadre.classList.remove("deplacement"); };
  cadre.addEventListener("pointerup", finir);
  cadre.addEventListener("pointercancel", finir);
  cadre.addEventListener("dblclick", reinitialiser);
  new ResizeObserver(() => appliquer()).observe(cadre);
  requestAnimationFrame(appliquer);

  const api = { cadre, etat, zoomer, reinitialiser, regler, quandChange: (f) => rappels.push(f), aCarte: Boolean(chaleur) };
  visionneuseActive = api;
  return api;
}

/* Barre d'outils au-dessus de l'image, comme sur un poste de lecture. */
function barreOutils(v) {
  const outil = (nom, titre, action, bascule = null) => {
    const b = el("button", { class: "outil-image", type: "button", title: titre, "aria-label": titre }, icone(nom));
    if (bascule) {
      b.setAttribute("aria-pressed", "false");
      v.quandChange((etat) => b.setAttribute("aria-pressed", String(bascule(etat))));
    }
    b.addEventListener("click", action);
    return b;
  };
  const barre = el("div", { class: "barre-outils", role: "toolbar", "aria-label": "Outils de la visionneuse" },
    outil("zoomPlus", "Zoomer (+)", () => v.zoomer(1.4)),
    outil("zoomMoins", "Dézoomer (−)", () => v.zoomer(1 / 1.4)),
    outil("reinitialiser", "Image entière (0)", v.reinitialiser),
    el("span", { class: "separateur" }),
    outil("contraste", "Contraste renforcé", () => v.regler({ contraste: v.etat.contraste === 100 ? 160 : 100 }), (e) => e.contraste !== 100),
    outil("inverser", "Inverser les niveaux de gris", () => v.regler({ inverse: !v.etat.inverse }), (e) => e.inverse));
  if (v.aCarte) {
    barre.append(el("span", { class: "separateur" }),
      outil("carte", "Afficher la carte Grad-CAM", () => v.regler({ carte: !v.etat.carte }), (e) => e.carte),
      outil("comparer", "Comparer radio et carte", () => v.regler({ carte: true, coupe: v.etat.coupe ? 0 : 50 }), (e) => e.coupe > 0));
  }
  const imprimer = outil("imprimer", "Imprimer ou enregistrer en PDF (P)", () => window.print());
  imprimer.classList.add("a-droite");
  barre.append(imprimer);
  return barre;
}

/* Curseurs de réglage fin, sous l'image. */
function reglagesImage(v) {
  const curseur = (libelle, cle, min, max) => {
    const sortie = el("output", { text: `${v.etat[cle]} %` });
    const entree = el("input", { type: "range", min, max, value: v.etat[cle], "aria-label": libelle });
    entree.addEventListener("input", () => v.regler({ [cle]: Number(entree.value) }));
    v.quandChange((etat) => { entree.value = etat[cle]; sortie.textContent = `${etat[cle]} %`; });
    return el("label", {}, el("span", { text: libelle }), sortie, entree);
  };
  const zone = el("div", { class: "commandes-image" });
  if (v.aCarte) zone.append(curseur("Comparer radio et carte", "coupe", 0, 100), curseur("Opacité de la carte", "opacite", 0, 100));
  zone.append(curseur("Contraste", "contraste", 50, 200), curseur("Luminosité", "luminosite", 50, 200));
  return zone;
}

/* Vignettes de présentation, comme « Standard / Heatmap » sur les postes de lecture. */
function vignettes(v, src, srcChaleur) {
  const presets = [
    ["Standard", src, { carte: false, coupe: 0, contraste: 100, luminosite: 100, inverse: false }, ""],
    ...(srcChaleur ? [["Grad-CAM", srcChaleur, { carte: true, coupe: 0, opacite: 100, contraste: 100, luminosite: 100, inverse: false }, ""]] : []),
    ["Contraste", src, { carte: false, coupe: 0, contraste: 170, luminosite: 95, inverse: false }, "filtre-contraste"],
    ["Inversée", src, { carte: false, coupe: 0, contraste: 100, luminosite: 100, inverse: true }, "filtre-inverse"],
  ];
  const boutons = presets.map(([nom, image, reglage, filtre]) => {
    const b = el("button", { class: "vignette", type: "button", "aria-pressed": "false" },
      el("img", { src: image, alt: "", class: filtre || null }), el("span", { text: nom }));
    b.addEventListener("click", () => {
      v.regler(reglage);
      boutons.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    return b;
  });
  boutons[srcChaleur ? 1 : 0].setAttribute("aria-pressed", "true");
  return el("div", { class: "vignettes" }, ...boutons);
}

function anneau(valeur, libelle, classe = "") {
  const rayon = 52, tour = 2 * Math.PI * rayon;
  const cercle = svg("circle", { class: "anneau-valeur", cx: 60, cy: 60, r: rayon });
  cercle.style.strokeDasharray = `${tour}`;
  cercle.style.strokeDashoffset = `${tour * (1 - (valeur ?? 0))}`;
  const dessin = svg("svg", { viewBox: "0 0 120 120", "aria-hidden": "true" });
  dessin.append(svg("circle", { class: "anneau-fond", cx: 60, cy: 60, r: rayon }), cercle);
  return el("div", { class: `anneau-score ${classe}`, role: "img", "aria-label": `${libelle} : ${pourcent(valeur)}` }, dessin,
    el("div", {}, el("strong", { text: valeur == null ? "–" : pourcent(valeur) }), el("span", { text: libelle })));
}

function blocProbabilites(res) {
  const probas = Object.entries(res.probabilities ?? {}).sort((a, b) => b[1] - a[1]);
  if (!probas.length) return null;
  const titre = res.multi_label ? "Probabilité de chaque problème" : "Probabilité de chaque réponse";
  return el("section", { class: "bloc-panneau" }, el("h4", { text: titre }),
    el("ul", { class: "liste-probas" }, ...probas.map(([classe, p]) => {
      const choisie = res.multi_label ? p >= 0.5 : classe === res.label;
      const remplissage = el("i");
      remplissage.style.width = `${p * 100}%`;
      return el("li", { class: choisie ? "choisie" : null }, remplissage, el("span", { text: libelle(classe) }), el("strong", { text: pourcent(p) }));
    })),
    res.multi_label ? el("p", { class: "discret", text: "Chaque problème est évalué à part : les pourcentages ne s'additionnent pas." }) : null);
}

function afficherCompteRendu(res, nomFichier) {
  const refus = REFUS.has(res.status);
  const carte = !refus && res.heatmap_png_base64 ? `data:image/png;base64,${res.heatmap_png_base64}` : null;
  const v = creerVisionneuse(urlApercu, carte, {
    fichier: nomFichier, type: refus ? "Type inconnu" : NOM_TYPE[res.radio_type] ?? res.radio_type,
    date: new Date().toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }),
    mention: "Prédiction expérimentale, non clinique",
  });
  derniereAnalyse = { res, nomFichier, v, carte };
  const colonneImage = el("div", { class: "station-image" }, barreOutils(v), v.cadre, reglagesImage(v));

  const panneau = el("aside", { class: "station-panneau", "aria-label": "Présentation de l'image et lecture de l'IA" });
  panneau.append(vignettes(v, urlApercu, carte));
  const lecture = el("section", { class: "bloc-panneau bloc-score" });
  if (refus) {
    lecture.append(res.status === "unknown_type" ? anneau(res.router_confidence, "confiance du routeur", "anneau-refus") : null,
      el("div", {}, el("span", { class: "etiquette refus", text: res.status === "uniform_image" ? "Image uniforme" : "Type inconnu" }),
        el("p", { text: res.message || "Le système refuse de répondre." })));
  } else {
    lecture.append(anneau(res.confidence, "confiance", res.uncertain ? "anneau-incertain" : ""),
      el("div", {},
        el("span", { class: "discret", text: `Lecture de l'IA · ${NOM_TYPE[res.radio_type] ?? res.radio_type}` }),
        el("strong", { class: "prediction", text: texteLabel(res.label) }),
        res.uncertain ? el("span", { class: "etiquette incertain", text: "Incertain, à vérifier" }) : el("span", { class: "etiquette sur", text: "Au-dessus du seuil du modèle" })));
  }
  const versDiagnostic = el("button", { class: "bouton large", type: "button" }, "Passer au diagnostic", icone("fleche"));
  versDiagnostic.addEventListener("click", ouvrirDiagnostic);
  panneau.append(lecture,
    el("section", { class: "bloc-panneau bloc-suite" },
      el("p", { class: "discret", text: "Travaillez l'image (zoom, contraste, carte), puis passez au diagnostic : le rapport reprendra l'image telle que vous l'avez réglée." }),
      versDiagnostic));

  $("bouton-autre-radio").hidden = false;
  $("zone-apercu").hidden = true;
  $("resultat").replaceChildren(el("article", { class: "analyse station" }, colonneImage, panneau));
  etape(3);
}

/* ---------- DIAGNOSTIC ----------
   L'identité du patient et le commentaire ne quittent jamais cette page : ils ne servent qu'au PDF.
   Seul l'avis (d'accord ou bonne réponse) peut être transmis à l'API, avec le n° d'analyse. */

let examen = null;

function chargerImage(source) {
  return new Promise((ok, ko) => {
    const image = new Image();
    image.addEventListener("load", () => ok(image), { once: true });
    image.addEventListener("error", ko, { once: true });
    image.src = source;
  });
}

/* L'image telle que le médecin l'a réglée : contraste, luminosité, inversion, carte et son opacité. */
async function instantane(v, source, sourceCarte) {
  const image = await chargerImage(source);
  const r = Math.min(1, 1400 / Math.max(image.naturalWidth, image.naturalHeight));
  const toile = el("canvas");
  toile.width = Math.round(image.naturalWidth * r);
  toile.height = Math.round(image.naturalHeight * r);
  const ctx = toile.getContext("2d");
  const e = v.etat;
  ctx.fillStyle = "#000";
  ctx.fillRect(0, 0, toile.width, toile.height);
  ctx.filter = `contrast(${e.contraste}%) brightness(${e.luminosite}%)${e.inverse ? " invert(1)" : ""}`;
  ctx.drawImage(image, 0, 0, toile.width, toile.height);
  if (sourceCarte && e.carte) {
    const carte = await chargerImage(sourceCarte);
    ctx.save();
    ctx.beginPath();
    ctx.rect(toile.width * e.coupe / 100, 0, toile.width, toile.height);
    ctx.clip();
    ctx.globalAlpha = e.opacite / 100;
    ctx.drawImage(carte, 0, 0, toile.width, toile.height);
    ctx.restore();
  }
  const reglages = [
    sourceCarte && e.carte ? `carte Grad-CAM ${e.opacite} %` : "sans carte",
    `contraste ${e.contraste} %`, `luminosité ${e.luminosite} %`, e.inverse ? "niveaux inversés" : null,
  ].filter(Boolean).join(", ");
  return { toile, legende: `Image entière, réglages du médecin : ${reglages}.` };
}

function possiblesCorrections(res) {
  return [...(etiquettes[res.radio_type] ?? []), ...(res.radio_type === "dents" ? ["saine"] : [])].filter((c) => c !== res.label);
}

function lignesResultat(res) {
  if (REFUS.has(res.status)) {
    return [["Décision de l'IA", res.status === "uniform_image" ? "Refus : image uniforme" : "Refus : type inconnu"],
      ["Confiance du routeur", `${pourcent(res.router_confidence)} (seuil ${pourcent(seuils.routeur)})`],
      ["N° d'analyse", res.prediction_id ?? "–"]];
  }
  const probas = Object.entries(res.probabilities ?? {}).sort((a, b) => b[1] - a[1]).slice(0, 5)
    .map(([c, p]) => `${libelle(c)} ${pourcent(p)}`).join(", ");
  return [
    ["Type reconnu", `${NOM_TYPE[res.radio_type] ?? res.radio_type} (routeur ${pourcent(res.router_confidence)})`],
    ["Résultat", texteLabel(res.label)],
    ["Confiance", `${pourcent(res.confidence)} (seuil ${pourcent(seuils.modules[res.radio_type])})`],
    ["Statut", res.uncertain ? "Incertain, à vérifier" : "Au-dessus du seuil du modèle"],
    ...(probas ? [["Probabilités", probas]] : []),
    ["Version du modèle", res.model_version ?? "–"],
    ["N° d'analyse", res.prediction_id ?? "–"],
  ];
}

async function ouvrirDiagnostic() {
  if (!derniereAnalyse) return;
  const { res, nomFichier, v, carte } = derniereAnalyse;
  const { toile, legende } = await instantane(v, urlApercu, carte);
  const refus = REFUS.has(res.status);
  if (examen?.res !== res) {
    // Nouvel examen : on repart d'un formulaire vide, sauf le n° de la radio proposé par défaut.
    $("formulaire-diagnostic").reset();
    $("dg-numero").value = res.prediction_id ?? "";
  }
  examen = { res, nomFichier, toile, legende, avisEnvoye: examen?.res === res ? examen.avisEnvoye : false };
  $("diagnostic-image").src = toile.toDataURL("image/jpeg", 0.92);
  $("diagnostic-legende").textContent = legende;

  const zone = $("dg-resultat");
  // À l'écran, les probabilités sont en barres juste en dessous : pas besoin de la ligne de texte (gardée dans le PDF).
  zone.replaceChildren(el("dl", { class: "lignes-cr" }, ...lignesResultat(res).filter(([t]) => t !== "Probabilités").map(([t, val]) =>
    el("div", {}, el("dt", { text: t }), el("dd", { text: val })))));
  if (refus) zone.prepend(el("span", { class: "etiquette refus", text: "L'IA a refusé de répondre" }));
  else {
    zone.prepend(el("span", { class: res.uncertain ? "etiquette incertain" : "etiquette sur", text: res.uncertain ? "Incertain, à vérifier" : "Au-dessus du seuil" }));
    const probas = blocProbabilites(res);
    if (probas) zone.append(probas);
  }

  $("dg-choix").hidden = refus;
  $("dg-transmettre").closest("label").hidden = refus || !res.prediction_id;
  $("dg-correction").replaceChildren(...possiblesCorrections(res).map((c) => el("option", { value: c, text: libelle(c) })));
  $("dg-erreur").hidden = true;

  montrerVue("vue-diagnostic");
  etape(4);
  window.scrollTo({ top: 0 });
  $("titre-diagnostic").focus({ preventScroll: true });
}

function montrerVue(id) {
  document.querySelectorAll(".vue").forEach((vue) => { vue.hidden = vue.id !== id; });
  window.scrollTo({ top: 0 });
}

function revenirImage() {
  montrerVue("vue-analyser");
  history.replaceState(null, "", "#analyser");
  etape(derniereAnalyse ? 3 : $("zone-apercu").hidden ? 1 : 2);
}
function revenirDiagnostic() {
  montrerVue("vue-diagnostic");
  etape(4);
}
$("retour-image").addEventListener("click", revenirImage);
$("retour-image-2").addEventListener("click", revenirImage);
$("retour-image-3").addEventListener("click", revenirImage);
$("retour-diagnostic").addEventListener("click", revenirDiagnostic);
$("bouton-modifier").addEventListener("click", revenirDiagnostic);
$("titre-diagnostic").tabIndex = -1;

document.querySelectorAll('input[name="decision"]').forEach((r) => r.addEventListener("change", () => {
  $("dg-correction").closest("label").hidden = r.value !== "correction" || !r.checked;
}));

async function envoyerAvis(res, decision, correction) {
  try {
    const r = await appel(`${API}/retours`, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(decision === "accord" ? { prediction_id: res.prediction_id, accord: true } : { prediction_id: res.prediction_id, accord: false, correction }) });
    if (!r.ok) { toast((await lireJson(r)).detail || `Avis non transmis (erreur ${r.status}).`, "erreur"); return false; }
    return true;
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) toast("Le serveur ne répond pas : avis non transmis.", "erreur");
    return false;
  }
}

$("formulaire-diagnostic").addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  if (!examen) return;
  const { res } = examen;
  const refus = REFUS.has(res.status);
  const valeur = (id) => $(id).value.trim();
  const manquants = [["dg-numero", "le n° de la radio"], ["dg-nom", "le nom du patient"], ["dg-id", "l'ID du patient"], ["dg-secu", "le n° de sécurité sociale"]]
    .filter(([id]) => !valeur(id));
  const decision = document.querySelector('input[name="decision"]:checked')?.value;
  const erreurs = [];
  if (manquants.length) erreurs.push(`Compléter ${manquants.map(([, t]) => t).join(", ")}.`);
  if (!refus && !decision) erreurs.push("Choisir votre décision : confirmer ou corriger le résultat de l'IA.");
  if (refus && !valeur("dg-commentaire")) erreurs.push("L'IA a refusé de répondre : écrire votre conclusion.");
  if (erreurs.length) {
    $("dg-erreur").textContent = erreurs.join(" ");
    $("dg-erreur").hidden = false;
    $(manquants[0]?.[0] ?? (refus ? "dg-commentaire" : "dg-choix"))?.focus?.();
    return;
  }
  $("dg-erreur").hidden = true;
  const correction = $("dg-correction").value;
  const bouton = $("bouton-rapport");
  bouton.disabled = true;
  try {
    let transmis = examen.avisEnvoye;
    if (!refus && res.prediction_id && $("dg-transmettre").checked && !examen.avisEnvoye) {
      transmis = examen.avisEnvoye = await envoyerAvis(res, decision, correction);
    }
    const blob = await new Promise((ok) => examen.toile.toBlob(ok, "image/jpeg", 0.9));
    const octets = new Uint8Array(await blob.arrayBuffer());
    const pdf = PDF.rapport({
      service: "Service de radiologie · Assistant radiographies",
      medecin: utilisateur ? `${utilisateur.nom} (${utilisateur.identifiant})` : "",
      date: new Date().toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" }),
      identite: [["N° de la radio", valeur("dg-numero")], ["Nom du patient", valeur("dg-nom")], ["ID du patient", valeur("dg-id")], ["N° de sécurité sociale", valeur("dg-secu")]],
      image: { octets, largeur: examen.toile.width, hauteur: examen.toile.height, legende: examen.legende.replace("Image entière, réglages du médecin : ", "Réglages : ") },
      resultatIa: lignesResultat(res),
      decision: [
        ["Décision", refus ? "L'IA a refusé de répondre ; conclusion du médecin ci-dessous" : decision === "accord" ? "Résultat de l'IA confirmé" : `Résultat corrigé : ${libelle(correction)}`],
        ["Avis transmis (surveillance)", refus ? "sans objet" : transmis ? "oui, sans identité ni commentaire" : "non"],
      ],
      commentaire: $("dg-commentaire").value.trim(),
      mentions: [
        "Le résultat de l'IA est une prédiction expérimentale d'un modèle non validé en conditions cliniques. Il ne remplace pas l'avis du médecin, qui seul pose le diagnostic.",
        "La carte Grad-CAM montre les zones qui ont le plus pesé dans la prédiction, pas la cause du résultat.",
      ],
    });
    examen.pdf = pdf;
    examen.nomPdf = `rapport_${valeur("dg-numero").replace(/[^\w.-]+/g, "_")}.pdf`;
    afficherRapport({
      resume: [["N° de la radio", valeur("dg-numero")], ["Patient", `${valeur("dg-nom")} (ID ${valeur("dg-id")})`],
        ["N° de sécurité sociale", valeur("dg-secu")],
        ["Résultat de l'IA", REFUS.has(res.status) ? "Pas de réponse (refus)" : `${texteLabel(res.label)}, ${pourcent(res.confidence)}`],
        ["Décision", refus ? "Conclusion du médecin" : decision === "accord" ? "Résultat de l'IA confirmé" : `Résultat corrigé : ${libelle(correction)}`],
        ["Médecin", utilisateur ? `${utilisateur.nom} (${utilisateur.identifiant})` : ""]],
      conclusion: $("dg-commentaire").value.trim() || "Aucune conclusion écrite.",
    });
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) toast(`Le rapport n'a pas pu être créé : ${erreur.message}`, "erreur");
  } finally {
    bouton.disabled = false;
  }
});

function autreRadio() {
  $("resultat").replaceChildren();
  $("zone-apercu").hidden = true;
  $("zone-depot").hidden = false;
  $("bouton-autre-radio").hidden = true;
  $("fichier-une").value = "";
  $("formulaire-diagnostic").reset();
  $("dg-correction").closest("label").hidden = true;
  examen = null;
  derniereAnalyse = null;
  visionneuseActive = null;
  revenirImage();
}
$("bouton-autre-radio").addEventListener("click", autreRadio);

function afficherRapport({ resume, conclusion }) {
  $("rapport-image").src = $("diagnostic-image").src;
  $("rapport-resume").replaceChildren(...resume.map(([t, v]) => el("div", {}, el("dt", { text: t }), el("dd", { text: v }))));
  $("rapport-conclusion").textContent = conclusion;
  montrerVue("vue-rapport");
  etape(5);
  $("titre-rapport").focus({ preventScroll: true });
}
$("titre-rapport").tabIndex = -1;

$("bouton-telecharger").addEventListener("click", () => {
  if (!examen?.pdf) return;
  const lien = el("a", { href: URL.createObjectURL(examen.pdf), download: examen.nomPdf });
  document.body.append(lien);
  lien.click();
  lien.remove();
  setTimeout(() => URL.revokeObjectURL(lien.href), 10000);
  toast("Rapport téléchargé.");
});
$("bouton-nouvel-examen").addEventListener("click", autreRadio);

/* ---------- LOT ---------- */

let resultatsLot = [];

$("fichiers-lot").addEventListener("change", (e) => {
  const n = e.target.files.length;
  $("bouton-lot").disabled = !n;
  $("progression-lot").textContent = n ? `${n} image(s) choisie(s).` : "PNG ou JPG, 15 Mo au plus chacune.";
});

$("bouton-lot").addEventListener("click", async () => {
  const fichiers = [...$("fichiers-lot").files];
  const corps = $("table-lot").tBodies[0];
  corps.replaceChildren();
  $("zone-table-lot").hidden = false;
  resultatsLot = [];
  $("bouton-lot").disabled = true;
  $("bouton-csv").disabled = true;
  try {
    for (const [i, fichier] of fichiers.entries()) {
      $("progression-lot").textContent = `Analyse ${i + 1} sur ${fichiers.length}…`;
      let ligne;
      try {
        const res = await predire(fichier);
        ligne = { fichier: fichier.name, decision: LIBELLE_DECISION[res.status] ?? res.status, type: res.radio_type ?? "",
          resultat: texteLabel(res.label), confiance: res.confidence ?? null, confiance_routeur: res.router_confidence,
          incertain: res.uncertain ?? false, temps_ms: res.latency_ms ?? null, refus: REFUS.has(res.status) };
      } catch (erreur) {
        if (erreur instanceof SessionTerminee) return;
        ligne = { fichier: fichier.name, decision: `Erreur : ${erreur.message}`, type: "", resultat: "",
          confiance: null, confiance_routeur: null, incertain: false, temps_ms: null, refus: false };
      }
      resultatsLot.push(ligne);
      corps.append(el("tr", {},
        el("td", { text: ligne.fichier }),
        el("td", {}, ligne.refus ? el("span", { class: "etiquette refus", text: ligne.decision }) : ligne.decision),
        el("td", { text: NOM_TYPE[ligne.type] ?? ligne.type }),
        el("td", {}, ligne.resultat, ligne.incertain ? el("span", { class: "etiquette incertain", text: "incertain" }) : null),
        el("td", { class: "nombre", text: pourcent(ligne.confiance) }),
        el("td", { class: "nombre", text: pourcent(ligne.confiance_routeur) }),
        el("td", { class: "nombre", text: nombre(ligne.temps_ms, 1) }),
      ));
    }
    const refus = resultatsLot.filter((l) => l.refus).length;
    $("progression-lot").textContent = `Terminé : ${fichiers.length} image(s), dont ${refus} refusée(s).`;
  } finally {
    $("bouton-lot").disabled = false;
    $("bouton-csv").disabled = !resultatsLot.length;
  }
});

$("bouton-csv").addEventListener("click", () => {
  const colonnes = ["fichier", "decision", "type", "resultat", "confiance", "confiance_routeur", "incertain", "temps_ms"];
  const echapper = (v) => `"${String(v ?? "").replaceAll('"', '""')}"`;
  const texte = [colonnes.join(";"), ...resultatsLot.map((l) => colonnes.map((c) => echapper(l[c])).join(";"))].join("\n");
  const url = URL.createObjectURL(new Blob(["\ufeff" + texte], { type: "text/csv" }));
  const lien = el("a", { href: url, download: "analyse_par_lot.csv" });
  document.body.append(lien);
  lien.click();
  lien.remove();
  URL.revokeObjectURL(url);
});

/* ---------- journal ---------- */

async function lireJournal() {
  const r = await appel(JOURNAL);
  if (r.status === 404) return [];
  if (!r.ok) throw new Error(`Le journal n'a pas pu être lu (erreur ${r.status}).`);
  return (await r.text()).split("\n").filter(Boolean).flatMap((ligne) => {
    try { return [JSON.parse(ligne)]; } catch { return []; }  // une ligne coupée ne bloque pas tout
  });
}

/* ---------- HISTORIQUE ---------- */

let journalHistorique = [];

async function chargerHistorique() {
  try {
    journalHistorique = (await lireJournal()).reverse().slice(0, 500);
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("compte-historique").textContent = erreur.message;
    return;
  }
  afficherHistorique();
}

function afficherHistorique() {
  const decision = $("filtre-decision").value;
  const type = $("filtre-type").value;
  const moi = $("filtre-medecin").value === "moi";
  const lignes = journalHistorique.filter((l) => (!decision || l.status === decision) && (!type || l.radio_type === type)
    && (!moi || l.utilisateur === utilisateur?.identifiant));
  const corps = $("table-historique").tBodies[0];
  if (!lignes.length) {
    corps.replaceChildren(el("tr", {}, el("td", { colspan: "9", class: "discret",
      text: journalHistorique.length ? "Aucune analyse ne correspond à ces filtres." : "Aucune analyse pour l'instant. Les analyses apparaîtront ici." })));
  } else {
    corps.replaceChildren(...lignes.map((l) => el("tr", {},
      el("td", { class: "tabulaire", text: dateLisible(l.time) }),
      el("td", { class: "tabulaire", text: l.image_hash ?? "–" }),
      el("td", { text: l.utilisateur ?? "–" }),
      el("td", {}, REFUS.has(l.status) ? el("span", { class: "etiquette refus", text: LIBELLE_DECISION[l.status] }) : el("span", { class: "etiquette sur", text: "Réponse donnée" })),
      el("td", { text: NOM_TYPE[l.radio_type] ?? (l.status === "uniform_image" ? "Image vide" : "Non reconnu") }),
      el("td", {}, REFUS.has(l.status) ? "Pas de réponse" : texteLabel(l.label), l.uncertain ? el("span", { class: "etiquette incertain", text: "à vérifier" }) : null),
      el("td", { class: "nombre", text: REFUS.has(l.status) ? "Sans objet" : pourcent(l.confidence) }),
      el("td", { text: l.model_version ?? "" }),
      el("td", { class: "nombre", text: nombre(l.latency_ms, 1) }),
    )));
  }
  $("compte-historique").textContent = `${lignes.length} analyse(s) affichée(s).`;
}

$("filtre-type").append(...TYPES.map((t) => el("option", { value: t, text: NOM_TYPE[t] })));
["filtre-decision", "filtre-type", "filtre-medecin"].forEach((id) => $(id).addEventListener("change", afficherHistorique));
$("bouton-rafraichir-historique").addEventListener("click", chargerHistorique);

/* ---------- SUIVI DE QUALITÉ ----------
   Pour le médecin : ses propres analyses et ses propres avis, en mots simples. Les chiffres techniques
   (latence, confiance du routeur, dérive) sont dans la Surveillance technique, réservée aux administrateurs. */

async function chargerQualite() {
  let journal, retours;
  try {
    [journal, retours] = await Promise.all([lireJournal(), lireRetours()]);
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("alerte-qualite").replaceChildren(message("erreur", erreur.message));
    return;
  }
  const moi = utilisateur?.identifiant;
  const maintenant = Date.now();
  const depuis = (jours) => (l) => maintenant - new Date(l.time).getTime() <= jours * JOUR;
  const miennes = journal.filter((l) => !moi || l.utilisateur === moi);
  const mesAvis = retours.filter((r) => !moi || r.utilisateur === moi);
  const analyses30 = miennes.filter(depuis(30));
  const avis30 = mesAvis.filter(depuis(30));
  const avisParId = new Map(mesAvis.map((r) => [r.prediction_id, r]));
  const aVerifier = analyses30.filter((l) => l.uncertain || REFUS.has(l.status)).reverse();
  const daccord = avis30.filter((r) => r.accord).length;

  // Alertes en clair
  const alertes = [];
  if (avis30.length >= 5) {
    const taux = daccord / avis30.length;
    if (taux < 0.8) {
      alertes.push({ niveau: taux < 0.6 ? "rouge" : "ambre", titre: "L'IA se trompe plus souvent que d'habitude",
        detail: `Vous l'avez corrigée sur ${avis30.length - daccord} de vos ${avis30.length} derniers avis (${pourcent(taux)} d'accord). Restez vigilant et prévenez l'administrateur du service.` });
    } else {
      alertes.push({ niveau: "verte", titre: "Rien d'inhabituel",
        detail: `Vous êtes d'accord avec l'IA sur ${pourcent(taux)} de vos avis des 30 derniers jours.` });
    }
  } else {
    alertes.push({ niveau: "grise", titre: "Pas encore assez d'avis",
      detail: "Donnez votre avis sur la page Diagnostic (« Je confirme » ou « Je corrige ») : à partir de 5 avis, ce suivi vous dit si l'IA se trompe plus souvent." });
  }
  const semaine = miennes.filter(depuis(7));
  if (semaine.length >= 5) {
    const part = semaine.filter((l) => l.uncertain || REFUS.has(l.status)).length / semaine.length;
    if (part > 0.3) alertes.push({ niveau: "ambre", titre: "Beaucoup de radios à vérifier cette semaine",
      detail: `${pourcent(part)} de vos radios des 7 derniers jours sont sous le seuil ou refusées. Vérifiez la qualité des images envoyées.` });
  }
  afficherAlertes($("alerte-qualite"), alertes);

  // Comparaison avec la semaine d'avant, en points de pourcentage
  const avisSemaine = mesAvis.filter(depuis(7));
  const avisAvant = mesAvis.filter((r) => { const age = maintenant - new Date(r.time).getTime(); return age > 7 * JOUR && age <= 14 * JOUR; });
  const taux = (liste) => (liste.length ? liste.filter((r) => r.accord).length / liste.length : null);
  const ecart = taux(avisSemaine) != null && taux(avisAvant) != null ? Math.round((taux(avisSemaine) - taux(avisAvant)) * 100) : null;
  const sansAvis = analyses30.filter((l) => l.status === "ok" && !avisParId.has(l.prediction_id)).length;
  const tuiles = [
    ["Mes analyses", nombre(analyses30.length), `dont ${nombre(miennes.filter(depuis(7)).length)} cette semaine`],
    ["D'accord avec l'IA", avis30.length ? pourcent(daccord / avis30.length) : "Pas d'avis",
      ecart == null ? "pas de comparaison possible" : `${ecart >= 0 ? "+" : ""}${ecart} points sur la semaine`],
    ["Mes avis donnés", nombre(avis30.length), `${nombre(sansAvis)} résultat(s) sans avis`],
    ["Radios à vérifier", nombre(aVerifier.length), analyses30.length ? `${pourcent(aVerifier.length / analyses30.length)} de mes radios` : "aucune radio"],
  ];
  $("tuiles-qualite").replaceChildren(...tuiles.map(([libelleTuile, valeur, detail]) =>
    el("div", { class: "tuile" }, el("div", { class: "valeur", text: valeur }), el("div", { class: "libelle", text: libelleTuile }),
      el("div", { class: "detail-tuile", text: detail }))));

  // Où l'IA se trompe le plus : les corrections qui reviennent
  const paires = new Map();
  for (const r of avis30.filter((a) => !a.accord)) {
    const cle = `${r.radio_type}|${r.label_predit}|${r.correction}`;
    paires.set(cle, { ...(paires.get(cle) ?? { type: r.radio_type, ia: r.label_predit, medecin: r.correction, n: 0 }), n: (paires.get(cle)?.n ?? 0) + 1 });
  }
  const frequentes = [...paires.values()].sort((a, b) => b.n - a.n).slice(0, 5);
  $("erreurs-frequentes").replaceChildren(...(frequentes.length ? frequentes.map((p) => el("li", {},
    el("span", { class: "type-erreur", text: NOM_TYPE[p.type] ?? p.type }),
    el("span", { class: "paire-erreur" }, el("span", { class: "ia", text: libelle(p.ia) }), el("span", { class: "fleche-erreur", "aria-label": "corrigé en", text: "→" }),
      el("strong", { text: libelle(p.medecin) })),
    el("span", { class: "nb-erreur", text: `${p.n} fois` }))) : [el("li", { class: "vide-erreurs", text: "Aucune correction sur les 30 derniers jours." })]));

  // Par type de radio : volume et part à vérifier
  const max = Math.max(1, ...TYPES.map((t) => analyses30.filter((l) => l.radio_type === t).length));
  $("types-analyses").replaceChildren(...TYPES.map((t) => {
    const duType = analyses30.filter((l) => l.radio_type === t);
    const remplissage = el("span");
    remplissage.style.width = `${(duType.length / max) * 100}%`;
    const douteux = duType.filter((l) => l.uncertain).length;
    return el("div", { class: "repartition-ligne ligne-accord" },
      el("span", { text: NOM_TYPE[t] }), el("span", { class: "jauge-barre" }, remplissage),
      el("strong", { text: nombre(duType.length) }),
      el("span", { class: "discret nb-avis", text: duType.length ? `${pourcent(douteux / duType.length)} à vérifier` : "" }));
  }));

  // Taux d'accord par type
  $("accord-par-type").replaceChildren(...TYPES.map((t) => {
    const avisType = avis30.filter((r) => r.radio_type === t);
    const taux = avisType.length ? avisType.filter((r) => r.accord).length / avisType.length : null;
    const remplissage = el("span");
    remplissage.style.width = `${(taux ?? 0) * 100}%`;
    return el("div", { class: "repartition-ligne ligne-accord" },
      el("span", { text: NOM_TYPE[t] }), el("span", { class: "jauge-barre" }, remplissage),
      el("strong", { text: taux == null ? "" : pourcent(taux) }),
      el("span", { class: "discret nb-avis", text: `${avisType.length} avis` }));
  }));

  // Activité des 14 derniers jours
  const jours = [...Array(14)].map((_, i) => {
    const d = new Date(maintenant - (13 - i) * JOUR);
    const cle = d.toLocaleDateString("fr-CA");
    return { nom: d.toLocaleDateString("fr-FR", { day: "numeric", month: "numeric" }),
      valeur: miennes.filter((l) => new Date(l.time).toLocaleDateString("fr-CA") === cle).length };
  });
  dessinerBarres($("graphique-activite"), jours, "Mes analyses par jour, 14 derniers jours");

  // Radios à vérifier
  $("compte-a-verifier").textContent = `${aVerifier.length} radio(s)`;
  $("table-a-verifier").tBodies[0].replaceChildren(...(aVerifier.length ? aVerifier.slice(0, 200).map((l) => {
    const avis = avisParId.get(l.prediction_id);
    return el("tr", {},
      el("td", { class: "tabulaire", text: dateCourte(l.time) }),
      el("td", { text: NOM_TYPE[l.radio_type] ?? (l.status === "uniform_image" ? "Image vide" : "Non reconnu") }),
      el("td", {}, REFUS.has(l.status) ? el("span", { class: "etiquette refus", text: LIBELLE_DECISION[l.status] }) : texteLabel(l.label),
        l.uncertain ? el("span", { class: "etiquette incertain", text: "à vérifier" }) : null),
      el("td", { class: "nombre", text: REFUS.has(l.status) ? (l.router_confidence != null ? `${pourcent(l.router_confidence)} (type)` : "Sans objet") : pourcent(l.confidence) }),
      el("td", { text: avis ? (avis.accord ? "D'accord" : `Corrigé : ${libelle(avis.correction)}`) : REFUS.has(l.status) ? "Sans objet" : "Pas encore donné" }));
  }) : [el("tr", {}, el("td", { colspan: "5", class: "discret", text: "Aucune radio à vérifier sur les 30 derniers jours." }))]));
}
$("bouton-rafraichir-qualite").addEventListener("click", chargerQualite);

/* ---------- SURVEILLANCE ---------- */

async function chargerSurveillance() {
  let journal, retours;
  try {
    [journal, retours] = await Promise.all([lireJournal(), lireRetours()]);
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("tuiles").replaceChildren(message("erreur", erreur.message));
    return;
  }
  afficherAlertes($("alertes-surveillance"), calculerAlertes(journal, retours));
  const jours = Number($("filtre-periode").value);
  if (jours) {
    const debut = Date.now() - jours * JOUR;
    journal = journal.filter((l) => new Date(l.time).getTime() >= debut);
    retours = retours.filter((r) => new Date(r.time).getTime() >= debut);
  }
  afficherJustesse($("justesse"), retours);
  const quotidien = parJour(journal);
  const optionsJour = { formatX: jourLisible, maxY: 1, formatY: (v) => pourcent(v), etiquettesX: quotidien.length ? [jourLisible(quotidien[0].jour), jourLisible(quotidien.at(-1).jour)] : ["", ""],
    vide: "Il faut au moins deux jours d'analyses pour tracer une courbe." };
  dessinerLigne($("graphique-refus-jour"), quotidien.map((j) => ({ x: j.jour, y: j.refus, n: j.n })), { ...optionsJour, aria: "Part de refus par jour" });
  dessinerLigne($("graphique-confiance-jour"), quotidien.filter((j) => j.confiance != null).map((j) => ({ x: j.jour, y: j.confiance, n: j.n })), { ...optionsJour, aria: "Confiance moyenne du routeur par jour" });
  remplirTable($("table-jours"), ["Jour", "Analyses", "Refus", "Incertaines", "Confiance du routeur", "Temps médian (ms)"],
    quotidien.map((j) => [jourLisible(j.jour), j.n, pourcent(j.refus), pourcent(j.incertains), pourcent(j.confiance), nombre(j.temps, 0)]));
  const total = journal.length;
  const reponses = journal.filter((l) => l.status === "ok");
  const refus = total - reponses.length;
  const incertains = reponses.filter((l) => l.uncertain).length;
  const confRouteur = journal.map((l) => l.router_confidence).filter((x) => x != null);
  const temps = journal.map((l) => l.latency_ms).filter((x) => x != null);

  const tuiles = [
    ["Analyses", nombre(total)],
    ["Refus (type inconnu ou image uniforme)", total ? pourcent(refus / total) : "–"],
    ["Réponses incertaines", reponses.length ? pourcent(incertains / reponses.length) : "–"],
    ["Confiance moyenne du routeur", confRouteur.length ? pourcent(confRouteur.reduce((a, b) => a + b, 0) / confRouteur.length) : "–"],
    ["Temps de réponse médian", temps.length ? `${nombre(mediane(temps), 0)} ms` : "–"],
  ];
  $("tuiles").replaceChildren(...tuiles.map(([libelle, valeur]) =>
    el("div", { class: "tuile" }, el("div", { class: "valeur", text: valeur }), el("div", { class: "libelle", text: libelle }))));

  if (!total) {
    $("graphique-decisions").replaceChildren(el("p", { class: "discret", text: "Aucune analyse sur cette période." }));
    $("graphique-temps").replaceChildren();
    return;
  }
  const decisions = [...TYPES.map((t) => ({ nom: NOM_TYPE[t], valeur: reponses.filter((l) => l.radio_type === t).length, refus: false })),
    { nom: "Refus", valeur: refus, refus: true }];
  dessinerBarres($("graphique-decisions"), decisions);
  remplirTable($("table-decisions"), ["Type", "Analyses"], decisions.map((d) => [d.nom, d.valeur]));

  const derniers = journal.filter((l) => l.latency_ms != null).slice(-100);
  dessinerLigne($("graphique-temps"), derniers.map((l) => ({ x: l.time, y: l.latency_ms })));
  remplirTable($("table-temps"), ["Date", "Temps (ms)"], derniers.map((l) => [dateLisible(l.time), nombre(l.latency_ms, 1)]));
}

$("filtre-periode").addEventListener("change", chargerSurveillance);
$("bouton-rafraichir-surveillance").addEventListener("click", chargerSurveillance);
document.querySelectorAll("[data-bascule]").forEach((b) => b.addEventListener("click", () => {
  const cible = $(b.dataset.bascule);
  cible.hidden = !cible.hidden;
  b.textContent = cible.hidden ? "Voir le tableau" : "Masquer le tableau";
}));

function remplirTable(table, entetes, lignes) {
  table.replaceChildren(
    el("thead", {}, el("tr", {}, ...entetes.map((e, i) => el("th", { class: i ? "nombre" : null, text: e })))),
    el("tbody", {}, ...lignes.map((l) => el("tr", {}, ...l.map((v, i) => el("td", { class: i ? "nombre" : null, text: String(v) }))))),
  );
}

/* ---------- graphiques SVG (sans bibliothèque) ---------- */

const SVG = "http://www.w3.org/2000/svg";
function svg(balise, attributs = {}) {
  const n = document.createElementNS(SVG, balise);
  for (const [cle, valeur] of Object.entries(attributs)) n.setAttribute(cle, valeur);
  return n;
}
function texteSvg(attributs, contenu) {
  const t = svg("text", attributs);
  t.textContent = contenu;
  return t;
}

const infobulle = $("infobulle");
function montrerInfobulle(evenement, texte) {
  infobulle.textContent = texte;
  infobulle.hidden = false;
  infobulle.style.left = `${evenement.clientX + 12}px`;
  infobulle.style.top = `${evenement.clientY + 12}px`;
}
const cacherInfobulle = () => { infobulle.hidden = true; };

function graduations(max, n = 4, entiers = false) {
  const pas = Math.pow(10, Math.floor(Math.log10(max / n || 1)));
  let pasRond = [1, 2, 5, 10].map((m) => m * pas).find((p) => max / p <= n) ?? 10 * pas;
  if (entiers) pasRond = Math.max(1, pasRond);  // des nombres d'analyses : pas de demi-graduation
  const haut = Math.max(pasRond, Math.ceil(max / pasRond) * pasRond);
  const valeurs = [];
  for (let v = 0; v <= haut + 1e-9; v += pasRond) valeurs.push(v);
  return { haut, valeurs };
}

/* Barres : une seule série, une seule couleur ; le refus en gris neutre. */
function dessinerBarres(zone, donnees, description = "Nombre d'analyses par type de radio, et nombre de refus") {
  const L = 520, H = 260, m = { g: 40, d: 10, h: 20, b: 32 };
  const { haut, valeurs } = graduations(Math.max(...donnees.map((d) => d.valeur), 1), 4, true);
  const largeur = (L - m.g - m.d) / donnees.length;
  const y = (v) => H - m.b - (v / haut) * (H - m.h - m.b);
  const racine = svg("svg", { viewBox: `0 0 ${L} ${H}`, role: "img", "aria-label": description });
  for (const v of valeurs) {
    racine.append(svg("line", { class: "grille", x1: m.g, x2: L - m.d, y1: y(v), y2: y(v) }),
      texteSvg({ x: m.g - 6, y: y(v) + 4, "text-anchor": "end" }, nombre(v)));
  }
  donnees.forEach((d, i) => {
    const x = m.g + i * largeur + 8, l = largeur - 16, yv = y(d.valeur), h = Math.max(H - m.b - yv, 0);
    const r = Math.min(4, l / 2, h);  // arrondi en haut seulement, posé sur la ligne de base
    const chemin = `M${x},${H - m.b} V${yv + r} Q${x},${yv} ${x + r},${yv} H${x + l - r} Q${x + l},${yv} ${x + l},${yv + r} V${H - m.b} Z`;
    const zoneSurvol = svg("rect", { class: "barre-cible", x: m.g + i * largeur, y: m.h, width: largeur, height: H - m.h - m.b });
    const texte = `${d.refus ? "Refus (type inconnu ou image uniforme)" : d.nom} : ${nombre(d.valeur)} analyse(s)`;
    zoneSurvol.addEventListener("mousemove", (e) => montrerInfobulle(e, texte));
    zoneSurvol.addEventListener("mouseleave", cacherInfobulle);
    racine.append(svg("path", { class: d.refus ? "barre refus" : "barre", d: chemin }),
      texteSvg({ x: x + l / 2, y: H - m.b + 18, "text-anchor": "middle" }, d.nom),
      d.valeur ? texteSvg({ class: "valeur-barre", x: x + l / 2, y: yv - 6, "text-anchor": "middle" }, nombre(d.valeur)) : "",
      zoneSurvol);
  });
  racine.append(svg("line", { class: "axe", x1: m.g, x2: L - m.d, y1: H - m.b, y2: H - m.b }));
  zone.replaceChildren(racine);
}

/* Ligne dans le temps, avec curseur et infobulle au survol. */
function dessinerLigne(zone, points, options = {}) {
  const { formatY = (v) => `${nombre(v)} ms`, formatX = dateLisible, maxY = null,
    etiquettesX = ["plus ancienne", "plus récente"], aria = "Temps de réponse des dernières analyses, en millisecondes",
    vide = "Pas encore assez d'analyses pour tracer une courbe." } = options;
  const L = 520, H = 260, m = { g: 56, d: 10, h: 20, b: 32 };
  if (points.length < 2) {
    zone.replaceChildren(el("p", { class: "discret", text: vide }));
    return;
  }
  const { haut, valeurs } = maxY != null ? { haut: maxY, valeurs: [0, maxY / 4, maxY / 2, (3 * maxY) / 4, maxY] }
    : graduations(Math.max(...points.map((p) => p.y), 1));
  const x = (i) => m.g + (i / (points.length - 1)) * (L - m.g - m.d);
  const y = (v) => H - m.b - (v / haut) * (H - m.h - m.b);
  const racine = svg("svg", { viewBox: `0 0 ${L} ${H}`, role: "img", "aria-label": aria });
  for (const v of valeurs) {
    racine.append(svg("line", { class: "grille", x1: m.g, x2: L - m.d, y1: y(v), y2: y(v) }),
      texteSvg({ x: m.g - 6, y: y(v) + 4, "text-anchor": "end" }, formatY(v)));
  }
  racine.append(svg("line", { class: "axe", x1: m.g, x2: L - m.d, y1: H - m.b, y2: H - m.b }));
  for (const [i, texte] of [[0, etiquettesX[0]], [points.length - 1, etiquettesX[1]]]) {
    racine.append(texteSvg({ x: x(i), y: H - m.b + 18, "text-anchor": i ? "end" : "start" }, texte));
  }
  racine.append(svg("path", { class: "ligne", d: points.map((p, i) => `${i ? "L" : "M"}${x(i)},${y(p.y)}`).join(" ") }));
  const curseur = svg("line", { class: "curseur", y1: m.h, y2: H - m.b, visibility: "hidden" });
  const point = svg("circle", { class: "point", r: 5, visibility: "hidden" });
  const survol = svg("rect", { class: "cible", x: m.g, y: m.h, width: L - m.g - m.d, height: H - m.h - m.b });
  survol.addEventListener("mousemove", (e) => {
    const boite = racine.getBoundingClientRect();
    const xSvg = ((e.clientX - boite.left) / boite.width) * L;
    const i = Math.max(0, Math.min(points.length - 1, Math.round(((xSvg - m.g) / (L - m.g - m.d)) * (points.length - 1))));
    curseur.setAttribute("x1", x(i)); curseur.setAttribute("x2", x(i)); curseur.setAttribute("visibility", "visible");
    point.setAttribute("cx", x(i)); point.setAttribute("cy", y(points[i].y)); point.setAttribute("visibility", "visible");
    montrerInfobulle(e, `${formatX(points[i].x)} : ${formatY(points[i].y)}${points[i].n != null ? ` (${points[i].n} analyses)` : ""}`);
  });
  survol.addEventListener("mouseleave", () => {
    curseur.setAttribute("visibility", "hidden"); point.setAttribute("visibility", "hidden"); cacherInfobulle();
  });
  racine.append(curseur, point, survol);
  zone.replaceChildren(racine);
}

/* ---------- MODELES ---------- */

async function chargerModeles() {
  const zone = $("contenu-modeles");
  try {
    const r = await appel(`${API}/modules`);
    if (!r.ok) throw new Error(`erreur ${r.status}`);
    const m = await r.json();
    const table = el("table", { class: "donnees" });
    remplirTable(table, ["Composant", "Version", "Seuil", "Réponses possibles"], [
      ["Routeur", m.router.version ?? "–", `${pourcent(m.router.threshold)}, refus en dessous`, TYPES.map((t) => NOM_TYPE[t]).join(", ")],
      ...Object.entries(m.modules).map(([nom, c]) => [NOM_TYPE[nom] ?? nom, c.version ?? "–", `${pourcent(c.threshold)}, incertain en dessous`, (c.labels ?? []).join(", ")]),
    ]);
    zone.replaceChildren(el("div", { class: "tableau-defilant" }, table));
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) zone.replaceChildren(message("erreur", `Les modèles n'ont pas pu être lus (${erreur.message}).`));
  }
}

$("bouton-recharger").addEventListener("click", async () => {
  const zone = $("message-modeles");
  try {
    const r = await appel(`${API}/reload`, { method: "POST" });
    const contenu = await lireJson(r);
    zone.className = r.ok ? "message info" : "message erreur";
    zone.textContent = r.ok ? "Configuration rechargée. Les versions ci-dessous sont celles en service." : (contenu.detail || `Erreur ${r.status}.`);
  } catch (erreur) {
    if (erreur instanceof SessionTerminee) return;
    zone.className = "message erreur";
    zone.textContent = "Le serveur ne répond pas.";
  }
  zone.hidden = false;
  chargerModeles();
  verifierSysteme();
});

/* ---------- avis des médecins ---------- */

async function lireRetours() {
  try {
    const r = await appel(`${API}/retours`);
    return r.ok ? await r.json() : [];
  } catch (erreur) {
    if (erreur instanceof SessionTerminee) throw erreur;
    return [];
  }
}

/* ---------- alertes de dérive ----------
   On compare les 7 derniers jours aux 30 jours d'avant (la référence). Seuils volontairement simples,
   écrits ici pour être lus et discutés : ce sont des signaux à vérifier, pas des preuves. */

const JOUR = 24 * 3600 * 1000;
const MIN_ANALYSES = 20;

function resumer(lignes) {
  const reponses = lignes.filter((l) => l.status === "ok");
  const conf = lignes.map((l) => l.router_confidence).filter((x) => x != null);
  const temps = lignes.map((l) => l.latency_ms).filter((x) => x != null);
  return {
    n: lignes.length,
    refus: lignes.length ? (lignes.length - reponses.length) / lignes.length : null,
    incertains: reponses.length ? reponses.filter((l) => l.uncertain).length / reponses.length : null,
    confiance: conf.length ? conf.reduce((a, b) => a + b, 0) / conf.length : null,
    temps: temps.length ? mediane(temps) : null,
  };
}

function calculerAlertes(journal, retours, maintenant = Date.now()) {
  const date = (l) => new Date(l.time).getTime();
  const recent = resumer(journal.filter((l) => maintenant - date(l) <= 7 * JOUR));
  const reference = resumer(journal.filter((l) => maintenant - date(l) > 7 * JOUR && maintenant - date(l) <= 37 * JOUR));
  const alertes = [];
  const points = (x) => Math.round(x * 100);

  if (recent.n < MIN_ANALYSES) {
    alertes.push({ niveau: "grise", titre: "Pas assez d'analyses pour surveiller une dérive",
      detail: `${recent.n} analyse(s) sur les 7 derniers jours ; il en faut ${MIN_ANALYSES} au moins.` });
  } else if (reference.n < MIN_ANALYSES) {
    alertes.push({ niveau: "grise", titre: "Pas encore de période de référence",
      detail: `La comparaison commence quand les 30 jours d'avant comptent ${MIN_ANALYSES} analyses (aujourd'hui : ${reference.n}).` });
    if (recent.refus > 0.3) alertes.push({ niveau: "ambre", titre: `Beaucoup de refus : ${pourcent(recent.refus)} sur 7 jours`, detail: "Vérifier les images envoyées (type, qualité) avant de soupçonner le modèle." });
  } else {
    const ecartRefus = recent.refus - reference.refus;
    if (ecartRefus >= 0.1) alertes.push({ niveau: ecartRefus >= 0.2 ? "rouge" : "ambre",
      titre: `Les refus augmentent : ${pourcent(recent.refus)} contre ${pourcent(reference.refus)}`,
      detail: `+${points(ecartRefus)} points sur 7 jours. Des radios d'un autre type ou d'un autre appareil arrivent peut-être (dérive des données).` });
    const ecartConf = recent.confiance - reference.confiance;
    if (ecartConf <= -0.05) alertes.push({ niveau: "ambre",
      titre: `La confiance du routeur baisse : ${pourcent(recent.confiance)} contre ${pourcent(reference.confiance)}`,
      detail: `${points(ecartConf)} points. Les images ressemblent moins à celles de l'entraînement.` });
    const ecartIncertains = recent.incertains - reference.incertains;
    if (ecartIncertains >= 0.1) alertes.push({ niveau: "ambre",
      titre: `Plus de prédictions incertaines : ${pourcent(recent.incertains)} contre ${pourcent(reference.incertains)}`,
      detail: `+${points(ecartIncertains)} points. Regarder quels types de radio sont concernés.` });
    if (recent.temps > reference.temps * 1.5) alertes.push({ niveau: "ambre",
      titre: `Réponses plus lentes : ${nombre(recent.temps, 0)} ms contre ${nombre(reference.temps, 0)} ms`,
      detail: "Temps de réponse médian. Vérifier la charge du serveur et la taille des images." });
  }

  const avisRecents = retours.filter((r) => maintenant - new Date(r.time).getTime() <= 30 * JOUR);
  if (avisRecents.length >= 10) {
    const accord = avisRecents.filter((r) => r.accord).length / avisRecents.length;
    if (accord < 0.8) alertes.push({ niveau: accord < 0.6 ? "rouge" : "ambre",
      titre: `Les médecins ne sont d'accord qu'avec ${pourcent(accord)} des prédictions`,
      detail: `Sur ${avisRecents.length} avis en 30 jours. C'est la mesure la plus directe de la justesse : envisager un retour à la version précédente ou un réentraînement.` });
  }
  if (!alertes.some((a) => a.niveau !== "grise") && recent.n >= MIN_ANALYSES && reference.n >= MIN_ANALYSES) {
    alertes.unshift({ niveau: "verte", titre: "Aucune dérive détectée",
      detail: `Refus, confiance, prédictions incertaines et temps de réponse des 7 derniers jours restent proches des 30 jours d'avant.` });
  }
  return alertes;
}

function afficherAlertes(zone, alertes) {
  const ICONE = { rouge: "attention", ambre: "attention", verte: "ok", grise: "info" };
  zone.replaceChildren(...alertes.map((a) => el("div", { class: `alerte ${a.niveau}`, role: a.niveau === "rouge" ? "alert" : null },
    icone(ICONE[a.niveau]), el("div", {}, el("strong", { text: a.titre }), el("span", { text: a.detail })))));
}

/* Regroupe le journal par jour (date locale). */
function parJour(journal) {
  const jours = new Map();
  for (const l of journal) {
    const cle = new Date(l.time).toLocaleDateString("fr-CA");  // AAAA-MM-JJ
    if (!jours.has(cle)) jours.set(cle, []);
    jours.get(cle).push(l);
  }
  return [...jours.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([jour, lignes]) => ({ jour, ...resumer(lignes) }));
}

const jourLisible = (cle) => new Date(`${cle}T12:00:00`).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });

function afficherJustesse(zone, retours) {
  if (!retours.length) {
    zone.replaceChildren(el("p", { class: "discret", text: "Aucun avis pour l'instant. Sous chaque compte rendu, le médecin peut dire s'il est d'accord avec la prédiction." }));
    return;
  }
  const accord = retours.filter((r) => r.accord).length / retours.length;
  const lignes = TYPES.map((t) => {
    const avis = retours.filter((r) => r.radio_type === t);
    return [t, avis.length, avis.length ? avis.filter((r) => r.accord).length / avis.length : null];
  }).filter(([, n]) => n);
  zone.replaceChildren(
    el("div", { class: "tuile" }, el("div", { class: "valeur", text: pourcent(accord) }),
      el("div", { class: "libelle", text: `d'accord, sur ${retours.length} avis de médecins` })),
    el("div", { class: "repartition" }, ...lignes.map(([t, n, part]) => {
      const remplissage = el("span");
      remplissage.style.width = `${part * 100}%`;
      return el("div", { class: "repartition-ligne", title: `${n} avis` }, el("span", { text: NOM_TYPE[t] }),
        el("span", { class: "jauge-barre" }, remplissage), el("strong", { text: pourcent(part) }));
    })));
  zone.querySelector(".repartition").style.marginTop = "16px";
}

/* ---------- VERSIONS ---------- */

const NOM_ACTION = { demarrage: "Démarrage", rechargement: "Rechargement", retour: "Retour arrière" };

async function chargerVersions() {
  let donnees;
  try {
    const r = await appel(`${API}/versions`);
    if (!r.ok) throw new Error(`erreur ${r.status}`);
    donnees = await r.json();
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("versions-en-service").replaceChildren(message("erreur", `Les versions n'ont pas pu être lues (${erreur.message}).`));
    return;
  }
  const actuelle = donnees.en_service;
  $("versions-en-service").replaceChildren(
    el("div", { class: "tuile" }, el("div", { class: "valeur", text: actuelle.router ?? "–" }), el("div", { class: "libelle", text: "Routeur" })),
    ...Object.entries(actuelle.modules).map(([n, v]) =>
      el("div", { class: "tuile" }, el("div", { class: "valeur", text: v ?? "–" }), el("div", { class: "libelle", text: NOM_TYPE[n] ?? n }))));
  const admin = utilisateur?.role === "administrateur";
  const identique = (v) => JSON.stringify(v) === JSON.stringify(actuelle);
  const table = $("table-versions");
  table.replaceChildren(
    el("thead", {}, el("tr", {}, ...["Date", "Événement", "Par", "Routeur", "Modules", ""].map((t) => el("th", { text: t })))),
    el("tbody", {}, ...(donnees.historique.length ? donnees.historique.map((e, i) => {
      let action = null;
      if (i === 0 && identique(e.versions)) action = el("span", { class: "etiquette service", text: "En service" });
      else if (admin) {
        action = el("button", { class: "bouton secondaire petit", type: "button", text: "Revenir à cette version" });
        action.addEventListener("click", () => restaurerVersion(e));
      }
      return el("tr", {},
        el("td", { class: "tabulaire", text: dateLisible(e.time) }),
        el("td", { text: NOM_ACTION[e.action] ?? e.action }),
        el("td", { text: e.utilisateur ?? "système" }),
        el("td", { text: e.versions.router ?? "–" }),
        el("td", { text: Object.entries(e.versions.modules).map(([n, v]) => `${n} ${v}`).join(", ") }),
        el("td", {}, action));
    }) : [el("tr", {}, el("td", { colspan: "6", class: "discret", text: "Aucune version notée pour l'instant." }))])));
}

async function restaurerVersion(entree) {
  const { ok } = await confirmer({ titre: "Revenir à cette version ?",
    texte: `Les modèles en service le ${dateLisible(entree.time)} seront remis en service tout de suite, pour tous les médecins. Le changement est noté dans l'historique.`,
    bouton: "Revenir à cette version" });
  if (!ok) return;
  try {
    const r = await appel(`${API}/versions/${encodeURIComponent(entree.id)}/restaurer`, { method: "POST" });
    const contenu = await lireJson(r);
    if (!r.ok) { toast(contenu.detail || `Retour impossible (erreur ${r.status}).`, "erreur"); return; }
    toast("Version précédente remise en service.");
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) toast("Le serveur ne répond pas.", "erreur");
    return;
  }
  chargerVersions();
  verifierSysteme();
}

$("bouton-rafraichir-versions").addEventListener("click", chargerVersions);

/* ---------- COMPTES (administrateurs) ---------- */

async function chargerComptes() {
  let comptes;
  try {
    const r = await appel(`${API}/auth/comptes`);
    if (!r.ok) throw new Error(`erreur ${r.status}`);
    comptes = await r.json();
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) $("table-comptes").replaceChildren(el("tbody", {}, el("tr", {}, el("td", { text: `Les comptes n'ont pas pu être lus (${erreur.message}).` }))));
    return;
  }
  $("table-comptes").replaceChildren(
    el("thead", {}, el("tr", {}, ...["Matricule", "Nom", "Rôle", "Statut", ""].map((t) => el("th", { text: t })))),
    el("tbody", {}, ...comptes.map((c) => {
      const actions = el("div", { class: "actions-compte" });
      const moi = c.identifiant === utilisateur?.identifiant;
      const bascule = el("button", { class: "bouton secondaire petit", type: "button", text: c.actif ? "Désactiver" : "Réactiver", disabled: moi });
      bascule.addEventListener("click", () => basculerCompte(c));
      const mdp = el("button", { class: "bouton secondaire petit", type: "button", text: "Nouveau mot de passe" });
      mdp.addEventListener("click", () => nouveauMotDePasse(c));
      actions.append(bascule, mdp);
      return el("tr", {},
        el("td", { class: "tabulaire", text: c.identifiant }),
        el("td", { text: c.nom }),
        el("td", { text: NOM_ROLE[c.role] ?? c.role }),
        el("td", {}, el("span", { class: c.actif ? "etiquette sur" : "etiquette refus", text: c.actif ? "Actif" : "Désactivé" })),
        el("td", {}, actions));
    })));
}

async function envoyerCompte(adresse, corps, reussite) {
  try {
    const r = await appel(adresse, { method: "POST", headers: { "Content-Type": "application/json" }, body: corps ? JSON.stringify(corps) : undefined });
    const contenu = await lireJson(r);
    if (!r.ok) { toast(contenu.detail || `Erreur ${r.status}.`, "erreur"); return false; }
    if (reussite) toast(reussite);
    chargerComptes();
    return contenu;
  } catch (erreur) {
    if (!(erreur instanceof SessionTerminee)) toast("Le serveur ne répond pas.", "erreur");
    return false;
  }
}

async function basculerCompte(c) {
  if (c.actif) {
    const { ok } = await confirmer({ titre: `Désactiver ${c.identifiant} ?`,
      texte: "La personne est déconnectée tout de suite et ne peut plus se connecter. Ses analyses restent dans le journal.", bouton: "Désactiver" });
    if (!ok) return;
    envoyerCompte(`${API}/auth/comptes/${encodeURIComponent(c.identifiant)}/desactiver`, null, `${c.identifiant} est désactivé.`);
  } else {
    envoyerCompte(`${API}/auth/comptes/${encodeURIComponent(c.identifiant)}/activer`, null, `${c.identifiant} est réactivé.`);
  }
}

async function nouveauMotDePasse(c) {
  const { ok, valeur } = await confirmer({ titre: `Nouveau mot de passe pour ${c.identifiant}`,
    texte: "Mot de passe provisoire, 10 caractères au moins. Transmettez-le en personne.", bouton: "Enregistrer", saisie: "Mot de passe provisoire" });
  if (!ok) return;
  envoyerCompte(`${API}/auth/comptes/${encodeURIComponent(c.identifiant)}/mot-de-passe`, { mot_de_passe: valeur }, "Mot de passe changé.");
}

$("formulaire-compte").addEventListener("submit", async (e) => {
  e.preventDefault();
  const donnees = Object.fromEntries(new FormData(e.currentTarget));
  const formulaire = e.currentTarget;
  const compte = await envoyerCompte(`${API}/auth/comptes`, donnees, null);
  if (!compte) return;
  formulaire.reset();
  const zone = $("message-compte");
  zone.replaceChildren(el("span", {}, "Compte créé. Matricule de ", el("strong", { text: compte.nom }), " : ",
    el("strong", { class: "matricule", text: compte.identifiant }), ". Donnez-le en personne avec le mot de passe provisoire."));
  zone.hidden = false;
  toast(`Compte ${compte.identifiant} créé.`);
});

/* ---------- fenêtre de confirmation ---------- */

function confirmer({ titre, texte, bouton, saisie = null }) {
  const dialogue = $("dialogue-confirmer");
  $("titre-confirmer").textContent = titre;
  $("texte-confirmer").textContent = texte;
  $("bouton-confirmer").textContent = bouton;
  $("champ-confirmer").hidden = !saisie;
  $("libelle-confirmer").textContent = saisie ?? "";
  $("saisie-confirmer").value = "";
  dialogue.returnValue = "";
  dialogue.showModal();
  if (saisie) $("saisie-confirmer").focus();
  return new Promise((resoudre) => dialogue.addEventListener("close", () => {
    resoudre({ ok: dialogue.returnValue === "oui", valeur: $("saisie-confirmer").value });
    $("saisie-confirmer").value = "";
  }, { once: true }));
}

/* ---------- mode sombre et raccourcis clavier ---------- */

function appliquerTheme(theme) {
  const sombre = theme !== "clair";  // l'espace médecin est sombre par défaut, comme un poste de lecture
  document.body.classList.toggle("theme-clair", !sombre);
  const bouton = $("bouton-theme");
  bouton.replaceChildren(icone(sombre ? "soleil" : "lune"), sombre ? "Mode clair" : "Mode sombre");
  bouton.setAttribute("aria-pressed", String(sombre));
}
$("bouton-theme").addEventListener("click", () => {
  const theme = document.body.classList.contains("theme-clair") ? "sombre" : "clair";
  ecrireReglage("theme-espace", theme);
  appliquerTheme(theme);
});
$("bouton-aide").prepend(icone("clavier"));
$("bouton-aide").addEventListener("click", () => $("dialogue-aide").showModal());
$("dialogue-aide").querySelector("[data-fermer]").addEventListener("click", () => $("dialogue-aide").close());

document.addEventListener("keydown", (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector("dialog[open]")) return;
  if (e.target.closest("input, textarea, select, [contenteditable]")) return;
  const vueAnalyse = !$("vue-analyser").hidden;
  const actions = {
    n: () => { ouvrir($("onglet-analyser"), true); if (!$("zone-depot").hidden) return; autreRadio(); },
    a: () => { window.location.href = "/accueil.html"; },
    h: () => ouvrir($("onglet-historique"), true),
    s: () => ouvrir($("onglet-qualite"), true),
    d: () => $("bouton-theme").click(),
    p: () => { if (vueAnalyse && $("resultat").querySelector(".analyse")) window.print(); },
    "?": () => $("dialogue-aide").showModal(),
    "+": () => vueAnalyse && visionneuseActive?.zoomer(1.4),
    "-": () => vueAnalyse && visionneuseActive?.zoomer(1 / 1.4),
    0: () => vueAnalyse && visionneuseActive?.reinitialiser(),
  };
  const action = actions[e.key.toLowerCase()] ?? actions[e.key];
  if (action) { e.preventDefault(); action(); }
});

/* ---------- démarrage : la page ne s'affiche qu'avec une session valide ---------- */

async function demarrer() {
  const session = await monterPage({ pied: false, entete: false });
  if (!session) return;
  utilisateur = session;
  $("utilisateur-nom").textContent = session.nom;
  $("utilisateur-role").textContent = NOM_ROLE[session.role] ?? session.role;
  $("utilisateur-initiales").textContent = initiales(session.nom);
  $("bouton-recharger").hidden = session.role !== "administrateur";
  const admin = session.role === "administrateur";
  document.querySelectorAll("[data-admin]").forEach((e) => { e.hidden = !admin; });
  document.body.classList.toggle("role-medecin", !admin);  // colonnes techniques cachées pour les radiologues
  if (!admin) onglets = tousLesOnglets.filter((o) => !o.hasAttribute("data-admin"));
  appliquerTheme(lireReglage("theme-espace", "sombre"));
  $("icone-depot").replaceWith(icone("depot"));
  $("icone-depot-lot").replaceWith(icone("depot"));
  $("icone-attention").replaceWith(icone("attention"));
  $("icone-cadenas-dg").replaceWith(icone("cadenas"));
  const fleche = icone("fleche");
  fleche.classList.add("fleche-retour");
  $("retour-accueil").prepend(fleche);
  $("contenu").hidden = false;
  await verifierSysteme();
  const ouvrirDepuisAdresse = () => {
    const demande = onglets.find((o) => `#${o.id.replace("onglet-", "")}` === window.location.hash);
    if (demande) ouvrir(demande);
    return demande;
  };
  if (!ouvrirDepuisAdresse()) ouvrir($("onglet-analyser"));
  window.addEventListener("hashchange", ouvrirDepuisAdresse);
}

demarrer();
