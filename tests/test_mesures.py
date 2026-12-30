import subprocess

import mesures


PING_OUTPUT = """PING google.com (142.250.1.1) 56(84) bytes of data.
64 bytes from 142.250.1.1: icmp_seq=1 ttl=117 time=12.1 ms

--- google.com ping statistics ---
4 packets transmitted, 4 received, 0% packet loss, time 3004ms
rtt min/avg/max/mdev = 11.802/12.345/13.010/0.402 ms
"""


def test_parse_vcgencmd():
    assert mesures.parse_vcgencmd("temp=48.3'C\n") == 48.3
    assert mesures.parse_vcgencmd("") is None
    assert mesures.parse_vcgencmd("[Errno 2] No such file") is None


def test_parse_ping():
    assert mesures.parse_ping(PING_OUTPUT) == 12.345
    assert mesures.parse_ping("ping: unknown host") is None


def test_temperature_sans_vcgencmd_ni_capteur(monkeypatch):
    # Cas du VPS : l'ancien script plantait (IndexError) ici.
    monkeypatch.setattr(mesures.shutil, "which", lambda name: None)
    monkeypatch.setattr(mesures.psutil, "sensors_temperatures", lambda: {}, raising=False)
    assert mesures.get_temperature() is None


def test_temperature_via_psutil(monkeypatch):
    class Sensor:
        current = 55.0
    monkeypatch.setattr(mesures.shutil, "which", lambda name: None)
    monkeypatch.setattr(mesures.psutil, "sensors_temperatures", lambda: {"coretemp": [Sensor()]}, raising=False)
    assert mesures.get_temperature() == 55.0


def test_ping_en_echec_renvoie_none(monkeypatch):
    def boom(*a, **kw):
        raise subprocess.TimeoutExpired("ping", 20)
    monkeypatch.setattr(mesures.shutil, "which", lambda name: "/bin/ping")
    monkeypatch.setattr(mesures.subprocess, "run", boom)
    assert mesures.get_ping_latency("example.invalid") is None


def test_format_report_gere_les_valeurs_absentes():
    report = mesures.format_report({"host": "pi", "temperature": None, "cpu_usage": 12.5, "ram_usage": 40.0, "ping_time": None})
    assert "Température: indisponible" in report
    assert "CPU: 12.5%" in report
