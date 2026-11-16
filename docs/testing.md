# Testing

An interface showing **Up**, rising RX counters, or a map listing isn't proof of a working route. Each test below checks real delivery, or a route answered over the air.

| # | Test | Status |
|---|---|---|
| 1 | Relay sandbox: kernel enforces loopback-only networking | ✅ Passed |
| 2 | Uplink: I2P tunnels to backbone transports, remote routes learned | ✅ Passed |
| 3 | Radio path: radio-only client gets a backbone route answered by the relay over LoRa | ✅ Passed |
| 4 | Phone announce heard by the relay over LoRa | ✅ Passed |
| 5 | Phone ↔ laptop LXMF message and reply through the relay | ⏳ Pending (laptop setup) |
| 6 | Radio-only device ↔ internet contact over the backbone | ⏳ Pending |
| 7 | Uplink outage: stop i2pd → remote delivery stops; restart → resumes | ⏳ Pending |
| 8 | Reboot persistence: power-cycle the relay, repeat test 5 | ⏳ Pending |

## 1. Relay sandbox

```
unrestricted -> 1.1.1.1:443 : reachable
restricted   -> 1.1.1.1:443 : blocked
restricted   -> 127.0.0.1:7656 (SAM): reachable
```

`systemd-analyze security`: reticulum-relay **3.1 OK**, i2pd **1.3 OK**.

## 2. Uplink

```
I2PInterfacePeer[I2P Uplink to fc22…b32.i2p]   Status: Up   I2P: Tunnel Active
I2PInterfacePeer[I2P Uplink to emrp…b32.i2p]   Status: Up   I2P: Tunnel Active
```

About 350 paths were in the relay's table about 20 minutes after first start, all learned over I2P. After restarting i2pd, both tunnels re-established on their own within about a minute.

## 3. Radio path

From a test client with only an RNode interface (no internet):

```
$ rnpath -w 75 <backbone destination>
Path found, destination <…> is 3 hops away via <relay> on RNodeInterface[Test V3]
```

Answered in about 2 s.

## 4. Phone heard over LoRa

Relay path table:

```
<phone LXMF address>  via <phone LXMF address> on RNodeInterface[LoRa Relay]
```

Relay radio: noise floor −95 to −98 dBm, "no interference"; airtime about 2–4 %.
