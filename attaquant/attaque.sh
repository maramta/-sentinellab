#!/bin/bash
# SentinelLab - scénarios d'attaque pour la démonstration (labo uniquement !)
# Usage : bash attaque.sh [scan|ssh|web|test]
CIBLE=${CIBLE:-192.168.110.20}

case "$1" in
  scan)   # scan SYN -> règle « Scan de ports » (gravité 2)
    # --max-retries 1 et --host-timeout : le scan reste court même quand
    # la cible se met à bloquer (sinon nmap réessaie longuement).
    echo ">> Scan de ports vers $CIBLE"
    sudo nmap -sS -T4 --max-retries 1 --host-timeout 30s -p 1-500 "$CIBLE" ;;
  ssh)    # simulation de force brute SSH -> règle « Force brute SSH » (gravité 1)
    # La détection repose sur le NOMBRE de connexions, pas sur le contenu :
    # on génère donc 15 chaînes factices (essai-1, essai-2, …) avec seq.
    echo ">> Simulation de force brute SSH vers $CIBLE (utilisateur soc)"
    seq -f "essai-%g" 15 > /tmp/essais.txt
    hydra -l soc -P /tmp/essais.txt -t 4 -W 1 "ssh://$CIBLE" ;;
  web)    # requête avec le User-Agent du scanner Nikto -> gravité 3 (journalisée seulement)
    echo ">> Scanner web vers $CIBLE"
    curl -s -o /dev/null -w "HTTP %{http_code}\n" -A "Mozilla/5.00 (Nikto/2.5.0)" "http://$CIBLE/" ;;
  test)   # la cible me répond-elle encore ? (pour voir le blocage)
    echo ">> Test d'accès à $CIBLE"
    timeout 3 bash -c "echo > /dev/tcp/$CIBLE/80" && echo "Port 80 : JOIGNABLE" || echo "Port 80 : BLOQUÉ (pas de réponse)"
    timeout 3 bash -c "echo > /dev/tcp/$CIBLE/22" && echo "Port 22 : JOIGNABLE" || echo "Port 22 : BLOQUÉ (pas de réponse)" ;;
  *) echo "usage : bash $0 [scan|ssh|web|test]" ;;
esac
