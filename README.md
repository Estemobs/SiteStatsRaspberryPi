<div align="center">

<img src="img/logo_raspberry.png" width="90" alt="Raspberry Pi logo">

# SiteStatsRaspberryPi

**Tableau de bord pour surveiller un Raspberry Pi et d'autres machines** — valeurs actuelles et historique de la température, du CPU, de la RAM et de la latence réseau, servis via une petite API FastAPI et stockés en SQLite.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/framework-FastAPI-009688)
![SQLite](https://img.shields.io/badge/database-SQLite-003B57)
![License](https://img.shields.io/badge/config-.env-lightgrey)

<img src="img/screenshot.png" width="700" alt="Aperçu du tableau de bord (données de démonstration)">

</div>

## Sommaire

- [Fonctionnement](#fonctionnement)
- [Configuration (.env)](#configuration-env)
- [Installation](#installation)
- [Lancer le projet](#lancer-le-projet)
- [État du projet](#état-du-projet)

## Fonctionnement

| Fichier | Rôle |
|---|---|
| `transfert_valeur.py` | Serveur **FastAPI** : sert le tableau de bord (`GET /`) et reçoit les mesures (`POST /api/measurements`, protégé par jeton) |
| `mesures.py` | Collecte commune (température, CPU, RAM, ping) — une mesure indisponible vaut `None` au lieu de faire planter le script |
| `mesure_valeur.py` | À lancer **sur la même machine** que le serveur (le Pi lui-même) — écrit directement dans SQLite |
| `mesure_valeur_vps.py` | À lancer **depuis une machine distante** — envoie ses mesures au serveur en HTTP, authentifié par jeton |
| `db.py` | Accès à la base **SQLite** (table `data`, purge automatique au-delà de `RETENTION_DAYS`) |
| `config.py` | Charge toute la configuration depuis `.env` — aucun identifiant en dur dans le code |
| `adminPI.html` | Template Jinja2 du tableau de bord |
| `assets/dashboard.js` | Courbes et actualisation automatique, sans bibliothèque externe |

```
┌────────────────────┐        direct (SQLite)        ┌──────────────────────┐
│  mesure_valeur.py   │ ─────────────────────────────▶│                      │
│  (sur le Pi)        │                                │  transfert_valeur.py │──▶ GET / (dashboard)
└────────────────────┘                                │  (serveur FastAPI)   │
                                                        │                      │
┌────────────────────┐   HTTP POST + jeton Bearer      │                      │
│ mesure_valeur_vps.py│ ─────────────────────────────▶│                      │
│  (machine distante)  │                                └──────────────────────┘
└────────────────────┘
```

## Configuration (.env)

Aucun secret n'est stocké dans le code. Copiez `.env.example` en `.env` et renseignez vos valeurs :

```bash
cp .env.example .env
```

```
DB_PATH=data.db
API_HOST=0.0.0.0
API_PORT=2006
API_TOKEN=            # générez-en un: python -c "import secrets; print(secrets.token_hex(32))"
API_URL=http://localhost:2006/api/measurements
MACHINE_NAME=         # nom affiché pour cette machine (vide = nom d'hôte)
PING_TARGET=google.com
STALE_MINUTES=60      # au-delà, la mesure est signalée comme ancienne
RETENTION_DAYS=30     # conservation des mesures (0 = illimitée)
```

La température est lue via `vcgencmd` sur un Raspberry Pi, et via les capteurs du
noyau (`psutil`) ailleurs ; sur une machine sans capteur (VPS), elle est simplement
affichée comme « — ».

`.env` est ignoré par git (voir `.gitignore`) et ne doit jamais être commité.

- Sur la machine qui héberge le serveur **et** `mesure_valeur.py` : renseignez `DB_PATH` et `API_TOKEN`.
- Sur une machine distante qui exécute `mesure_valeur_vps.py` : renseignez `API_URL` (adresse publique du serveur) et le même `API_TOKEN` que le serveur.

Le tableau de bord affiche un bloc par machine, avec l'heure de sa dernière mesure et une courbe par valeur sur 24 h, 7 jours ou 30 jours. Les points sont des moyennes (5 min, 30 min ou 2 h selon la période) ; une courbe s'interrompt quand la collecte s'est arrêtée. La page s'actualise seule toutes les minutes ; la précision dépend de la fréquence de votre tâche cron. Si deux machines portent le même nom d'hôte, donnez-leur des `MACHINE_NAME` différents.

**Mise à jour depuis la version 1.0** : la colonne `host` est ajoutée à la base au premier démarrage. Les anciennes mesures ne disent pas de quelle machine elles viennent : elles restent en base, mais ne s'affichent plus dès qu'une machine nommée envoie une mesure. Mettez aussi à jour les machines distantes ; sinon elles apparaissent sous le nom « Machine distante ».

## Installation

```bash
git clone https://github.com/Estemobs/SiteStatsRaspberryPi.git
cd SiteStatsRaspberryPi
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis éditez .env
```

## Lancer le projet

1. **Démarrez le serveur** (crée aussi la base SQLite si besoin) :
   ```bash
   python transfert_valeur.py
   ```

2. **Collectez des données** :
   - Depuis le Raspberry Pi / la machine du serveur :
     ```bash
     python mesure_valeur.py
     ```
   - Depuis un serveur distant :
     ```bash
     python mesure_valeur_vps.py
     ```

3. **Ouvrez le tableau de bord** : [http://localhost:2006](http://localhost:2006)

> Astuce : planifiez `mesure_valeur.py` (ou `mesure_valeur_vps.py`) via une tâche cron pour une mise à jour périodique des mesures.

## Tests

```bash
pip install -r requirements-dev.txt
ruff check . && pytest -q
```

## État du projet

Les fonctionnalités décrites ci-dessus sont livrées.
Aucun ticket fonctionnel ouvert ; les mises à jour de dépendances sont automatisées par Renovate.
