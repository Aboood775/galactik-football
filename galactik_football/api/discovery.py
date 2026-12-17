"""Let the app find this laptop on the same Wi-Fi without typing an address.

The phone sends a UDP broadcast ``GALACTIK_DISCOVER`` to the discovery port; every server
on the network answers with a small JSON (name + HTTP port). The phone then uses the
sender's IP. Nothing is sent unless asked, and the answer holds no secrets.
"""

from __future__ import annotations

import json
import logging
import socket
import threading

log = logging.getLogger(__name__)

MAGIC = b"GALACTIK_DISCOVER"


def lan_addresses() -> list[str]:
    """IPv4 addresses of this machine on local networks (best effort, no external traffic)."""
    ips: set[str] = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(str(info[4][0]))
    except OSError:
        pass
    # the interface the OS would use for outbound traffic (UDP connect sends nothing)
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            ips.add(s.getsockname()[0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127.") and not ip.startswith("169.254."))


def reply_payload(http_port: int, name: str | None = None) -> bytes:
    return json.dumps(
        {"service": "galactik-football", "name": name or socket.gethostname(), "port": http_port}
    ).encode()


def start_responder(http_port: int, discovery_port: int) -> threading.Thread:
    """Answer discovery broadcasts in a daemon thread."""

    def run() -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("0.0.0.0", discovery_port))
        except OSError as e:
            log.warning("discovery disabled, port %d busy: %s", discovery_port, e)
            return
        payload = reply_payload(http_port)
        while True:
            try:
                data, addr = sock.recvfrom(256)
            except OSError:
                return
            if data.strip() == MAGIC:
                sock.sendto(payload, addr)

    t = threading.Thread(target=run, name="discovery", daemon=True)
    t.start()
    return t
