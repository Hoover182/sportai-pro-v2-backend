import csv

import pytest

from bot_telegram import bot as B
from bot_telegram import picks as P

PARTIDOS = [
    {"liga": "Premier", "local": "Arsenal", "visitante": "Chelsea", "hora": "14:30",
     "top3": [{"mercado": "Over 1.5 goles", "prob": 82.0, "cuota": 1.25},   # cuota baja: afuera
              {"mercado": "Ambos marcan", "prob": 61.0, "cuota": 1.70},
              {"mercado": "Over 8.5 corners", "prob": 64.0, "cuota": 1.85}]},
    {"liga": "Serie A", "local": "Lecce", "visitante": "Inter", "hora": "12:00",
     "top3": [{"mercado": "Gana Inter", "prob": 70.0, "cuota": 1.45},
              {"mercado": "Over 2.5 goles", "prob": 58.0, "cuota": 1.80}]},
    {"liga": "Bundesliga", "local": "Bayern", "visitante": "Werder", "hora": "",
     "top3": [{"mercado": "Under 4.5 tarjetas", "prob": 66.0, "cuota": None}]},
    {"liga": "Liga", "local": "Real", "visitante": "Betis", "top3": [{"mercado": "Gana Real", "prob": 55.0, "cuota": 1.9}]},
]


def test_elegir_uno_por_partido_cuota_minima_y_recomendado():
    elegidos, rec = P.elegir(P.candidatos(PARTIDOS))
    assert [p.mercado for p in elegidos] == ["Gana Inter", "Under 4.5 tarjetas", "Over 8.5 corners"]
    assert len({p.partido for p in elegidos}) == 3
    # valor: Inter 0.70*1.45-1 = 0.015; corners 0.64*1.85-1 = 0.184; tarjetas sin cuota
    assert rec.mercado == "Over 8.5 corners"


def test_elegir_vacio_y_sin_cuotas():
    assert P.elegir([]) == ([], None)
    picks = P.candidatos([{"local": "A", "visitante": "B", "top3": [{"mercado": "X", "prob": 60, "cuota": "-"}]}])
    elegidos, rec = P.elegir(picks)
    assert rec is elegidos[0] and rec.cuota is None


def test_formato_hoy():
    elegidos, rec = P.elegir(P.candidatos(PARTIDOS))
    t = P.formato_hoy(elegidos, rec, "18/12")
    assert "Picks del día 18/12" in t
    assert "Modelo 70,0 % · cuota 1,45" in t
    assert "cuota sin confirmar" in t
    assert "⭐ Recomendado: Over 8.5 corners (Arsenal vs Chelsea)" in t
    assert "No apostar" in P.formato_hoy([], None)


def test_traer_partidos_usa_url_y_casa():
    llamadas = {}

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"partidos": PARTIDOS}

    def get(url, params, timeout):
        llamadas.update(url=url, params=params)
        return R()

    assert P.traer_partidos("http://x:1/", get=get) == PARTIDOS
    assert llamadas == {"url": "http://x:1/futbol/partidos-hoy", "params": {"casa": "betano"}}


def test_texto_hoy_backend_caido(monkeypatch):
    def falla(*a, **k):
        raise ConnectionError("sin backend")
    monkeypatch.setattr(P, "traer_partidos", falla)
    assert "No pude consultar el modelo" in B.texto_hoy()


def test_historial(tmp_path):
    ruta = tmp_path / "reg.csv"
    filas = [dict(partido="A - B", pick="gana A", cuota_tomada="2.00", resultado="1"),
             dict(partido="C - D", pick="mas de 2.5", cuota_tomada="1.80", resultado="-1"),
             dict(partido="E - F", pick="empate", cuota_tomada="3.10", resultado="")]
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)
    t = P.formato_historial(P.leer_historial(str(ruta)))
    assert "1 ganados · 1 perdidos de 2 liquidados" in t
    assert "Saldo: +0,00 unidades" in t  # +1 (cuota 2) - 1
    assert "Pendientes de resultado: 1" in t
    assert "✅ A - B" in t and "❌ C - D" in t


def test_historial_sin_archivo(monkeypatch):
    monkeypatch.delenv("HISTORIAL_CSV", raising=False)
    assert "Todavía no hay historial" in P.formato_historial(P.leer_historial())


@pytest.mark.parametrize("txt,pide", [("¿Qué hay para hoy?", True), ("picks", True), ("hola", False)])
def test_detecta_pedido_de_hoy(txt, pide):
    assert bool(B.PIDE_HOY.search(txt)) is pide


def test_main_sin_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    with pytest.raises(SystemExit, match="TELEGRAM_BOT_TOKEN"):
        B.main()
