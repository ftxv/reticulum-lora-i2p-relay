#!/usr/bin/env bash
# Set up a Linux laptop as a radio-only Reticulum client (Sideband + Heltec V3).
# Usage: bash setup-laptop.sh      (run as your normal user, not root)
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
apps="$HOME/Applications"

if [ "$(id -u)" -eq 0 ]; then echo "Run as your normal user, not root."; exit 1; fi

echo "==> 1/4 Serial port access (dialout group)"
if id -nG | tr ' ' '\n' | grep -qx dialout; then
  echo "    already in dialout"
else
  sudo usermod -aG dialout "$USER"
  echo "    added. LOG OUT AND BACK IN before starting Sideband."
fi

echo "==> 2/4 Reticulum config (~/.reticulum/config)"
mkdir -p "$HOME/.reticulum"
if [ -f "$HOME/.reticulum/config" ]; then
  cp --backup=numbered "$HOME/.reticulum/config" "$HOME/.reticulum/config.before-relay"
  echo "    backed up existing config to ~/.reticulum/config.before-relay"
fi
install -m 600 "$here/reticulum-config" "$HOME/.reticulum/config"

echo "==> 3/4 Sideband AppImage (latest release from github.com/markqvist/Sideband)"
mkdir -p "$apps"
url=$(curl -fsSL https://api.github.com/repos/markqvist/Sideband/releases/latest \
      | grep -o '"browser_download_url": *"[^"]*"' | cut -d'"' -f4 \
      | grep -i 'x86_64' | grep -i 'appimage$' | head -n1)
if [ -z "$url" ]; then echo "    could not find an x86_64 AppImage in the latest release"; exit 1; fi
echo "    $url"
curl -fL --progress-bar -o "$apps/sideband.appimage" "$url"
chmod u+x "$apps/sideband.appimage"

echo "==> 4/4 Check for the V3"
if ls /dev/serial/by-id/ 2>/dev/null | grep -q CP2102; then
  echo "    V3 detected"
else
  echo "    V3 not detected: plug it in with a data cable (antenna attached)"
fi

cat <<EOF

Done. Start Sideband with:
  $apps/sideband.appimage
Then in Sideband: Conversations -> Ctrl-S shows interface status.
"RNodeInterface[LoRa]" should say Up at 3.52 kbps.
EOF
