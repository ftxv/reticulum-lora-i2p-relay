<img src="assets/icon.svg" width="64" height="64" alt="">

# Reticulum LoRa Relay with a Private I2P Uplink

A three-node [Reticulum](https://reticulum.network) network built from $18 LoRa boards. An iPhone and a laptop, each with **no internet connection**, send end-to-end encrypted messages through a Raspberry Pi relay over 915 MHz radio. The relay also bridges them to the **worldwide public Reticulum backbone** through an outbound-only **I2P** tunnel, so the relay never exposes its home IP address.

![Network pipeline](assets/network-pipeline.png)

## What it shows

- **Radio mesh without infrastructure:** two clients that can't hear each other directly still talk through a relay over LoRa.
- **What Reticulum adds over LoRa-only meshes:** one network spanning very different links (LoRa ↔ I2P ↔ TCP backbone). A radio-only phone can message someone on the other side of the planet, and nothing in between can read it.
- **Running a public node privately:** anyone in range may use the relay. The relay operator stays anonymous to the backbone, and the relay process is sandboxed by the kernel so it can only reach its local I2P router.
- **Observability:** a custom packet tracer logs every packet on the air (type, hops, RSSI/SNR, app type, path requests, links) and follows your own messages into the backbone. It never logs contents, and it pseudonymises other people's traffic.

## Architecture

```mermaid
flowchart LR
  subgraph Clients["Clients (no internet)"]
    P["📱 iPhone<br/>Ratspeak"] -- BLE --> V1["V3 RNode"]
    L["💻 Laptop<br/>Sideband"] -- USB --> V3["V3 RNode"]
  end
  V1 -. "LoRa 915 MHz<br/>250 kHz · SF9" .-> V2
  V3 -. "LoRa" .-> V2
  subgraph Relay["Raspberry Pi 3 A+ relay"]
    V2["V3 RNode"] -- USB --> R["reticulum-relay<br/>(transport, gateway mode)<br/>+ packet tracer"]
    R -- "127.0.0.1:7656 SAM" --> I["i2pd"]
  end
  I == "outbound I2P tunnels" ==> B["Public I2P backbone<br/>transports"]
  B ==> W["🌍 Reticulum backbone<br/>(anyone, anywhere)"]
```

| Layer | What runs there |
|---|---|
| Clients | [Ratspeak](https://ratspeak.org) on iOS (BLE to RNode) · [Sideband](https://github.com/markqvist/Sideband) on Ubuntu (USB to RNode) |
| Radio | 3× Heltec WiFi LoRa 32 V3 with [RNode firmware](https://unsigned.io/rnode/) 1.86 · 915 MHz · 250 kHz · SF9 · CR 4/5 · 21 dBm (~125 mW) |
| Relay | Raspberry Pi 3 A+ · Raspberry Pi OS 13 · Reticulum 1.6.0 transport instance (`mode = gateway`) |
| Uplink | i2pd 2.56 · Reticulum `I2PInterface`, `connectable = no`, `mode = boundary` · two public I2P backbone transports for redundancy |

More detail: [docs/architecture.md](docs/architecture.md)

## Security and privacy model

| Control | How it's done | Verified |
|---|---|---|
| Relay process can't reach the internet | systemd `IPAddressDeny=any` + `IPAddressAllow=localhost` (eBPF, kernel-enforced) | A sandboxed process reaches `127.0.0.1:7656` but not `1.1.1.1:443` |
| Home IP hidden from the Reticulum network | Only path out is I2P; no listener (`connectable = no`), UPnP off | Backbone peers see only an I2P destination |
| No inbound exposure | nftables default-drop; SSH from the LAN only; key-only SSH | Password login refused |
| Least privilege | Dedicated `rns` system user, no shell, only `dialout`; `ProtectSystem=strict`, empty capability set, device allow-list | `systemd-analyze security` |
| No personal keys on the relay | Messaging identities live only on the phone and laptop | The relay holds just a transport identity |
| Logs can't betray other users | The tracer never reads payloads; unknown destinations are HMAC-pseudonymised with a key kept in memory and rotated daily | See [docs/logging.md](docs/logging.md) |

Threat model and limits (what radio, ISP and I2P observers can still see): [docs/security.md](docs/security.md)

## Repository layout

```
pi/                      everything that runs on the relay
  install.sh             one-shot installer for a fresh Raspberry Pi OS
  reticulum/config       Reticulum config (LoRa + I2P interfaces)
  i2pd/i2pd.conf         I2P router: SAM on loopback only, proxies & UPnP off
  systemd/               sandboxed service unit
  relay/relayd.py        transport daemon + packet tracer
  relay/relay-trace      live log viewer
  nftables.conf          firewall
clients/
  laptop/                Ubuntu setup script + radio-only Reticulum config
  iphone.md              Ratspeak radio settings
docs/                    architecture, security, logging, hardware, testing, build log
```

## Build it

1. **Hardware** (~$110): see [docs/hardware.md](docs/hardware.md).
2. **Flash the radios** with `rnodeconf --autoinstall` (Heltec LoRa32 v3, 915 MHz).
3. **Relay:** on Raspberry Pi OS, `git clone` this repo, plug in a V3, then run `sudo pi/install.sh --lan <your LAN CIDR>`.
4. **Laptop:** `bash clients/laptop/setup-laptop.sh`.
5. **iPhone:** follow [clients/iphone.md](clients/iphone.md).

## Watching traffic

Illustrative output. Real captures from the test runs are in [docs/testing.md](docs/testing.md).

```
$ relay-trace -f -w
10:41:07.412  ⇦ RX  LoRa Relay     ANNOUNCE lxmf.delivery    phone            hops=0  254B  rssi=-61dBm snr=9.5dB
10:41:22.903  ⇦ RX  LoRa Relay     PATH_REQUEST              laptop           hops=0   83B  rssi=-61dBm snr=9.25dB
10:41:23.118  ⇨ TX  LoRa Relay     ANNOUNCE lxmf.delivery    laptop           hops=1  254B  via=relay
```

## Test results

See [docs/testing.md](docs/testing.md): radio path, phone ↔ laptop through the relay, radio-only to the backbone, uplink outage and recovery, reboot persistence.

## Build log

The real story, including the dead ends: a reboot loop caused by a thin USB cable, radios that shipped half-provisioned, and why the radio link has no IFAC password. See [docs/build-log.md](docs/build-log.md).

## License

MIT. See [LICENSE](LICENSE).
