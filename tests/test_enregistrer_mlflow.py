"""Le script d'enregistrement recopie exactement les chiffres des rapports."""
from pathlib import Path

import pytest
import yaml

from mlops.enregistrer_mlflow import CONFIG, chemin_modele, lire_version, version_api
from mlops.rapports import lire_metriques_routeur, lire_rapport

ENTREES = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))["versions"]


def test_les_six_modeles_ont_une_version_1():
    v1 = {e["modele"] for e in ENTREES if e["version"] == "v1"}
    assert v1 == {"thorax", "os", "genou", "colonne", "dents", "routeur"}


def test_dents_trois_versions_avec_limites_et_modele_retenu():
    dents = {e["version"]: e for e in ENTREES if e["modele"] == "dents"}
    assert set(dents) == {"v1", "v2", "v2-seuils-cv"}
    assert dents["v2-seuils-cv"]["alias"] == "prod"      # reports/README.md : modèle retenu
    assert dents["v1"]["alias"] == "secours"
    assert all(e["limites"] for e in dents.values())


def test_routeur_v2_en_service_v1_en_secours():
    routeur = {e["version"]: e for e in ENTREES if e["modele"] == "routeur"}
    assert routeur["v2"]["alias"] == "prod"
    assert routeur["v1"]["alias"] == "secours"


def test_versions_servies_identiques_a_modules_torch():
    """L'alias prod de MLflow doit désigner le même fichier que celui chargé par l'API."""
    torch_cfg = yaml.safe_load(Path("modules.torch.yaml").read_text(encoding="utf-8"))
    assert Path(torch_cfg["router"]["path"]).name == "router_v2.pt"
    prod = {e["modele"] for e in ENTREES if e.get("alias") == "prod"}
    assert prod == {"thorax", "os", "genou", "colonne", "dents", "routeur"}


def test_un_seul_modele_par_defaut_par_type():
    for modele in {e["modele"] for e in ENTREES}:
        prod = [e for e in ENTREES if e["modele"] == modele and e.get("alias") == "prod"]
        assert len(prod) == 1, modele


@pytest.mark.parametrize("entree", [e for e in ENTREES if "rapport" in e], ids=lambda e: e["modele"] + e["version"])
def test_chaque_rapport_donne_scores_et_version_des_donnees(entree):
    lu = lire_version(entree)
    assert lu["reglages"]["empreinte_decoupage"] == "5947341ff4dc"
    assert "meilleure_epoque" in lu["reglages"]
    assert "f1_macro_test" in lu["scores"]
    assert any(k.startswith("rappel_") for k in lu["scores"])


def test_chiffres_recopies_sans_recalcul():
    os_ = lire_rapport("reports/os/resume.md")
    assert os_["scores"]["f1_macro_test"] == 0.717
    assert os_["scores"]["exactitude_test"] == 0.782
    assert os_["scores"]["precision_fracture"] == 0.440
    assert os_["reglages"]["meilleure_epoque"] == 4

    dents_v2 = lire_rapport("reports/dents_v2/resume.md")
    assert dents_v2["scores"]["f1_macro_test"] == 0.525
    assert dents_v2["reglages"]["seuil_carie"] == 0.19
    assert "exactitude_test" not in dents_v2["scores"]   # pas d'exactitude pour les dents

    dents_cv = lire_rapport("reports/dents_cv/resume.md")
    assert dents_cv["scores"]["f1_macro_test"] == 0.560
    assert dents_cv["reglages"]["seuil_carie"] == 0.07


def test_modeles_lus_dans_un_autre_dossier(tmp_path, monkeypatch):
    entree = {"fichier": "models_v2/dents/model.pt"}
    monkeypatch.delenv("XRAY_MODELES", raising=False)
    with pytest.raises(SystemExit):
        chemin_modele(entree)  # jamais le dépôt par défaut : models/dents y est la copie du modèle retenu
    assert chemin_modele(entree, tmp_path) == tmp_path / "models_v2/dents/model.pt"
    monkeypatch.setenv("XRAY_MODELES", str(tmp_path))
    assert chemin_modele(entree) == tmp_path / "models_v2/dents/model.pt"


def test_version_api_identique_a_celle_de_l_api():
    """Exemples mesurés dans l'API (docs/format-modeles.md et docs/retour-en-arriere.md)."""
    par_version = {(e["modele"], e["version"]): version_api(e, lire_version(e)["reglages"]) for e in ENTREES}
    assert par_version[("thorax", "v1")] == "thorax-epoque6-cd1e770f"
    assert par_version[("dents", "v1")] == "dents-epoque1-323fa4e8"
    assert par_version[("routeur", "v2")] == "routeur-0dde6280"
    assert par_version[("routeur", "v1")] == "routeur-bf90afe0"
    assert len(set(par_version.values())) == len(ENTREES)  # deux versions n'ont jamais la même


def test_routeur():
    lu = lire_metriques_routeur("metrics/router_metrics.json")
    assert lu["scores"]["f1_macro_test"] == 0.9974
    assert lu["reglages"]["epoques"] == 8
    v2 = lire_metriques_routeur("metrics/router_v2_metrics.json")
    assert v2["scores"]["f1_macro_test_6_classes"] == 0.9978
    assert v2["scores"]["refus_autre_test"] == 149
    assert v2["reglages"]["seuil"] == 0.6


def test_enregistrement_complet_dans_un_mlflow_temporaire(tmp_path, monkeypatch):
    mlflow = pytest.importorskip("mlflow")  # sauté si MLflow n'est pas installé (CI)
    from mlops.enregistrer_mlflow import enregistrer

    racine = Path.cwd()
    config = tmp_path / "versions.yaml"
    entrees = [{**e, **{k: str(racine / e[k]) for k in ("rapport", "metriques") if k in e}} for e in ENTREES]
    config.write_text(yaml.safe_dump({"versions": entrees}, allow_unicode=True), encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    drive = tmp_path / "drive"
    for e in ENTREES:
        (drive / e["fichier"]).parent.mkdir(parents=True, exist_ok=True)
        (drive / e["fichier"]).write_bytes(b"faux modele")

    uri = f"sqlite:///{tmp_path / 'mlflow.db'}"
    with pytest.raises(SystemExit, match="différent de celui du rapport"):
        enregistrer(config, uri, exiger_fichiers=True, modeles=drive)  # faux fichiers : refusés
    enregistrer(config, uri, modeles=drive)
    enregistrer(config, uri, modeles=drive)  # relancer ne crée pas de doublon

    client = mlflow.MlflowClient(tracking_uri=uri)
    assert len(client.search_model_versions("name='xray-dents'")) == 3
    assert client.get_model_version_by_alias("xray-dents", "prod").tags["version"] == "v2-seuils-cv"
    assert client.get_model_version_by_alias("xray-dents", "secours").tags["version"] == "v1"
    assert client.get_model_version_by_alias("xray-routeur", "prod").tags["version"] == "v2"
    prod_dents = client.get_model_version_by_alias("xray-dents", "prod")
    assert prod_dents.tags["version_api"] == "dents-epoque27-05b9d232"
    run = prod_dents.run_id
    assert [a.path for a in client.list_artifacts(run, "modele")] == ["modele/model.pt"]
