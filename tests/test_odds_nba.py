"""Tests del colector de The Odds API con respuestas simuladas (sin red ni clave real)."""
import csv
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import odds_nba as O  # noqa: E402

EVENTOS = [
    {"id": "e1", "commence_time": "2026-12-14T00:10:00Z", "home_team": "Denver Nuggets", "away_team": "Utah Jazz"},
    {"id": "e2", "commence_time": "2026-12-14T03:00:00Z", "home_team": "LA Lakers", "away_team": "Boston Celtics"},
    {"id": "e3", "commence_time": "2026-12-20T03:00:00Z", "home_team": "X", "away_team": "Y"},
]
EV1 = {"id": "e1", "commence_time": "2026-12-14T00:10:00Z", "home_team": "Denver Nuggets", "away_team": "Utah Jazz",
       "bookmakers": [{"key": "draftkings", "title": "DraftKings", "markets": [
           {"key": "player_points_rebounds_assists", "last_update": "2026-12-13T18:00:00Z", "outcomes": [
               {"name": "Over", "description": "Nikola Jokic", "price": 1.87, "point": 52.5},
               {"name": "Under", "description": "Nikola Jokic", "price": 1.95, "point": 52.5}]},
           {"key": "player_points", "outcomes": [{"name": "Over", "description": "Nikola Jokic", "price": 1.9, "point": 29.5}]},
       ]}]}


class Resp:
    def __init__(self, data, restantes, ultimo):
        self.status_code, self._d, self.text = 200, data, ""
        self.headers = {"x-requests-remaining": str(restantes), "x-requests-used": "0", "x-requests-last": str(ultimo)}

    def json(self):
        return self._d


class HttpFalso:
    def __init__(self, restantes=500):
        self.restantes, self.llamadas = restantes, []

    def get(self, url, params, timeout):
        assert params["apiKey"] == "CLAVE-DE-PRUEBA"
        self.llamadas.append(url)
        if url.endswith("/events"):
            return Resp(EVENTOS, self.restantes, 0)
        self.restantes -= 3
        return Resp(EV1 if "/e1/" in url else {**EV1, "id": "e2", "bookmakers": []}, self.restantes, 3)


def test_snapshot_guarda_lineas_y_respeta_presupuesto(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "DIR_SALIDA", str(tmp_path))
    monkeypatch.setattr(O, "ESTADO", str(tmp_path / "_uso.json"))
    http = HttpFalso()
    ruta = O.snapshot("CLAVE-DE-PRUEBA", ahora=datetime(2026, 12, 13, 18, tzinfo=timezone.utc), http=http, log=lambda *a: None)
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    assert len(filas) == 1  # solo PRA (player_points no esta en los mercados pedidos)
    f = filas[0]
    assert (f["jugador"], f["mercado"], f["linea"], f["over"], f["under"]) == ("Nikola Jokic", "PRA", "52.5", "1.87", "1.95")
    assert len(http.llamadas) == 3  # events + 2 partidos del dia (e3 es de otra semana)
    # segunda corrida el mismo dia: no gasta
    assert O.snapshot("CLAVE-DE-PRUEBA", ahora=datetime(2026, 12, 13, 20, tzinfo=timezone.utc), http=http,
                      log=lambda *a: None) is None
    assert len(http.llamadas) == 3
    assert "CLAVE-DE-PRUEBA" not in open(ruta, encoding="utf-8").read()


def test_freno_por_creditos(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "DIR_SALIDA", str(tmp_path))
    monkeypatch.setattr(O, "ESTADO", str(tmp_path / "_uso.json"))
    http = HttpFalso(restantes=12)
    O.snapshot("CLAVE-DE-PRUEBA", ahora=datetime(2026, 12, 13, 18, tzinfo=timezone.utc), http=http, log=lambda *a: None)
    assert len(http.llamadas) == 1  # 12 - 3 < reserva 10: no pide ningun partido


def test_sin_clave(monkeypatch):
    monkeypatch.delenv("ODDS_API_KEY", raising=False)
    monkeypatch.setattr(O.sys, "platform", "linux")
    try:
        O.leer_clave()
        assert False
    except O.SinClave:
        pass


EQUIPO = [{"id": "e1", "commence_time": "2026-12-14T00:10:00Z", "home_team": "Denver Nuggets", "away_team": "Utah Jazz",
           "bookmakers": [{"key": "fanduel", "markets": [
               {"key": "h2h", "last_update": "x", "outcomes": [{"name": "Denver Nuggets", "price": 1.3},
                                                               {"name": "Utah Jazz", "price": 3.6}]},
               {"key": "spreads", "outcomes": [{"name": "Denver Nuggets", "price": 1.91, "point": -9.5},
                                               {"name": "Utah Jazz", "price": 1.91, "point": 9.5}]},
               {"key": "totals", "outcomes": [{"name": "Over", "price": 1.9, "point": 231.5},
                                              {"name": "Under", "price": 1.92, "point": 231.5}]}]}]}]


class HttpEquipo:
    def __init__(self):
        self.llamadas = []

    def get(self, url, params, timeout):
        assert params["apiKey"] == "CLAVE-DE-PRUEBA"
        self.llamadas.append((url, params))
        return Resp(EQUIPO, 467, 3)


def test_snapshot_equipo_una_llamada_y_no_repite(tmp_path, monkeypatch):
    monkeypatch.setattr(O, "DIR_SALIDA", str(tmp_path))
    monkeypatch.setattr(O, "DIR_EQUIPO", str(tmp_path / "equipo"))
    monkeypatch.setattr(O, "ESTADO", str(tmp_path / "_uso.json"))
    http = HttpEquipo()
    ahora = datetime(2026, 12, 13, 18, tzinfo=timezone.utc)
    ruta = O.snapshot_equipo("CLAVE-DE-PRUEBA", ahora=ahora, http=http, log=lambda *a: None)
    filas = list(csv.DictReader(open(ruta, encoding="utf-8")))
    assert len(filas) == 6
    assert {f["mercado"] for f in filas} == {"ganador", "handicap", "total"}
    assert len(http.llamadas) == 1 and http.llamadas[0][0].endswith("/sports/basketball_nba/odds")
    assert http.llamadas[0][1]["commenceTimeFrom"] == "2026-12-13T18:00:00Z"
    assert O.snapshot_equipo("CLAVE-DE-PRUEBA", ahora=ahora, http=http, log=lambda *a: None) is None
    assert len(http.llamadas) == 1
    assert O.leer_estado()["creditos_restantes"] == 467
