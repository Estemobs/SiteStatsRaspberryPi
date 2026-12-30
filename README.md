<div align="center">

<img src="img/logo_raspberry.png" width="90" alt="Raspberry Pi logo">

# SiteStatsRaspberryPi

**Dashboard to monitor a Raspberry Pi and other machines**: current values and history of the temperature, CPU, RAM and network latency, served by a small FastAPI API and stored in SQLite.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)
![SQLite](https://img.shields.io/badge/database-SQLite-003B57)
![License](https://img.shields.io/badge/config-.env-lightgrey)

<img src="img/dashboard.png" width="700" alt="Dashboard preview (demo data)">

</div>

## Contents

- [How it works](#how-it-works)
- [Configuration (.env)](#configuration-env)
- [Installation](#installation)
- [Run the project](#run-the-project)
- [Project status](#project-status)

## How it works

| File | Role |
|---|---|
| `transfert_valeur.py` | **FastAPI** server: serves the dashboard (`GET /`) and receives the measurements (`POST /api/measurements`, protected by a token) |
| `mesures.py` | Shared collection (temperature, CPU, RAM, ping); an unavailable measurement is `None` instead of crashing the script |
| `mesure_valeur.py` | Run it **on the same machine** as the server (the Pi itself); writes directly to SQLite |
| `mesure_valeur_vps.py` | Run it **on a remote machine**; sends its measurements to the server over HTTP, authenticated by a token |
| `db.py` | Access to the **SQLite** database (table `data`, automatic purge after `RETENTION_DAYS`) |
| `config.py` | Loads the whole configuration from `.env`; no credentials in the code |
| `adminPI.html` | Jinja2 template of the dashboard |
| `assets/dashboard.js` | Charts and automatic refresh, without any external library |

```
┌───────────────────────┐        direct (SQLite)         ┌────────────────────────┐
│ mesure_valeur.py      │ ─────────────────────────────▶ │                        │
│ (on the Pi)           │                                │ transfert_valeur.py    │──▶ GET / (dashboard)
└───────────────────────┘                                │ (FastAPI server)       │
                                                         │                        │
┌───────────────────────┐    HTTP POST + Bearer token    │                        │
│ mesure_valeur_vps.py  │ ─────────────────────────────▶ │                        │
│ (remote machine)      │                                └────────────────────────┘
└───────────────────────┘
```

## Configuration (.env)

No secret is stored in the code. Copy `.env.example` to `.env` and fill in your values:

```bash
cp .env.example .env
```

```
DB_PATH=data.db
API_HOST=0.0.0.0
API_PORT=2006
API_TOKEN=            # generate one: python -c "import secrets; print(secrets.token_hex(32))"
API_URL=http://localhost:2006/api/measurements
MACHINE_NAME=         # name shown for this machine (empty = host name)
PING_TARGET=google.com
STALE_MINUTES=60      # beyond this, the measurement is marked as old
RETENTION_DAYS=30     # how long measurements are kept (0 = forever)
```

The temperature is read with `vcgencmd` on a Raspberry Pi, and from the kernel's
sensors (`psutil`) elsewhere; on a machine without a sensor (VPS), it is simply
shown as "—".

`.env` is ignored by Git (see `.gitignore`) and must never be committed.

- On the machine that hosts the server **and** `mesure_valeur.py`: set `DB_PATH` and `API_TOKEN`.
- On a remote machine that runs `mesure_valeur_vps.py`: set `API_URL` (public address of the server) and the same `API_TOKEN` as the server.

The dashboard shows one block per machine, with the time of its last measurement and one chart per value over 24 hours, 7 days or 30 days. The points are averages (5 min, 30 min or 2 h depending on the period); a line breaks where the collection stopped. The page refreshes itself every minute; the precision depends on how often your cron job runs. If two machines have the same host name, give them different `MACHINE_NAME` values.

**Updating from version 1.0**: the `host` column is added to the database on first start. The old measurements do not say which machine they come from: they stay in the database, but are no longer shown once a named machine sends a measurement. Update the remote machines too; otherwise they appear as "Remote machine".

## Installation

```bash
git clone https://github.com/Estemobs/SiteStatsRaspberryPi.git
cd SiteStatsRaspberryPi
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit .env
```

## Run the project

1. **Start the server** (also creates the SQLite database if needed):
   ```bash
   python transfert_valeur.py
   ```

2. **Collect data**:
   - On the Raspberry Pi / the server's machine:
     ```bash
     python mesure_valeur.py
     ```
   - On a remote server:
     ```bash
     python mesure_valeur_vps.py
     ```

3. **Open the dashboard**: [http://localhost:2006](http://localhost:2006)

> Tip: schedule `mesure_valeur.py` (or `mesure_valeur_vps.py`) with cron to update the measurements regularly.

## Tests

```bash
pip install -r requirements-dev.txt
ruff check . && pytest -q
```

## Project status

The features described above are available.
Renovate automates the dependency updates.
