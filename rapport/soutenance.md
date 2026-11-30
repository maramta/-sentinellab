# Soutenance SentinelLab – plan, démo et questions du jury

## 1. Plan de présentation (10 à 12 minutes)

| # | Partie | Durée | Contenu |
|---|---|---|---|
| 1 | Introduction | 1 min | Le problème : réagir à une attaque réseau en quelques secondes, pas en heures. |
| 2 | Objectifs | 1 min | Détecter, décider, bloquer automatiquement, tracer, afficher. |
| 3 | Lien avec les modules | 1 min | Git/CI (M1), API REST (M2), concepts SDN (M3), inventaire et parallèle (M4), SOAR (M5). |
| 4 | Architecture | 2 min | Les 3 VM, le schéma, la chaîne détection → décision → réponse. |
| 5 | Technologies | 1 min | Suricata, nftables, Flask, YAML, SQLite, GitHub Actions. |
| 6 | **Démonstration** | 3 min | Dashboard au repos → attaque → blocage en direct → déblocage automatique. |
| 7 | Tests et résultats | 1 min | Délai de blocage ~0,1 à 0,3 s, 17 tests, CI verte. |
| 8 | Problèmes et solutions | 1 min | Les pannes réelles rencontrées et corrigées. |
| 9 | Conclusion | 1 min | Bilan, limites assumées, perspectives. |

## 2. Scénario de démonstration (pas à pas)

**Préparation (avant le jury)**
- Démarrer les 3 VM.
- Ouvrir le dashboard dans le navigateur : `http://192.168.110.10:5000`.
- Vérifier l'état propre (3 machines en vert, 0 blocage).

**Déroulé**
1. **Montrer le dashboard au repos** : « Les 3 machines sont en ligne, aucune adresse bloquée. »
2. **Montrer qu'on peut joindre la cible** depuis l'attaquant :
   ```bash
   bash attaquant/attaque.sh test      # Port 80 et 22 : JOIGNABLE
   ```
3. **Lancer l'attaque** (force brute SSH) :
   ```bash
   bash attaquant/attaque.sh ssh
   ```
4. **Regarder le dashboard** : en quelques secondes, l'attaquant `192.168.110.30` apparaît en rouge dans « Liste noire », et une ligne « bloquer » s'ajoute à la chronologie avec le délai en millisecondes.
5. **Montrer que la cible ne répond plus** :
   ```bash
   bash attaquant/attaque.sh test      # Port 80 et 22 : BLOQUÉ
   ```
6. **Montrer la liste blanche** : expliquer que si l'administrateur (l'hôte) lançait la même commande, il ne serait pas bloqué (règle du playbook).
7. **(Optionnel) Déblocage manuel** depuis le dashboard, ou attendre le déblocage automatique (timeout).

**Phrase de conclusion de la démo :** « La réaction a pris environ deux dixièmes de seconde, sans intervention humaine, et chaque décision est enregistrée. »

## 3. Quinze questions probables du jury (avec réponses)

**Q1. Quelle est la différence entre un IDS et un IPS ? Lequel avez-vous ?**
Un IDS (comme Suricata ici) *détecte* et alerte ; un IPS *bloque* lui-même. Mon Suricata est en mode IDS ; c'est le SOAR, via l'API et nftables, qui bloque. L'ensemble se comporte donc comme un IPS, mais la décision est séparée de la détection, ce qui la rend lisible et modifiable.

**Q2. Pourquoi avoir séparé la détection (cible) et la décision (SOC) ?**
Pour centraliser la politique de sécurité : un seul playbook décide pour toutes les cibles. C'est l'idée des interfaces *northbound* / *southbound* du module 3, et cela évite de dupliquer la logique sur chaque machine.

**Q3. Qu'est-ce qu'un webhook ?**
C'est un appel HTTP envoyé automatiquement quand un événement se produit. Ici, dès qu'une alerte apparaît, l'agent fait un `POST` vers le SOC, au lieu que le SOC vienne interroger la cible en boucle. C'est de la télémétrie *push*.

**Q4. Pourquoi nftables plutôt qu'iptables ?**
nftables est le pare-feu moderne de Debian (successeur d'iptables). Surtout, son *set* avec l'option `timeout` débloque les adresses toutes seules : je n'ai pas eu à écrire de minuterie.

**Q5. Qu'est-ce que l'idempotence et où l'utilisez-vous ?**
Une opération idempotente donne le même résultat si on la répète. Mon `PUT /api/blocages/<ip>` est idempotent : bloquer deux fois la même adresse ne crée pas de doublon. Cela permet aussi de réémettre l'ordre sans risque en cas de désynchronisation.

**Q6. Comment protégez-vous votre API ?**
Par un token envoyé dans l'en-tête `Authorization: Bearer ...`. Toute requête sans token valide reçoit un code 401. Le token est dans un fichier `.env`, exclu de Git.

**Q7. Comment évitez-vous de bloquer un administrateur par erreur (faux positif) ?**
Par une liste blanche dans le playbook : l'hôte, la passerelle et le SOC n'y sont jamais bloqués. De plus, l'API de l'agent refuse explicitement de bloquer l'adresse du SOC.

**Q8. Que se passe-t-il si le SOC tombe en panne pendant une attaque ?**
La cible continue de détecter et de journaliser, mais le blocage automatique s'arrête, car la décision est centralisée. C'est une limite assumée ; une évolution serait un mode de secours local sur la cible.

**Q9. Comment mesurez-vous le délai de blocage ?**
Je compare l'horodatage de l'alerte Suricata et l'instant du blocage. Les horloges des VM sont synchronisées par NTP (`timedatectl set-ntp true`), sinon la mesure serait fausse.

**Q10. Pourquoi Debian sans interface graphique ?**
Pour économiser la RAM (mon PC n'a que 7,3 Go). Une Debian sans bureau consomme environ 150 Mo au repos, ce qui permet de faire tourner trois VM.

**Q11. À quoi sert le fichier d'inventaire YAML ?**
C'est la « source de vérité » du module 4 : la liste des machines à surveiller. Le SOC le lit pour savoir qui interroger. Ajouter une machine, c'est ajouter quelques lignes, sans toucher au code.

**Q12. Qu'apporte la collecte en parallèle ?**
Avec `ThreadPoolExecutor`, le SOC interroge les trois machines en même temps au lieu d'une par une. C'est le principe de Nornir (TP14). Avec beaucoup de machines, le gain de temps est important.

**Q13. Que vérifie votre pipeline CI ?**
À chaque push : le style du code (flake8), la validité des fichiers YAML, la syntaxe des règles nftables, et les tests de logique du SOAR (pytest). Si un test échoue, le pipeline passe au rouge.

**Q14. Comment Suricata distingue-t-il un scan d'une force brute ?**
Par mes règles : le scan vise beaucoup de ports différents (sauf 22 et 80), la force brute vise le port 22 avec beaucoup de connexions en peu de temps. Chaque règle a un seuil (`threshold`) et une gravité, que le SOAR utilise pour décider.

**Q15. Quelles sont les limites et les améliorations possibles ?**
Limites : serveur Flask de développement, règles simples, pare-feu local à la cible, module 3 au niveau conceptuel. Améliorations : plus de types d'attaques, liste noire partagée entre cibles, dashboard en temps réel (WebSocket), serveur WSGI de production.

## 4. Conseils pour l'oral

- Lancer la démo **une fois en répétition** juste avant, pour vérifier l'état propre.
- Si une VM est lente, fermer Chrome et VS Code pour libérer de la RAM.
- Garder une capture de secours du dashboard bloqué, au cas où la démo en direct échoue.
- Savoir expliquer **une** ligne de code de chaque partie (agent, décision, règle Suricata).
