#!/bin/bash
# SentinelLab - outils d'attaque (usage pédagogique, uniquement dans le labo)
# Usage : sudo bash deploiement/05_attaquant.sh
set -e
apt-get install -y nmap hydra
echo "Outils installés : $(nmap --version | head -1) / $(hydra -h | head -1)"
