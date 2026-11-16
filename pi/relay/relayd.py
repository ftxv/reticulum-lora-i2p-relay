#!/usr/bin/env python3
"""
reticulum-relay: runs the Reticulum transport instance (what `rnsd` does)
and traces packets so the operator can follow traffic through the relay.

What gets logged (JSON lines in --logdir):
  radio.jsonl  every packet sent/received on an RNode (LoRa) interface:
               direction, packet type, destination, hops, size, RSSI/SNR,
               announce aspect, path-request target, link association.
               Plus packets on ANY interface (e.g. the I2P uplink) that
               involve a watched destination, so a message can be followed
               from LoRa into the backbone and back.
  stats.jsonl  once a minute: per-interface byte counters and deltas,
               airtime, channel load, noise floor, path table size,
               active links.

What is never logged: payloads. Message contents are end-to-end
encrypted; only header metadata is read.

Privacy for an open relay: destinations not in the watch list are
pseudonymised with an HMAC keyed by a random secret that lives only in
memory and rotates every 24 h. Within a day you can see "the same
unknown node did X then Y"; across days, or after a restart, those
pseudonyms can't be linked, and they can't be reversed to real addresses.
"""

import argparse
import collections
import datetime
import hashlib
import hmac
import json
import os
import queue
import secrets
import signal
import sys
import threading
import time

import RNS

PACKET_TYPES = {0: "DATA", 1: "ANNOUNCE", 2: "LINKREQUEST", 3: "PROOF"}
DEST_TYPES = {0: "SINGLE", 1: "GROUP", 2: "PLAIN", 3: "LINK"}
CONTEXTS = {
    v: k for k, v in vars(RNS.Packet).items()
    if k.isupper() and isinstance(v, int) and k not in PACKET_TYPES.values()
    and k not in ("HEADER_1", "HEADER_2", "BROADCAST", "TRANSPORT", "RELAY", "TUNNEL",
                  "PLAIN_MDU", "ENCRYPTED_MDU", "MDU", "HEADER_MAXSIZE", "HEADER_MINSIZE",
                  "IFAC_MIN_SIZE", "TIMEOUT_PER_HOP", "FLAG_SET", "FLAG_UNSET")
}

# Well-known application names, recognised in announces by their name hash.
KNOWN_ASPECTS = [
    "lxmf.delivery", "lxmf.propagation", "nomadnetwork.node",
    "rnstransport.remote.management", "rnstransport.probe",
    "rnstransport.info.blackhole", "rnstransport.discovery.interface",
    "lxst.telephony", "rrc.hub", "call.audio",
]
NAME_HASH_LEN = RNS.Identity.NAME_HASH_LENGTH // 8
KEYSIZE = RNS.Identity.KEYSIZE // 8
DST_LEN = RNS.Reticulum.TRUNCATED_HASHLENGTH // 8


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds")


class Tracer:
    def __init__(self, logdir, watch, redact_others=True):
        self.logdir = logdir
        self.watch = {bytes.fromhex(h): label for h, label in watch.items()}
        self.redact_others = redact_others
        self.aspects = {
            RNS.Identity.full_hash(name.encode())[:NAME_HASH_LEN]: name for name in KNOWN_ASPECTS
        }
        self.links = collections.OrderedDict()  # link_id -> destination_hash
        self.q = queue.Queue(maxsize=10000)
        self.dropped = 0
        self._rotate_secret()
        os.makedirs(logdir, exist_ok=True)

    # ----- privacy -------------------------------------------------------
    def _rotate_secret(self):
        self.secret = secrets.token_bytes(32)
        self.secret_born = time.time()

    def label(self, h):
        if h is None:
            return None
        if h in self.watch:
            return self.watch[h]
        if RNS.Transport.identity and h == RNS.Transport.identity.hash:
            return "relay"
        if not self.redact_others:
            return h.hex()
        if time.time() - self.secret_born > 86400:
            self._rotate_secret()
        return "anon-" + hmac.new(self.secret, h, hashlib.sha256).hexdigest()[:8]

    # ----- packet inspection ----------------------------------------------
    def describe(self, raw, interface, direction):
        p = RNS.Packet(None, raw)
        if not p.unpack():
            return None

        involved = {p.destination_hash}
        ev = {
            "ts": now_iso(),
            "dir": direction,
            "iface": getattr(interface, "name", str(interface)),
            "type": PACKET_TYPES.get(p.packet_type, str(p.packet_type)),
            "dest_type": DEST_TYPES.get(p.destination_type, str(p.destination_type)),
            "context": CONTEXTS.get(p.context, p.context),
            "hops": p.hops,
            "bytes": len(raw),
        }
        if p.transport_id:
            ev["via"] = self.label(p.transport_id)

        target = p.destination_hash

        if p.packet_type == RNS.Packet.ANNOUNCE:
            name_hash = p.data[KEYSIZE:KEYSIZE + NAME_HASH_LEN]
            ev["aspect"] = self.aspects.get(name_hash, "unknown")

        elif p.packet_type == RNS.Packet.LINKREQUEST:
            link_id = RNS.Link.link_id_from_lr_packet(p)
            self.links[link_id] = p.destination_hash
            if len(self.links) > 4000:
                self.links.popitem(last=False)
            ev["link"] = self.label(link_id)

        elif p.destination_type == RNS.Destination.LINK:
            ev["link"] = self.label(p.destination_hash)
            if p.destination_hash in self.links:
                target = self.links[p.destination_hash]
                involved.add(target)

        elif (RNS.Transport.path_request_destination is not None
              and p.destination_hash == RNS.Transport.path_request_destination.hash):
            ev["type"] = "PATH_REQUEST"
            requested = p.data[:DST_LEN]
            involved.add(requested)
            target = requested
            ev["requested"] = self.label(requested)

        ev["dest"] = self.label(target)

        watched = [self.watch[h] for h in involved if h in self.watch]
        if watched:
            ev["watch"] = sorted(set(watched))

        if direction == "rx" and hasattr(interface, "r_stat_rssi"):
            ev["rssi"] = interface.r_stat_rssi
            ev["snr"] = interface.r_stat_snr

        return ev, bool(watched)

    def trace(self, raw, interface, direction):
        try:
            is_radio = type(interface).__name__ == "RNodeInterface"
            if not is_radio and not self.watch:
                return
            result = self.describe(raw, interface, direction)
            if result is None:
                return
            ev, watched = result
            if is_radio or watched:
                self.q.put_nowait(("radio.jsonl", ev))
        except queue.Full:
            self.dropped += 1
        except Exception as e:  # tracing must never break forwarding
            RNS.log(f"[relay-tracer] trace error: {e}", RNS.LOG_DEBUG)

    # ----- stats ------------------------------------------------------------
    def stats_loop(self, reticulum, interval=60):
        last = {}
        while True:
            time.sleep(interval)
            try:
                s = reticulum.get_interface_stats()
                ifaces = []
                for i in s.get("interfaces", []):
                    name = i.get("short_name") or i.get("name")
                    rxb, txb = i.get("rxb", 0), i.get("txb", 0)
                    prev = last.get(name, (rxb, txb))
                    last[name] = (rxb, txb)
                    entry = {
                        "iface": name, "up": bool(i.get("status")),
                        "rxb": rxb, "txb": txb,
                        "rx_delta": rxb - prev[0], "tx_delta": txb - prev[1],
                    }
                    for k in ("airtime_short", "airtime_long", "channel_load_short",
                              "channel_load_long", "noise_floor", "bitrate"):
                        if i.get(k) is not None:
                            entry[k] = i[k]
                    ifaces.append(entry)
                self.q.put_nowait(("stats.jsonl", {
                    "ts": now_iso(),
                    "paths": len(RNS.Transport.path_table),
                    "links": len(RNS.Transport.link_table),
                    "trace_dropped": self.dropped,
                    "interfaces": ifaces,
                }))
            except Exception as e:
                RNS.log(f"[relay-tracer] stats error: {e}", RNS.LOG_DEBUG)

    # ----- writer -------------------------------------------------------------
    def writer_loop(self):
        while True:
            fname, ev = self.q.get()
            batch = collections.defaultdict(list)
            batch[fname].append(ev)
            try:
                while True:
                    f2, e2 = self.q.get_nowait()
                    batch[f2].append(e2)
            except queue.Empty:
                pass
            for f, evs in batch.items():
                with open(os.path.join(self.logdir, f), "a") as fh:
                    for e in evs:
                        fh.write(json.dumps(e, separators=(",", ":")) + "\n")

    # ----- hooks --------------------------------------------------------------
    def install(self):
        T = RNS.Transport
        orig_inbound, orig_transmit = T.inbound, T.transmit
        tracer = self

        def inbound(raw, interface=None, tc=None, ifac_handled=False):
            tracer.trace(raw, interface, "rx")
            return orig_inbound(raw, interface=interface, tc=tc, ifac_handled=ifac_handled)

        def transmit(interface, raw):
            tracer.trace(raw, interface, "tx")
            return orig_transmit(interface, raw)

        T.inbound = staticmethod(inbound)
        T.transmit = staticmethod(transmit)


def main():
    ap = argparse.ArgumentParser(description="Reticulum relay daemon with packet tracing")
    ap.add_argument("--config", required=True, help="Reticulum config directory")
    ap.add_argument("--logdir", default="/var/log/reticulum-relay")
    ap.add_argument("--watch", default="/etc/reticulum-relay/watch.json",
                    help='JSON {"<destination hash hex>": "label", ...}')
    ap.add_argument("--no-redact", action="store_true",
                    help="log real hashes for unwatched destinations (not recommended on a public relay)")
    args = ap.parse_args()

    watch = {}
    if os.path.exists(args.watch):
        with open(args.watch) as fh:
            watch = {k.lower(): v for k, v in json.load(fh).items() if not k.startswith("_")}

    tracer = Tracer(args.logdir, watch, redact_others=not args.no_redact)
    tracer.install()  # before interfaces start, so nothing is missed

    reticulum = RNS.Reticulum(configdir=args.config)
    RNS.log(f"[relay-tracer] tracing to {args.logdir}, watching {len(watch)} destination(s)", RNS.LOG_NOTICE)

    threading.Thread(target=tracer.writer_loop, daemon=True).start()
    threading.Thread(target=tracer.stats_loop, args=(reticulum,), daemon=True).start()

    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *a: stop.set())
    signal.signal(signal.SIGINT, lambda *a: stop.set())
    while not stop.is_set():
        stop.wait(1)
    RNS.exit()


if __name__ == "__main__":
    main()
