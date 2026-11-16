# Build log

What actually happened, dead ends included.

## 1. Planning: three nodes, no custom cases

The original plan had custom 3D-printed handhelds. That was dropped to keep the project about **the network** rather than enclosures and shipping times: three bare Heltec V3 boards, one per node, with a Raspberry Pi as the relay.

## 2. First radio: Sideband over USB, Ratspeak over Bluetooth

- A V3 was flashed with RNode firmware from the browser flasher and worked on the first try with Sideband on a Linux desktop. Sideband failed to install through `pip` on Python 3.14; the official AppImage worked.
- The serial port is owned by group `dialout`, so `Permission denied` until the user joined that group and logged in again.
- Pairing with Ratspeak on iOS worked once, then stopped showing the PIN prompt. Using **nRF Connect** to subscribe to the RNode's UART TX characteristic forced iOS to show the pairing dialog again.

## 3. No gateway in range, so build one

The phone was up but heard nothing: no public RNode on matching radio settings within range. Internet entry points listed on [RMAP](https://rmap.world) (TCP backbone nodes) would have meant putting the phone itself on the internet. The decision was to **build a private entrance to the public backbone**: a Pi relay that joins the backbone over **I2P**, so that neither the clients nor the relay expose an IP address.

## 4. The Pi that wouldn't show up

The Pi came on a preloaded SD card. It was configured offline from a Linux desktop (NetworkManager keyfile, `ssh` marker, `userconf.txt`, Wi-Fi country), but it never appeared on the network.

**Problem 1: Wi-Fi was off twice over.** The image had `WirelessEnabled=false` in NetworkManager's state file **and** the Wi-Fi radio soft-blocked in `/var/lib/systemd/rfkill/`. Both were fixed on the card.

Still nothing. The journal was volatile (in RAM only), so a boot diagnostic and a persistent journal were added to the card.

**Problem 2: a reboot loop.** The persistent journal showed 8 boots in a row, each ending about 17 s in with:

```
kernel: hwmon hwmon1: Undervoltage detected!
```

That's exactly when the Wi-Fi firmware loads, with the V3 also drawing power from the Pi's USB port. The Pi browned out and reset before it could join Wi-Fi, while the green LED flickered as if it were busy. Things changed one at a time:

| Change | Under-voltage samples |
|---|---|
| Original cable, V3 attached | reboot loop |
| Bluetooth off, CPU capped at 1 GHz, no desktop; V3 detached | 0–13 per minute, stays up |
| Second power bank, same cable | about the same |
| **Shorter, thicker cable**, V3 attached | **0 per 30 s, 0 during boot** |

The cable was the culprit.

**Problem 3: shared identity.** The preloaded image had the vendor's SSH host keys and machine-id baked in. Both were regenerated on first login.

## 5. "LoRa Error": half-provisioned radios

The relay's V3 showed **LoRa Error** and didn't answer `rnodeconf -i`. Firmware 1.86 was on the board, but the EEPROM was never provisioned. `rnodeconf --autoinstall` fixed it, and the laptop's V3 had the same problem. Flashing was done from the desktop rather than the Pi, because the Pi's power was still marginal at the time.

## 6. Relay software

- Reticulum 1.6.0 + LXMF in a venv. i2pd from Debian, with SAM on loopback and everything else off.
- A dedicated `rns` user and a heavily sandboxed systemd unit. Kernel enforcement of `IPAddressDeny` was **tested, not assumed**.
- Both I2P tunnels to public backbone transports were up within about 2 minutes. The relay learned about 350 routes to destinations worldwide before any radio was even attached.
- Debian's i2pd unit scored 9.2 "UNSAFE" in `systemd-analyze security`. A hardening drop-in brought it to 1.3.

## 7. First proof over the air

A radio-only test client on the desktop asked for a path to a destination on the backbone:

```
Path found, destination <…> is 3 hops away via <relay> on RNodeInterface
```

The answer came back over LoRa in about 2 seconds: client → LoRa → relay → I2P → backbone.

## 8. The phone joins

Ratspeak was set to the shared profile (915 MHz / 250 kHz / SF9 / CR5 / 21 dBm). Within minutes the relay's path table held the phone's LXMF address, "1 hop away on RNodeInterface[LoRa Relay]".

## 9. Packet tracer

The relay needed to show how traffic moves without spying on the people using it. That led to [`relayd.py`](../pi/relay/relayd.py): a drop-in for `rnsd` that traces packet headers, follows your own devices across interfaces, and pseudonymises everyone else. See [logging.md](logging.md).
