#!/usr/bin/env python3
"""Agent SentinelLab - tourne sur la VM « cible ».

Deux rôles :
1. Télémétrie PUSH : lit les alertes de Suricata (eve.json) et les envoie
   au SOC par webhook (POST HTTP + token).
2. API REST (southbound) : permet au SOC de bloquer / débloquer une IP
   dans le pare-feu nftables (table « inet sentinel », set « liste_noire »).
"""
import ipaddress
import json
import os
import socket
import subprocess
import threading
import time

import requests
from flask import Flask, jsonify, request

# ---------- Configuration (lue dans le fichier .env, jamais dans Git) ----------


def charger_env(chemin):
    """Lit un fichier .env simple (CLE=valeur) et remplit os.environ."""
    if not os.path.exists(chemin):
        return
    with open(chemin, encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if ligne and not ligne.startswith("#") and "=" in ligne:
                cle, valeur = ligne.split("=", 1)
                os.environ.setdefault(cle.strip(), valeur.strip())


DOSSIER = os.path.dirname(os.path.abspath(__file__))
charger_env(os.path.join(DOSSIER, "..", ".env"))

TOKEN = os.environ.get("SENTINEL_TOKEN", "")
SOC_URL = os.environ.get("SOC_URL", "http://192.168.110.10:5000")
EVE_FILE = os.environ.get("EVE_FILE", "/var/log/suricata/eve.json")
PORT = int(os.environ.get("AGENT_PORT", "8080"))
HOTE = socket.gethostname()
DEMARRE_LE = time.time()

TABLE = ["inet", "sentinel"]
SET = "liste_noire"

app = Flask(__name__)


# ---------- Pare-feu nftables ----------

def nft(*args):
    """Exécute une commande nft (liste d'arguments = pas d'injection shell)."""
    return subprocess.run(["nft", *args], capture_output=True, text=True)


def lister_blocages():
    """Retourne la liste des IP bloquées avec le temps restant (secondes)."""
    res = nft("-j", "list", "set", *TABLE, SET)
    if res.returncode != 0:
        return []
    blocages = []
    for objet in json.loads(res.stdout).get("nftables", []):
        for elem in objet.get("set", {}).get("elem", []):
            if isinstance(elem, dict):          # élément avec timeout
                e = elem["elem"]
                blocages.append({"ip": e["val"], "expire_dans": e.get("expires", 0),
                                 "duree": e.get("timeout", 0)})
            else:                               # élément sans timeout
                blocages.append({"ip": elem, "expire_dans": None, "duree": None})
    return blocages


def ip_valide(ip):
    """Vérifie que la chaîne est bien une adresse IPv4."""
    try:
        return ipaddress.ip_address(ip).version == 4
    except ValueError:
        return False


# ---------- Sécurité de l'API ----------

def token_ok():
    """L'appelant doit envoyer l'en-tête « Authorization: Bearer <token> »."""
    return TOKEN and request.headers.get("Authorization") == f"Bearer {TOKEN}"


@app.before_request
def verifier_token():
    if not token_ok():
        return jsonify(erreur="token absent ou invalide"), 401


# ---------- API REST ----------

@app.get("/api/sante")
def sante():
    suricata = subprocess.run(["systemctl", "is-active", "suricata"],
                              capture_output=True, text=True).stdout.strip()
    table_ok = nft("list", "table", *TABLE).returncode == 0
    return jsonify(hote=HOTE, suricata=suricata, pare_feu=table_ok,
                   nb_blocages=len(lister_blocages()),
                   uptime_s=int(time.time() - DEMARRE_LE))


@app.get("/api/blocages")
def get_blocages():
    return jsonify(lister_blocages())


@app.put("/api/blocages/<ip>")
def bloquer(ip):
    """PUT = idempotent : bloquer 2 fois la même IP ne crée pas de doublon."""
    if not ip_valide(ip):
        return jsonify(erreur="adresse IP invalide"), 400
    soc_ip = SOC_URL.split("//")[1].split(":")[0]
    if ip == soc_ip:  # sécurité : ne jamais couper le SOC
        return jsonify(erreur="refus : c'est l'adresse du SOC"), 403
    duree = int((request.get_json(silent=True) or {}).get("duree", 300))
    deja = any(b["ip"] == ip for b in lister_blocages())
    if deja:
        return jsonify(ip=ip, resultat="deja_bloquee"), 200
    res = nft("add", "element", *TABLE, SET, "{", f"{ip} timeout {duree}s", "}")
    if res.returncode != 0:
        return jsonify(erreur=res.stderr.strip()), 500
    print(f"[pare-feu] {ip} bloquée pour {duree}s", flush=True)
    return jsonify(ip=ip, resultat="bloquee", duree=duree), 201


@app.delete("/api/blocages/<ip>")
def debloquer(ip):
    if not ip_valide(ip):
        return jsonify(erreur="adresse IP invalide"), 400
    if not any(b["ip"] == ip for b in lister_blocages()):
        return jsonify(erreur="IP non bloquée"), 404
    nft("delete", "element", *TABLE, SET, "{", ip, "}")
    print(f"[pare-feu] {ip} débloquée", flush=True)
    return jsonify(ip=ip, resultat="debloquee"), 200


# ---------- Télémétrie push : suivi de eve.json ----------

def envoyer_au_soc(ev):
    """Transforme un événement Suricata en alerte simple et l'envoie au SOC."""
    alerte = {
        "capteur": HOTE,
        "horodatage": ev.get("timestamp"),
        "ip_source": ev.get("src_ip"),
        "ip_dest": ev.get("dest_ip"),
        "port_dest": ev.get("dest_port"),
        "sid": ev["alert"].get("signature_id"),
        "signature": ev["alert"].get("signature"),
        "gravite": ev["alert"].get("severity"),
    }
    try:
        r = requests.post(f"{SOC_URL}/api/alertes", json=alerte, timeout=3,
                          headers={"Authorization": f"Bearer {TOKEN}"})
        print(f"[webhook] {alerte['signature']} de {alerte['ip_source']} -> SOC {r.status_code}",
              flush=True)
    except requests.RequestException as e:
        print(f"[webhook] SOC injoignable : {e}", flush=True)


def suivre_eve():
    """Lit eve.json comme « tail -f » : on part de la fin, on lit les nouvelles lignes."""
    while not os.path.exists(EVE_FILE):
        time.sleep(2)
    f = open(EVE_FILE, encoding="utf-8")
    f.seek(0, os.SEEK_END)
    inode = os.fstat(f.fileno()).st_ino
    while True:
        ligne = f.readline()
        if not ligne:
            time.sleep(0.3)
            # fichier remplacé (rotation des logs) -> on le rouvre
            if os.path.exists(EVE_FILE) and os.stat(EVE_FILE).st_ino != inode:
                f.close()
                f = open(EVE_FILE, encoding="utf-8")
                inode = os.fstat(f.fileno()).st_ino
            continue
        try:
            ev = json.loads(ligne)
        except json.JSONDecodeError:
            continue
        if ev.get("event_type") == "alert":
            envoyer_au_soc(ev)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("SENTINEL_TOKEN manquant dans .env")
    threading.Thread(target=suivre_eve, daemon=True).start()
    print(f"Agent démarré sur {HOTE}:{PORT}, SOC = {SOC_URL}", flush=True)
    app.run(host="0.0.0.0", port=PORT)
