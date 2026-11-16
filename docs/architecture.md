# Architecture

## Nodes

| Node | Hardware | Software | Role |
|---|---|---|---|
| Phone | iPhone 15 + Heltec V3 over Bluetooth LE | Ratspeak (iOS) | Client. Holds its own LXMF identity |
| Laptop | Linux laptop + Heltec V3 over USB | Sideband 2.3 on Ubuntu 26.04 LTS | Client. Holds its own LXMF identity |
| Relay | Raspberry Pi 3 A+ + Heltec V3 over USB | Reticulum 1.6.0, i2pd 2.56 | Transport node and backbone gateway. Holds no personal keys |

All three radios run RNode firmware 1.86 with an identical radio profile:

| Frequency | Bandwidth | Spreading factor | Coding rate | TX power | Bitrate |
|---|---|---|---|---|---|
| 915.000 MHz | 250 kHz | 9 | 4/5 | 21 dBm (~125 mW) | 3.52 kbps |

This matches Ratspeak's "Medium Fast" preset, so the phone can be configured from a preset. SF9 at 250 kHz trades some speed for range compared with "Short Turbo" (SF7 / 500 kHz).

## How a message moves

1. **Announce.** Each client periodically announces its LXMF delivery destination over LoRa. The relay records "destination X is 1 hop away on the LoRa interface" and re-broadcasts the announce, both over LoRa and up the I2P uplink. That's how the other client, and the rest of the world, learn the route.
2. **Path request.** When a client wants to message an address it has no route for, it sends a path request. Because the relay's LoRa interface runs in `gateway` mode, the relay answers from its own table, or goes and asks the backbone on the client's behalf.
3. **Delivery.** The LXMF message is encrypted on the sender for the recipient's public key, then forwarded hop by hop. Small messages go as a single packet; larger ones over an encrypted Reticulum *link*. Every hop in between handles only ciphertext.

### Phone to laptop (local relay)

```
phone ──BLE──▶ V3 ··LoRa··▶ V3 ──USB──▶ relay ──USB──▶ V3 ··LoRa··▶ V3 ──USB──▶ laptop
```

### Phone to someone on the internet (backbone)

```
phone ··LoRa··▶ relay ──SAM──▶ i2pd ══I2P══▶ backbone transport ══TCP/I2P══▶ … ══▶ recipient
```

## Interface modes, and why

| Interface | Mode | Why |
|---|---|---|
| LoRa Relay (RNode) | `gateway` | Radio clients are "leaves". Gateway mode makes the relay actively discover paths for them, so a phone can reach a destination the relay has never heard of yet |
| I2P Uplink | `boundary` | Marks the edge between this small radio network and the much larger backbone. Combined with `announce_cap = 2` on LoRa, it stops the flood of backbone announces from saturating the slow radio channel. Local, low-hop announces are prioritised |
| AutoInterface | disabled | No Reticulum traffic on the home LAN or Wi-Fi; the only paths are LoRa and I2P |

## Why I2P for the uplink

A plain TCP connection to a backbone node would show that node the relay's home IP address. With I2P:

- The relay makes **outbound** tunnel connections only (`connectable = no`). It publishes no reachable Reticulum endpoint, and there's no port forwarding or UPnP.
- Backbone peers see an I2P destination, not an IP address.
- Two independent backbone peers are configured, so losing one doesn't cut the uplink.

## Why the radio link is open (no IFAC)

Reticulum can authenticate an interface with a shared network name and passphrase (IFAC), so that only holders of the passphrase can use it. Ratspeak 1.1.0 only supports IFAC on TCP/backbone connections, not on radio interfaces, and a single RNode interface can't run with and without IFAC at the same time. The relay is therefore an **open** access point. This is safe for message confidentiality, because LXMF is end-to-end encrypted. The trade-off is that anyone in range on the same radio settings can route through it, which this project accepts deliberately: it's a public node. See [security.md](security.md).

## Files on the relay

| Path | What |
|---|---|
| `/opt/reticulum` | Python venv with `rns==1.6.0`, `lxmf==1.3.0` |
| `/opt/reticulum-relay/relayd.py` | Transport daemon + packet tracer |
| `/var/lib/reticulum/config` | Reticulum config (owner `rns`, mode 600) |
| `/etc/reticulum-relay/watch.json` | Your own devices' addresses, for labelled tracing (never committed) |
| `/var/log/reticulum-relay/*.jsonl` | Packet trace and per-minute stats, rotated daily, 7 days kept |
| `/etc/i2pd/i2pd.conf` | I2P router config |
| `/etc/systemd/system/reticulum-relay.service` | Sandboxed service |
| `/etc/systemd/system/i2pd.service.d/hardening.conf` | Sandbox for i2pd |
| `/etc/nftables.conf` | Firewall |
