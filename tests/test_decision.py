"""Tests de non-régression du SOAR (exécutés par GitHub Actions à chaque push / PR)."""
import os
import sys

import yaml

RACINE = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(RACINE, "soc"))
from decision import decider, dans_liste_blanche  # noqa: E402


def charger(nom):
    with open(os.path.join(RACINE, "soc", nom), encoding="utf-8") as f:
        return yaml.safe_load(f)


PLAYBOOK = charger("playbook.yaml")


def alerte(ip, gravite):
    return {"ip_source": ip, "gravite": gravite, "signature": "test"}


def test_force_brute_ssh_bloquee_10_min():
    d = decider(alerte("192.168.110.30", 1), PLAYBOOK, set())
    assert d["action"] == "bloquer" and d["duree"] == 600


def test_scan_bloque_5_min():
    d = decider(alerte("192.168.110.30", 2), PLAYBOOK, set())
    assert d["action"] == "bloquer" and d["duree"] == 300


def test_gravite_faible_journalisee():
    assert decider(alerte("192.168.110.30", 3), PLAYBOOK, set())["action"] == "journaliser"


def test_liste_blanche_jamais_bloquee():
    assert decider(alerte("192.168.110.1", 1), PLAYBOOK, set())["action"] == "ignorer"


def test_idempotence_deja_bloquee():
    d = decider(alerte("192.168.110.30", 1), PLAYBOOK, {"192.168.110.30"})
    assert d["action"] == "deja_bloquee"


def test_ip_invalide_rejetee():
    assert decider(alerte("pas-une-ip", 1), PLAYBOOK, set())["action"] == "rejeter"


def test_liste_blanche_cidr():
    assert dans_liste_blanche("10.0.0.5", ["10.0.0.0/24"])
    assert not dans_liste_blanche("10.0.1.5", ["10.0.0.0/24"])


def test_securite_le_soc_et_l_hote_sont_proteges():
    """Firewall-as-Code : une modification du playbook ne doit jamais couper le SOC ni l'admin."""
    inventaire = charger("inventory.yaml")["equipements"]
    ip_soc = next(e["ip"] for e in inventaire if e["nom"] == "soc")
    for ip in (ip_soc, "192.168.110.1"):
        assert dans_liste_blanche(ip, PLAYBOOK["liste_blanche"]), f"{ip} doit être en liste blanche"


def test_inventaire_complet():
    noms = {e["nom"] for e in charger("inventory.yaml")["equipements"]}
    assert noms == {"soc", "cible", "attaquant"}
