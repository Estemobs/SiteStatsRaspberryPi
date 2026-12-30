import pytest
from fastapi.testclient import TestClient

import db
import transfert_valeur
from config import settings

VALID = {"host": "pi", "temperature": 48.3, "cpu_usage": 12.5, "ram_usage": 40.0, "ping_time": 12.3}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "test.db"))
    monkeypatch.setattr(settings, "api_token", "secret")
    with TestClient(transfert_valeur.app) as c:
        yield c


def auth(token="secret"):
    return {"Authorization": f"Bearer {token}"}


def test_mesure_acceptee_et_affichee(client):
    r = client.post("/api/measurements", json=VALID, headers=auth())
    assert r.status_code == 200
    page = client.get("/")
    assert "48,3" in page.text and "12,3" in page.text


def test_jeton_invalide(client):
    assert client.post("/api/measurements", json=VALID, headers=auth("faux")).status_code == 401
    assert client.post("/api/measurements", json=VALID).status_code == 401


def test_sans_jeton_serveur(client, monkeypatch):
    monkeypatch.setattr(settings, "api_token", "")
    assert client.post("/api/measurements", json=VALID, headers=auth()).status_code == 503


def test_valeurs_absentes_acceptees(client):
    payload = dict(VALID, temperature=None, ping_time=None)
    assert client.post("/api/measurements", json=payload, headers=auth()).status_code == 200
    assert "—" in client.get("/").text


def test_valeurs_invalides_refusees(client):
    for bad in ({"cpu_usage": "erreur"}, {"ram_usage": 250}, {}):
        payload = dict(VALID, **bad) if bad else {"temperature": 1}
        assert client.post("/api/measurements", json=payload, headers=auth()).status_code == 422


def test_retention(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "r.db"))
    monkeypatch.setattr(settings, "retention_days", 30)
    db.init_db()
    with db.get_connection() as conn:
        conn.execute("INSERT INTO data (cpu_usage, timestamp) VALUES (1, datetime('now', '-40 days'))")
        conn.commit()
    db.insert_measurement("pi", None, 2.0, 3.0, None)
    with db.get_connection() as conn:
        rows = conn.execute("SELECT cpu_usage FROM data").fetchall()
    assert rows == [(2.0,)]


def test_un_bloc_par_machine(client):
    for host, cpu in (("vps", 11.1), ("pi", 22.2), ("vps", 33.3)):
        client.post("/api/measurements", json=dict(VALID, host=host, cpu_usage=cpu), headers=auth())
    assert [(row["host"], row["cpu_usage"]) for row in db.get_latest()] == [("pi", 22.2), ("vps", 33.3)]
    page = client.get("/").text
    assert "22.2" in page and "33.3" in page and "11.1" not in page


def test_nom_de_machine(client):
    sans_nom = {k: v for k, v in VALID.items() if k != "host"}
    assert client.post("/api/measurements", json=sans_nom, headers=auth()).status_code == 200
    assert "Machine distante" in client.get("/").text
    client.post("/api/measurements", json=dict(VALID, host="<b>x</b>"), headers=auth())
    assert "<b>x</b>" not in client.get("/").text
    assert client.post("/api/measurements", json=dict(VALID, host="  "), headers=auth()).status_code == 422


def test_base_vide(client):
    assert "Aucune mesure" in client.get("/").text


def test_migration_d_une_base_1_0(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "db_path", str(tmp_path / "old.db"))
    with db.get_connection() as conn:
        conn.execute("CREATE TABLE data (id INTEGER PRIMARY KEY AUTOINCREMENT, temperature REAL, cpu_usage REAL,"
                     " ram_usage REAL, ping_time REAL, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO data (cpu_usage) VALUES (1)")
        conn.commit()
    db.init_db()
    db.init_db()
    assert [(row["host"], row["cpu_usage"]) for row in db.get_latest()] == [(None, 1.0)]
    db.insert_measurement("pi", None, 2.0, 3.0, None)
    assert [row["host"] for row in db.get_latest()] == ["pi"]
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM data").fetchone() == (2,)


def test_mesure_ancienne_signalee(client):
    client.post("/api/measurements", json=VALID, headers=auth())
    page = client.get("/").text
    assert "Dernière mesure" in page and "ancienne" not in page
    with db.get_connection() as conn:
        conn.execute("UPDATE data SET timestamp = datetime('now', '-61 minutes')")
        conn.commit()
    assert "ancienne" in client.get("/").text


def add_measurement(host, age, temperature):
    with db.get_connection() as conn:
        conn.execute(
            "INSERT INTO data (host, temperature, cpu_usage, ram_usage, ping_time, timestamp)"
            " VALUES (?, ?, 10, 20, NULL, datetime('now', ?))", (host, temperature, age))
        conn.commit()


def test_historique_par_machine_et_par_tranche(client):
    add_measurement("pi", "-3 hours", 40)
    add_measurement("pi", "-3 hours", 50)
    add_measurement("pi", "-1 hours", 60)
    add_measurement("pi", "-2 days", 99)
    add_measurement("vps", "-1 hours", None)
    history = db.get_history(24 * 3600, 300)
    assert [point[1:] for point in history["pi"]] == [[45, 10, 20, None], [60, 10, 20, None]]
    assert all(point[0] % 300 == 0 for point in history["pi"])
    assert [point[1] for point in history["vps"]] == [None]


def test_historique_ignore_les_anciens_messages_d_erreur(client):
    add_measurement("pi", "-1 hours", "erreur vcgencmd")
    add_measurement("pi", "-1 hours", 50)
    assert [point[1] for point in db.get_history(24 * 3600, 300)["pi"]] == [50]


def test_choix_de_la_periode(client):
    add_measurement("pi", "-2 days", 77.7)
    client.post("/api/measurements", json=VALID, headers=auth())
    assert "77.7" not in client.get("/").text
    week = client.get("/?period=7d").text
    assert "77.7" in week and '"?period=7d" aria-current' in week
    assert client.get("/?period=1y").status_code == 422


def test_nom_de_machine_echappe(client):
    client.post("/api/measurements", json={**VALID, "host": '"><script>alert(1)</script>'}, headers=auth())
    assert "<script>alert" not in client.get("/").text
