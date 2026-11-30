# SentinelLab – Mini-SOC d'auto-défense réseau

**Projet de Programmation Réseaux**
Institut Supérieur des Études Technologiques (ISET) – Réseaux et Systèmes Informatiques

- **Étudiant :** _(à compléter)_
- **Encadrant :** _(à compléter)_
- **Année universitaire :** 2026 – 2027
- **Dépôt GitHub :** https://github.com/maramta/-sentinellab

---

## Sommaire

1. Introduction
2. Analyse des modules
3. Étude et conception
4. Réalisation
5. Tests et résultats
6. Problèmes rencontrés et solutions
7. Conclusion et perspectives
8. Annexes

---

## 1. Introduction

### 1.1 Contexte

Le module de Programmation Réseaux couvre cinq grands thèmes : le versioning avec Git et GitHub (module 1), les API REST pour piloter des équipements (module 2), la modélisation YANG et l'approche SDN (module 3), l'approche NetDevOps et l'orchestration (module 4), et enfin la sécurité automatisée ou NetSecDevOps (module 5).

L'objectif de ce travail est de **réunir ces modules dans un seul mini-projet concret, visuel et fonctionnel**, tournant entièrement sur des machines virtuelles, plutôt que de les traiter séparément.

### 1.2 Problématique

Un serveur exposé sur un réseau subit en permanence des **scans de ports** et des **tentatives de force brute SSH**. Lorsqu'un administrateur réagit à la main, trois problèmes apparaissent :

- **la lenteur** : voir l'alerte, l'analyser, se connecter et écrire la règle de pare-feu prend des minutes, alors que l'attaque dure quelques secondes ;
- **l'oubli** : une adresse bloquée à la main reste souvent bloquée indéfiniment ;
- **l'absence de traces** : on ne sait plus qui a été bloqué, quand, ni pourquoi.

> **Question centrale :** comment détecter automatiquement une attaque réseau et y répondre en quelques secondes, de façon contrôlée et traçable ?

### 1.3 Objectifs

1. Détecter un scan de ports et une force brute SSH avec un IDS.
2. Transmettre chaque alerte en temps réel à un moteur de décision central.
3. Décider automatiquement de la réponse selon un playbook lisible.
4. Appliquer le blocage via une API REST, avec déblocage automatique.
5. Afficher le tout sur un dashboard en temps réel.
6. Conduire le projet comme une équipe DevOps (Git, issues, PR, CI).

> _**Capture à insérer (figure 1) :** page d'accueil du dashboard SentinelLab (`captures/03_dashboard_repos.png`)._

---

## 2. Analyse des modules

Le détail figure dans `analyse.md`. En résumé, chaque module apporte une brique au projet :

| Module | Apport concret au projet |
|---|---|
| 1 – Git & GitHub | Conduite du projet : dépôt, commits, branches, Pull Requests, tags, secrets hors dépôt, pipeline CI. |
| 2 – API REST & embarqué | Client **et** serveur d'API REST (token, codes HTTP, idempotence, timeouts), échanges JSON. |
| 3 – YANG & SDN | Concepts repris : télémétrie *push* vs *pull*, architecture à contrôleur central, interfaces *northbound* / *southbound*. |
| 4 – NetDevOps | Inventaire YAML (source de vérité), collecte en parallèle sur plusieurs hôtes. |
| 5 – NetSecDevOps | Cœur du projet : SOAR (détection → décision → réponse), webhook, Firewall-as-Code, moindre privilège, rapport automatique. |

**Choix honnête sur le module 3 :** ses TP reposent sur du matériel Cisco et Arista (NETCONF, RESTCONF, eAPI) impossible à faire tourner avec 7,3 Go de RAM. Le projet en reprend donc les **concepts** (télémétrie et interfaces nord/sud) sans forcer l'usage de YANG/NETCONF.

---

## 3. Étude et conception

Le détail figure dans `etude.md`.

### 3.1 Principe de fonctionnement

1. La VM **attaquant** lance un scan ou une force brute SSH.
2. Sur la VM **cible**, l'IDS **Suricata** détecte l'attaque et écrit une alerte.
3. L'**agent** de la cible envoie l'alerte au **SOC** par webhook (télémétrie *push*).
4. Le moteur **SOAR** applique son **playbook** (gravité, liste blanche).
5. Le SOAR appelle l'**API REST** de l'agent, qui bloque l'adresse avec **nftables**.
6. Le déblocage est **automatique** après une durée fixée (timeout nftables).
7. Le SOC interroge en parallèle l'état des machines (télémétrie *pull*) et affiche le **dashboard**.

> _**Capture à insérer (figure 2) :** schéma d'architecture (voir `etude.md`, section 5)._

### 3.2 Machines virtuelles

| VM | IP | OS | RAM | Rôle |
|---|---|---|---|---|
| soc | 192.168.110.10 | Debian 13 (sans interface) | 1 Go | SOAR, dashboard, base SQLite, inventaire |
| cible | 192.168.110.20 | Debian 13 (sans interface) | 1 Go | Nginx, SSH, Suricata, pare-feu nftables, agent |
| attaquant | 192.168.110.30 | Debian 13 (sans interface) | 512 Mo | nmap, hydra |

Réseau NAT VMware **VMnet8** : `192.168.110.0/24` (passerelle `.2`).

### 3.3 Technologies retenues (justification résumée)

| Besoin | Choix | Pourquoi |
|---|---|---|
| Virtualisation | VMware Workstation 17 | Demandé ; clones et snapshots faciles. |
| OS des VM | Debian 13 netinst | ISO légère (~750 Mo), faible consommation de RAM. |
| Détection | Suricata | IDS open source de référence, sortie JSON exploitable en Python. |
| Pare-feu | nftables (set avec timeout) | Natif Debian ; déblocage automatique intégré. |
| API & SOAR | Python 3 + Flask | Vu en cours ; API REST en quelques lignes. |
| Configuration | YAML (playbook, inventaire) | Lisible ; modifiable sans toucher au code. |
| Stockage | SQLite | Un seul fichier, inclus dans Python. |
| Dashboard | HTML + JavaScript | Simple, sans framework lourd. |
| Parallélisme | ThreadPoolExecutor | Même idée que Nornir, sans dépendance. |
| CI | GitHub Actions | Obligatoire (module 1 + TP15). |

---

## 4. Réalisation

### 4.1 Mise en place des machines

Une seule VM Debian a été installée, puis **clonée deux fois** (clones complets VMware) pour créer `cible` et `attaquant`. Chaque clone reçoit ensuite son nom et son IP fixe via le script `02_reseau.sh`, qui régénère aussi le `machine-id` et les clés d'hôte SSH (un clone hérite sinon de l'identité de l'original).

Les scripts de déploiement (`deploiement/01` à `05`) installent les paquets et les services :
- `01_base.sh` : paquets communs (Python, Flask, nftables, open-vm-tools) ;
- `03_cible.sh` : Suricata, Nginx, agent (service systemd) ;
- `04_soc.sh` : SOAR et dashboard (service systemd, tournant sous l'utilisateur `soc`, pas en root) ;
- `05_attaquant.sh` : nmap et hydra.

### 4.2 L'agent de la cible (`cible/agent.py`)

Il remplit deux rôles :
- **Télémétrie push** : il suit le fichier `eve.json` de Suricata (à la manière de `tail -f`) et envoie chaque alerte au SOC par webhook HTTP authentifié par token.
- **API REST** (interface *southbound*) : elle permet au SOC de bloquer ou débloquer une adresse dans nftables.

| Méthode | Chemin | Effet |
|---|---|---|
| GET | `/api/sante` | état de Suricata et du pare-feu |
| GET | `/api/blocages` | adresses bloquées et temps restant |
| PUT | `/api/blocages/<ip>` | bloquer (idempotent) |
| DELETE | `/api/blocages/<ip>` | débloquer |

Deux sécurités notables : l'API refuse toute requête sans token (401) et refuse de bloquer l'adresse du SOC (403).

### 4.3 Le moteur SOAR (`soc/soar.py` et `soc/decision.py`)

- Il reçoit les alertes (webhook `POST /api/alertes`).
- La décision est isolée dans `decision.py` (fonction pure, donc testable) : elle applique le **playbook** (`playbook.yaml`) selon la gravité et la **liste blanche**.
- Si la décision est « bloquer », il appelle l'API REST de l'agent.
- Chaque décision est enregistrée dans **SQLite** (traçabilité).
- Un fil de fond interroge toutes les 5 secondes l'état des machines de l'**inventaire** (`inventory.yaml`), **en parallèle** (`ThreadPoolExecutor`).

### 4.4 Le dashboard (`soc/templates/dashboard.html`)

Interface *northbound* : page web qui interroge `/api/etat` toutes les 2 secondes et affiche les indicateurs (alertes, adresses bloquées, faux positifs évités, délai moyen de blocage), l'état des trois machines, les alertes par type et la chronologie des décisions. Un bouton permet le déblocage manuel (avec token).

> _**Capture à insérer (figure 3) :** dashboard pendant une attaque, l'attaquant apparaît bloqué (`captures/04_dashboard_blocage.png`)._

### 4.5 Conduite DevOps (module 1)

- Dépôt Git avec commits atomiques et messages en *Conventional Commits* (`feat:`, `fix:`, `docs:`, `style:`).
- Secrets (le token) dans `.env`, exclu par `.gitignore` ; un modèle `.env.example` est fourni.
- Pipeline **GitHub Actions** (`.github/workflows/ci.yml`) : à chaque push, il exécute flake8 (style), la validation des YAML, la vérification de la syntaxe nftables et les tests pytest.

> _**Capture à insérer (figure 4) :** onglet Actions de GitHub, pipeline au vert (`captures/05_github_actions.png`)._

---

## 5. Tests et résultats

Le détail figure dans `tests.md`. Les tests ont été exécutés réellement sur les trois VM.

| Catégorie | Résultat mesuré |
|---|---|
| Tests unitaires du SOAR (pytest, CI) | 9 réussis |
| Blocage automatique d'une force brute SSH | adresse bloquée, **délai 326 ms** |
| Blocage automatique d'un scan de ports | adresse bloquée, **délai 133 ms** |
| Scanner web (gravité faible) | journalisé seulement, pas de blocage |
| Liste blanche (anti-faux positif) | le SOC et l'hôte ne sont jamais bloqués |
| API REST (401 / 400 / 403 / 404) | tous les codes corrects |
| Déblocage manuel et automatique | fonctionnels |
| Pipeline CI GitHub Actions | au vert |

**Lecture importante :** le délai mesuré entre la détection par Suricata et l'application du blocage est de l'ordre de **0,1 à 0,3 seconde**, à comparer aux minutes d'une réaction humaine. C'est le résultat central du projet.

---

## 6. Problèmes rencontrés et solutions

Conformément à la méthode de travail, seuls des faits réels sont rapportés (détail dans `journal.md`).

| # | Problème | Cause | Solution |
|---|---|---|---|
| 1 | `apt update` bloqué sur le CD-ROM | Aucun miroir réseau choisi à l'installation | Ajout des dépôts `deb.debian.org` |
| 2 | Perte du DNS après redémarrage | `dhcpcd` réécrit `/etc/resolv.conf` | Utilisation de `/etc/resolv.conf.head` |
| 3 | Fausses alertes SSH | Le SOC testait le port 22 de l'attaquant | Surveillance par ping ICMP |
| 4 | Désynchronisation SOC / agent | Le SOC se fiait à sa mémoire | Réémission idempotente du blocage ; l'agent fait foi |
| 5 | Fil de surveillance planté | `import subprocess` oublié | Import ajouté |
| 6 | Pipeline CI en échec | Erreur d'indentation flake8 | Correction du style |

> _**Capture à insérer (figure 5) :** l'erreur APT sur le CD-ROM (`captures/01_erreur_apt_cdrom.png`)._

---

## 7. Conclusion et perspectives

SentinelLab démontre, sur trois machines virtuelles légères, une chaîne complète **détection → décision → réponse** : une attaque réseau est bloquée automatiquement en une fraction de seconde, de façon tracée et sans bloquer les administrateurs. Le projet réunit les cinq modules du cours autour d'un problème de sécurité concret, et il est conduit avec les bonnes pratiques DevOps (Git, CI, secrets hors dépôt).

**Limites assumées :** le serveur Flask est un serveur de développement ; les règles Suricata sont volontairement simples ; le pare-feu protège la cible et non tout le réseau ; le module 3 n'est repris qu'au niveau des concepts.

**Perspectives :** ajouter d'autres types d'attaques, partager la liste noire entre plusieurs cibles, remplacer l'interrogation du dashboard par du temps réel (WebSocket), et passer à un serveur WSGI de production.

---

## 8. Annexes

- `analyse.md` – analyse détaillée des modules
- `etude.md` – étude et conception (architecture, besoins, risques)
- `journal.md` – journal de bord (daté)
- `tests.md` – tableau des tests réels
- `README.md` – prise en main du projet
- Dépôt : https://github.com/maramta/-sentinellab
