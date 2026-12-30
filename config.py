import os
import socket

from dotenv import load_dotenv

load_dotenv()


class Settings:
    db_path: str = os.getenv("DB_PATH", "data.db")
    host: str = os.getenv("API_HOST", "0.0.0.0")
    port: int = int(os.getenv("API_PORT", "2006"))
    api_token: str = os.getenv("API_TOKEN", "")
    api_url: str = os.getenv("API_URL", "http://localhost:2006/api/measurements")
    ping_target: str = os.getenv("PING_TARGET", "google.com")
    # Nom affiché pour cette machine (64 caractères au plus, limite de l'API)
    machine_name: str = (os.getenv("MACHINE_NAME", "").strip() or socket.gethostname())[:64]
    # Âge en minutes à partir duquel une mesure est signalée comme ancienne
    stale_minutes: int = int(os.getenv("STALE_MINUTES", "60"))
    # Durée de conservation des mesures en jours (0 = illimitée)
    retention_days: int = int(os.getenv("RETENTION_DAYS", "30"))


settings = Settings()
