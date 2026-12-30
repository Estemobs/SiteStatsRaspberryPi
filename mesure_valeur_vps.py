"""Collecte distante : envoie les mesures au serveur FastAPI (jeton Bearer)."""
import sys

import requests

from config import settings
from mesures import collect, format_report


def main():
    if not settings.api_token:
        sys.exit("API_TOKEN n'est pas défini dans .env : impossible de s'authentifier auprès du serveur.")
    mesures = collect()
    response = requests.post(
        settings.api_url,
        json=mesures,
        headers={"Authorization": f"Bearer {settings.api_token}"},
        timeout=10,
    )
    response.raise_for_status()
    print(format_report(mesures))


if __name__ == "__main__":
    main()
