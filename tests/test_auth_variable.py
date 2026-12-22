"""Créer un compte sans terminal : le mot de passe vient d'une variable d'environnement (secret d'un service)."""
import pytest

from app import auth

SECRET = "secret-de-test-2026"


@pytest.fixture(autouse=True)
def comptes_temporaires(tmp_path, monkeypatch):
    monkeypatch.setattr(auth, "COMPTES_PATH", tmp_path / "comptes.json")


def ajouter(role, variable="MOT_DE_PASSE_TEST"):
    return auth.main(["ajouter", "--nom", "Compte de test", "--role", role, "--mot-de-passe-env", variable])


def test_compte_cree_depuis_la_variable(monkeypatch, capsys):
    monkeypatch.setenv("MOT_DE_PASSE_TEST", SECRET)
    assert ajouter("administrateur") == 0
    assert ajouter("medecin") == 0
    comptes = auth.lire_comptes()
    assert set(comptes) == {"ADM-0001", "RAD-0001"}
    assert auth.mot_de_passe_valide(SECRET, comptes["ADM-0001"]["mot_de_passe"])
    assert comptes["RAD-0001"]["role"] == "medecin" and comptes["RAD-0001"]["actif"] is True
    sortie = capsys.readouterr()
    assert "ADM-0001" in sortie.out
    assert SECRET not in sortie.out + sortie.err                      # jamais affiché
    assert SECRET not in auth.COMPTES_PATH.read_text(encoding="utf-8")  # jamais écrit en clair


def test_variable_absente_ou_vide(monkeypatch, capsys):
    monkeypatch.delenv("MOT_DE_PASSE_TEST", raising=False)
    assert ajouter("administrateur") == 1
    monkeypatch.setenv("MOT_DE_PASSE_TEST", "")
    assert ajouter("administrateur") == 1
    assert "MOT_DE_PASSE_TEST" in capsys.readouterr().out
    assert auth.lire_comptes() == {}  # aucun compte à moitié créé


def test_mot_de_passe_trop_court_n_est_pas_affiche(monkeypatch, capsys):
    court = "abc123xy"  # 8 caractères : sous le minimum
    monkeypatch.setenv("MOT_DE_PASSE_TEST", court)
    assert ajouter("administrateur") == 1
    sortie = capsys.readouterr()
    assert "trop court" in sortie.out and court not in sortie.out + sortie.err
    assert auth.lire_comptes() == {}


def test_sans_l_option_le_mot_de_passe_reste_demande_au_clavier(monkeypatch):
    monkeypatch.setattr(auth.getpass, "getpass", lambda invite="": SECRET)
    assert auth.main(["ajouter", "--nom", "Au clavier", "--role", "medecin"]) == 0
    assert auth.mot_de_passe_valide(SECRET, auth.lire_comptes()["RAD-0001"]["mot_de_passe"])
