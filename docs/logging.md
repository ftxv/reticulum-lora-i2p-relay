# Relay logging and the packet tracer

The relay runs [`relayd.py`](../pi/relay/relayd.py) instead of the stock `rnsd`. It starts the same Reticulum transport instance, then wraps the two functions every packet passes through, `Transport.inbound` and `Transport.transmit`, to record header metadata. The wrapper never changes or delays forwarding; a tracing error is swallowed and logged at debug level.

## Three log streams

| Stream | Where | What |
|---|---|---|
| Reticulum log | `journalctl -u reticulum-relay` | Interface up/down, serial and I2P tunnel events, errors (verbose level) |
| Packet trace | `/var/log/reticulum-relay/radio.jsonl` | One JSON line per packet on the LoRa interface, plus any packet on any interface that involves a watched device |
| Stats | `/var/log/reticulum-relay/stats.jsonl` | Every 60 s: per-interface bytes and deltas, airtime, channel load, noise floor, path-table size, active links |

## A trace record (example)

```json
{"ts":"2026-11-16T18:41:07.412+00:00","dir":"rx","iface":"LoRa Relay","type":"ANNOUNCE",
 "dest_type":"SINGLE","context":"NONE","hops":0,"bytes":254,"aspect":"lxmf.delivery",
 "dest":"phone","watch":["phone"],"rssi":-61,"snr":9.5}
```

| Field | Meaning |
|---|---|
| `dir` | `rx` received / `tx` transmitted by the relay |
| `type` | `ANNOUNCE`, `PATH_REQUEST`, `LINKREQUEST`, `PROOF` or `DATA` |
| `aspect` | For announces: the application, recognised by name hash (`lxmf.delivery`, `lxmf.propagation`, `nomadnetwork.node`, …) |
| `context` | Reticulum packet context, e.g. `LRPROOF`, `RESOURCE`, `PATH_RESPONSE`, `KEEPALIVE` |
| `dest` | Destination label: a name from your watch list, `relay`, or a pseudonym `anon-xxxxxxxx` |
| `requested` | For path requests: which destination is being looked for |
| `link` | For link traffic: the link pseudonym. Packets on a link are attributed to the destination the link was opened to |
| `via` | Transport node a packet is addressed through |
| `rssi`, `snr` | Signal quality of received radio packets, reported by the RNode |
| `watch` | Present when the packet involves one of your own devices |

## Following your own messages

Put your devices' LXMF delivery addresses in `/etc/reticulum-relay/watch.json`:

```json
{ "<32-hex address of phone>": "phone", "<32-hex address of laptop>": "laptop" }
```

Then:

```bash
relay-trace -f -w      # live, only your devices
relay-trace -n 200     # last 200 radio packets
relay-trace --stats    # latest interface stats
```

Packets involving watched devices are traced on **every** interface, so a message from the radio-only phone to an internet contact shows up as LoRa RX followed by I2P TX.

## Privacy of other users

This is an open relay, so most of the traffic belongs to strangers.

- **No payloads:** only the packet header and the announce name hash are read.
- **Pseudonyms:** destinations not on the watch list are logged as `anon-` + HMAC-SHA256(key, hash), truncated. The key is 32 random bytes generated at start-up, held only in memory, and replaced every 24 hours. Pseudonyms are consistent within a day, so patterns stay visible, but they can't be reversed, and can't be linked across days or restarts.
- **Retention:** logrotate runs daily and keeps 7 compressed days.
- **Access:** log files are `0640 rns:rns`. Only the relay account and the admin (added to group `rns`) can read them.
- `--no-redact` exists for lab use, and isn't recommended on a public relay.
