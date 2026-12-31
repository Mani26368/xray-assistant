"""Le démarrage tout-en-un (app/demonstration.py et docker-compose.demo.yml). Sans réseau, sans Docker."""
import hashlib
import io
import zipfile
from pathlib import Path

import pytest
import yaml

from app import auth, demonstration

RACINE = Path(__file__).resolve().parents[1]


@pytest.fixture
def release(tmp_path, monkeypatch):
    """Une fausse page de téléchargement, dans un dossier."""
    source = tmp_path / "release"
    source.mkdir()
    monkeypatch.setattr(demonstration, "ADRESSE", source.as_uri())
    monkeypatch.setattr(demonstration.time, "sleep", lambda _: None)
    return source


def sha(contenu: bytes) -> str:
    return hashlib.sha256(contenu).hexdigest()


def test_les_modeles_telecharges_sont_ceux_de_la_configuration():
    cfg = yaml.safe_load((RACINE / "modules.torch.yaml").read_text(encoding="utf-8"))
    attendus = {cfg["router"]["path"]} | {m["path"] for m in cfg["modules"].values()}
    assert {f"models/{chemin}" for chemin, _ in demonstration.MODELES.values()} == attendus


def test_telechargement_verifie(release, tmp_path):
    (release / "m.pt").write_bytes(b"modele")
    destination = tmp_path / "models" / "m.pt"
    demonstration.telecharger("m.pt", destination, sha(b"modele"))
    assert destination.read_bytes() == b"modele"


def test_un_fichier_modifie_est_refuse(release, tmp_path):
    (release / "m.pt").write_bytes(b"autre chose")
    destination = tmp_path / "m.pt"
    with pytest.raises(OSError):
        demonstration.telecharger("m.pt", destination, sha(b"modele"))
    assert not destination.exists() and not list(tmp_path.glob("*.partiel"))


def test_les_radios_du_site_sont_installees(release, tmp_path, monkeypatch):
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as z:
        z.writestr("site/os.jpg", b"image")
        z.writestr("a-analyser/01.jpg", b"autre")
    (release / "radios-exemples.zip").write_bytes(tampon.getvalue())
    monkeypatch.setattr(demonstration, "RADIOS", ("radios-exemples.zip", sha(tampon.getvalue())))
    monkeypatch.setattr(demonstration, "DOSSIER_RADIOS", tmp_path / "radios")
    demonstration.installer_radios()
    assert (tmp_path / "radios" / "os.jpg").read_bytes() == b"image"
    assert not (tmp_path / "radios" / "01.jpg").exists()


def test_les_comptes_sont_crees_puis_reutilises(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "COMPTES_PATH", tmp_path / "comptes.json")
    matricules, premier = demonstration.preparer_comptes()
    assert matricules == {"medecin": "RAD-0001", "administrateur": "ADM-0001"}
    assert len(premier) >= auth.LONGUEUR_MIN
    encore, second = demonstration.preparer_comptes()
    assert encore == matricules and second != premier and len(auth.lire_comptes()) == 2
    assert auth.mot_de_passe_valide(second, auth.lire_comptes()["RAD-0001"]["mot_de_passe"])
    assert second not in (tmp_path / "comptes.json").read_text(encoding="utf-8")


def test_la_demonstration_reste_sur_cet_ordinateur():
    services = yaml.safe_load((RACINE / "docker-compose.demo.yml").read_text(encoding="utf-8"))["services"]
    assert "ports" not in services["api"]
    assert all(p.startswith("127.0.0.1:") for p in services["web"]["ports"])
    assert "AUTH_REQUISE=1" in services["api"]["environment"]
