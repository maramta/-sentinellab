#!/bin/bash
# SentinelLab - préparation commune des VM (à lancer UNE fois sur la VM de base, AVANT les clones)
# Usage : sudo bash 01_base.sh
set -e
apt-get update
# python3-* : dépendances Python installées par apt (pas besoin de pip)
# nftables : pare-feu ; open-vm-tools : intégration VMware (heure, arrêt propre)
apt-get install -y python3-flask python3-requests python3-yaml git curl nftables open-vm-tools
timedatectl set-ntp true || true      # heure synchronisée = délais mesurés justes
echo "Base prête. Éteins la VM puis clone-la dans VMware (clone complet)."
