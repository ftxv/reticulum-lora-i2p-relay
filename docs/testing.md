# Testing

An interface showing **Up**, rising RX counters, or a map listing isn't proof of a working route. Each test below checks real delivery, or a route answered over the air.

| # | Test | Status |
|---|---|---|
| 1 | Relay sandbox: kernel enforces loopback-only networking | ✅ Passed |
| 2 | Uplink: I2P tunnels to backbone transports, remote routes learned | ✅ Passed |
| 3 | Radio path: radio-only client gets a backbone route answered by the relay over LoRa | ✅ Passed |
| 4 | Phone announce heard by the relay over LoRa | ✅ Passed |
| 5 | Phone ↔ laptop LXMF message and reply through the relay | ⏳ In progress |
| 6 | Radio-only device ↔ internet contact over the backbone | ⏳ Not started |
| 7 | Uplink outage: stop i2pd → remote delivery stops; restart → resumes | ⏳ Not started |
| 8 | Reboot persistence: power-cycle the relay, repeat test 5 | ⏳ Not started |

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

After restarting i2pd, both tunnels re-established on their own within about a minute.

About 350 paths were in the relay's table about 20 minutes after first start, all learned over I2P. The table keeps growing as announces arrive. About 1.5 hours in:

```
$ relay-trace --stats
10:45:20.407  paths=1278  links=3  trace_dropped=0
```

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

### Bonus capture: a link through the relay to a remote destination

Unedited `relay-trace` output (2026-11-16, Pi clock in UTC). A device near the relay (RSSI −59 dBm) opens a Reticulum link through it (`via=relay`), runs a request/response over the link and closes it. The link proof and the response come back with `hops=3`: the destination is three hops from the relay. The relay has only LoRa and I2P interfaces, and no other Reticulum transport node is in radio range (see the [build log](build-log.md#3-no-gateway-in-range-so-build-one)), so the destination is on the far side of the I2P uplink. The 10:38:47 line is an unrelated backbone announce being rebroadcast over LoRa. The destination is pseudonymised by the tracer, so which service it was can't be identified from the log, by design.

```
10:38:42.403 ⇦ RX LoRa Relay LINKREQUEST                anon-74fb6669  hops=0  102B link=anon-551031df via=relay rssi=-59 snr=10.5
10:38:43.453 ⇨ TX LoRa Relay PROOF [LRPROOF]            anon-74fb6669  hops=3  118B link=anon-551031df
10:38:47.265 ⇨ TX LoRa Relay ANNOUNCE lxmf.delivery     anon-6ad1d0e9  hops=3  253B via=relay
10:38:48.367 ⇦ RX LoRa Relay DATA [LRRTT]               anon-74fb6669  hops=0   83B link=anon-551031df rssi=-63 snr=10.0
10:38:49.281 ⇦ RX LoRa Relay DATA [LINKIDENTIFY]        anon-74fb6669  hops=0  211B link=anon-551031df rssi=-62 snr=10.75
10:38:49.695 ⇦ RX LoRa Relay DATA [REQUEST]             anon-74fb6669  hops=0   99B link=anon-551031df rssi=-59 snr=11.0
10:38:50.780 ⇨ TX LoRa Relay DATA [RESPONSE]            anon-74fb6669  hops=3   99B link=anon-551031df
10:38:52.447 ⇦ RX LoRa Relay DATA [LINKCLOSE]           anon-74fb6669  hops=0   99B link=anon-551031df rssi=-64 snr=10.5
```

