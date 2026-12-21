[← Accueil](../README.md) · [Installation](installation.md) · [Données](donnees.md) · [Reproduire les données](reproduire-donnees.md) · [Pipeline](pipeline.md) · [Routeur](routeur.md) · [Modèles spécialisés](modeles.md) · [Limites](limites.md)

---

# Reproduire les données

À faire depuis la racine du dépôt. Tous les fichiers vont dans `data/raw/<type>/`.

## Préparer les dossiers

```bash
mkdir -p data/raw/{thorax/shenzhen,os,genou,colonne,dents}
```

## Thorax

1. Ouvrir dans le navigateur :
   https://data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/Shenzhen-Hospital-CXR-Set/CXR_png/
2. Le serveur bloque les téléchargements par script (`wget` et `curl` reçoivent une erreur 403).
   Il faut passer par le navigateur. Une extension qui télécharge tous les liens d'une page,
   comme DownThemAll, évite de cliquer 662 fois.
3. Enregistrer les 662 fichiers `.png` dans `data/raw/thorax/shenzhen/`.
4. Lire les conditions d'utilisation dans `NLM-ChinaCXRSet-ReadMe.docx`, dans le dossier parent
   de la même page.

## Os

1. Télécharger `FracAtlas.zip` depuis https://doi.org/10.6084/m9.figshare.22363012
2. Décompresser :

```bash
mv ~/Downloads/FracAtlas.zip data/raw/os/
cd data/raw/os && unzip -q FracAtlas.zip && cd -
```

## Genou

1. Créer un compte Kaggle (gratuit).
2. Télécharger le jeu depuis
   https://www.kaggle.com/datasets/shashwatwork/knee-osteoarthritis-dataset-with-severity
3. Décompresser :

```bash
mv ~/Downloads/KneeOsteoarthritis.zip data/raw/genou/
cd data/raw/genou && unzip -q KneeOsteoarthritis.zip && cd -
```

## Colonne

1. Télécharger l'archive depuis https://data.mendeley.com/datasets/xkt857dsxk/1
   (bouton « Download All »).
2. Décompresser les deux niveaux d'archives :

```bash
mv ~/Downloads/xkt857dsxk-1.zip data/raw/colonne/
cd data/raw/colonne && unzip -q xkt857dsxk-1.zip
cd xkt857dsxk-1 && unzip -q ImagesOriginalSize.zip -d ImagesOriginalSize && cd ../../../..
```

## Dents

1. Télécharger l'archive depuis https://data.mendeley.com/datasets/c4hhrkxytw
   (bouton « Download All »).
2. Décompresser :

```bash
mv ~/Downloads/"Dental OPG XRAY Dataset.zip" data/raw/dents/
cd data/raw/dents && unzip -q "Dental OPG XRAY Dataset.zip" && cd -
```

## Vérifier

```bash
cd data/raw
echo "thorax  : $(find thorax/shenzhen -iname '*.png' | wc -l)   (attendu : 662)"
echo "os      : $(find os/FracAtlas/images -type f | wc -l)   (attendu : 4085, dont 2 copies retirées par l'inventaire)"
echo "genou   : $(find genou/train genou/val genou/test -iname '*.png' | wc -l)   (attendu : 8260)"
echo "colonne : $(find colonne/xkt857dsxk-1/ImagesOriginalSize -type f | wc -l)   (attendu : 338)"
echo "dents   : $(find 'dents/Dental OPG XRAY Dataset/Dental OPG (Classification)' -type f | wc -l)   (attendu : 517)"
cd -
```

Une fois les dossiers vérifiés, les archives `.zip` peuvent être supprimées pour gagner de la place.

## Arborescence obtenue

```
data/raw/
├── thorax/shenzhen/                         CHNCXR_xxxx_0.png, CHNCXR_xxxx_1.png
├── os/FracAtlas/images/                     Fractured/, Non_fractured/
├── genou/                                   train/, val/, test/  (dossiers 0 à 4)
├── colonne/xkt857dsxk-1/ImagesOriginalSize/ NormalFinal/, SpondFinal/, ScolFinal/
└── dents/Dental OPG XRAY Dataset/Dental OPG (Classification)/   un dossier par classe
```

## Ensuite

Les données brutes sont prêtes. Pour produire l'inventaire, le découpage et le jeu du routeur, voir le [pipeline](pipeline.md).
