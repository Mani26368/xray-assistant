"""Le script des images du site : licence vérifiée, crédits écrits, image suivante si refus. Sans réseau."""
import importlib.util
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]


def charger():
    spec = importlib.util.spec_from_file_location("images_site", RACINE / "scripts" / "images_site.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_licences_acceptees_et_refusees():
    m = charger()
    for libre in ["CC0", "Public domain", "PD-USGov", "CC BY 4.0", "CC BY-SA 3.0", "CC-BY-SA-4.0"]:
        assert m.LICENCE_LIBRE.match(libre), libre
    for fermee in ["CC BY-NC 4.0", "CC BY-NC-SA 3.0", "CC BY-ND 4.0", "Fair use", ""]:
        assert not m.LICENCE_LIBRE.match(fermee), fermee


def test_telechargement_avec_credits(tmp_path, monkeypatch):
    m = charger()
    monkeypatch.setattr(m, "IMAGES", {"thorax": ["Interdite.jpg", "Libre.jpg"], "dents": ["Absente.jpg"]})
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    reponses = {
        "Interdite.jpg": {"query": {"pages": {"1": {"imageinfo": [{"url": "u", "extmetadata": {"LicenseShortName": {"value": "CC BY-NC 4.0"}}}]}}}},
        "Libre.jpg": {"query": {"pages": {"2": {"imageinfo": [{"url": "https://x/o.jpg", "thumburl": "https://x/t.jpg",
            "descriptionurl": "https://commons/Libre", "extmetadata": {"LicenseShortName": {"value": "CC0"},
            "Artist": {"value": "<a href='x'>Dr Exemple</a>"}}}]}}}},
        "Absente.jpg": {"query": {"pages": {"-1": {"missing": ""}}}},
    }
    monkeypatch.setattr(m, "lire_json", lambda url: next(v for k, v in reponses.items() if k.replace(".", "") in url.replace(".", "").replace("%2E", "")))
    telecharges = []
    monkeypatch.setattr(m, "telecharger", lambda url, dest: (telecharges.append(url), dest.write_bytes(b"jpg")))
    assert m.main(["--dossier", str(tmp_path), "--source", "commons"]) == 0
    assert telecharges == ["https://x/t.jpg"]
    credits = json.loads((tmp_path / "credits.json").read_text(encoding="utf-8"))
    assert list(credits) == ["thorax"] and credits["thorax"]["auteur"] == "Dr Exemple" and credits["thorax"]["licence"] == "CC0"
    assert (tmp_path / "thorax.jpg").exists() and not (tmp_path / "dents.jpg").exists()


def test_images_hors_de_git():
    ignore = (RACINE / ".gitignore").read_text(encoding="utf-8")
    assert "web/assets/radios/" in ignore


def test_images_prises_dans_nos_donnees(tmp_path, monkeypatch):
    import numpy as np
    from PIL import Image

    m = charger()
    lignes = ["jeu,chemin,label,split"]
    for type_radio, label in [("thorax", "normal"), ("thorax", "tuberculose"), ("os", "fracture"),
                              ("genou", "kl_2"), ("colonne", "scoliose"), ("dents", "carie")]:
        for k, ecart in enumerate([5, 60]):  # la plus contrastée doit être choisie
            chemin = f"data/raw/{type_radio}_{label}_{k}.png"
            (tmp_path / "data" / "raw").mkdir(parents=True, exist_ok=True)
            valeurs = np.clip(np.random.default_rng(k).normal(128, ecart, (300, 400)), 0, 255).astype(np.uint8)
            Image.fromarray(valeurs).save(tmp_path / chemin)
            lignes.append(f"{type_radio},{chemin},{label},test")
    (tmp_path / "data" / "splits.csv").write_text("\n".join(lignes), encoding="utf-8")
    monkeypatch.setattr(m, "RACINE", tmp_path)
    monkeypatch.setattr(m, "informations", lambda titre: (_ for _ in ()).throw(AssertionError("pas de Commons")))
    sortie = tmp_path / "radios"
    assert m.main(["--dossier", str(sortie)]) == 0
    credits = json.loads((sortie / "credits.json").read_text(encoding="utf-8"))
    assert set(credits) == set(m.DONNEES)
    assert credits["os"]["licence"] == "CC BY 4.0" and "Abedeen" in credits["os"]["auteur"]
    with Image.open(sortie / "genou.jpg") as image:
        assert image.size == (400, 300) and np.asarray(image.convert("L")).std() > 30
