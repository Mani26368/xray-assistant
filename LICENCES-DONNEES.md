# Licences des données

[← Accueil](README.md)

Nous ne sommes pas les auteurs des images utilisées dans ce projet. **Les jeux de données ne sont pas dans
ce dépôt** : chacun les télécharge depuis la source, en acceptant ses conditions
([Reproduire les données](docs/reproduire-donnees.md)). Cette page dit d'où vient chaque jeu, sous quelle
licence, et comment le citer. La licence du code ([LICENSE](LICENSE)) ne s'applique pas aux données.

## Les jeux utilisés

| Usage | Jeu de données | Auteurs | Licence | Source |
| --- | --- | --- | --- | --- |
| Thorax | Shenzhen Hospital CXR Set | National Library of Medicine (États-Unis) et hôpital n° 3 de Shenzhen (Chine) | Conditions du fichier ReadMe de la NLM | [NLM](https://data.lhncbc.nlm.nih.gov/public/Tuberculosis-Chest-X-ray-Datasets/Shenzhen-Hospital-CXR-Set/index.html) |
| Os | FracAtlas | Abedeen et al. | CC BY 4.0 | [figshare](https://doi.org/10.6084/m9.figshare.22363012) |
| Genou | Knee Osteoarthritis Severity Grading Dataset | Chen, d'après l'Osteoarthritis Initiative (OAI) | CC BY 4.0 | [Mendeley Data](https://doi.org/10.17632/56rmx5bjcr.1) |
| Colonne | Spine X-ray dataset | Fraiwan et al. | CC BY 4.0 | [Mendeley Data](https://data.mendeley.com/datasets/xkt857dsxk/1) |
| Dents | Dental OPG XRAY Dataset | Rahman et al. | CC BY 4.0 | [Mendeley Data](https://doi.org/10.17632/c4hhrkxytw.4) |
| Classe « autre » du routeur | MedMNIST+ : OrganCMNIST, BreastMNIST, RetinaMNIST | Yang et al. | CC BY 4.0 | [MedMNIST](https://medmnist.com) |

## Ce que ces licences demandent

- **CC BY 4.0** : on peut partager et adapter les images, à condition de citer les auteurs, d'indiquer la
  licence et de signaler les modifications. Texte complet :
  [creativecommons.org](https://creativecommons.org/licenses/by/4.0/deed.fr).
- **Thorax (NLM)** : nous ne publions aucune image de ce jeu, ni dans le dépôt, ni dans le rapport, ni dans
  la présentation.

**Modifications faites pour ce projet :** images passées en niveaux de gris et redimensionnées, images
abîmées et étiquettes contradictoires retirées, grades du genou regroupés en 3 niveaux. Le détail est dans
[Les données](docs/donnees.md).

## Les images du rapport et de la présentation

Quelques radiographies servent d'illustration dans `rapport/`. Toutes sont sous licence libre :

- radiographies du groupe de test des jeux os, genou, colonne et dents ci-dessus, avec ou sans carte
  Grad-CAM ajoutée (CC BY 4.0) ;
- images de Wikimedia Commons : M. Häggström (CC0), L. Monfils (CC BY-SA 3.0) et Coronation Dental
  Specialty Group (CC BY 3.0).

Les patients qui apparaissent dans les captures de l'application sont fictifs.

## Les images d'exemple

L'archive `radios-exemples.zip`, publiée avec les modèles (version `modeles-v1`), contient quelques
radiographies à essayer et les images de décor du site. Elles viennent des mêmes sources libres ; la liste et
les licences sont dans son fichier `LISEZMOI.txt`. Aucune image de la NLM n'y figure.

## Comment citer les jeux

- Jaeger S., Candemir S., Antani S. et al. (2014). *Two public chest X-ray datasets for computer-aided
  screening of pulmonary diseases.* Quantitative Imaging in Medicine and Surgery, 4(6).
  doi:10.3978/j.issn.2223-4292.2014.11.20
- Abedeen I., Rahman M. A., Prottyasha F. Z. et al. (2023). *FracAtlas: A Dataset for Fracture
  Classification, Localization and Segmentation of Musculoskeletal Radiographs.* Scientific Data, 10.
  doi:10.1038/s41597-023-02432-4
- Chen P. (2018). *Knee Osteoarthritis Severity Grading Dataset.* Mendeley Data.
  doi:10.17632/56rmx5bjcr.1
- Fraiwan M., Audat Z., Fraiwan L., Manasreh T. (2022). *Using deep transfer learning to detect scoliosis
  and spondylolisthesis from x-ray images.* PLoS One, 17(5). doi:10.1371/journal.pone.0267851
- Rahman R. B., Tanim S. A., Alfaz N. et al. (2024). *Dental OPG XRAY Dataset.* Mendeley Data, version 4.
  doi:10.17632/c4hhrkxytw.4
- Yang J., Shi R., Wei D. et al. (2023). *MedMNIST v2: A large-scale lightweight benchmark for 2D and 3D
  biomedical image classification.* Scientific Data, 10. doi:10.1038/s41597-022-01721-8
