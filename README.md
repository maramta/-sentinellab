# 🛡️ SentinelLab – mini-SOC d'auto-défense

Mini-projet du module **Programmation Réseaux** (ISET, Réseaux et Systèmes Informatiques).

Le projet détecte automatiquement une attaque réseau (scan de ports, force brute SSH) et y répond en quelques secondes : l'IP de l'attaquant est bloquée par **API REST** sur le pare-feu de la cible, puis débloquée automatiquement. Tout s'affiche sur un **dashboard** en temps réel.

```
attaquant (.30) --attaque--> cible (.20) : Suricata détecte -> agent --webhook--> soc (.10) : SOAR décide
                                 ^                                                  |
                                 +------ PUT /api/blocages/<ip> (nftables) ---------+
```

## Machines (VMware, réseau NAT VMnet8 192.168.110.0/24)

| VM | IP | Rôle |
|---|---|---|
| soc | 192.168.110.10 | SOAR (Flask) + dashboard + SQLite + inventaire |
| cible | 192.168.110.20 | Nginx, SSH, IDS Suricata, pare-feu nftables, agent (API REST) |
| attaquant | 192.168.110.30 | nmap, hydra (scénarios de démonstration) |

## Arborescence

```
cible/        agent.py (webhook + API pare-feu), sentinel.nft, sentinel.rules (Suricata), service systemd
soc/          soar.py (SOAR + dashboard), decision.py (playbook), playbook.yaml, inventory.yaml, templates/
attaquant/    attaque.sh (scan | ssh | web | test)
deploiement/  scripts d'installation 01 à 05
tests/        tests pytest (lancés par GitHub Actions)
```

## Installation (résumé)

1. Sur la VM de base : `sudo bash deploiement/01_base.sh`, puis 2 clones VMware.
2. Sur chaque VM : `sudo bash deploiement/02_reseau.sh <nom> <ip>`.
3. `git clone` du dépôt, puis copie de `.env.example` en `.env` avec le même token sur soc et cible.
4. cible : `sudo bash deploiement/03_cible.sh` · soc : `sudo bash deploiement/04_soc.sh` · attaquant : `sudo bash deploiement/05_attaquant.sh`.
5. Dashboard : http://192.168.110.10:5000

## Démonstration

```bash
# sur la VM attaquant
bash attaquant/attaque.sh test   # la cible répond
bash attaquant/attaque.sh ssh    # force brute -> bloquée en quelques secondes
bash attaquant/attaque.sh test   # la cible ne répond plus
```

## API REST de l'agent (token « Authorization: Bearer … »)

| Méthode | Chemin | Effet | Codes |
|---|---|---|---|
| GET | `/api/sante` | état de Suricata et du pare-feu | 200, 401 |
| GET | `/api/blocages` | IP bloquées et temps restant | 200, 401 |
| PUT | `/api/blocages/<ip>` | bloquer (idempotent), body `{"duree": 300}` | 201 créé, 200 déjà bloquée, 400, 403 (SOC), 401 |
| DELETE | `/api/blocages/<ip>` | débloquer | 200, 404, 401 |

Documents du projet : `analyse.md`, `idees.md`, `etude.md`, `journal.md`, `tests.md`, `rapport/`.
