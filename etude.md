# Étape 4 – Étude et conception : SentinelLab

> Mini-SOC d'auto-défense : détection d'attaques réseau et réponse automatique (SOAR) sur machines virtuelles.

## 1. Problématique

Un serveur exposé sur un réseau reçoit en permanence des **scans de ports** et des tentatives de **force brute SSH**. Bloquer l'attaquant à la main pose trois problèmes :
- **la lenteur** : l'administrateur doit voir l'alerte, analyser, se connecter et écrire la règle de pare-feu, ce qui prend des minutes ou des heures alors que l'attaque dure quelques secondes ;
- **l'oubli** : une IP bloquée à la main reste souvent bloquée pour toujours ;
- **l'absence de traces** : on ne sait plus qui a été bloqué, quand ni pourquoi.

**Question centrale** : comment détecter automatiquement une attaque réseau et y répondre en quelques secondes, de façon contrôlée (sans bloquer un administrateur légitime) et traçable ?

## 2. Objectifs

1. Détecter un scan de ports et une force brute SSH avec un IDS (Suricata).
2. Transmettre chaque alerte en temps réel (webhook, télémétrie *push*) à un moteur de décision central.
3. Décider automatiquement selon un **playbook** lisible (YAML) : bloquer, ignorer (liste blanche) ou seulement journaliser.
4. Appliquer le blocage via une **API REST** sur le pare-feu nftables de la cible, avec **déblocage automatique** après une durée donnée.
5. Afficher le tout sur un **dashboard web** en temps réel.
6. Gérer le projet comme une équipe DevOps : GitHub, issues, branches, PR, tags et pipeline CI.

## 3. Solutions existantes

| Solution | Principe | Pourquoi ne pas simplement l'utiliser |
|---|---|---|
| **Fail2ban** | Lit les logs (ex. `auth.log`) et bloque via iptables/nftables | Local à une machine, ne voit pas les scans réseau, pas de décision centrale ni de dashboard |
| **CrowdSec** | Détection par logs et partage communautaire des IP malveillantes | Complet mais boîte noire pour un projet pédagogique, demande un compte en ligne pour la console |
| **Wazuh** (SIEM + réponse active) | Agents, corrélation, réponses actives | Trop lourd : le serveur Wazuh demande au moins 4 à 8 Go de RAM, impossible sur ce PC |
| **Suricata + OPNsense + SOAR commercial** (TP17) | Chaîne professionnelle | OPNsense ajoute une VM lourde (au moins 2 Go), et un SOAR commercial est payant |

**Position du projet** : reproduire **en petit et de façon lisible** la chaîne détection → décision → réponse de ces outils, avec du code que l'étudiant comprend et peut défendre.

## 4. Besoins

### Besoins fonctionnels
| ID | Besoin |
|---|---|
| BF1 | Détecter un scan de ports TCP vers la cible |
| BF2 | Détecter une force brute SSH (nombreuses connexions sur le port 22 en peu de temps) |
| BF3 | Envoyer chaque alerte au SOC par webhook HTTP authentifié par token |
| BF4 | Décider de l'action selon le playbook (gravité, liste blanche) |
| BF5 | Bloquer l'IP sur la cible via l'API REST (`PUT /api/blocks/<ip>`) |
| BF6 | Débloquer automatiquement après X minutes, ou manuellement depuis le dashboard |
| BF7 | Afficher sur le dashboard : alertes, IP bloquées, chronologie des décisions, état des VM |
| BF8 | Surveiller l'état des VM en parallèle à partir d'un inventaire YAML |

### Besoins non fonctionnels
| ID | Besoin |
|---|---|
| BNF1 | **Rapidité** : moins de 10 secondes entre l'attaque et le blocage |
| BNF2 | **Sécurité** : API protégée par token, secrets dans `.env` (jamais dans Git), liste blanche pour éviter de bloquer l'admin |
| BNF3 | **Idempotence** : bloquer deux fois la même IP ne crée pas de doublon |
| BNF4 | **Légèreté** : les 3 VM tiennent dans environ 2,5 Go de RAM |
| BNF5 | **Lisibilité** : code Python simple, commenté en français |
| BNF6 | **Traçabilité** : chaque décision est enregistrée (SQLite) et le code est versionné (GitHub) |

## 5. Architecture

```
                     PC Windows (hôte) : navigateur -> dashboard http://<soc>:5000
                                   |
   ============================ VMnet8 (NAT VMware) ===============================
        |                                   |                                   |
 +--------------+   1) attaque       +-------------------------+          +-----------------------+
 |  attaquant   | -----------------> |          cible          |          |          soc          |
 |  .30         |  nmap / hydra      |  .20                    |          |  .10                  |
 |  nmap, hydra |                    |  Nginx + SSH (victimes) |  2) alerte (webhook POST, push)    |
 +--------------+                    |  Suricata (IDS) --------+--------> |  SOAR (Flask)         |
        ^                            |     -> eve.json         |          |   - playbook.yaml     |
        |   5) paquets rejetés       |  agent.py (API REST)    | <--------+   - décision          |
        +----------------------------|   -> nftables (set      | 3) PUT   |   - SQLite (traces)   |
                                     |      noire + timeout)   |  /api/blocks/<ip>  - dashboard   |
                                     +-------------------------+          |  4) GET /api/health   |
                                                                          |     (pull, parallèle) |
                                                                          +-----------------------+
```

**Déroulement** :
1. L'attaquant lance un scan ou une force brute.
2. Suricata détecte l'attaque et écrit l'alerte dans `eve.json`. L'agent lit ce fichier et **pousse** l'alerte au SOC (webhook).
3. Le SOAR applique le playbook. Si la décision est « bloquer », il appelle l'API REST de l'agent.
4. Le SOC **interroge** (pull) régulièrement l'état de chaque VM de l'inventaire, en parallèle.
5. nftables rejette désormais les paquets de l'attaquant, puis le timeout le débloque automatiquement.

**Lien avec le module 3** : l'interface *southbound* (SOC → équipements) correspond à l'API de l'agent, et l'interface *northbound* (SOC → humain/applications) au dashboard et à l'API `/api/state`. On y retrouve aussi la télémétrie push (alertes) et pull (état).

## 6. Machines virtuelles

| VM | Rôle | OS | RAM | Disque | IP (réseau NAT VMnet8) |
|---|---|---|---|---|---|
| **soc** | SOAR, dashboard, base SQLite, inventaire | Debian 13 sans interface graphique | 768 Mo | 10 Go | `192.168.110.10` |
| **cible** | Serveur protégé : Nginx, SSH, Suricata, agent pare-feu | Debian 13 sans interface graphique | 1 Go (Suricata) | 10 Go | `192.168.110.20` |
| **attaquant** | Simulation d'attaques : nmap, hydra | Debian 13 sans interface graphique | 512 Mo | 10 Go | `192.168.110.30` |

Le réseau NAT VMnet8 relevé sur le PC est `192.168.110.0/24` (hôte Windows = .1, passerelle NAT VMware = .2). **Total : environ 2,3 Go de RAM**, ce qui laisse environ 5 Go à Windows.

**Méthode** : une seule installation de Debian, puis 2 **clones complets** VMware (on change seulement le nom d'hôte et l'IP). On gagne ainsi environ 30 minutes.

## 7. Technologies et justification

| Besoin | Choix | Pourquoi | Alternative écartée | Limite |
|---|---|---|---|---|
| Virtualisation | VMware Workstation Pro | Demandé, gratuit pour un usage personnel, clones et snapshots faciles | VirtualBox | Nécessite un compte Broadcom |
| OS des VM | Debian 13 netinst | ISO de 750 Mo, environ 150 Mo de RAM au repos, paquets Python/Flask/Suricata disponibles avec `apt` | Ubuntu Server (ISO de 4 Go, plus gourmand) | Installation en mode texte |
| Détection | Suricata (IDS) | IDS open source de référence, utilisé dans TP17 ; sortie JSON `eve.json` facile à lire en Python | Snort ; lecture simple de `auth.log` (ne voit pas les scans) | Environ 300 à 500 Mo de RAM ; règles écrites par nous (pas de règles commerciales) |
| Pare-feu | nftables + *set* avec timeout | Pare-feu natif de Debian ; le *set* avec `timeout` débloque tout seul | OPNsense (VM de plus de 2 Go en plus) | Protège la cible seulement, pas tout le réseau |
| API de l'agent et SOAR | Python 3 + Flask + requests | Python vu en cours (TP5), Flask = API REST en quelques lignes, installé par `apt` (pas de pip) | FastAPI (plus de notions à apprendre) | Serveur de développement Flask, suffisant en labo |
| Configuration | YAML (playbook, inventaire) | Lisible, source de vérité du module 4 | JSON (moins lisible), Python en dur | — |
| Stockage | SQLite | Un seul fichier, déjà inclus dans Python | MySQL (serveur en plus) | Pas fait pour beaucoup d'écritures simultanées |
| Dashboard | HTML + JavaScript (`fetch` toutes les 2 s) | Simple, sans framework | React (trop long pour ce soir) | Rafraîchissement par interrogation, pas en push |
| Collecte en parallèle | `ThreadPoolExecutor` | Même idée que Nornir (TP14), sans dépendance de plus | Nornir (installation pip, surdimensionné pour 3 VM) | — |
| Versioning / CI | Git + GitHub + GitHub Actions (flake8 + pytest) | Obligatoire, module 1 + TP15 | GitLab CI | Les tests CI vérifient la logique de décision, pas les VM |

## 8. Planning (aujourd'hui, 2026-11-30)

| Créneau | Tâche |
|---|---|
| 17h00 – 17h30 | Étapes 1 à 4 (analyse, choix, étude) ; installation de VMware ; téléchargement de Debian |
| 17h30 – 18h30 | Installation de Debian, 2 clones, IP fixes, SSH (en parallèle : écriture du code) |
| 18h30 – 19h45 | Partie A : cible (Suricata, nftables, agent) · Partie B : SOC (SOAR, dashboard) · Partie C : attaquant |
| 19h45 – 20h15 | Tests réels + dépôt GitHub + CI + tag v1.0 |
| 20h15 – 21h30 | Rapport avec captures |
| 21h30 – 22h00 | Plan de soutenance, scénario de démo, questions du jury |

## 9. Risques

| Risque | Probabilité | Impact | Parade |
|---|---|---|---|
| Retard dans le téléchargement ou l'installation de VMware | Moyenne | Élevé | Le code est écrit en parallèle ; en dernier recours, le SOC tourne sous Windows |
| Manque de RAM (7,3 Go) | Moyenne | Élevé | VM sans interface graphique, RAM réduite, fermer Chrome/VS Code pendant la démo |
| Suricata ne détecte pas l'attaque (règle trop stricte) | Moyenne | Moyen | Règles locales simples avec seuils bas, testées une par une |
| Bloquer l'administrateur (faux positif) | Faible | Élevé | Liste blanche (IP de l'hôte et du SOC) dans le playbook |
| Délai de 22h00 dépassé | Moyenne | Élevé | Priorité au cœur (détection → blocage → dashboard) ; les extras (CI, déblocage manuel) viennent après |

