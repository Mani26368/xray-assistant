/* Rapport du patient en PDF, fabriqué entièrement dans le navigateur : rien n'est envoyé au serveur.
   Petit écrivain PDF sans bibliothèque : polices standard Helvetica (sans les inclure), image JPEG
   (la radiographie telle que le médecin l'a réglée), mise en page A4 avec saut de page automatique. */
"use strict";

const PDF = (() => {
  const A4 = { l: 595.28, h: 841.89 };
  const MARGE = 48;

  /* Largeurs Helvetica (1/1000 d'em) des caractères 32 à 126. Les lettres accentuées prennent la largeur
     de leur lettre de base. Le gras est un peu plus large : on majore de 8 % pour ne jamais déborder. */
  const LARGEURS = [278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556, 1015,
    667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778, 667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611,
    278, 278, 278, 469, 556, 333,
    556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556, 556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500,
    334, 260, 334, 584];
  const SPECIAUX = { "€": 0x80, "‚": 0x82, "„": 0x84, "…": 0x85, "‘": 0x91, "’": 0x92, "“": 0x93, "”": 0x94, "•": 0x95, "–": 0x96, "—": 0x97, "Œ": 0x8c, "œ": 0x9c };

  function largeurCaractere(c) {
    const code = c.charCodeAt(0);
    if (code >= 32 && code <= 126) return LARGEURS[code - 32];
    const base = c.normalize("NFD")[0];
    if (base !== c && base.charCodeAt(0) >= 32 && base.charCodeAt(0) <= 126) return LARGEURS[base.charCodeAt(0) - 32];
    return { "«": 556, "»": 556, "·": 278, "×": 584, "°": 400, "’": 222, "–": 556, "—": 1000, "œ": 944, "…": 1000 }[c] ?? 556;
  }
  const largeur = (texte, taille, gras = false) =>
    [...texte].reduce((s, c) => s + largeurCaractere(c), 0) * taille / 1000 * (gras ? 1.08 : 1);

  /* Texte vers octets WinAnsi, écrits en échappements octaux pour garder le fichier lisible. */
  function chaine(texte) {
    let sortie = "(";
    for (const c of texte.replace(/[\u202f\u2009]/g, " ")) {
      let code = SPECIAUX[c] ?? c.charCodeAt(0);
      if (code > 255) code = 63;  // « ? » pour un caractère hors de la police
      if (c === "(" || c === ")" || c === "\\") sortie += `\\${c}`;
      else if (code < 32 || code > 126) sortie += `\\${code.toString(8).padStart(3, "0")}`;
      else sortie += c;
    }
    return `${sortie})`;
  }

  function couper(texte, taille, largeurMax, gras = false) {
    const lignes = [];
    for (const paragraphe of String(texte).split("\n")) {
      let ligne = "";
      for (const mot of paragraphe.split(/\s+/).filter(Boolean)) {
        const essai = ligne ? `${ligne} ${mot}` : mot;
        if (largeur(essai, taille, gras) <= largeurMax || !ligne) ligne = essai;
        else { lignes.push(ligne); ligne = mot; }
      }
      lignes.push(ligne);
    }
    return lignes;
  }

  const n = (x) => (Math.round(x * 100) / 100).toString();
  const couleur = (hex) => [1, 3, 5].map((i) => n(parseInt(hex.slice(i, i + 2), 16) / 255)).join(" ");

  /* Une page = une liste d'opérations PDF ; le curseur y descend de haut en bas. */
  class Document {
    constructor() { this.pages = []; this.image = null; this.nouvellePage(); }

    nouvellePage() {
      this.ops = [];
      this.pages.push(this.ops);
      this.y = A4.h - MARGE;
    }

    place(hauteur) { if (this.y - hauteur < MARGE + 30) this.nouvellePage(); }

    texte(x, y, contenu, { taille = 10, gras = false, teinte = "#1b2230" } = {}) {
      this.ops.push(`BT /${gras ? "F2" : "F1"} ${n(taille)} Tf ${couleur(teinte)} rg ${n(x)} ${n(y)} Td ${chaine(contenu)} Tj ET`);
    }

    rectangle(x, y, l, h, { fond = null, trait = null } = {}) {
      if (fond) this.ops.push(`${couleur(fond)} rg ${n(x)} ${n(y)} ${n(l)} ${n(h)} re f`);
      if (trait) this.ops.push(`${couleur(trait)} RG 0.6 w ${n(x)} ${n(y)} ${n(l)} ${n(h)} re S`);
    }

    trait(x1, y1, x2, y2, teinte = "#d5dbe5") { this.ops.push(`${couleur(teinte)} RG 0.6 w ${n(x1)} ${n(y1)} m ${n(x2)} ${n(y2)} l S`); }

    paragraphe(contenu, { x = MARGE, largeurMax = A4.l - 2 * MARGE, taille = 10, gras = false, teinte, interligne = 1.4 } = {}) {
      for (const ligne of couper(contenu, taille, largeurMax, gras)) {
        this.place(taille * interligne);
        this.y -= taille * interligne;
        this.texte(x, this.y, ligne, { taille, gras, teinte });
      }
    }

    titreSection(titre) {
      this.place(34);
      this.y -= 22;
      this.texte(MARGE, this.y, titre.toUpperCase(), { taille: 8.5, gras: true, teinte: "#2b8a7e" });
      this.y -= 6;
      this.trait(MARGE, this.y, A4.l - MARGE, this.y);
    }

    /* Lignes « libellé : valeur » sur une largeur donnée. */
    tableau(lignes, { x = MARGE, largeurTotale = A4.l - 2 * MARGE, colonneLibelle = 150 } = {}) {
      for (const [libelle, valeur] of lignes) {
        const morceaux = couper(valeur || "–", 10, largeurTotale - colonneLibelle, true);
        this.place(14 * morceaux.length + 4);
        this.y -= 15;
        this.texte(x, this.y, libelle, { taille: 9, teinte: "#5d6878" });
        morceaux.forEach((m, i) => this.texte(x + colonneLibelle, this.y - i * 13, m, { taille: 10, gras: true }));
        this.y -= (morceaux.length - 1) * 13;
      }
    }

    imageJpeg(octets, largeurPx, hauteurPx, x, yHaut, boiteL, boiteH) {
      this.image = { octets, largeurPx, hauteurPx };
      const echelle = Math.min(boiteL / largeurPx, boiteH / hauteurPx);
      const l = largeurPx * echelle, h = hauteurPx * echelle;
      this.rectangle(x, yHaut - boiteH, boiteL, boiteH, { fond: "#0b0f17" });
      this.ops.push(`q ${n(l)} 0 0 ${n(h)} ${n(x + (boiteL - l) / 2)} ${n(yHaut - boiteH + (boiteH - h) / 2)} cm /Im1 Do Q`);
    }

    /* Assemble le fichier : objets, table des positions (xref) et fin de fichier. */
    versBlob(piedDePage) {
      const encodeur = new TextEncoder();
      const morceaux = [];
      const positions = [];
      let taille = 0;
      const ecrire = (x) => { const o = typeof x === "string" ? encodeur.encode(x) : x; morceaux.push(o); taille += o.length; };
      const objet = (numero, corps) => { positions[numero] = taille; ecrire(`${numero} 0 obj\n`); corps(); ecrire("\nendobj\n"); };

      const total = this.pages.length;
      this.pages.forEach((ops, i) => {
        ops.push(`BT /F1 7.5 Tf ${couleur("#7a8494")} rg ${n(MARGE)} ${n(MARGE - 18)} Td ${chaine(piedDePage)} Tj ET`);
        ops.push(`BT /F1 7.5 Tf ${couleur("#7a8494")} rg ${n(A4.l - MARGE - 40)} ${n(MARGE - 18)} Td ${chaine(`Page ${i + 1} / ${total}`)} Tj ET`);
      });

      ecrire("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
      const premierePage = 6;
      const kids = this.pages.map((_, i) => `${premierePage + 2 * i} 0 R`).join(" ");
      objet(1, () => ecrire("<< /Type /Catalog /Pages 2 0 R >>"));
      objet(2, () => ecrire(`<< /Type /Pages /Kids [${kids}] /Count ${total} >>`));
      objet(3, () => ecrire("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"));
      objet(4, () => ecrire("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"));
      objet(5, () => {
        if (!this.image) { ecrire("<< >>"); return; }
        const { octets, largeurPx, hauteurPx } = this.image;
        ecrire(`<< /Type /XObject /Subtype /Image /Width ${largeurPx} /Height ${hauteurPx} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${octets.length} >>\nstream\n`);
        ecrire(octets);
        ecrire("\nendstream");
      });
      this.pages.forEach((ops, i) => {
        const numero = premierePage + 2 * i;
        const ressources = `<< /Font << /F1 3 0 R /F2 4 0 R >>${this.image ? " /XObject << /Im1 5 0 R >>" : ""} >>`;
        objet(numero, () => ecrire(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${A4.l} ${A4.h}] /Resources ${ressources} /Contents ${numero + 1} 0 R >>`));
        const flux = encodeur.encode(ops.join("\n"));
        objet(numero + 1, () => { ecrire(`<< /Length ${flux.length} >>\nstream\n`); ecrire(flux); ecrire("\nendstream"); });
      });
      const debutXref = taille;
      const nombreObjets = premierePage + 2 * total;
      let xref = `xref\n0 ${nombreObjets}\n0000000000 65535 f \n`;
      for (let i = 1; i < nombreObjets; i++) xref += `${String(positions[i]).padStart(10, "0")} 00000 n \n`;
      ecrire(xref);
      ecrire(`trailer\n<< /Size ${nombreObjets} /Root 1 0 R >>\nstartxref\n${debutXref}\n%%EOF\n`);
      return new Blob(morceaux, { type: "application/pdf" });
    }
  }

  /* Le rapport du patient : en-tête, identité, image, résultat de l'IA, décision du médecin. */
  function rapport({ service, medecin, date, identite, image, resultatIa, decision, commentaire, mentions }) {
    const d = new Document();
    // Bandeau
    d.rectangle(0, A4.h - 92, A4.l, 92, { fond: "#0e1728" });
    d.rectangle(0, A4.h - 95, A4.l, 3, { fond: "#5ccfc1" });
    d.texte(MARGE, A4.h - 44, "Rapport d'examen radiographique", { taille: 18, gras: true, teinte: "#ffffff" });
    d.texte(MARGE, A4.h - 64, service, { taille: 9.5, teinte: "#b8c4d6" });
    d.texte(A4.l - MARGE - largeur(date, 9.5), A4.h - 44, date, { taille: 9.5, teinte: "#b8c4d6" });
    const nomMedecin = `Médecin : ${medecin}`;
    d.texte(A4.l - MARGE - largeur(nomMedecin, 9.5), A4.h - 64, nomMedecin, { taille: 9.5, teinte: "#b8c4d6" });
    d.y = A4.h - 100;

    d.titreSection("Patient et examen");
    d.tableau(identite);

    // Image à gauche, résultat de l'IA à droite
    d.titreSection("Radiographie et résultat de l'IA");
    const haut = d.y - 12;
    const boite = 236;
    if (image) {
      d.imageJpeg(image.octets, image.largeur, image.hauteur, MARGE, haut, boite, boite);
      d.texte(MARGE, haut - boite - 12, image.legende, { taille: 7.5, teinte: "#5d6878" });
    }
    d.y = haut + 15;
    const xDroite = MARGE + boite + 22;
    d.tableau(resultatIa, { x: xDroite, largeurTotale: A4.l - MARGE - xDroite, colonneLibelle: 112 });
    d.y = Math.min(d.y, haut - boite - 20);

    d.titreSection("Décision du médecin");
    d.tableau(decision);
    d.y -= 8;
    d.place(30);
    d.y -= 4;
    d.texte(MARGE, d.y - 10, "Conclusion et commentaire", { taille: 9, teinte: "#5d6878" });
    d.y -= 12;
    d.paragraphe(commentaire || "Aucun commentaire.", { taille: 10.5, interligne: 1.45 });

    d.titreSection("Mentions");
    for (const m of mentions) d.paragraphe(m, { taille: 8.5, teinte: "#5d6878" });

    d.place(60);
    d.y -= 40;
    d.trait(A4.l - MARGE - 180, d.y, A4.l - MARGE, d.y, "#9aa4b2");
    d.texte(A4.l - MARGE - 180, d.y - 12, `Signature : ${medecin}`, { taille: 8.5, teinte: "#5d6878" });

    return d.versBlob("Document confidentiel : données de santé. Démonstration technique, non clinique.");
  }

  return { rapport };
})();
