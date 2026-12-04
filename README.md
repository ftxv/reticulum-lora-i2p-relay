# Reticulum LoRa Relay with a Private I2P Uplink

*Capstone project, 2026*

[Reticulum](https://reticulum.network) is an encrypted networking stack that runs over almost any link, from LoRa radio to the internet. This project builds a three-node Reticulum network: an iPhone and a laptop with **no internet connection** talk over 915 MHz LoRa to a Raspberry Pi relay, and the relay bridges them to the **worldwide public Reticulum backbone**. The relay reaches the backbone only through an outbound I2P tunnel, so its IP address is never revealed to the Reticulum network.

Hardware: three $18 Heltec V3 boards and a $25 Raspberry Pi.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
    <img src="assets/architecture-light.svg" width="100%" alt="Architecture: an iPhone (Ratspeak, over Bluetooth) and a laptop (Sideband, over USB) each drive an RNode radio. Both reach the Raspberry Pi relay's RNode over 915 MHz LoRa. On the Pi, the RNode feeds the Reticulum transport node and packet tracer, which talks over loopback only to the i2pd router. i2pd makes an outbound-only I2P tunnel to the public Reticulum backbone. Messages are end-to-end encrypted, so the relay and network carry ciphertext only.">
  </picture>
</p>

## How it works

| Layer | Component | Configuration |
|---|---|---|
| Clients | [Ratspeak](https://ratspeak.org) (iOS) · [Sideband](https://github.com/markqvist/Sideband) (Ubuntu) | Radio is the only interface; each device keeps its own identity and keys |
| Radio | 3 × Heltec WiFi LoRa 32 V3, [RNode firmware](https://unsigned.io/rnode/) 1.86 | 915 MHz · 250 kHz · SF9 · CR 4/5 · 21 dBm (≈ 3.5 kbps) |
| Relay | Raspberry Pi 3 A+, Reticulum 1.6.0 | Transport node; LoRa interface in `gateway` mode |
| Uplink | i2pd 2.56, Reticulum `I2PInterface` | `connectable = no`, `mode = boundary`, two backbone peers |

Clients announce their addresses over LoRa. The relay passes the announces on, locally and to the backbone, and answers clients' path requests, asking the backbone when it doesn't know a route itself. Messages are encrypted on the sending device for the recipient, so the relay, I2P and the backbone only ever carry ciphertext. → [Architecture](docs/architecture.md)

## Security

| Measure | How it's enforced |
|---|---|
| Reticulum can't reach the internet | systemd `IPAddressDeny=any`, `IPAddressAllow=localhost` (kernel eBPF). Tested on the Pi: loopback reachable, `1.1.1.1:443` blocked |
| Relay's IP hidden from the network | I2P is Reticulum's only route out; no listening Reticulum endpoint, no UPnP, no port forwarding |
| Nothing exposed to the internet | nftables drops all inbound traffic except SSH from the LAN; SSH is key-only |
| Least privilege | Dedicated no-login user, empty capability sets. `systemd-analyze security` exposure (0–10, lower is better): relay **3.1**, i2pd **1.3**, versus 9.2 for Debian's default i2pd unit |
| No personal keys on the relay | Messaging identities exist only on the phone and laptop |

Radio transmitters can still be located, and the ISP can see that an I2P router is running. The [threat model](docs/security.md) lists what each observer can learn.

## Watching the relay

A custom tracer logs every packet the relay's radio sends or decodes, with its type, hop count and signal quality. It never reads payloads, and it replaces strangers' addresses with pseudonyms that rotate daily. Your own devices appear by name. → [Logging](docs/logging.md)

Real `relay-trace` capture, unedited. A nearby device opens a link through the relay to a destination three hops beyond it, across the I2P uplink, then makes a request and closes the link. The 10:38:47 line is unrelated: a backbone announce being rebroadcast over LoRa.

```text
10:38:42.403 ⇦ RX LoRa Relay LINKREQUEST                anon-74fb6669  hops=0  102B link=anon-551031df via=relay rssi=-59 snr=10.5
10:38:43.453 ⇨ TX LoRa Relay PROOF [LRPROOF]            anon-74fb6669  hops=3  118B link=anon-551031df
10:38:47.265 ⇨ TX LoRa Relay ANNOUNCE lxmf.delivery     anon-6ad1d0e9  hops=3  253B via=relay
10:38:48.367 ⇦ RX LoRa Relay DATA [LRRTT]               anon-74fb6669  hops=0   83B link=anon-551031df rssi=-63 snr=10.0
10:38:49.281 ⇦ RX LoRa Relay DATA [LINKIDENTIFY]        anon-74fb6669  hops=0  211B link=anon-551031df rssi=-62 snr=10.75
10:38:49.695 ⇦ RX LoRa Relay DATA [REQUEST]             anon-74fb6669  hops=0   99B link=anon-551031df rssi=-59 snr=11.0
10:38:50.780 ⇨ TX LoRa Relay DATA [RESPONSE]            anon-74fb6669  hops=3   99B link=anon-551031df
10:38:52.447 ⇦ RX LoRa Relay DATA [LINKCLOSE]           anon-74fb6669  hops=0   99B link=anon-551031df rssi=-64 snr=10.5
```

`relay-trace -f` follows live; `-w` shows only your own devices.

## Status

As of 2026-11-16. Commands and captured output for each test are in [docs/testing.md](docs/testing.md).

| Test | Result |
|---|---|
| Sandbox blocks the internet but allows i2pd's SAM bridge | ✅ |
| I2P uplink up; over 1,000 backbone routes learned | ✅ |
| Radio-only client gets a backbone route from the relay over LoRa | ✅ |
| Phone heard by the relay over LoRa | ✅ |
| Phone ↔ laptop message through the relay | ⏳ in progress |
| Radio-only device ↔ internet contact | ⏳ not started |
| Uplink outage and recovery | ⏳ not started |
| Relay survives reboot | ⏳ not started |

## Build your own

About $110 in parts ([hardware list](docs/hardware.md)).

<p align="center">
  <img src="docs/images/assembled-build.jpg" width="100%" alt="A Heltec WiFi LoRa 32 V3, zip-tied and powered over USB-C from a power bank, next to a Raspberry Pi 3 in a clear case. The Pi's Heltec V3 shows LORA MODE 0 on its OLED, with an SMA antenna through the lid and a red power LED on.">
</p>
<p align="center"><em>Assembled build: a Heltec V3 running from a USB power bank, next to the Raspberry Pi 3 relay in a clear case. The relay's V3 shows "LORA MODE 0".</em></p>

<p align="center">
  <img src="docs/images/components.jpg" width="70%" alt="An unboxed Raspberry Pi 3 on its official box, a screw and standoff assortment kit, and a static-shielding bag.">
</p>
<p align="center"><em>Parts before assembly: the Raspberry Pi 3, a screw and standoff kit, and a static-shielding bag.</em></p>

1. Flash each V3: `pipx install rns` (`sudo apt install pipx` if needed), then `rnodeconf --autoinstall` (Heltec LoRa32 v3, 915 MHz).
2. On the Pi (Raspberry Pi OS 13), plug in a V3 and run:
   ```bash
   git clone https://github.com/ftxv/reticulum-lora-i2p-relay && cd reticulum-lora-i2p-relay
   sudo pi/install.sh --lan <your LAN, e.g. 192.168.1.0/24>
   ```
   The installer sets up Reticulum, i2pd, both sandboxes, the firewall and key-only SSH (only if you already have an authorized key).
3. Laptop: `bash clients/laptop/setup-laptop.sh`. iPhone: [Ratspeak settings](clients/iphone.md).
4. Optional, to have the tracer label your devices: once they've announced, find their 32-character LXMF addresses: match the address each app shows against the `lxmf.delivery` announces in `relay-trace`, or the LoRa entries in the relay's path table (`sudo -u rns /opt/reticulum/bin/rnpath --config /var/lib/reticulum -t`). Add them to `/etc/reticulum-relay/watch.json` with `sudo` ([example](pi/relay/watch.example.json)), then run `sudo systemctl restart reticulum-relay`.

## Documentation

| Page | Covers |
|---|---|
| [Architecture](docs/architecture.md) | Nodes, message flow, interface modes, why I2P, why the radio link is open |
| [Security](docs/security.md) | Controls, verification, and what observers can still see |
| [Logging](docs/logging.md) | Tracer design, record format, pseudonymisation |
| [Hardware](docs/hardware.md) | Parts, costs, power and firmware lessons |
| [Testing](docs/testing.md) | Acceptance tests and captured results |
| [Build log](docs/build-log.md) | The full story, including a reboot loop traced to a USB cable |

```text
pi/        installer, Reticulum + i2pd configs, systemd units, firewall, tracer
clients/   laptop setup script, iPhone settings
docs/      the pages above
```

## License

[MIT](LICENSE)
