"""Prépare les vraies radiographies affichées par le site.

    python scripts/images_site.py                    # nos données d'abord, Wikimedia Commons sinon
    python scripts/images_site.py --source commons   # seulement Wikimedia Commons

Deux sources :
- nos propres jeux de données (data/, déjà sur la machine après `dvc repro`) : une image du test par type,
  choisie parmi les plus contrastées, avec sa citation et sa licence (docs/donnees.md) ;
- Wikimedia Commons, pour un type qui manque.

Pourquoi un script : les radiographies ne vont jamais dans Git (règle du projet, vérifiée par la CI).
Le script les place dans web/assets/radios/ (ignoré par Git) avec credits.json, qui garde pour chaque
image son titre, son auteur, sa licence et sa page. Le site affiche ces crédits (page À propos).
Sans ces fichiers, le site affiche ses illustrations dessinées : rien ne casse.

Seules les licences libres qui permettent la réutilisation sont acceptées : domaine public, CC0,
CC BY et CC BY-SA. Une image sous une autre licence (NC, ND...) est refusée et la suivante de la liste
est essayée. La licence est lue dans les métadonnées de Commons au moment du téléchargement.
"""
import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
AGENT = "xray-assistant/1.0 (projet etudiant M2 IAMD, Universite de Djibouti; https://github.com/Mani26368/xray-assistant)"
LARGEUR = 960
DOSSIER = Path(__file__).resolve().parents[1] / "web" / "assets" / "radios"

# Pour chaque emplacement du site, des fichiers Commons à essayer dans l'ordre.
IMAGES = {
    "thorax": ["Normal posteroanterior (PA) chest radiograph (X-ray).jpg"],
    "thorax-exemple": ["Tuberculosis-x-ray-1.jpg", "Normal posteroanterior (PA) chest radiograph (X-ray).jpg"],
    "os": ["X-ray of normal hand by dorsoplantar projection.jpg", "X-ray of normal hand by oblique projection.jpg"],
    "genou": ["X-ray of a normal knee by anteroposterior projection.jpg", "X-ray of a normal knee by lateral projection.jpg"],
    "colonne": ["SpondylolisthesisL5S1.jpg", "X-ray of normal lumbar spine by lateral projection.jpg"],
    "dents": ["Basic panoramic radiograph.jpg"],
}

RACINE = Path(__file__).resolve().parents[1]

# Nos jeux de données : quelle image montrer, et comment la citer (docs/donnees.md).
DONNEES = {
    "thorax": ("thorax", "normal"),
    "thorax-exemple": ("thorax", "tuberculose"),
    "os": ("os", "fracture"),
    "genou": ("genou", "kl_2"),
    "colonne": ("colonne", "scoliose"),
    "dents": ("dents", None),
}
CITATIONS = {
    "thorax": ("NLM Shenzhen, image de test", "Jaeger S. et al., 2014", "Conditions du ReadMe NLM (usage recherche, citation demandée)",
               "https://doi.org/10.3978/j.issn.2223-4292.2014.11.20"),
    "os": ("FracAtlas, image de test", "Abedeen I. et al., 2023", "CC BY 4.0", "https://doi.org/10.1038/s41597-023-02432-4"),
    "genou": ("Knee Osteoarthritis Severity Grading, image de test", "Chen P., 2018 (images de l'Osteoarthritis Initiative)", "CC BY 4.0",
              "https://doi.org/10.17632/56rmx5bjcr.1"),
    "colonne": ("Spine X-ray dataset, image de test", "Fraiwan M. et al., 2022", "CC BY 4.0", "https://doi.org/10.1371/journal.pone.0267851"),
    "dents": ("Dental OPG XRAY Dataset, image de test", "Mendeley Data", "CC BY 4.0", "https://doi.org/10.17632/c4hhrkxytw"),
}

LICENCE_LIBRE = re.compile(r"^(public domain|pd\b|pd-|cc0|cc[ -]by(-sa)?[ -]\d)", re.IGNORECASE)


def texte_simple(html: str) -> str:
    """Les métadonnées Commons contiennent parfois du HTML (liens) : on garde le texte."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", html or "")).strip()


def lire_json(url: str) -> dict:
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=30) as reponse:
        return json.load(reponse)


def informations(titre: str) -> dict | None:
    parametres = {"action": "query", "format": "json", "prop": "imageinfo", "titles": f"File:{titre}",
                  "iiprop": "url|extmetadata", "iiurlwidth": LARGEUR}
    donnees = lire_json(f"{API}?{urllib.parse.urlencode(parametres)}")
    page = next(iter(donnees.get("query", {}).get("pages", {}).values()), {})
    if "imageinfo" not in page:
        return None
    info = page["imageinfo"][0]
    meta = info.get("extmetadata", {})
    valeur = lambda cle: texte_simple(meta.get(cle, {}).get("value", ""))  # noqa: E731
    return {
        "titre": titre,
        "url": info.get("thumburl") or info["url"],
        "page": info.get("descriptionurl", f"https://commons.wikimedia.org/wiki/File:{urllib.parse.quote(titre)}"),
        "auteur": valeur("Artist") or "auteur non indiqué",
        "licence": valeur("LicenseShortName"),
        "licence_url": valeur("LicenseUrl"),
    }


def telecharger(url: str, destination: Path) -> None:
    requete = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(requete, timeout=60) as reponse:
        destination.write_bytes(reponse.read())


def depuis_donnees(role: str, destination: Path, splits) -> dict | None:
    """Une image du test de nos données, la plus contrastée parmi les 40 premières de l'étiquette voulue."""
    import numpy as np
    from PIL import Image

    sys.path.insert(0, str(RACINE))
    from app.pretraitement import vers_gris_8_bits

    type_radio, etiquette = DONNEES[role]
    lignes = splits[(splits["jeu"] == type_radio) & (splits["split"] == "test")]
    if etiquette is not None:
        lignes = lignes[lignes["label"] == etiquette]
    meilleure, meilleur_score = None, -1.0
    for chemin in lignes["chemin"].drop_duplicates().head(40):
        fichier = RACINE / chemin
        if not fichier.is_file():
            continue
        with Image.open(fichier) as image:
            gris = vers_gris_8_bits(image)
        largeur, hauteur = gris.size
        if min(largeur, hauteur) < 200:  # les radios du genou font 224 × 224
            continue
        score = float(np.asarray(gris, dtype=np.float32).std())
        if score > meilleur_score:
            meilleure, meilleur_score = gris, score
    if meilleure is None:
        return None
    meilleure.thumbnail((1024, 1024))
    meilleure.convert("RGB").save(destination, "JPEG", quality=88)
    titre, auteur, licence, page = CITATIONS[type_radio]
    return {"titre": titre, "auteur": auteur, "licence": licence, "page": page, "source": "données du projet"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dossier", type=Path, default=DOSSIER)
    parser.add_argument("--source", choices=["auto", "donnees", "commons"], default="auto")
    args = parser.parse_args(argv)
    args.dossier.mkdir(parents=True, exist_ok=True)

    credits, manquantes = {}, []
    fichier_splits = RACINE / "data" / "splits.csv"
    if args.source in ("auto", "donnees"):
        if fichier_splits.is_file():
            import pandas as pd

            splits = pd.read_csv(fichier_splits, keep_default_na=False)
            for role in DONNEES:
                info = depuis_donnees(role, args.dossier / f"{role}.jpg", splits)
                if info:
                    credits[role] = info
                    print(f"  {role} : {info['titre']} ({info['licence']})")
                else:
                    print(f"  {role} : aucune image de test trouvée dans data/")
        else:
            print("  data/splits.csv absent : lancer `dvc repro` pour utiliser nos données.")
    if args.source == "donnees":
        a_chercher = {}
    else:
        a_chercher = {r: t for r, t in IMAGES.items() if r not in credits}

    for role, titres in a_chercher.items():
        for titre in titres:
            try:
                info = informations(titre)
            except OSError as erreur:
                print(f"  {role} : Commons injoignable ({erreur})")
                manquantes.append(role)
                break
            if info is None:
                print(f"  {role} : « {titre} » introuvable sur Commons, essai suivant")
                continue
            if not LICENCE_LIBRE.match(info["licence"]):
                print(f"  {role} : « {titre} » refusée, licence « {info['licence']} »")
                continue
            telecharger(info["url"], args.dossier / f"{role}.jpg")
            credits[role] = {k: v for k, v in info.items() if k != "url"}
            print(f"  {role} : {titre} ({info['licence']}, {info['auteur']})")
            time.sleep(0.5)  # politesse envers Wikimedia
            break
        else:
            manquantes.append(role)

    (args.dossier / "credits.json").write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(credits)} image(s) dans {args.dossier}.")
    if manquantes:
        print("Sans image (le site garde son illustration) : " + ", ".join(manquantes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
