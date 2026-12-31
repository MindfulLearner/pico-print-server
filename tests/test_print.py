"""Run the real Pico code and the real CUPS backend against a simulated Pico.

    python3 -m unittest discover tests
"""
import os
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
import urllib.error
import urllib.request

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
TOKEN = "test-token"
# a configuration with a storage interface first, then a printer with IN and OUT endpoints
CONFIG = bytes([9, 2, 48, 0, 2, 1, 0, 0xC0, 0,
                9, 4, 0, 0, 1, 8, 6, 80, 0, 7, 5, 0x01, 2, 64, 0, 0,
                9, 4, 1, 0, 2, 7, 1, 2, 0, 7, 5, 0x82, 2, 64, 0, 0, 7, 5, 0x03, 2, 64, 0, 0])


class FakePrinter:
    def __init__(self):
        self.reset()

    def reset(self):
        self.plugged, self.port, self.paper, self.fail = True, 0x18, bytearray(), False

    def set_configuration(self):
        pass

    def ctrl_transfer(self, kind, request, value, index, data, timeout):
        if not self.plugged:
            raise OSError("no device")
        if kind == 0x80:
            data[:] = CONFIG[:len(data)]
        elif (kind, request, index) == (0xA1, 1, 1):
            data[0] = self.port
        else:
            raise OSError("unexpected request")

    def write(self, endpoint, data, timeout):
        if self.fail or not self.plugged:
            raise OSError("write failed")
        assert endpoint == 0x03
        part = data[:700]  # a printer may take less than we offer
        self.paper += part
        return len(part)


class Pool:
    AF_INET, SOCK_STREAM = socket.AF_INET, socket.SOCK_STREAM
    SOL_SOCKET, SO_REUSEADDR = socket.SOL_SOCKET, socket.SO_REUSEADDR
    port, ready = None, threading.Event()

    def __init__(self, radio):
        pass

    def socket(self, *kind):
        class Server(socket.socket):
            def bind(self, address):
                super().bind(("127.0.0.1", 0))
                Pool.port = self.getsockname()[1]

            def listen(self, n):
                super().listen(n)
                Pool.ready.set()
        return Server(*kind)


fake = FakePrinter()
restarts = []


def restart():
    restarts.append(1)
    fake.plugged = True  # restarting brings the printer back


def module(name, **content):
    sys.modules[name] = types.ModuleType(name)
    sys.modules[name].__dict__.update(content)


def setUpModule():
    core = types.SimpleNamespace(find=lambda find_all: [fake] if fake.plugged else [])
    module("usb", core=core)
    module("usb.core", find=core.find)
    module("board", GP16=16, GP17=17)
    module("usb_host", Port=lambda plus, minus: None)
    module("microcontroller", reset=restart)
    module("socketpool", SocketPool=Pool)
    module("wifi", radio=types.SimpleNamespace(ipv4_address="127.0.0.1"))
    os.environ["PRINT_TOKEN"] = TOKEN
    sys.path.insert(0, os.path.join(ROOT, "pico"))
    code = os.path.join(ROOT, "pico", "code.py")
    threading.Thread(target=runpy.run_path, args=(code,), daemon=True).start()
    assert Pool.ready.wait(5)


class PrintTest(unittest.TestCase):
    def setUp(self):
        fake.reset()
        restarts.clear()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.token_file = os.path.join(self.folder.name, "token")
        with open(self.token_file, "w") as f:
            f.write(TOKEN + "\n")

    def backend(self, data, *more, copies="1"):
        env = dict(os.environ, DEVICE_URI=f"picoprint://127.0.0.1:{Pool.port}/",
                   PICOPRINT_TOKEN_FILE=self.token_file, PICOPRINT_RUN_DIR=self.folder.name)
        return subprocess.run([sys.executable, os.path.join(ROOT, "cups", "picoprint"), "1", "me", "job", copies, "", *more],
                              input=data, env=env, capture_output=True, timeout=30)

    def post(self, path, token, data=b"x"):
        request = urllib.request.Request(f"http://127.0.0.1:{Pool.port}{path}", data=data, headers={"X-Token": token})
        try:
            return urllib.request.urlopen(request, timeout=5).status
        except urllib.error.HTTPError as error:
            error.close()
            return error.code

    def test_job_arrives_whole(self):
        job = os.urandom(300_001)
        result = self.backend(job)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(bytes(fake.paper), job)

    def test_copies_of_a_file(self):
        path = os.path.join(self.folder.name, "job")
        with open(path, "wb") as f:
            f.write(b"page")
        self.assertEqual(self.backend(b"", path, copies="3").returncode, 0)
        self.assertEqual(bytes(fake.paper), b"page" * 3)

    def test_out_of_paper_and_error_keep_the_job(self):
        for port, text in ((0x38, b"out of paper"), (0x10, b"reports an error")):
            fake.port = port
            result = self.backend(b"job")
            self.assertEqual(result.returncode, 1)
            self.assertIn(text, result.stderr)
        self.assertEqual(bytes(fake.paper), b"")

    def test_lost_printer_restarts_the_pico_once(self):
        fake.plugged = False
        result = self.backend(b"job")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((len(restarts), bytes(fake.paper)), (1, b"job"))
        fake.plugged = False
        self.assertEqual(self.backend(b"job").returncode, 1)
        self.assertEqual(len(restarts), 1)

    def test_write_failure_then_recovery(self):
        fake.fail = True
        self.assertEqual(self.backend(b"job").returncode, 1)
        fake.fail = False
        self.assertEqual(self.backend(b"job").returncode, 0)

    def test_token_and_bad_requests(self):
        self.assertEqual(self.post("/print", "wrong"), 403)
        self.assertEqual(self.post("/restart", "wrong"), 403)
        self.assertEqual(self.post("/other", TOKEN), 404)
        with socket.create_connection(("127.0.0.1", Pool.port)) as s:
            s.sendall(b"garbage\r\n\r\n")
        self.assertEqual(self.post("/print", TOKEN), 200)
        self.assertEqual((restarts, bytes(fake.paper)), ([], b"x"))


if __name__ == "__main__":
    unittest.main()
