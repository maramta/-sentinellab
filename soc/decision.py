"""Moteur de décision du SOAR (logique pure, testée par pytest dans la CI).

Entrée : une alerte + le playbook + les IP déjà bloquées.
Sortie : une décision {action, raison, duree}.
"""
import ipaddress


def dans_liste_blanche(ip, liste_blanche):
    """Vrai si l'IP appartient à une entrée de la liste blanche (IP ou réseau CIDR)."""
    try:
        adresse = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(adresse in ipaddress.ip_network(str(e), strict=False) for e in liste_blanche)


def decider(alerte, playbook, ips_bloquees):
    """Applique le playbook à une alerte et renvoie la décision."""
    ip = alerte.get("ip_source")

    # 1) donnée invalide -> on ne fait rien
    try:
        ipaddress.ip_address(ip)
    except (ValueError, TypeError):
        return {"action": "rejeter", "raison": "IP source invalide", "duree": 0}

    # 2) liste blanche -> protège l'admin et le SOC (faux positif évité)
    if dans_liste_blanche(ip, playbook.get("liste_blanche", [])):
        return {"action": "ignorer", "raison": "IP en liste blanche", "duree": 0}

    # 3) déjà bloquée -> idempotence, pas de deuxième blocage
    if ip in ips_bloquees:
        return {"action": "deja_bloquee", "raison": "IP déjà dans la liste noire", "duree": 0}

    # 4) règle selon la gravité Suricata (1 = grave)
    regles = playbook.get("regles", {})
    regle = regles.get(alerte.get("gravite")) or regles.get(str(alerte.get("gravite"))) \
        or playbook.get("defaut", {"action": "journaliser"})
    if regle["action"] == "bloquer":
        return {"action": "bloquer", "raison": f"gravité {alerte.get('gravite')}",
                "duree": int(regle.get("duree", 300))}
    return {"action": "journaliser", "raison": f"gravité {alerte.get('gravite')} (faible)",
            "duree": 0}
