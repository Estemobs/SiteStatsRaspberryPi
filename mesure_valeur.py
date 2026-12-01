"""Collecte locale : à lancer sur la machine qui héberge le serveur (écrit dans SQLite)."""
import db
from mesures import collect, format_report


def main():
    mesures = collect()
    db.init_db()
    db.insert_measurement(**mesures)
    print(format_report(mesures))


if __name__ == "__main__":
    main()
