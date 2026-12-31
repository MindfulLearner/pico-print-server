"""Talk to a USB printer through the Pico's USB host port."""
import usb.core

PRINTER_CLASS = 7
TIMEOUT = 1000  # ms
WRITE_TIMEOUT = 15000  # ms: the printer makes us wait while it warms up


class PrinterError(Exception):
    pass


def _configuration(device):
    header = bytearray(9)
    device.ctrl_transfer(0x80, 6, 0x0200, 0, header, TIMEOUT)
    data = bytearray(header[2] | header[3] << 8)
    device.ctrl_transfer(0x80, 6, 0x0200, 0, data, TIMEOUT)
    return data


def find_endpoint(data):
    """Return (interface, bulk OUT endpoint) of the printer interface, or None."""
    i = 0
    interface = None
    while i + 1 < len(data) and data[i]:
        if data[i + 1] == 4:  # interface descriptor
            interface = data[i + 2] if data[i + 5] == PRINTER_CLASS else None
        elif data[i + 1] == 5 and interface is not None:  # endpoint descriptor
            if data[i + 3] & 3 == 2 and not data[i + 2] & 0x80:
                return interface, data[i + 2]
        i += data[i]
    return None


class Printer:
    def __init__(self):
        self.device = None

    def _connect(self):
        if self.device is not None:
            return
        for device in usb.core.find(find_all=True):
            found = find_endpoint(_configuration(device))
            if found:
                device.set_configuration()
                self.interface, self.endpoint = found
                self.device = device
                return
        raise PrinterError("no USB printer found")

    def status(self):
        """Ask the printer how it is (USB printer class GET_PORT_STATUS)."""
        self._connect()
        port = bytearray(1)
        try:
            self.device.ctrl_transfer(0xA1, 1, 0, self.interface, port, TIMEOUT)
        except Exception:
            self.device = None  # unplugged or restarted: look for it again next time
            raise
        return {
            "port_status": "0x%02X" % port[0],
            "paper_empty": bool(port[0] & 0x20),
            "error": not port[0] & 0x08,
        }

    def write(self, data):
        self._connect()
        try:
            sent = 0
            while sent < len(data):
                n = self.device.write(self.endpoint, bytes(data[sent:]), WRITE_TIMEOUT)
                if not n:
                    raise PrinterError("the printer stopped accepting data")
                sent += n
        except Exception:
            self.device = None
            raise
