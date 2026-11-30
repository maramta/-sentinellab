# Étape 3 – Propositions de mini-projets

Contraintes prises en compte : PC avec 7,3 Go de RAM (donc 3 VM Debian légères au maximum, sans interface graphique), VMware Workstation, rendu **aujourd'hui à 22h00**, Python niveau débutant/intermédiaire, GitHub obligatoire, gestion de configuration réseau exclue comme sujet.

| # | Nom | Problème réel résolu | Modules / labs couverts | Rôle de chaque VM | Contenu du dashboard | Difficulté | Durée estimée |
|---|---|---|---|---|---|---|---|
| 1 | **SentinelLab – mini-SOC d'auto-défense (SOAR)** | Un serveur exposé subit des scans et des attaques par force brute SSH. Un humain réagit en minutes ou en heures, alors que l'attaque dure quelques secondes. → Détection et blocage automatiques de l'IP attaquante, avec une trace de chaque décision. | M1 complet (dépôt, issues, branches/PR, tags, `.gitignore`/`.env`, GitHub Actions) · M2 TP5/TP7 (client **et** serveur d'API REST, token, codes HTTP, idempotence, timeouts) · M4 TP14 (inventaire YAML, collecte en parallèle) · M5 TP17 (SOAR, webhook) et TP15 (pipeline CI). **M3 : seulement le concept** de télémétrie push/pull et d'interfaces northbound/southbound, sans YANG/NETCONF (s'intègre mal, pas de Cisco possible avec 7 Go). | **cible** : Debian + Nginx + SSH + IDS Suricata + agent pare-feu (API REST → nftables). **soc** : moteur SOAR (reçoit les alertes, décide, ordonne le blocage) + dashboard. **attaquant** : nmap et hydra pour simuler les attaques. | Alertes en temps réel, IP bloquées (avec compte à rebours de déblocage), chronologie détection → décision → réponse, état des VM, compteurs (alertes, blocages, faux positifs évités grâce à la liste blanche). | Moyenne | 4 h |
| 2 | **ZeroGate – accès Zero Trust avec WireGuard** | Des employés en télétravail ont accès à tout le réseau avec un VPN classique. → Chaque pair ne voit que les serveurs autorisés (moindre privilège), avec ajout et retrait des pairs par API. | M5 TP16 · M2 (API REST) · M4 (inventaire) · M1. M3 absent. M5 SOAR absent. | **gateway** : WireGuard + API de provisioning. **serveur-rh** et **serveur-dev** : ressources protégées. | Pairs connectés, dernier handshake, trafic par pair, matrice d'accès autorisé/refusé. | Élevée (clés, routage, politiques) | 6 h et plus, **risqué pour ce soir** |
| 3 | **PulseNet – télémétrie et disponibilité des services** | Savoir avant les utilisateurs qu'un service (web, DNS, SSH) est tombé ou lent. | M3 (télémétrie push vs pull) · M2 · M4 (inventaire, parallèle) · M1. M5 faible. | **sonde** : collecte et pousse les mesures. **services** : web, DNS. **supervision** : stockage + dashboard. | Disponibilité, latence, historique, alertes. | Faible à moyenne | 3 h |
| 4 | **AuditBot – conformité sécurité continue** | Vérifier que les serveurs respectent une politique de sécurité (SSH root interdit, ports d'administration non exposés…) et produire un rapport. | M5 TP19 · M4 (SSH, parsing) · M1. M2 et M3 faibles. | **auditeur** : scanner Python. **serveur-1** et **serveur-2** : cibles volontairement mal sécurisées. | Score de conformité par serveur, règles OK/KO, historique. | Moyenne | 4 h |

## Points d'honnêteté

- **Idée 3** : la plus proche du projet de ton ami (collecte périodique + dashboard) et l'équivalent d'outils existants comme Zabbix. Elle est donc peu originale.
- **Idée 4** : elle lit la configuration des serveurs, ce qui est proche du sujet exclu.
- **Idée 2** : la plus risquée avec le délai de 22h00.

## Recommandation : idée 1 (SentinelLab)

1. **Problème réel et concret** : les attaques par force brute SSH sur les serveurs exposés à Internet sont permanentes.
2. **Démonstration très visuelle** : à l'oral, on lance une attaque depuis la VM attaquant et le jury voit en direct sur le dashboard l'alerte, la décision puis le blocage. Ensuite, l'attaquant ne peut plus joindre le serveur.
3. **Meilleure couverture des modules** : tous sauf la partie Cisco du module 3. Je le signale au lieu de forcer le lien.
4. **Différente du projet de l'ami** : réaction à des événements (webhook) au lieu d'un cron toutes les 5 minutes, et on ne modifie pas la configuration réseau, on se défend contre une attaque.
5. **Réalisable ce soir** : 3 VM Debian identiques (une seule installation, puis 2 clones VMware).
