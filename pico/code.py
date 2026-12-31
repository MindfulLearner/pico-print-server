"""Pico print server: receives print data over Wi-Fi and writes it to a USB printer.

    GET  /status    what the printer says (JSON)
    POST /print     body = data already in the printer's own language
    POST /restart   restart the Pico

POST requests need the X-Token header, equal to PRINT_TOKEN in settings.toml.
"""
import json
import os
import time

import board
import microcontroller
import socketpool
import usb_host
import wifi

from usb_printer import Printer

CHUNK = 1024  # the Pico has little memory: everything goes through in small pieces
MAX_HEADERS = 2048

usb_port = usb_host.Port(board.GP16, board.GP17)  # D+, D-
printer = Printer()
token = os.getenv("PRINT_TOKEN") or ""


def read_request(client):
    """Return (method, path, headers, first bytes of the body)."""
    buffer = bytearray(CHUNK)
    data = b""
    while b"\r\n\r\n" not in data:
        n = client.recv_into(buffer)
        if not n or len(data) > MAX_HEADERS:
            raise ValueError("bad request")
        data += bytes(buffer[:n])
    head, body = data.split(b"\r\n\r\n", 1)
    lines = head.decode().split("\r\n")
    method, path = lines[0].split(" ")[:2]
    headers = {}
    for line in lines[1:]:
        name, value = line.split(":", 1)
        headers[name.strip().lower()] = value.strip()
    return method, path, headers, body


def reply(client, code, data):
    body = json.dumps(data).encode()
    head = "HTTP/1.0 %d -\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n"
    message = (head % (code, len(body))).encode() + body
    while message:
        message = message[client.send(message):]


def print_body(client, total, body):
    """Pass the body to the printer while it arrives. Return the bytes written."""
    body = body[:total]
    if body:
        printer.write(body)
    done = len(body)
    buffer = bytearray(CHUNK)
    while done < total:
        n = client.recv_into(buffer, min(CHUNK, total - done))
        if not n:
            break
        printer.write(buffer[:n])
        done += n
    return done


def serve(client):
    client.settimeout(10)
    method, path, headers, body = read_request(client)
    if (method, path) == ("GET", "/status"):
        try:
            reply(client, 200, dict(printer.status(), ok=True))
        except Exception as error:
            reply(client, 503, {"ok": False, "message": str(error) or repr(error)})
    elif method != "POST" or path not in ("/print", "/restart"):
        reply(client, 404, {"ok": False, "message": "not found"})
    elif not token or headers.get("x-token") != token:
        reply(client, 403, {"ok": False, "message": "missing or wrong token"})
    elif path == "/restart":
        reply(client, 200, {"ok": True})
        client.close()
        time.sleep(0.3)
        microcontroller.reset()
    else:
        total = int(headers.get("content-length") or 0)
        if total <= 0:
            reply(client, 400, {"ok": False, "message": "empty body"})
            return
        try:
            done = print_body(client, total, body)
            reply(client, 200, {"ok": done == total, "bytes": done})
        except Exception as error:
            reply(client, 503, {"ok": False, "message": str(error) or repr(error)})


def main():
    pool = socketpool.SocketPool(wifi.radio)
    server = pool.socket(pool.AF_INET, pool.SOCK_STREAM)
    server.setsockopt(pool.SOL_SOCKET, pool.SO_REUSEADDR, 1)
    server.bind(("0.0.0.0", 80))
    server.listen(4)
    print("ready on http://%s/status" % wifi.radio.ipv4_address)
    while True:
        client, _ = server.accept()
        try:
            serve(client)
        except Exception as error:  # one bad request must not stop the server
            print("request failed:", repr(error))
        finally:
            client.close()


main()
