"""Rapport de données par type et baselines : data/splits.csv -> metrics/statistiques.json et .md

Pour chaque type de radio et chaque partie (train, val, test) :
- le nombre d'images et de radios uniques (groupes) ;
- le nombre d'exemples par classe, avec les classes des modèles spécialisés
  (genou regroupé en 3 niveaux, dents en 5 problèmes, « saine » = aucun problème) ;
- une baseline sur le test : le score d'un modèle qui ne regarde pas l'image.

Unité de comptage, comme dans l'évaluation des modèles : l'image, sauf pour les dents,
où toutes les images d'une même radio sont réunies (une radio peut avoir plusieurs problèmes).

Lancement depuis la racine du dépôt : python scripts/statistiques.py
"""
import json
from pathlib import Path

import pandas as pd

ENTREE = Path("data/splits.csv")
SORTIE_JSON = Path("metrics/statistiques.json")
SORTIE_MD = Path("metrics/statistiques.md")
PARTS = ["train", "val", "test"]
PEU_D_EXEMPLES = 10

# Les mêmes classes que les modèles spécialisés (training/prepare_data.py)
CLASSES = {
    "thorax": ["normal", "tuberculose"],
    "os": ["pas_de_fracture", "fracture"],
    "genou": ["kl_0_1", "kl_2", "kl_3_4"],
    "colonne": ["normal", "spondylolisthesis", "scoliose"],
    "dents": ["carie", "incluse", "infection", "fracturee", "couronne_racine_detruite"],
}
GRADES_GENOU = {"kl_0": "kl_0_1", "kl_1": "kl_0_1", "kl_2": "kl_2", "kl_3": "kl_3_4", "kl_4": "kl_3_4"}


def f1_toujours_oui(p):
    """F1 d'une classe quand on répond toujours « oui » : précision p, rappel 1."""
    return 2 * p / (1 + p) if p > 0 else 0.0


def exemples(splits, jeu):
    """Une ligne par exemple évalué, avec la liste de ses étiquettes."""
    lignes = splits[splits["jeu"] == jeu].copy()
    if jeu == "genou":
        lignes["label"] = lignes["label"].map(GRADES_GENOU)
    if jeu != "dents":
        lignes["etiquettes"] = lignes["label"].map(lambda e: [e])
        return lignes[["groupe", "split", "etiquettes"]]
    # dents : une ligne par radio, avec tous ses problèmes (sans « saine »)
    radios = lignes.groupby("groupe").agg(split=("split", "first"), labels=("label", set)).reset_index()
    radios["etiquettes"] = radios["labels"].map(lambda e: sorted(e - {"saine"}))
    return radios[["groupe", "split", "etiquettes"]]


def stats_type(splits, jeu):
    donnees = exemples(splits, jeu)
    classes = CLASSES[jeu]
    lignes_jeu = splits[splits["jeu"] == jeu]
    resultat = {"unite": "radio" if jeu == "dents" else "image", "multi_etiquettes": jeu == "dents", "parts": {}}

    for part in PARTS:
        sous = donnees[donnees["split"] == part]
        resultat["parts"][part] = {
            "images": int((lignes_jeu["split"] == part).sum()),
            "radios_uniques": int(lignes_jeu.loc[lignes_jeu["split"] == part, "groupe"].nunique()),
            "exemples": len(sous),
            "par_classe": {c: int(sous["etiquettes"].map(lambda e, c=c: c in e).sum()) for c in classes},
        }
        if jeu == "dents":
            resultat["parts"][part]["sans_probleme"] = int(sous["etiquettes"].map(len).eq(0).sum())

    test = resultat["parts"]["test"]
    n = test["exemples"]
    if jeu == "dents":
        par_classe = {c: round(f1_toujours_oui(test["par_classe"][c] / n), 3) for c in classes}
        resultat["baseline"] = {
            "regle": "répondre toujours « oui » pour chaque problème",
            "f1_par_classe": par_classe,
            "f1_macro": round(sum(par_classe.values()) / len(classes), 3),
        }
    else:
        train = resultat["parts"]["train"]["par_classe"]
        majoritaire = max(classes, key=train.get)
        p = test["par_classe"][majoritaire] / n
        resultat["baseline"] = {
            "regle": f"répondre toujours « {majoritaire} » (la classe la plus fréquente en train)",
            "exactitude": round(p, 3),
            "f1_macro": round(f1_toujours_oui(p) / len(classes), 3),
        }
    resultat["petites_classes_test"] = [c for c in classes if test["par_classe"][c] < PEU_D_EXEMPLES]
    return resultat


def en_markdown(rapport):
    texte = ["# Statistiques des données et baselines", "",
             "Produit par `scripts/statistiques.py` (étape DVC `statistiques`) à partir de `data/splits.csv`.", "",
             "**Baseline** : le score d'un modèle qui ne regarde pas l'image. Un modèle spécialisé doit "
             "faire nettement mieux sur le même test pour montrer qu'il a appris quelque chose.", "",
             "**Groupes** : radios uniques (copies d'une même radio réunies) ; pour le genou, patients "
             "(2 images par patient). Le découpage se fait par groupe.", ""]
    for jeu, s in rapport.items():
        unite = "radios" if s["unite"] == "radio" else "images"
        texte += [f"## {jeu.capitalize()}", ""]
        if s["multi_etiquettes"]:
            texte += ["Une radio peut avoir plusieurs problèmes : la somme des exemples par classe peut "
                      "dépasser le nombre de radios. Une radio sans problème est « saine ».", ""]
        entete = ["Partie", "Images", "Groupes", f"Exemples ({unite})"] + list(s["parts"]["train"]["par_classe"])
        if s["multi_etiquettes"]:
            entete.append("sans problème")
        texte += ["| " + " | ".join(entete) + " |", "|" + " --- |" * len(entete)]
        for part, d in s["parts"].items():
            valeurs = [part, d["images"], d["radios_uniques"], d["exemples"], *d["par_classe"].values()]
            if s["multi_etiquettes"]:
                valeurs.append(d["sans_probleme"])
            texte.append("| " + " | ".join(str(v) for v in valeurs) + " |")
        b = s["baseline"]
        texte += ["", f"**Baseline sur le test** : {b['regle']}. F1 macro **{b['f1_macro']}**"
                  + (f", exactitude {b['exactitude']}." if "exactitude" in b else ".")]
        if "f1_par_classe" in b:
            texte.append("F1 par classe : " + ", ".join(f"{c} {v}" for c, v in b["f1_par_classe"].items()) + ".")
        if s["petites_classes_test"]:
            texte.append(f"Moins de {PEU_D_EXEMPLES} exemples en test (scores peu fiables) : "
                         + ", ".join(s["petites_classes_test"]) + ".")
        texte.append("")
    return "\n".join(texte)


def main():
    splits = pd.read_csv(ENTREE, keep_default_na=False)
    rapport = {jeu: stats_type(splits, jeu) for jeu in CLASSES}

    SORTIE_JSON.parent.mkdir(parents=True, exist_ok=True)
    SORTIE_JSON.write_text(json.dumps(rapport, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    SORTIE_MD.write_text(en_markdown(rapport), encoding="utf-8")

    for jeu, s in rapport.items():
        print(f"{jeu:8s} test : {s['parts']['test']['exemples']:5d} {s['unite']}s | "
              f"baseline F1 macro {s['baseline']['f1_macro']}")
    print(f"\n{SORTIE_JSON} et {SORTIE_MD} écrits")


if __name__ == "__main__":
    main()
