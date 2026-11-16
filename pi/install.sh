#!/usr/bin/env bash
# Build the Reticulum LoRa/I2P relay on a fresh Raspberry Pi OS (Debian 13 "trixie") install.
#
#   sudo ./install.sh [--lan 192.168.1.0/24]
#
# Run from inside the repo's pi/ directory with the relay's V3 (RNode firmware) plugged in.
# Safe to re-run. Existing configs are backed up with a .orig suffix the first time.
set -euo pipefail

LAN="192.168.1.0/24"
while [ $# -gt 0 ]; do
  case "$1" in
    --lan) LAN="$2"; shift 2 ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
done

[ "$(id -u)" -eq 0 ] || { echo "run with sudo"; exit 1; }
cd "$(dirname "$0")"
RNS_VERSION="1.6.0"
LXMF_VERSION="1.3.0"

step() { echo; echo "==> $*"; }
backup() { [ -f "$1" ] && [ ! -f "$1.orig" ] && cp -a "$1" "$1.orig" || true; }

step "Packages"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-venv python3-pip i2pd nftables >/dev/null

step "Reticulum $RNS_VERSION + LXMF $LXMF_VERSION in /opt/reticulum"
[ -x /opt/reticulum/bin/python ] || python3 -m venv /opt/reticulum
/opt/reticulum/bin/pip install -q --upgrade pip
/opt/reticulum/bin/pip install -q "rns==$RNS_VERSION" "lxmf==$LXMF_VERSION"

step "Service account 'rns' (no login, serial access only)"
id rns >/dev/null 2>&1 || useradd --system --home-dir /var/lib/reticulum --shell /usr/sbin/nologin --groups dialout rns
install -d -o rns -g rns -m 700 /var/lib/reticulum
if [ ! -f /var/lib/reticulum/config ]; then
  install -o rns -g rns -m 600 reticulum/config /var/lib/reticulum/config
else
  echo "    keeping existing /var/lib/reticulum/config"
fi
SUDO_USER_NAME="${SUDO_USER:-}"
[ -n "$SUDO_USER_NAME" ] && usermod -aG rns "$SUDO_USER_NAME"   # lets the admin read relay logs

step "i2pd: SAM on loopback, no proxies, no UPnP"
backup /etc/i2pd/i2pd.conf
install -m 644 i2pd/i2pd.conf /etc/i2pd/i2pd.conf
backup /etc/i2pd/tunnels.conf
echo "# no client tunnels; Reticulum uses SAM" > /etc/i2pd/tunnels.conf
if compgen -G "/etc/i2pd/tunnels.d/*.conf" >/dev/null; then
  mkdir -p /etc/i2pd/tunnels.d.disabled && mv /etc/i2pd/tunnels.d/*.conf /etc/i2pd/tunnels.d.disabled/
fi
install -d /etc/systemd/system/i2pd.service.d
install -m 644 systemd/i2pd-hardening.conf /etc/systemd/system/i2pd.service.d/hardening.conf
systemctl daemon-reload
systemctl enable -q --now i2pd
systemctl restart i2pd

step "Relay daemon + packet tracer"
install -d -m 755 /opt/reticulum-relay /etc/reticulum-relay
install -m 644 relay/relayd.py /opt/reticulum-relay/relayd.py
install -m 755 relay/relay-trace /usr/local/bin/relay-trace
install -m 644 relay/logrotate.conf /etc/logrotate.d/reticulum-relay
if [ ! -f /etc/reticulum-relay/watch.json ]; then
  echo '{}' > /etc/reticulum-relay/watch.json
  echo "    add your devices' LXMF addresses to /etc/reticulum-relay/watch.json (see relay/watch.example.json)"
fi
chown root:rns /etc/reticulum-relay/watch.json; chmod 640 /etc/reticulum-relay/watch.json
install -m 644 systemd/reticulum-relay.service /etc/systemd/system/reticulum-relay.service
systemctl daemon-reload
systemctl disable -q --now rnsd 2>/dev/null || true
systemctl enable -q --now reticulum-relay

step "Persistent journal (logs survive reboots)"
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nStorage=persistent\nSystemMaxUse=200M\n' > /etc/systemd/journald.conf.d/90-persistent.conf
systemctl restart systemd-journald

step "Firewall: inbound SSH from $LAN only"
sed "s#192.168.1.0/24#$LAN#" nftables.conf > /tmp/nftables.relay
nft -c -f /tmp/nftables.relay
backup /etc/nftables.conf
install -m 644 /tmp/nftables.relay /etc/nftables.conf
systemctl enable -q nftables
nft -f /etc/nftables.conf

step "Bluetooth off (not needed by the relay)"
BOOTCFG=/boot/firmware/config.txt
if [ -f "$BOOTCFG" ] && ! grep -q '^dtoverlay=disable-bt' "$BOOTCFG"; then
  backup "$BOOTCFG"
  printf '\n[all]\n# reticulum relay\ndtoverlay=disable-bt\n' >> "$BOOTCFG"
  echo "    takes effect after reboot"
fi
systemctl disable -q --now hciuart.service bluetooth.service 2>/dev/null || true

step "SSH: key-only login"
ADMIN_HOME=$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)
if [ -z "${SUDO_USER:-}" ] || [ "${SUDO_USER}" = "root" ]; then
  echo "    SKIPPED: run via sudo from your admin account (not a root shell) to harden SSH safely."
elif [ -s "$ADMIN_HOME/.ssh/authorized_keys" ]; then
  DROPIN=/etc/ssh/sshd_config.d/10-relay-hardening.conf
  printf '%s\n' "PasswordAuthentication no" "KbdInteractiveAuthentication no" "PermitRootLogin no" \
    "X11Forwarding no" "MaxAuthTries 3" "AllowUsers ${SUDO_USER}" > "$DROPIN"
  if sshd -t; then
    systemctl reload ssh
    echo "    password logins disabled; SSH limited to ${SUDO_USER}"
  else
    rm -f "$DROPIN"
    echo "    sshd config check failed; hardening not applied"
  fi
else
  echo "    SKIPPED: $ADMIN_HOME/.ssh/authorized_keys is empty. Add your public key, then re-run,"
  echo "    otherwise disabling passwords would lock you out."
fi

step "Verify kernel enforces the relay's loopback-only network sandbox"
out=$(systemd-run -q --wait --pipe -p IPAddressDeny=any -p IPAddressAllow=localhost \
      bash -c 'timeout 5 bash -c "echo > /dev/tcp/1.1.1.1/443" 2>/dev/null && echo LEAK || echo blocked')
if [ "$out" = "blocked" ]; then
  echo "    OK: sandboxed processes cannot reach the internet"
else
  echo "    WARNING: IPAddressDeny is NOT enforced on this kernel. Do not rely on it."
fi

step "Done"
echo "Status:  sudo -u rns /opt/reticulum/bin/rnstatus --config /var/lib/reticulum"
echo "Trace:   relay-trace -f     (log out/in first so your 'rns' group membership applies)"
