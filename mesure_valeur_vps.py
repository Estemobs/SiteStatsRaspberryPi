"""Remote collection: sends the measurements to the FastAPI server (Bearer token)."""
import sys

import requests

from config import settings
from mesures import collect, format_report


def main():
    if not settings.api_token:
        sys.exit("API_TOKEN is not set in .env: cannot authenticate with the server.")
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
