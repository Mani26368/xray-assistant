/* Page « À propos » (interne) : en-tête, pied de page et crédits des radiographies. */
"use strict";

monterPage().then((session) => {
  if (!session) return;
  const credits = document.getElementById("credits-images");
  if (credits) afficherCredits(credits);
});
