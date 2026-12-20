"""Range les radios brutes en data/<type>/{train,val,test}.

    python -m training.prepare_data --source ../data.zip

La source est soit le zip, soit le dossier data/raw décrit dans le README.

Les règles :
- une même personne (ou une même radio) reste dans un seul groupe ;
- toutes les images sortent en PNG 8 bits, en niveaux de gris, 512 pixels au plus ;
- une source incomplète est refusée, avec la liste de ce qui manque
  (sauf avec --accepter-incomplet).
"""
import argparse
import csv
import hashlib
import io
import mmap
import random
import shutil
import struct
import sys
import zipfile
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

GRAINE = 42
PARTS = {"train": 0.70, "val": 0.15, "test": 0.15}
TAILLE_MAX = 512
# Nombre de fichiers image attendus pour chaque type (voir le README).
ATTENDU = {"thorax": 662, "os": 4085, "genou": 8260, "colonne": 338, "dents": 517}

CLASSES = {
    "thorax": ["normal", "tuberculose"],
    "os": ["pas_de_fracture", "fracture"],
    "genou": ["kl_0_1", "kl_2", "kl_3_4"],
    "colonne": ["normal", "spondylolisthesis", "scoliose"],
    # Dents : une radio peut avoir plusieurs problèmes. Aucun problème = saine.
    "dents": ["carie", "incluse", "infection", "fracturee", "couronne_racine_detruite"],
}
DOSSIERS_DENTS = {
    "Healthy Teeth": None,
    "Caries": "carie",
    "Impacted teeth": "incluse",
    "Infection": "infection",
    "Fractured Teeth": "fracturee",
    "BDC-BDR": "couronne_racine_detruite",
}
DOSSIERS_COLONNE = {"NormalFinal": "normal", "SpondFinal": "spondylolisthesis", "ScolFinal": "scoliose"}
GRADES_GENOU = {"0": "kl_0_1", "1": "kl_0_1", "2": "kl_2", "3": "kl_3_4", "4": "kl_3_4"}
CSV_OS = "os/FracAtlas/dataset.csv"
BASE_DENTS = "dents/Dental OPG XRAY Dataset/Dental OPG (Classification)/"


class SourceIncomplete(Exception):
    pass


# ---------------------------------------------------------------- lecture de la source
# Chaque source donne : noms (chemins relatifs à data/raw), lire(nom) et abimes.

def _relatif(nom):
    return nom.split("data/raw/", 1)[1] if "data/raw/" in nom else nom


class SourceDossier:
    def __init__(self, racine):
        self.racine = Path(racine)
        self.noms = [p.relative_to(self.racine).as_posix() for p in self.racine.rglob("*") if p.is_file()]

    def lire(self, nom):
        return (self.racine / nom).read_bytes()


class SourceZip:
    def __init__(self, chemin):
        self.zip = zipfile.ZipFile(chemin)
        self.entrees = {_relatif(i.filename): i for i in self.zip.infolist() if not i.is_dir()}
        self.noms = list(self.entrees)

    def lire(self, nom):
        return self.zip.read(self.entrees[nom])  # vérifie aussi le code de contrôle (CRC)


class SourceZipCoupe:
    """Zip sans son index de fin : on retrouve les fichiers un par un grâce à leurs en-têtes."""

    def __init__(self, chemin):
        self.fichier = open(chemin, "rb")
        self.carte = mmap.mmap(self.fichier.fileno(), 0, access=mmap.ACCESS_READ)
        debuts = []
        position = self.carte.find(b"PK\x03\x04")
        while position != -1:
            longueur = struct.unpack("<H", self.carte[position + 26:position + 28])[0]
            nom = self.carte[position + 30:position + 30 + longueur]
            if nom.startswith(b"data/"):
                debuts.append((position, nom.decode("utf-8", "replace")))
            position = self.carte.find(b"PK\x03\x04", position + 4)
        fins = [p for p, _ in debuts[1:]] + [len(self.carte)]
        self.entrees = {
            _relatif(nom): (debut, fin)
            for (debut, nom), fin in zip(debuts, fins)
            if not nom.endswith("/")
        }
        self.noms = list(self.entrees)

    def lire(self, nom):
        debut, fin = self.entrees[nom]
        entete = self.carte[debut:debut + 30]
        drapeaux, methode = struct.unpack("<2H", entete[6:10])
        crc, taille = struct.unpack("<2I", entete[14:22])
        n, m = struct.unpack("<2H", entete[26:30])
        bloc = self.carte[debut + 30 + n + m:fin]
        if methode == 8:
            decompresseur = zlib.decompressobj(-15)
            contenu = decompresseur.decompress(bloc)
            if not decompresseur.eof:
                raise ValueError("fichier coupé")
            suite = decompresseur.unused_data
        else:
            coupure = bloc.rfind(b"PK\x07\x08") if drapeaux & 8 else taille
            if coupure < 0:
                raise ValueError("fichier coupé")
            contenu, suite = bloc[:coupure], bloc[coupure:]
        if drapeaux & 8:  # le code de contrôle est écrit après le fichier
            suite = suite[4:] if suite.startswith(b"PK\x07\x08") else suite
            crc = struct.unpack("<I", suite[:4])[0]
        if zlib.crc32(contenu) != crc:
            raise ValueError("code de contrôle faux")
        return contenu


def ouvrir_source(chemin, accepter_incomplet=False):
    chemin = Path(chemin)
    if chemin.is_dir():
        return SourceDossier(chemin)
    if not chemin.is_file():
        raise SourceIncomplete(f"Source introuvable : {chemin}")
    try:
        return SourceZip(chemin)
    except zipfile.BadZipFile:
        if not accepter_incomplet:
            raise SourceIncomplete(
                f"{chemin} est incomplet ou abîmé (index de fin absent). Refaites le zip, "
                "ou relancez avec --accepter-incomplet pour récupérer les fichiers lisibles."
            ) from None
        return SourceZipCoupe(chemin)


# ---------------------------------------------------------------- images

def vers_gris_8_bits(image):
    """PNG/JPG quelconque -> niveaux de gris 8 bits.

    Une image 16 bits va de 0 à 65535 : la convertir directement la rendrait blanche.
    On étire d'abord ses valeurs entre 0 et 255.
    """
    image = ImageOps.exif_transpose(image)
    if image.mode.startswith("I") or image.mode == "F":
        valeurs = np.asarray(image, dtype=np.float64)
        bas, haut = valeurs.min(), valeurs.max()
        echelle = 255.0 / (haut - bas) if haut > bas else 0.0
        image = Image.fromarray(np.round((valeurs - bas) * echelle).astype(np.uint8))
    image = image.convert("L")
    image.thumbnail((TAILLE_MAX, TAILLE_MAX), Image.LANCZOS)  # réduit seulement, garde les proportions
    return image


# ---------------------------------------------------------------- étiquettes

def decrire(nom, fractures_csv):
    """Chemin d'une image -> (type, étiquette, personne ou radio, groupe imposé) ou None."""
    morceaux = nom.split("/")
    fichier = morceaux[-1]
    base, _, extension = fichier.rpartition(".")
    if extension.lower() not in ("png", "jpg", "jpeg") or fichier.startswith("."):
        return None
    if nom.startswith("thorax/shenzhen/"):
        _, numero, maladie = base.split("_")  # CHNCXR_0137_0
        return "thorax", CLASSES["thorax"][int(maladie)], numero, None
    if nom.startswith("os/FracAtlas/images/"):
        # Deux images sont dans les deux dossiers : dataset.csv tranche.
        casse = fractures_csv.get(fichier, morceaux[-2] == "Fractured")
        return "os", "fracture" if casse else "pas_de_fracture", base, None
    if nom.startswith("genou/") and len(morceaux) == 4 and morceaux[1] in PARTS:
        return "genou", GRADES_GENOU[morceaux[2]], base.rstrip("LR"), morceaux[1]
    if nom.startswith("colonne/") and "ImagesOriginalSize" in morceaux:
        return "colonne", DOSSIERS_COLONNE[morceaux[-2]], nom, None
    if nom.startswith(BASE_DENTS):
        return "dents", DOSSIERS_DENTS[morceaux[-2]], base, None
    return None


def lire_fractures(source):
    if CSV_OS not in source.noms:
        return {}
    texte = source.lire(CSV_OS).decode("utf-8-sig")
    return {ligne["image_id"]: ligne["fractured"] == "1" for ligne in csv.DictReader(io.StringIO(texte))}


# ---------------------------------------------------------------- groupes et découpage

def regrouper(images):
    """Met ensemble les images qui ont la même personne OU exactement le même contenu."""
    parent = list(range(len(images)))

    def racine(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    vus = {}
    for i, image in enumerate(images):
        cles = [("personne", image["personne"])]
        if image["imposé"] is None:
            cles.append(("contenu", image["empreinte"]))
        for cle in cles:
            if cle in vus:
                parent[racine(i)] = racine(vus[cle])
            else:
                vus[cle] = i
    groupes = defaultdict(list)
    for i, image in enumerate(images):
        groupes[racine(i)].append(image)
    return list(groupes.values())


def decouper(etiquettes_par_groupe, graine=GRAINE):
    """70 / 15 / 15 en gardant les mêmes proportions de chaque étiquette.

    On place d'abord les étiquettes rares (par exemple les 13 dents fracturées),
    pour que val et test en reçoivent aussi.
    """
    hasard = random.Random(graine)
    total = Counter(e for etiquettes in etiquettes_par_groupe for e in etiquettes)
    besoin = {p: {e: n * part for e, n in total.items()} for p, part in PARTS.items()}
    place = {p: len(etiquettes_par_groupe) * part for p, part in PARTS.items()}
    ordre = list(range(len(etiquettes_par_groupe)))
    hasard.shuffle(ordre)
    ordre.sort(key=lambda i: min(total[e] for e in etiquettes_par_groupe[i]))
    resultat = [None] * len(ordre)
    for i in ordre:
        etiquettes = etiquettes_par_groupe[i]
        rare = min(etiquettes, key=lambda e: (total[e], e))
        choix = max(PARTS, key=lambda p: (besoin[p][rare], place[p]))
        resultat[i] = choix
        place[choix] -= 1
        for e in etiquettes:
            besoin[choix][e] -= 1
    return resultat


# ---------------------------------------------------------------- programme

def verifier_completude(source, illisibles, attendu):
    """Renvoie la liste (en français) de ce qui manque."""
    fractures = {}
    trouves = defaultdict(list)
    for nom in source.noms:
        info = decrire(nom, fractures)
        if info and nom not in illisibles:
            trouves[info[0]].append(info)
    manques = []
    for type_radio, nombre in attendu.items():
        n = len(trouves[type_radio])
        if n < nombre:
            detail = ""
            if type_radio == "thorax" and nombre == ATTENDU["thorax"]:
                numeros = {int(info[2]) for info in trouves["thorax"]}
                absents = [f"{i:04d}" for i in range(1, nombre + 1) if i not in numeros]
                detail = f" (numéros absents ou abîmés : {', '.join(absents[:20])})"
            manques.append(f"{type_radio} : {n} images lisibles sur {nombre}{detail}")
    if "os" in attendu and CSV_OS not in source.noms:
        manques.append(f"fichier absent : {CSV_OS}")
    manques += [f"abîmé : {nom}" for nom in sorted(illisibles)]
    return manques


def preparer(chemin_source, sortie, accepter_incomplet=False, ecraser=False, attendu=ATTENDU):
    sortie = Path(sortie)
    deja_la = [sortie / t / p for t in CLASSES for p in PARTS if (sortie / t / p).exists()]
    if deja_la and not ecraser:
        raise SourceIncomplete(f"{deja_la[0]} existe déjà. Ajoutez --ecraser pour recommencer.")

    source = ouvrir_source(chemin_source, accepter_incomplet)
    fractures = lire_fractures(source)
    attente = sortie / "_en_cours"
    shutil.rmtree(attente, ignore_errors=True)
    attente.mkdir(parents=True)

    images, illisibles = [], set()
    for nom in sorted(source.noms):
        info = decrire(nom, fractures)
        if info is None:
            continue
        try:
            contenu = source.lire(nom)
            image = Image.open(io.BytesIO(contenu))
            image.load()
        except (OSError, ValueError, zlib.error, zipfile.BadZipFile, SyntaxError):
            illisibles.add(nom)
            continue
        fichier = attente / f"{len(images)}.png"
        vers_gris_8_bits(image).save(fichier)
        type_radio, etiquette, personne, impose = info
        images.append({
            "nom": nom, "type": type_radio, "etiquette": etiquette, "personne": personne,
            "imposé": impose, "empreinte": hashlib.md5(contenu).hexdigest(), "fichier": fichier,
        })
        if len(images) % 1000 == 0:
            print(f"  {len(images)} images lues...", flush=True)

    manques = verifier_completude(source, illisibles, attendu)
    if manques and not accepter_incomplet:
        shutil.rmtree(attente)
        raise SourceIncomplete("Données incomplètes :\n  - " + "\n  - ".join(manques))

    for dossier in deja_la:
        shutil.rmtree(dossier)

    comptes = {}
    for type_radio, classes in CLASSES.items():
        du_type = [i for i in images if i["type"] == type_radio]
        if du_type:
            comptes[type_radio] = ecrire_type(type_radio, classes, du_type, sortie)
    shutil.rmtree(attente)
    ecrire_rapport(sortie, comptes, manques)
    return comptes, manques


def ecrire_type(type_radio, classes, images, sortie):
    groupes = regrouper(images)
    if type_radio == "dents":
        # Un groupe = une radio. On garde la version la plus fréquente du fichier.
        radios = []
        for groupe in groupes:
            frequence = Counter(i["empreinte"] for i in groupe)
            choisie = max(groupe, key=lambda i: (frequence[i["empreinte"]], i["nom"]))
            etiquettes = sorted({i["etiquette"] for i in groupe if i["etiquette"]})
            radios.append((choisie, etiquettes))
        parties = decouper([e or ["saine"] for _, e in radios])
        lignes = [(image, partie, etiquettes) for (image, etiquettes), partie in zip(radios, parties)]
    elif groupes and groupes[0][0]["imposé"]:
        if any(len({i["imposé"] for i in g}) > 1 for g in groupes):
            raise SourceIncomplete(f"{type_radio} : une personne est dans deux groupes différents.")
        lignes = [(i, i["imposé"], [i["etiquette"]]) for g in groupes for i in g]
    else:
        parties = decouper([sorted({i["etiquette"] for i in g}) for g in groupes])
        lignes = []
        for groupe, partie in zip(groupes, parties):
            gardees = {}  # les copies exactes ne sont écrites qu'une fois
            for image in groupe:
                gardees.setdefault(image["empreinte"], image)
            lignes += [(image, partie, [image["etiquette"]]) for image in gardees.values()]

    comptes = {partie: Counter() for partie in PARTS}
    registre, etiquettes_dents = [], defaultdict(list)
    for image, partie, etiquettes in sorted(lignes, key=lambda ligne: ligne[0]["nom"]):
        base = Path(image["nom"]).stem.replace(" ", "_").replace(",", "")
        nom_sortie = f"{base}_{image['empreinte'][:8]}.png"
        if type_radio == "dents":
            dossier = sortie / type_radio / partie
            etiquettes_dents[partie].append([nom_sortie] + [int(c in etiquettes) for c in classes])
            comptes[partie].update(etiquettes or ["saine"])
        else:
            dossier = sortie / type_radio / partie / etiquettes[0]
            comptes[partie].update(etiquettes)
        comptes[partie]["images"] += 1
        dossier.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image["fichier"], dossier / nom_sortie)
        registre.append([nom_sortie, partie, "+".join(etiquettes) or "saine", image["nom"]])

    for partie, rangees in etiquettes_dents.items():
        ecrire_csv(sortie / type_radio / partie / "labels.csv", ["fichier", *classes], rangees)
    ecrire_csv(sortie / "splits" / f"{type_radio}.csv", ["fichier", "groupe", "etiquettes", "source"], registre)
    return comptes


def ecrire_csv(chemin, entete, lignes):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.writer(f)
        ecrivain.writerow(entete)
        ecrivain.writerows(lignes)


def ecrire_rapport(sortie, comptes, manques):
    lignes = ["# Préparation des données", ""]
    for type_radio, par_partie in comptes.items():
        classes = CLASSES[type_radio] + (["saine"] if type_radio == "dents" else [])
        lignes += [f"## {type_radio}", "", "| Classe | train | val | test |", "| --- | --- | --- | --- |"]
        for classe in [*classes, "images"]:
            lignes.append(f"| {classe} | " + " | ".join(str(par_partie[p][classe]) for p in PARTS) + " |")
        lignes.append("")
    if manques:
        lignes += ["## Données manquantes", ""] + [f"- {m}" for m in manques]
    texte = "\n".join(lignes) + "\n"
    (sortie / "rapport_preparation.md").write_text(texte, encoding="utf-8")
    print(texte)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", required=True, help="data.zip ou dossier data/raw")
    parser.add_argument("--sortie", default="data", help="dossier de sortie (défaut : data)")
    parser.add_argument("--accepter-incomplet", action="store_true")
    parser.add_argument("--ecraser", action="store_true", help="remplacer une préparation existante")
    args = parser.parse_args(argv)
    try:
        preparer(args.source, args.sortie, args.accepter_incomplet, args.ecraser)
    except SourceIncomplete as erreur:
        print(f"ARRÊT. {erreur}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
