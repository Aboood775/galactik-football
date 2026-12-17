import json
import socket
import time

from galactik_football.api.discovery import MAGIC, reply_payload, start_responder


def _free_udp_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_responder_answers_the_magic_word_only():
    port = _free_udp_port()
    start_responder(8000, port)
    time.sleep(0.2)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as c:
        c.settimeout(2)
        c.sendto(b"hello", ("127.0.0.1", port))
        c.sendto(MAGIC, ("127.0.0.1", port))
        data, _ = c.recvfrom(256)
    info = json.loads(data)
    assert info["service"] == "galactik-football" and info["port"] == 8000


def test_payload_has_no_secrets():
    info = json.loads(reply_payload(8000, "laptop"))
    assert set(info) == {"service", "name", "port"}
