/* Page de connexion : envoie l'identifiant et le mot de passe à l'API, qui pose le cookie de session.
   Le mot de passe ne passe jamais dans l'adresse et n'est jamais gardé par la page. */
"use strict";

const MESSAGES_ADRESSE = {
  sortie: "Vous êtes déconnecté.",
  expiree: "Connectez-vous pour accéder au service.",
};

function afficher(id, texte) {
  const zone = $(id);
  zone.textContent = texte;
  zone.hidden = !texte;
}

async function initialiser() {
  $("logo-porte").replaceWith(icone("logo"));
  appliquerRadios().then((credits) => {
    const c = credits.colonne;
    if (c) $("credit-fond").textContent = `Image de fond : ${c.titre}, ${c.auteur}, ${c.licence}`;
  });
  fetch(`${API}/health`, { cache: "no-store" })
    .then((r) => { if (!r.ok) throw new Error(); $("point-api-porte").className = "point ok"; $("etat-api-porte").textContent = "API en service"; })
    .catch(() => { $("point-api-porte").className = "point ko"; $("etat-api-porte").textContent = "API injoignable"; });
  const session = await lireSession();
  if (session) {
    window.location.replace("/accueil.html");
    return;
  }
  const parametres = new URLSearchParams(window.location.search);
  for (const [cle, texte] of Object.entries(MESSAGES_ADRESSE)) {
    if (parametres.has(cle)) afficher("message-info", texte);
  }
  $("identifiant").focus();
}

$("afficher-mdp").addEventListener("click", (evenement) => {
  const champ = $("mot-de-passe");
  const visible = champ.type === "password";
  champ.type = visible ? "text" : "password";
  evenement.currentTarget.textContent = visible ? "Masquer" : "Afficher";
  evenement.currentTarget.setAttribute("aria-pressed", String(visible));
});

$("formulaire-connexion").addEventListener("submit", async (evenement) => {
  evenement.preventDefault();
  afficher("message-erreur", "");
  const identifiant = $("identifiant").value.trim();
  const motDePasse = $("mot-de-passe").value;
  if (!identifiant || !motDePasse) {
    afficher("message-erreur", "Saisir l'identifiant et le mot de passe.");
    (identifiant ? $("mot-de-passe") : $("identifiant")).focus();
    return;
  }

  const bouton = $("bouton-connexion");
  bouton.disabled = true;
  bouton.replaceChildren(el("span", { class: "chargement", "aria-hidden": "true" }), " Connexion…");
  try {
    const r = await fetch(`${API}/auth/connexion`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ identifiant, mot_de_passe: motDePasse }),
    });
    if (r.ok) {
      window.location.replace("/accueil.html");
      return;
    }
    let detail = "";
    try { detail = (await r.json()).detail; } catch { /* réponse sans JSON */ }
    if (r.status === 401 || r.status === 429) afficher("message-erreur", detail);
    else afficher("message-erreur", `Le serveur n'a pas pu vérifier la connexion (erreur ${r.status}). Réessayer dans un instant.`);
    $("mot-de-passe").value = "";
    $("mot-de-passe").focus();
  } catch {
    afficher("message-erreur", "Le serveur ne répond pas. Vérifier que l'API est lancée, puis réessayer.");
  } finally {
    bouton.disabled = false;
    bouton.textContent = "Se connecter";
  }
});

initialiser();
