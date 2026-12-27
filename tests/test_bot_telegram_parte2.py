from datetime import datetime, timedelta, timezone

import pytest

from bot_telegram import bot as B
from bot_telegram import canal as C
from bot_telegram import codigos as K


@pytest.fixture(autouse=True)
def estado_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("BOT_ESTADO_DIR", str(tmp_path))


def test_codigo_se_canjea_una_vez_y_solo_se_guarda_el_hash(tmp_path):
    (c,) = K.nuevos(1, 30)
    assert len(K.normalizar(c)) == K.LARGO
    assert K.normalizar(c) not in (tmp_path / "codigos.json").read_text()
    ahora = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
    ok, msg = K.activar(111, c.lower(), ahora)          # sin importar mayusculas ni guion
    assert ok and "25/01/2027" in msg
    assert K.es_premium(111, ahora + timedelta(days=29)) and not K.es_premium(111, ahora + timedelta(days=31))
    ok, msg = K.activar(222, c, ahora)
    assert not ok and "ya fue usado" in msg
    assert not K.es_premium(222, ahora)


def test_codigos_se_suman_y_errores():
    a, b = K.nuevos(2, 10)
    ahora = datetime(2026, 12, 26, tzinfo=timezone.utc)
    K.activar(5, a, ahora)
    K.activar(5, b, ahora + timedelta(days=3))
    assert K.vence(5) == ahora + timedelta(days=20)
    assert not K.activar(5, "XXXXX-YYYYY", ahora)[0]
    assert "formato" in K.activar(5, "abc", ahora)[1]
    assert "No tenés acceso" in K.estado(999)
    assert "Mandame el código" in B.texto_activar(5, [])
    with pytest.raises(ValueError):
        K.nuevos(0, 30)


FILAS = [
    dict(fecha="2026-12-20", partido="Genoa-Udinese", pick="Mas de 1.5 goles", casa="Bet365", cuota_tomada="1.4",
         prob_modelo="75.7", stake_u="1", publicado="True", recomendada="True", resultado="1.0", ganancia_u="0.4", nota=""),
    dict(fecha="2026-12-20", partido="Westerlo-Gent", pick="Gent o empate", casa="Bet365", cuota_tomada="1.4",
         prob_modelo="68.2", stake_u="1", publicado="True", recomendada="False", resultado="0.0", ganancia_u="-1.0", nota=""),
    dict(fecha="2026-12-26", partido="Leuven-Westerlo", pick="Mas de 9.5 corners", casa="Betano", cuota_tomada="1.52",
         prob_modelo="68.9", stake_u="0.5", publicado="True", recomendada="True", resultado="", ganancia_u="",
         nota="sin publicar: RETIRADO"),
    dict(fecha="2026-12-27", partido="Porto-Nacional", pick="Porto -1.5", casa="Betano", cuota_tomada="1.9",
         prob_modelo="58", stake_u="0.5", publicado="False", recomendada="True", resultado="", ganancia_u="", nota=""),
    dict(fecha="2026-12-27", partido="Braga-Rio Ave", pick="Braga gana", casa="Betano", cuota_tomada="1.6",
         prob_modelo="70", stake_u="1", publicado="False", recomendada="False", resultado="", ganancia_u="", nota=""),
]


def test_post_con_pick_muestra_cuota_stake_modelo_y_fallos():
    t = C.post("2026-12-27", FILAS)
    assert "⭐ Apuesta recomendada" in t and "Porto -1.5" in t and "Braga" not in t
    assert "Cuota Betano 1,90 · Stake 0,5 u · Modelo 58,0 %" in t
    assert "1 ✅ · 1 ❌ · saldo -0,60 u" in t
    assert "❌ Westerlo-Gent: Gent o empate @1,40" in t      # los fallos se muestran
    assert "18" in t


def test_post_sin_pick_y_retirados_no_cuentan():
    t = C.post("2026-12-26", FILAS)                          # el unico del dia esta RETIRADO
    assert "Hoy no hay pick con valor" in t and "corners" not in t
    assert C.formato_post(None, [], "2026-12-26").startswith("⚽ SportAI Picks | 26/12")


def test_post_cuota_que_no_es_betano_se_avisa():
    f = dict(FILAS[0], fecha="2026-12-28", publicado="True", resultado="")
    assert "no es Betano" in C.post("2026-12-28", [f])


def test_enviar_lee_token_y_chat_del_entorno(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    with pytest.raises(SystemExit):
        C.enviar("hola", post_fn=lambda *a, **k: None)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "TOKEN-DE-PRUEBA")
    monkeypatch.setenv("CANAL_CHAT_ID", "-100123")
    visto = {}

    class R:
        def json(self):
            return {"ok": True, "result": {"message_id": 7}}

    def fake(url, data, timeout):
        visto.update(url=url, data=data)
        return R()
    assert C.enviar("hola", post_fn=fake) == 7
    assert visto["data"] == {"chat_id": "-100123", "text": "hola"} and visto["url"].endswith("/sendMessage")


def test_env_no_pisa_y_ignora_comentarios(tmp_path, monkeypatch):
    from bot_telegram import entorno
    f = tmp_path / ".env"
    f.write_text('# comentario\nCANAL_CHAT_ID="-100999"\nTELEGRAM_BOT_TOKEN=del-archivo\n', encoding="utf-8")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "ya-puesto")
    monkeypatch.delenv("CANAL_CHAT_ID", raising=False)
    entorno.cargar(str(f))
    import os
    assert os.environ["CANAL_CHAT_ID"] == "-100999" and os.environ["TELEGRAM_BOT_TOKEN"] == "ya-puesto"
