#!/bin/bash
# SentinelLab - installe la VM cible : Nginx, SSH, Suricata, pare-feu nftables, agent
# Usage (dans le dossier du dépôt) : sudo bash deploiement/03_cible.sh
set -e
cd "$(dirname "$0")/.."
DEPOT=$(pwd)
IFACE=$(ip -o link show | awk -F': ' '$2 != "lo" {print $2; exit}')

apt-get install -y suricata nginx

# 1) Pare-feu : table nftables dédiée
install -d /etc/sentinel
cp cible/sentinel.nft /etc/sentinel/sentinel.nft

# 2) IDS : nos règles + interface à écouter (surcharge systemd, sans toucher au fichier du paquet)
cp cible/sentinel.rules /etc/suricata/rules/sentinel.rules
mkdir -p /etc/systemd/system/suricata.service.d
cat > /etc/systemd/system/suricata.service.d/sentinel.conf <<CONF
[Service]
ExecStart=
ExecStart=/usr/bin/suricata -D --af-packet=$IFACE -c /etc/suricata/suricata.yaml --pidfile /run/suricata.pid -S /etc/suricata/rules/sentinel.rules
CONF

# 3) Agent (service systemd)
sed "s#__DEPOT__#$DEPOT#g" cible/sentinel-agent.service > /etc/systemd/system/sentinel-agent.service
systemctl daemon-reload
systemctl enable nginx
systemctl restart suricata
systemctl enable --now sentinel-agent
systemctl restart sentinel-agent
sleep 3
systemctl --no-pager --lines=0 status suricata sentinel-agent | grep -E "●|Active"
