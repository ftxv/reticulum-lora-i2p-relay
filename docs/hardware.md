# Hardware

| Qty | Item | Price (USD, Oct 2026) | Notes |
|---:|---|---:|---|
| 3 | [Heltec WiFi LoRa 32 V3](https://heltec.org/project/wifi-lora-32-v3/), 902–928 MHz, no shell | $17.90 each | ESP32-S3 + SX1262. Supplied antenna used |
| 1 | [Raspberry Pi 3 Model A+](https://www.raspberrypi.com/products/raspberry-pi-3-model-a-plus/) | $25.00 | 512 MB RAM is plenty for Reticulum + i2pd |
| 1 | 32 GB microSD with Raspberry Pi OS | $19.95 | Raspberry Pi OS 13 "trixie" |
| 2 | USB-A to USB-C data cables | $4.95 each | Relay and laptop radios |
| 1 | USB-A to micro-USB power cable | $1.95 | **Use a short, thick one** (see below) |
| | **Total** | **~$110** | Plus a 5 V / 2.4 A+ power source |

Re-used: iPhone 15, a Linux laptop, and a USB power bank for the relay.

## Build photos

![A Heltec WiFi LoRa 32 V3, zip-tied and powered over USB-C from a power bank, next to a Raspberry Pi 3 in a clear case. The Pi's Heltec V3 shows LORA MODE 0 on its OLED, with an SMA antenna through the lid and a red power LED on.](images/assembled-build.jpg)

*Assembled build: a Heltec V3 running from a USB power bank, next to the Raspberry Pi 3 relay in a clear case. The relay's V3 shows "LORA MODE 0".*

![An unboxed Raspberry Pi 3 on its official box, a screw and standoff assortment kit, and a static-shielding bag.](images/components.jpg)

*Parts before assembly: the Raspberry Pi 3, a screw and standoff kit, and a static-shielding bag.*

## Power: lessons learned

The Pi 3 A+ wants 5.1 V at 2.5 A. With a thin 1 m micro-USB cable from a 5 V / 2.4 A power bank, the Pi **reboot-looped**: the kernel logged `Undervoltage detected!` about 17 s into every boot, as Wi-Fi started, and the board reset. A shorter, thicker cable took it from constant under-voltage to zero under-voltage readings with the radio attached. The official Raspberry Pi 12.5 W micro-USB supply is the reliable choice for 24/7 operation.

Check at any time with:

```bash
vcgencmd get_throttled     # 0x0 = never under-volted; bit 0 = under-voltage now; bit 16 = has happened since boot
```

## Radio firmware

All three boards were flashed and provisioned with:

```bash
rnodeconf --autoinstall     # choose "Heltec LoRa32 v3", band "915 MHz"
rnodeconf /dev/ttyUSB0 -i   # verify: Heltec LoRa32 v3, firmware 1.86, SX1262, signature validated
```

Two of the boards arrived with firmware present but an unprovisioned EEPROM. They showed **"LoRa Error"** on screen and didn't answer `rnodeconf -i` until `--autoinstall` provisioned them.
