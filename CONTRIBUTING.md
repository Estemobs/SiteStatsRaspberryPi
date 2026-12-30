# Contributing

Thank you for helping with SiteStatsRaspberryPi!

## Development

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit .env
```

## Start

```bash
python transfert_valeur.py        # FastAPI server (dashboard)
python mesure_valeur.py           # local collection
python mesure_valeur_vps.py       # remote collection
```

## Checks before a PR

```bash
python -m compileall -q .
```

## Pull requests

1. Describe the problem you solved and test locally.
2. Keep the PR small and focused.
3. Reference the related issue in the description.

## License

This project is under the MIT license.
