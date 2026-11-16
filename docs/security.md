# Security and privacy

## Goals

1. Messages stay confidential and authentic end to end, whatever the relay does.
2. The relay operator's home IP and identity aren't revealed to the Reticulum network.
3. A compromise of the Reticulum process can't be used to reach the internet or the home LAN.
4. The relay is a public service: strangers may use it, and its logs must not become a liability for them.

## Controls

### End-to-end encryption

LXMF messages are encrypted on the sending device for the recipient's identity key, and signed by the sender. The relay, I2P and the backbone forward ciphertext. The relay has **no messaging identity at all**, only a Reticulum transport identity used for routing.

### Network isolation of the relay process

`reticulum-relay.service` runs with:

```ini
IPAddressDeny=any
IPAddressAllow=localhost
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
```

systemd enforces this with an eBPF program on the service's cgroup. It works only if the kernel supports cgroup BPF, so it was **tested on the actual Pi kernel**:

| Test (as user `rns`) | Result |
|---|---|
| Unrestricted process → `1.1.1.1:443` | reachable |
| Restricted process → `1.1.1.1:443` | **blocked** |
| Restricted process → `127.0.0.1:7656` (i2pd SAM) | reachable |

`install.sh` re-runs this check and warns if enforcement is missing.

The only process allowed out to the internet is **i2pd**, which is itself sandboxed (see below).

### Least privilege and sandboxing

| | reticulum-relay | i2pd |
|---|---|---|
| User | `rns` (system, no shell, groups: `dialout`) | `i2pd` |
| Filesystem | `ProtectSystem=strict`, writes only `/var/lib/reticulum` + its log dir | `ProtectSystem=strict`, writes only `/var/lib/i2pd` + logs |
| Devices | `DevicePolicy=closed`, only `char-ttyUSB` | `PrivateDevices=yes` |
| Capabilities | none | none |
| `systemd-analyze security` | **3.1 OK** | **1.3 OK** (Debian default: 9.2 UNSAFE) |

### Host hardening

- **Firewall** (`nftables`): inbound default-drop. Only SSH from the home LAN is allowed, plus established flows, ICMP and DHCP.
- **SSH:** public-key only (`PasswordAuthentication no`), `PermitRootLogin no`, `AllowUsers` limited to the admin account. The installer applies this only if that account already has an authorized key.
- **Fresh identity:** the preloaded SD card image shipped with the vendor's SSH host keys and machine-id, so every card made from that image shared them. Both were regenerated.
- **Reduced attack surface:** Bluetooth disabled (`dtoverlay=disable-bt`), no desktop session, i2pd's HTTP/SOCKS proxies, BOB, I2CP, I2PControl and UPnP disabled. The i2pd web console listens on `127.0.0.1` only.

### Logging that respects other users

See [logging.md](logging.md). In short: no payloads are ever read; unknown destinations are pseudonymised with a daily-rotating key that exists only in memory; logs stay on the relay and are deleted after 7 days.

## What observers can still see (honest limits)

| Observer | Can see | Can't see |
|---|---|---|
| Anyone with a radio nearby | That 915 MHz LoRa transmissions happen, and roughly where from (radio direction-finding). Packet headers: destination hashes, hop counts, sizes, timing | Message contents |
| Users of the open relay | That a Reticulum relay exists on this channel | The operator's IP, location or identity; other users' messages |
| Backbone peers | An I2P destination relaying Reticulum traffic | The relay's IP address |
| The ISP | That the Pi runs an I2P router, and how much traffic | That it's Reticulum; any contents |
| Other I2P routers | Normal I2P participation from this IP (as for any I2P router) | Which tunnels carry Reticulum |
| Timing correlation | A well-placed adversary watching both the radio and the internet side could correlate bursts of activity | — |

**Physical location:** a radio transmitter can be located. If separating the relay from a home matters, host it at another permitted site.

## Regulatory note

The radios run at 21 dBm (~125 mW) in the US 902–928 MHz ISM band, the Heltec V3's rated output and well under the FCC Part 15.247 ceiling of 1 W. Whether a particular board, antenna and firmware combination is covered by an equipment authorization is the operator's responsibility.
