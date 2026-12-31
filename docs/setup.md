# Setup

## You need

- a Raspberry Pi Pico 2 W and a USB power supply for it
- a USB-A female socket with wires, and the printer's USB cable
- a Linux computer with CUPS and a driver for your printer

## 1. Wire the USB socket

Disconnect the power first.

| USB-A socket | Pico 2 W |
|---|---|
| D+ (usually green) | GP16 |
| D- (usually white) | GP17 |
| 5 V (usually red) | VBUS, pin 40 |
| GND (usually black) | GND |

Wire colours vary, so check them with a multimeter. Keep the data wires short. The printer needs its own power supply: the Pico cannot power it.

## 2. Prepare the Pico

1. Install [CircuitPython for the Pico 2 W](https://circuitpython.org/board/raspberry_pi_pico2_w/).
2. Copy `pico/code.py` and `pico/usb_printer.py` to the `CIRCUITPY` drive.
3. Copy `pico/settings.toml.example` to the drive as `settings.toml`. Fill in your Wi-Fi and a long random token.
4. Move the Pico to its own USB power supply, then connect the printer and turn it on.
5. In your router, give the Pico a fixed address.

Open `http://PICO_ADDRESS/status`. With the printer ready you should see:

```json
{"port_status": "0x18", "paper_empty": false, "error": false, "ok": true}
```

## 3. Add the printer to CUPS

On Debian, Ubuntu or Raspberry Pi OS:

```sh
sudo apt install cups cups-filters avahi-daemon
```

Install your printer's driver too. The Samsung ML-2160 uses `printer-driver-splix`. Then find the driver's name and add the printer:

```sh
lpinfo -m | grep -i ml-2160
sudo sh cups/install.sh PICO_ADDRESS PRINTER_NAME "DRIVER"
```

`DRIVER` is the first part of the line that `lpinfo` shows. The script asks for the token, adds the printer and shares it on your network. It also changes two CUPS settings for every printer on that computer: a failed job is tried again each minute, for up to an hour.

## 4. Print

```sh
lp -d PRINTER_NAME file.pdf
```

On a Mac or iPhone, look for the printer in the normal print window. If a firewall is on, allow TCP port 631 and UDP port 5353 from your home network.
