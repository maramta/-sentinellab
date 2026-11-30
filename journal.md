# Journal de bord – Mini-projet Programmation Réseaux

## 2026-11-30 – Étape 1 : analyse des modules

**Travail réalisé**
- Lecture du descriptif des 5 modules et des 19 TP (texte collé dans la conversation).
- Création du dossier `D:\Projet_ProgReseaux` et du fichier `analyse.md` (tableau module / notions / labs / compétences + constats).

**Vérifications sur le PC (commandes PowerShell en lecture seule, résultats réels)**
- Windows 11 Famille 10.0.26200 ; CPU AMD Ryzen 5 7535HS (6 cœurs / 12 threads), virtualisation activée dans le firmware.
- RAM totale 7,3 Go (1,7 Go libre au moment du test).
- Disque C: 24,4 Go libres ; disque D: 113,9 Go libres.
- Installés : Git 2.51, Python 3.12.10 (commande `python`) et Python 3.14, VS Code.
- WSL 2 présent avec une seule distribution `docker-desktop` (arrêtée) ; la commande `docker` n'est pas reconnue.
- VMware Workstation : raccourci `D:\vmw\VMware Workstation Pro.lnk` présent mais l'exécutable ciblé n'existe plus → logiciel probablement désinstallé. VirtualBox non trouvé.
- ISO présentes sur D: : `kali-linux-2026.1-installer-amd64.iso`, `ubuntu-26.04-desktop-amd64.iso`.

**Problèmes / remarques**
- Les énoncés détaillés des TP n'ont pas été fournis (seulement les résumés).
- RAM de 7,3 Go : contrainte forte sur le nombre et la taille des VM.

**Tests** : aucun (étape d'analyse).

## 2026-11-30 (17h00) – Étapes 2 à 4 : questions, idées, étude

**Réponses de l'étudiant** : VMware imposé ; date limite aujourd'hui à 22h00 ; Python « un peu » ; dépôt GitHub obligatoire (compte tawelimaram44@gmail.com) ; accord donné pour télécharger les ISO nécessaires.

**Travail réalisé**
- VMware Workstation introuvable dans winget, et le dépôt public de VMware répond 404 : le téléchargement doit être fait par l'étudiant sur le portail Broadcom (compte obligatoire).
- `idees.md` : 4 idées. **Idée retenue : 1 – SentinelLab (mini-SOC d'auto-défense / SOAR).**
- Choix de Debian 13 netinst (environ 750 Mo) au lieu d'Ubuntu Server 24.04.5 (4,08 Go mesurés via l'en-tête `Content-Length`), à cause du délai et de la RAM.
- Lancement du téléchargement de `debian-13.8.0-amd64-netinst.iso` dans `D:\ISO`, avec vérification SHA256.
- Téléchargement terminé à 17h04 : `D:\ISO\debian-13.8.0-amd64-netinst.iso` (794 820 608 octets), **SHA256 OK** (3770c7a5…931e). La commande `sha256sum -c` a quand même renvoyé le code d'erreur 1, parce que le fichier de sommes contenait aussi la ligne de l'ISO « debian-mac », que je n'avais pas téléchargée. Ce n'est pas une erreur sur notre ISO. Correction pour la prochaine fois : filtrer avec `grep -v mac`.
- 17h10 : le dossier `Desktop\2eme\VMware Workstation` est une copie de fichiers (17.6.1) sans services, pilotes ni cartes réseau. Il ne permet pas de faire tourner une VM.
- 17h22 : l'étudiant a réinstallé VMware. Vérification réelle : VMware Workstation 17.6.1 enregistré ; services `VMAuthdService`, `VMnetDHCP` et `VMware NAT Service` démarrés ; pilotes `vmx86`, `vmnet*` et `vmci` en marche ; cartes VMnet1 (192.168.233.1/24) et **VMnet8 NAT (192.168.110.1/24)** actives.
- Plan d'adressage choisi sur VMnet8 : soc = 192.168.110.10, cible = .20, attaquant = .30, passerelle NAT VMware = .2.
- `etude.md` rédigé (problématique, besoins, architecture, VM, technologies, planning, risques).

## 2026-11-30 (17h25 – 17h40) – Étape 5 : écriture du code (validation de l'étude : « ok »)

**Travail réalisé**
- `cible/agent.py` (lecture de eve.json + webhook + API REST nftables), `cible/sentinel.nft`, `cible/sentinel.rules` (3 règles Suricata), service systemd.
- `soc/soar.py` (webhook, décision, appel REST, SQLite, collecte parallèle, dashboard), `soc/decision.py`, `playbook.yaml`, `inventory.yaml`, `templates/dashboard.html`.
- `attaquant/attaque.sh`, scripts `deploiement/01` à `05`, `tests/test_decision.py`, `.github/workflows/ci.yml`, modèle de PR, `.gitignore`, `.env.example`, `README.md`.

**Tests réels sur le PC Windows (pas encore sur les VM)**
- `pytest` : **9 tests réussis** (blocage selon la gravité, liste blanche, idempotence, IP invalide, CIDR, SOC protégé, inventaire).
- `py_compile` de `soar.py` et `agent.py` : OK.
- SOAR lancé en local (port 5055, base temporaire) :
  - alerte sans token → **401** ;
  - force brute (gravité 1) → décision `bloquer` 600 s, résultat `ECHEC (agent injoignable : ConnectTimeout)`. C'est le comportement attendu : les VM n'existent pas encore, et la gestion d'erreur par timeout fonctionne ;
  - IP 192.168.110.1 → `ignorer` (liste blanche) ;
  - Nikto (gravité 3) → `journaliser` ;
  - `/api/etat` renvoie les compteurs `{bloquer: 1, ignorer: 1, journaliser: 1}` ; le dashboard `/` répond 200 (8 387 octets).
- **Correction** : le délai détection → blocage était aussi calculé pour un blocage en échec. Il ne l'est plus que si le résultat commence par « OK ».

**Git** : dépôt local initialisé (identité locale maramta <tawelimaram44@gmail.com>), 2 commits (`docs:` puis `feat:`). Le token est dans `.env`, ignoré par Git (vérifié avec `git check-ignore`).

**Problème** : l'extension Chrome de Claude n'est pas connectée, donc impossible de créer le dépôt GitHub moi-même. L'étudiant doit le créer à la main.
- Clé SSH `~/.ssh/sentinellab_ed25519` générée sur l'hôte pour se connecter aux VM sans mot de passe.
