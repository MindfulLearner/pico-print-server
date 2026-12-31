# Pico print server

Put an old USB printer on your network with a Raspberry Pi Pico 2 W. Print from a Mac, an iPhone or a Linux computer, without a cable to the printer.

We built it to keep a working Samsung ML-2160 laser printer out of the bin.

## How it works

1. You print as usual, and a computer running [CUPS](https://openprinting.github.io/cups/) converts the page to the printer's own language.
2. CUPS sends the result to the Pico over Wi-Fi.
3. The Pico writes it to the printer over USB, one kilobyte at a time.

The Pico is too small to convert pages, so you need a Linux computer that stays on, such as a Raspberry Pi or a home server.

## What has been tested

- **On paper:** our home version, on a Pico 2 W with CircuitPython 10.3.2 and a Samsung ML-2160.
- **In simulation only:** the code in this repository, which is a cleaned-up rewrite of that version. The tests run it against a simulated Pico and printer.
- **Not tested:** other printers. It should work with USB printers that have a CUPS driver and only need to receive data. If you try one, please open an issue and tell us how it went.

[Set it up](docs/setup.md) | [Fix a problem](docs/troubleshooting.md)

## Security

Use it on your home network only. Printing and restarting need a token, but the connection is plain HTTP. Do not expose the Pico to the internet.

## License

[MIT](LICENSE). Written with help from an AI assistant.
