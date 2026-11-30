#!/bin/bash
# SentinelLab - donne un nom et une IP fixe à une VM (à lancer sur chaque VM après clonage)
# Usage : sudo bash 02_reseau.sh <nom> <ip>     ex : sudo bash 02_reseau.sh cible 192.168.110.20
set -e
NOM=$1; IP=$2
if [ -z "$NOM" ] || [ -z "$IP" ]; then echo "usage : sudo bash $0 <nom> <ip>"; exit 1; fi
IFACE=$(ip -o link show | awk -F': ' '$2 != "lo" {print $2; exit}')   # ex : ens33

hostnamectl set-hostname "$NOM"
cat > /etc/hosts <<HOSTS
127.0.0.1       localhost
127.0.1.1       $NOM
192.168.110.10  soc
192.168.110.20  cible
192.168.110.30  attaquant
HOSTS

cat > /etc/network/interfaces <<NET
# Fichier généré par SentinelLab (02_reseau.sh)
auto lo
iface lo inet loopback

allow-hotplug $IFACE
iface $IFACE inet static
    address $IP/24
    gateway 192.168.110.2
NET
# DNS = passerelle NAT VMware (.head : conservé même si dhcpcd réécrit resolv.conf)
echo "nameserver 192.168.110.2" | tee /etc/resolv.conf.head > /etc/resolv.conf

# Un clone garde l'identité de l'original : on la régénère
rm -f /etc/machine-id /var/lib/dbus/machine-id && systemd-machine-id-setup
rm -f /etc/ssh/ssh_host_* && ssh-keygen -A

echo "$NOM configurée en $IP sur $IFACE. Redémarrage..."
reboot
