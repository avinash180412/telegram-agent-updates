"""Atomic local settings with per-user DPAPI encryption on Windows."""

import json
import os
import tempfile

PREFIX = b"DPAPI1:"


def write_config(path, data):
    payload = json.dumps(data).encode()
    if os.name == "nt":
        import win32crypt

        payload = PREFIX + win32crypt.CryptProtectData(
            payload, None, None, None, None, 1
        )
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as f:
        f.write(payload)
    os.replace(f.name, path)


def read_config(path):
    payload = path.read_bytes()
    if payload.startswith(PREFIX):
        import win32crypt

        payload = win32crypt.CryptUnprotectData(
            payload[len(PREFIX) :], None, None, None, 1
        )[1]
    return json.loads(payload)
