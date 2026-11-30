#!/bin/bash
# SentinelLab - installe le SOAR et le dashboard sur la VM soc
# Usage (dans le dossier du dépôt) : sudo bash deploiement/04_soc.sh
set -e
cd "$(dirname "$0")/.."
DEPOT=$(pwd)
UTILISATEUR=${SUDO_USER:-admin}     # le SOAR ne tourne PAS en root (moindre privilège)
sed -e "s#__DEPOT__#$DEPOT#g" -e "s#__USER__#$UTILISATEUR#g" soc/sentinel-soar.service \
    > /etc/systemd/system/sentinel-soar.service
systemctl daemon-reload
systemctl enable --now sentinel-soar
systemctl restart sentinel-soar
sleep 3
systemctl --no-pager --lines=0 status sentinel-soar | grep -E "●|Active"
echo "Dashboard : http://192.168.110.10:5000"
