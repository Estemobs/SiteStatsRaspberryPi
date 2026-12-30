"""Local collection: run it on the machine that hosts the server (writes to SQLite)."""
import db
from mesures import collect, format_report


def main():
    mesures = collect()
    db.init_db()
    db.insert_measurement(**mesures)
    print(format_report(mesures))


if __name__ == "__main__":
    main()
