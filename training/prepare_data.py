"""Range les images listées dans data/splits.csv en data/<type>/{train,val,test}.

    dvc repro                          # produit data/splits.csv
    python -m training.prepare_data    # prépare les images
    python -m training.prepare_data --dents-v2   # dents seulement, en 448 x 224, dans data_v2

Ce script ne découpe rien et ne trie rien : le groupe de chaque image vient de la colonne
`split`. Les images abîmées ou retirées ne sont pas dans splits.csv, elles ne sont donc jamais lues.

Sorties : images PNG grises 8 bits de 224 x 224, rangées par classe.
Dents : une image par radio unique et un fichier labels.csv (5 réponses 0 ou 1).
"""
import argparse
import csv
import hashlib
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from app.pretraitement import TAILLE, mettre_au_format

PARTS = ["train", "val", "test"]
CLASSES = {
    "thorax": ["normal", "tuberculose"],
    "os": ["pas_de_fracture", "fracture"],
    "genou": ["kl_0_1", "kl_2", "kl_3_4"],
    "colonne": ["normal", "spondylolisthesis", "scoliose"],
    # Dents : une radio peut avoir plusieurs problèmes. Aucun problème = saine.
    "dents": ["carie", "incluse", "infection", "fracturee", "couronne_racine_detruite"],
}
# Les 5 grades du genou sont regroupés en 3 niveaux (le grade 4 est très rare).
GRADES_GENOU = {"kl_0": "kl_0_1", "kl_1": "kl_0_1", "kl_2": "kl_2", "kl_3": "kl_3_4", "kl_4": "kl_3_4"}
COLONNES = ["jeu", "chemin", "label", "groupe", "split"]


class ErreurPreparation(Exception):
    pass


def lire_splits(fichier):
    """Lit splits.csv et vérifie que chaque ligne est compréhensible."""
    fichier = Path(fichier)
    if not fichier.is_file():
        raise ErreurPreparation(f"{fichier} est absent. Lancez d'abord : dvc repro")
    with fichier.open(encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        manquantes = [c for c in COLONNES if c not in (lecteur.fieldnames or [])]
        if manquantes:
            raise ErreurPreparation(f"{fichier} : colonnes absentes : {', '.join(manquantes)}")
        lignes = list(lecteur)
    if not lignes:
        raise ErreurPreparation(f"{fichier} est vide.")

    split_du_groupe = {}
    for ligne in lignes:
        jeu, label = ligne["jeu"], ligne["label"]
        ligne["chemin"] = ligne["chemin"].replace("\\", "/")  # fichier produit sous Windows
        if jeu == "genou":
            label = GRADES_GENOU.get(label, label)
        connues = CLASSES.get(jeu, []) + (["saine"] if jeu == "dents" else [])
        if label not in connues or ligne["split"] not in PARTS:
            raise ErreurPreparation(
                f"Ligne inconnue : jeu={jeu}, label={ligne['label']}, split={ligne['split']}"
            )
        ligne["label"] = label
        # Simple contrôle : une radio ne doit pas être à la fois dans train et dans test.
        if split_du_groupe.setdefault((jeu, ligne["groupe"]), ligne["split"]) != ligne["split"]:
            raise ErreurPreparation(f"{jeu} : le groupe {ligne['groupe']} est dans deux splits.")
    return lignes


def images_a_ecrire(lignes):
    """[(jeu, split, fichier source, nom de sortie, étiquettes)].

    Une ligne = une image, sauf pour les dents : les lignes d'une même radio sont réunies.
    """
    resultat, radios = [], defaultdict(list)
    for ligne in lignes:
        if ligne["jeu"] == "dents":
            radios[ligne["groupe"]].append(ligne)
            continue
        chemin = ligne["chemin"]
        # L'empreinte du chemin évite que deux fichiers de même nom s'écrasent.
        nom = f"{Path(chemin).stem.replace(' ', '_')}_{hashlib.md5(chemin.encode()).hexdigest()[:8]}.png"
        resultat.append((ligne["jeu"], ligne["split"], chemin, nom, [ligne["label"]]))
    for groupe, membres in sorted(radios.items()):
        problemes = sorted({m["label"] for m in membres} - {"saine"})
        chemin = min(m["chemin"] for m in membres)
        resultat.append(("dents", membres[0]["split"], chemin, f"{groupe}.png", problemes))
    return resultat


def ecrire_csv(chemin, entete, lignes):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(entete)
        ecrivain.writerows(lignes)


def preparer(splits="data/splits.csv", sortie="data", racine=".", ecraser=False, dents_v2=False):
    sortie, racine = Path(sortie), Path(racine)
    images = images_a_ecrire(lire_splits(splits))
    jeux, taille = list(CLASSES), (TAILLE, TAILLE)
    if dents_v2:  # seules les dents sont écrites (et, avec --ecraser, seules elles sont effacées)
        jeux, taille = ["dents"], (448, 224)
        images = [image for image in images if image[0] == "dents"]

    absentes = [chemin for _, _, chemin, _, _ in images if not (racine / chemin).is_file()]
    if absentes:
        raise ErreurPreparation(
            f"{len(absentes)} images de splits.csv sont introuvables, par exemple {absentes[0]}. "
            "Les radios brutes sont-elles bien dans data/raw ?"
        )

    dossiers = [sortie / jeu / partie for jeu in jeux for partie in PARTS]
    deja_la = [d for d in dossiers if d.exists()]
    if deja_la and not ecraser:
        raise ErreurPreparation(f"{deja_la[0]} existe déjà. Ajoutez --ecraser pour recommencer.")
    # Sécurité : ne jamais effacer un dossier qui contient les radios brutes.
    sources = [(racine / chemin).resolve() for _, _, chemin, _, _ in images]
    for dossier in deja_la:
        if any(source.is_relative_to(dossier.resolve()) for source in sources):
            raise ErreurPreparation(f"{dossier} contient des radios brutes : choisissez une autre sortie.")
    for dossier in deja_la:
        shutil.rmtree(dossier)

    comptes = defaultdict(Counter)  # (jeu, split) -> nombre par classe
    etiquettes_dents = defaultdict(list)
    for numero, (jeu, partie, chemin, nom, etiquettes) in enumerate(images, 1):
        dossier = sortie / jeu / partie
        if jeu == "dents":
            etiquettes_dents[partie].append([nom] + [int(c in etiquettes) for c in CLASSES[jeu]])
            comptes[jeu, partie].update(etiquettes or ["saine"])
        else:
            dossier /= etiquettes[0]
            comptes[jeu, partie].update(etiquettes)
        comptes[jeu, partie]["images"] += 1
        dossier.mkdir(parents=True, exist_ok=True)
        try:
            with Image.open(racine / chemin) as image:
                mettre_au_format(image, taille).save(dossier / nom)
        except OSError as erreur:
            raise ErreurPreparation(f"{chemin} est illisible ({erreur}). Relancez dvc repro.") from None
        if numero % 1000 == 0:
            print(f"  {numero} / {len(images)} images...", flush=True)

    for partie, rangees in etiquettes_dents.items():
        ecrire_csv(sortie / "dents" / partie / "labels.csv", ["fichier", *CLASSES["dents"]], rangees)
    ecrire_rapport(sortie, comptes)
    return comptes


def ecrire_rapport(sortie, comptes):
    lignes = ["# Préparation des données", ""]
    for jeu, classes in CLASSES.items():
        if not any(j == jeu for j, _ in comptes):
            continue
        lignes += [f"## {jeu}", "", "| Classe | train | val | test |", "| --- | --- | --- | --- |"]
        for classe in [*classes, *(["saine"] if jeu == "dents" else []), "images"]:
            lignes.append(f"| {classe} | " + " | ".join(str(comptes[jeu, p][classe]) for p in PARTS) + " |")
        lignes.append("")
    texte = "\n".join(lignes)
    (sortie / "rapport_preparation.md").write_text(texte, encoding="utf-8")
    print(texte)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--splits", default="data/splits.csv", help="fichier produit par dvc repro")
    parser.add_argument("--sortie", help="dossier de sortie (défaut : data, ou data_v2)")
    parser.add_argument("--dents-v2", action="store_true", help="dents seulement, en 448 x 224")
    parser.add_argument("--racine", default=".", help="dossier d'où partent les chemins de splits.csv")
    parser.add_argument("--ecraser", action="store_true", help="remplacer une préparation existante")
    args = parser.parse_args(argv)
    try:
        sortie = args.sortie or ("data_v2" if args.dents_v2 else "data")
        preparer(args.splits, sortie, args.racine, args.ecraser, args.dents_v2)
    except ErreurPreparation as erreur:
        print(f"ARRÊT. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
