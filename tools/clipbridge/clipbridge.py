#!/usr/bin/env python3
"""Deskflow clipboard bridge.

Listens on a Unix domain socket for clipboard text pushed by deskflow-core,
then publishes it to the Wayland selection via wl-copy. This bypasses the
xdg-desktop-portal InputCapture v1 clipboard path, which KDE 6.6.7 does not
support.

Protocol (line-oriented, one JSON object per message):
    {"format": "text", "text": "..."}
    {"format": "html", "text": "..."}
    {"format": "clear"}
"""

import json
import logging
import os
import socket
import subprocess
import sys
import tempfile

SOCKET_PATH = "/run/user/1000/deskflow-clip.sock"
WL_COPY = "/mnt/tools/tools/prefix/bin/wl-copy"
LOG_PATH = "/mnt/tools/tools/deskflow-clipbridge/clipbridge.log"

logging.basicConfig(
    filename=LOG_PATH,
    level=logging.DEBUG,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("clipbridge")


def publish(text: str, fmt: str) -> None:
    """Set the Wayland selection to text via wl-copy."""
    if not text:
        log.info("empty payload, skipping")
        return
    data = text.encode("utf-8", errors="replace")
    log.info("publishing fmt=%s bytes=%d head=%r", fmt, len(data), data[:80])
    try:
        # wl-copy daemonizes and keeps the selection alive in a forked child.
        # Do NOT capture stdout/stderr via PIPE: the child inherits them and
        # keeps the pipe open, making communicate() block until timeout.
        proc = subprocess.run(
            [WL_COPY, "--type", "text/plain;charset=utf-8"],
            input=data,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        if proc.returncode != 0:
            log.error("wl-copy failed rc=%d", proc.returncode)
        else:
            log.info("wl-copy ok")
    except Exception as exc:  # noqa: BLE001
        log.error("wl-copy exception: %s", exc)


def handle(line: bytes) -> None:
    try:
        msg = json.loads(line.decode("utf-8"))
    except Exception as exc:  # noqa: BLE001
        log.warning("bad message: %s", exc)
        return
    fmt = msg.get("format", "text")
    text = msg.get("text", "")
    publish(text, fmt)


def main() -> int:
    env_missing = [k for k in ("WAYLAND_DISPLAY", "XDG_RUNTIME_DIR") if not os.environ.get(k)]
    if env_missing:
        log.error("missing env: %s", ", ".join(env_missing))
        return 1

    if os.path.exists(SOCKET_PATH):
        os.unlink(SOCKET_PATH)

    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCKET_PATH)
    os.chmod(SOCKET_PATH, 0o600)
    srv.listen(4)
    log.info("listening on %s", SOCKET_PATH)

    try:
        while True:
            conn, _ = srv.accept()
            with conn:
                buf = b""
                conn.settimeout(5)
                while True:
                    try:
                        chunk = conn.recv(65536)
                    except socket.timeout:
                        break
                    if not chunk:
                        break
                    buf += chunk
                    if b"\n" in buf:
                        break
                for line in buf.splitlines():
                    if line.strip():
                        handle(line)
    finally:
        try:
            os.unlink(SOCKET_PATH)
        except OSError:
            pass


if __name__ == "__main__":
    sys.exit(main())
