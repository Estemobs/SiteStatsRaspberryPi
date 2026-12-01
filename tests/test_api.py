import pytest
from fastapi.testclient import TestClient

import db
import transfert_valeur
from config import settings

VALID = {"temperature": 48.3, "cpu_usage": 12.5, "ram_usage": 40.0, "ping_time": 12.3}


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
    assert "48.3" in page.text and "12.3" in page.text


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
    db.insert_measurement(None, 2.0, 3.0, None)
    with db.get_connection() as conn:
        rows = conn.execute("SELECT cpu_usage FROM data").fetchall()
    assert rows == [(2.0,)]
