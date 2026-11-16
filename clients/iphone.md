# iPhone client (Ratspeak)

1. Install Ratspeak (TestFlight build) and let it create an identity. Your LXMF address appears at the top, e.g. `Ratspeak.org-xxxxxx`.
2. Power the phone's Heltec V3 (RNode firmware) and add it under **Connections → Radio → +** over Bluetooth. iOS asks for the 6-digit PIN shown on the V3's screen.
   - If the iOS pairing prompt never appears: install **nRF Connect**, connect to the RNode, and enable notifications on the **UART TX** characteristic. That triggers the PIN prompt; afterwards Ratspeak connects normally.
3. **Edit LoRa Device** and set:

| Field | Value |
|---|---|
| Band / Region | Americas (915 MHz) |
| Frequency | 915.000 MHz |
| Preset | Custom radio parameters (start from "Medium Fast") |
| Bandwidth | 250 kHz |
| Spreading factor | 9 |
| Coding rate | 5 |
| TX power | 21 dBm |

4. Leave **Internet/TCP**, **Bluetooth Peer** and **Local Network** empty, so Radio is the only connection.
5. Tap **Announce**. The relay's trace shows the announce arrive (`relay-trace -f`).

Ratspeak can't set an IFAC network name or passphrase on radio interfaces (v1.1.0), which is why the relay's radio link is open. See [../docs/architecture.md](../docs/architecture.md#why-the-radio-link-is-open-no-ifac).
