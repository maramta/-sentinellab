#!/usr/bin/env python3
"""SOAR SentinelLab - tourne sur la VM « soc ».

Cycle : détection (webhook reçu) -> décision (playbook) -> réponse (API de la cible).
Il fournit aussi le dashboard (interface northbound) et surveille l'état des
machines de l'inventaire en parallèle (télémétrie pull).
"""
import os
import sqlite3
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests
import yaml
from flask import Flask, jsonify, request, send_from_directory

from decision import decider

# ---------- Configuration ----------

DOSSIER = os.path.dirname(os.path.abspath(__file__))


def charger_env(chemin):
    """Lit un fichier .env simple (CLE=valeur)."""
    if not os.path.exists(chemin):
        return
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                os.environ.setdefault(cle.strip(), valeur.strip())


charger_env(os.path.join(DOSSIER, "..", ".env"))
TOKEN = os.environ.get("SENTINEL_TOKEN", "")
PORT = int(os.environ.get("SOC_PORT", "5000"))
BASE = os.environ.get("SOC_DB", os.path.join(DOSSIER, "sentinel.db"))
INTERVALLE_SANTE = 5  # secondes entre deux collectes d'état


def lire_yaml(nom):
    with open(os.path.join(DOSSIER, nom), encoding="utf-8") as f:
        return yaml.safe_load(f)


INVENTAIRE = lire_yaml("inventory.yaml")["equipements"]

app = Flask(__name__)
verrou = threading.Lock()          # une seule décision à la fois (pas de double blocage)
etat_equipements = {}              # rempli par la collecte parallèle
blocages_actifs = {}               # {ip: {"expire_dans": s, "duree": s, "agent": nom}}


# ---------- Base SQLite (traçabilité) ----------

def db():
    con = sqlite3.connect(BASE)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS evenements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            recu_le TEXT, detecte_le TEXT, capteur TEXT, ip_source TEXT,
            port_dest INTEGER, signature TEXT, gravite INTEGER,
            action TEXT, raison TEXT, resultat TEXT, delai_ms INTEGER)""")


# ---------- Réponse : appel de l'API REST de la cible ----------

def agent_de(capteur):
    """Trouve dans l'inventaire l'agent qui a envoyé l'alerte."""
    for eq in INVENTAIRE:
        if eq["nom"] == capteur and eq.get("api"):
            return eq
    return next((eq for eq in INVENTAIRE if eq.get("api")), None)


def appeler_agent(methode, agent, chemin, **kwargs):
    """Appel REST vers un agent : token + timeout + gestion d'erreur."""
    return requests.request(methode, f"{agent['api']}{chemin}", timeout=3,
                            headers={"Authorization": f"Bearer {TOKEN}"}, **kwargs)


def bloquer(agent, ip, duree):
    try:
        r = appeler_agent("PUT", agent, f"/api/blocages/{ip}", json={"duree": duree})
        if r.status_code in (200, 201):
            blocages_actifs[ip] = {"expire_dans": duree, "duree": duree, "agent": agent["nom"]}
            return f"OK ({r.status_code} {r.json().get('resultat')})"
        return f"ECHEC ({r.status_code} {r.text.strip()[:80]})"
    except requests.RequestException as e:
        return f"ECHEC (agent injoignable : {type(e).__name__})"


def delai_ms(horodatage):
    """Temps écoulé depuis la détection Suricata (horloges synchronisées par NTP)."""
    try:
        t = datetime.strptime(horodatage, "%Y-%m-%dT%H:%M:%S.%f%z")
        return int((datetime.now(t.tzinfo) - t).total_seconds() * 1000)
    except (TypeError, ValueError):
        return None


# ---------- Webhook : réception des alertes ----------

@app.post("/api/alertes")
def recevoir_alerte():
    if not TOKEN or request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return jsonify(erreur="token absent ou invalide"), 401
    alerte = request.get_json(silent=True)
    if not alerte or "ip_source" not in alerte:
        return jsonify(erreur="JSON invalide"), 400

    playbook = lire_yaml("playbook.yaml")   # relu à chaque alerte : modifiable à chaud
    with verrou:
        decision = decider(alerte, playbook, set(blocages_actifs))
        resultat = "-"
        # « deja_bloquee » : on réémet quand même l'ordre (PUT idempotent). Ainsi,
        # si la mémoire du SOC et le pare-feu de l'agent se sont désynchronisés,
        # le blocage se répare tout seul. L'agent reste la source de vérité.
        if decision["action"] in ("bloquer", "deja_bloquee"):
            agent = agent_de(alerte.get("capteur"))
            regles = playbook["regles"]
            regle = regles.get(alerte.get("gravite")) or regles.get(str(alerte.get("gravite")), {})
            duree = decision["duree"] or int(regle.get("duree", 300))
            resultat = bloquer(agent, alerte["ip_source"], duree) if agent \
                else "ECHEC (aucun agent)"
        delai = delai_ms(alerte.get("horodatage")) if resultat.startswith("OK") else None
        with db() as con:
            con.execute("""INSERT INTO evenements (recu_le, detecte_le, capteur, ip_source,
                port_dest, signature, gravite, action, raison, resultat, delai_ms)
                VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                        (datetime.now().isoformat(timespec="seconds"), alerte.get("horodatage"),
                         alerte.get("capteur"), alerte["ip_source"], alerte.get("port_dest"),
                         alerte.get("signature"), alerte.get("gravite"), decision["action"],
                         decision["raison"], resultat, delai))
    print(f"[SOAR] {alerte.get('signature')} de {alerte['ip_source']} -> "
          f"{decision['action']} {resultat}", flush=True)
    return jsonify(decision=decision, resultat=resultat), 200


# ---------- Télémétrie pull : état des machines en parallèle ----------

def verifier(eq):
    """Interroge une machine : API /api/sante si elle en a une, sinon simple ping.

    On utilise un ping ICMP (et non une connexion TCP sur le port 22) pour les
    machines sans API : cela évite que la surveillance déclenche elle-même la
    règle « force brute SSH » sur la cible.
    """
    debut = time.time()
    etat = {"nom": eq["nom"], "ip": eq["ip"], "role": eq["role"], "en_ligne": False}
    try:
        if eq.get("api"):
            r = appeler_agent("GET", eq, "/api/sante")
            etat.update(r.json(), en_ligne=r.ok)
            etat["blocages"] = appeler_agent("GET", eq, "/api/blocages").json()
        else:
            ping = subprocess.run(["ping", "-c", "1", "-W", "1", eq["ip"]],
                                  capture_output=True)
            etat["en_ligne"] = ping.returncode == 0
    except (OSError, requests.RequestException, ValueError):
        pass
    etat["latence_ms"] = int((time.time() - debut) * 1000)
    return etat


def boucle_sante():
    """Toutes les 5 s : collecte parallèle (comme Nornir) puis mise à jour des blocages."""
    with ThreadPoolExecutor(max_workers=len(INVENTAIRE)) as pool:
        while True:
            resultats = list(pool.map(verifier, INVENTAIRE))
            nouveaux = {}
            for etat in resultats:
                etat_equipements[etat["nom"]] = etat
                for b in etat.get("blocages", []):
                    nouveaux[b["ip"]] = {**b, "agent": etat["nom"]}
            # la vérité vient des agents : une IP expirée disparaît d'ici aussi
            agents_ok = [e for e, eq in zip(resultats, INVENTAIRE)
                         if eq.get("api") and e["en_ligne"]]
            if agents_ok:
                with verrou:
                    blocages_actifs.clear()
                    blocages_actifs.update(nouveaux)
            time.sleep(INTERVALLE_SANTE)


# ---------- Interface northbound : dashboard + API d'état ----------

@app.get("/")
def dashboard():
    return send_from_directory(os.path.join(DOSSIER, "templates"), "dashboard.html")


@app.get("/api/etat")
def etat():
    with db() as con:
        evts = [dict(r) for r in con.execute(
            "SELECT * FROM evenements ORDER BY id DESC LIMIT 40")]
        compteurs = {r["action"]: r["n"] for r in con.execute(
            "SELECT action, COUNT(*) n FROM evenements GROUP BY action")}
        par_type = [dict(r) for r in con.execute(
            "SELECT signature, COUNT(*) n FROM evenements GROUP BY signature ORDER BY n DESC")]
        moy = con.execute("SELECT AVG(delai_ms) FROM evenements WHERE delai_ms IS NOT NULL "
                          "AND delai_ms >= 0").fetchone()[0]
    return jsonify(
        heure=datetime.now().strftime("%H:%M:%S"),
        equipements=[etat_equipements.get(eq["nom"], {"nom": eq["nom"], "ip": eq["ip"],
                                                      "role": eq["role"], "en_ligne": False})
                     for eq in INVENTAIRE],
        blocages=[{"ip": ip, **info} for ip, info in blocages_actifs.items()],
        evenements=evts, compteurs=compteurs, par_type=par_type,
        delai_moyen_ms=int(moy) if moy is not None else None)


@app.post("/api/debloquer/<ip>")
def debloquer(ip):
    """Déblocage manuel depuis le dashboard (l'opérateur saisit le token)."""
    if request.headers.get("Authorization") != f"Bearer {TOKEN}":
        return jsonify(erreur="token invalide"), 401
    info = blocages_actifs.get(ip)
    agent = next((eq for eq in INVENTAIRE if info and eq["nom"] == info["agent"]), None)
    if not agent:
        return jsonify(erreur="IP non bloquée"), 404
    try:
        r = appeler_agent("DELETE", agent, f"/api/blocages/{ip}")
    except requests.RequestException:
        return jsonify(erreur="agent injoignable"), 502
    if r.ok:
        blocages_actifs.pop(ip, None)
        with db() as con:
            con.execute("""INSERT INTO evenements (recu_le, ip_source, signature, action,
                raison, resultat) VALUES (?,?,?,?,?,?)""",
                        (datetime.now().isoformat(timespec="seconds"), ip, "Déblocage manuel",
                         "debloquer", "opérateur", f"OK ({r.status_code})"))
    return jsonify(r.json()), r.status_code


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("SENTINEL_TOKEN manquant dans .env")
    init_db()
    threading.Thread(target=boucle_sante, daemon=True).start()
    print(f"SOAR démarré : http://0.0.0.0:{PORT}", flush=True)
    app.run(host="0.0.0.0", port=PORT, threaded=True)
