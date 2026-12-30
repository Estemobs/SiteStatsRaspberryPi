"""System measurements, shared by mesure_valeur.py and mesure_valeur_vps.py.

Each measurement returns a ``float``, or ``None`` when it is unavailable: a
missing sensor (VPS without ``vcgencmd``) or a blocked ping must never crash
the collection or write an error message in a numeric column.
"""
import re
import shutil
import subprocess  # nosec B404 - fixed commands, no shell

import psutil

from config import settings

_VCGENCMD_RE = re.compile(r"temp=([-\d.]+)")
_PING_RE = re.compile(r"=\s*[\d.]+/([\d.]+)/")


def parse_vcgencmd(output: str):
    """``temp=48.3'C`` → 48.3"""
    match = _VCGENCMD_RE.search(output or "")
    return float(match.group(1)) if match else None


def parse_ping(output: str):
    """Average latency (ms) from the line ``rtt min/avg/max/mdev = a/b/c/d ms``."""
    match = _PING_RE.search(output or "")
    return float(match.group(1)) if match else None


def get_temperature():
    """CPU temperature in °C: vcgencmd (Raspberry Pi), otherwise the psutil sensors."""
    vcgencmd = shutil.which("vcgencmd")
    if vcgencmd:
        try:
            out = subprocess.run([vcgencmd, "measure_temp"], capture_output=True,  # nosec B603
                                 text=True, timeout=5, check=True).stdout
            value = parse_vcgencmd(out)
            if value is not None:
                return value
        except (OSError, subprocess.SubprocessError):
            pass
    sensors = getattr(psutil, "sensors_temperatures", None)
    if sensors is None:
        return None
    try:
        temps = sensors() or {}
    except OSError:
        return None
    for name in ("cpu_thermal", "coretemp", "k10temp", "zenpower", "acpitz"):
        if temps.get(name):
            return float(temps[name][0].current)
    for entries in temps.values():
        if entries:
            return float(entries[0].current)
    return None


def get_ram_usage_percentage():
    return float(psutil.virtual_memory().percent)


def get_cpu_usage_percentage():
    return float(psutil.cpu_percent(interval=1))


def get_ping_latency(target: str | None = None):
    ping = shutil.which("ping")
    if not ping:
        return None
    try:
        out = subprocess.run([ping, "-c", "4", "-W", "2", target or settings.ping_target],  # nosec B603
                             capture_output=True, text=True, timeout=20, check=False).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_ping(out)


def collect() -> dict:
    return {
        "host": settings.machine_name,
        "temperature": get_temperature(),
        "cpu_usage": get_cpu_usage_percentage(),
        "ram_usage": get_ram_usage_percentage(),
        "ping_time": get_ping_latency(),
    }


def format_report(m: dict) -> str:
    def fmt(value, unit):
        return "unavailable" if value is None else f"{value:g}{unit}"
    return "\n".join([
        f"Machine: {m['host']}",
        f"Temperature: {fmt(m['temperature'], '°')}",
        f"RAM usage: {fmt(m['ram_usage'], '%')}",
        f"CPU usage: {fmt(m['cpu_usage'], '%')}",
        f"Latency (ping): {fmt(m['ping_time'], ' ms')}",
    ])
