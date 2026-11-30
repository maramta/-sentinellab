# Étape 6 – Tests réels de SentinelLab

Tests exécutés le 2026-11-30 sur les 3 VM (soc .10, cible .20, attaquant .30), réseau NAT VMnet8.
Les délais « détection → blocage » sont lus dans la base SQLite du SOC (champ `delai_ms`).

| # | Test | Procédure | Résultat attendu | Résultat obtenu | Statut |
|---|---|---|---|---|---|
| T1 | Tests unitaires du SOAR | `pytest` sur l'hôte et dans la CI GitHub Actions | 9 tests réussis | 9 passed in 0.50s | ✅ |
| T2 | API agent sans token | `curl http://192.168.110.20:8080/api/sante` | refus 401 | `{"erreur":"token absent ou invalide"}` [401] | ✅ |
| T3 | API agent avec token | même URL + `Authorization: Bearer <token>` | 200 + état | `{"hote":"cible","suricata":"active","pare_feu":true,...}` [200] | ✅ |
| T4 | Détection force brute SSH | `attaque.sh ssh` depuis .30 | alerte Suricata sid 9000002 | alerte dans fast.log, src 192.168.110.30 | ✅ |
| T5 | **Blocage automatique SSH** | idem, puis `attaque.sh test` | cible injoignable, blocage ≤ 10 s | ports 22 et 80 BLOQUÉS ; **délai 326 ms** | ✅ |
| T6 | Détection + blocage scan de ports | `attaque.sh scan` depuis .30 | alerte sid 9000001, blocage 5 min | bloquée, **délai 133 ms**, ports BLOQUÉS | ✅ |
| T7 | Scanner web Nikto (gravité faible) | `attaque.sh web` depuis .30 | journalisé seulement, PAS de blocage | action `journaliser`, cible JOIGNABLE | ✅ |
| T8 | Liste blanche (anti-faux positif) | alerte simulée avec ip_source = 192.168.110.1 | action `ignorer` | `ignorer – IP en liste blanche` | ✅ |
| T9 | Protection du SOC | `PUT /api/blocages/192.168.110.10` sur l'agent | refus 403 | `{"erreur":"refus : c'est l'adresse du SOC"}` [403] | ✅ |
| T10 | Idempotence du blocage | 2 PUT de suite sur la même IP | pas de doublon, 200 la 2ᵉ fois | 201 puis 200 `deja_bloquee` | ✅ |
| T11 | IP invalide | `PUT /api/blocages/999.1.1.1` | refus 400 | `{"erreur":"adresse IP invalide"}` [400] | ✅ |
| T12 | Déblocage manuel (REST) | `DELETE /api/blocages/<ip>` | 200 puis 404 si déjà absente | `debloquee` [200] puis [404] | ✅ |
| T13 | Déblocage automatique (timeout) | nftables `set` avec `timeout` | l'IP disparaît à l'expiration | `elements = { ... timeout 10m expires 8m39s }` qui décompte | ✅ |
| T14 | Télémétrie pull (santé) | `GET /api/etat` du SOC | 3 machines en ligne, Suricata actif | soc/cible/attaquant en ligne, latences 9–66 ms | ✅ |
| T15 | Collecte en parallèle | surveillance des 3 VM en même temps | mise à jour toutes les 5 s | `ThreadPoolExecutor`, dashboard rafraîchi | ✅ |
| T16 | Dashboard | ouverture de `http://192.168.110.10:5000` | page 200, données en direct | 200, KPI + chronologie + blocages | ✅ |
| T17 | Résistance à la désynchronisation | déblocage hors bande puis nouvelle attaque | le blocage se rétablit | PUT idempotent réémis, cible rebloquée | ✅ |
| T18 | Pipeline CI GitHub Actions | push sur `main` | flake8 + YAML + nft + pytest au vert | voir l'onglet Actions du dépôt | ⏳ à vérifier dans l'onglet Actions |

## Anomalies rencontrées et corrigées (détail dans journal.md)

1. **APT bloqué sur le CD-ROM** : aucun miroir réseau choisi à l'installation. Corrigé en ajoutant les dépôts `deb.debian.org`.
2. **DNS perdu après redémarrage** : `dhcpcd` réécrivait `/etc/resolv.conf`. Corrigé avec `/etc/resolv.conf.head`.
3. **Fausses alertes SSH générées par le SOC** : la surveillance testait le port 22 de l'attaquant. Remplacé par un ping ICMP.
4. **Désynchronisation SOC / agent** : le SOC se fiait à sa mémoire. Corrigé : l'ordre de blocage est réémis (PUT idempotent), l'agent fait foi.
5. **`import subprocess` oublié** dans `soar.py` : le fil de surveillance plantait. Corrigé.

## À compléter par l'étudiant
- T18 : ouvrir l'onglet **Actions** du dépôt GitHub et vérifier que le workflow est au vert (capture).
- Captures du dashboard (voir le rapport pour les emplacements).
