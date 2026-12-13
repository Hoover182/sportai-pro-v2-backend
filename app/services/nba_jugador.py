"""
Modelo de jugador NBA (props de PTS, REB, AST y combinados).

Port de `C:\\Users\\hoove\\NBA PAR.JUGA.py` (analizar_jugador, predecir_minutos,
detectar_tendencia, prediccion_machine_learning, monte_carlo_jugador), con
funciones que devuelven numeros en vez de imprimir y que leen los CSV de
app/services/nba_jugadores/ en vez de nba_api.

Cambios respecto del original (ver scripts/backtest_nba/PREREGISTRO_jugadores.md):
- La probabilidad del over sale de la CDF normal exacta en vez de 10.000
  normales al azar (misma cuenta, sin ruido).
- "Ultimos 10" = ultimos 10 partidos JUGADOS antes de la fecha, cruzando
  temporadas si hace falta (el game log de nba_api solo trae partidos jugados).
- El Random Forest queda igual que en el original. Ojo: entrena con MIN, PTS,
  REB y AST para predecir una estadistica armada con esas mismas columnas y
  predice una fila que ya vio, asi que devuelve casi el valor del ultimo
  partido. El backtest lo compara con la variante sin RF (usar_rf=False).

Todavia NO esta conectado a ninguna ruta: espera el backtest.
"""
from __future__ import annotations

import glob
import math
import os
from functools import lru_cache

import numpy as np
import pandas as pd

DIR_JUGADORES = os.path.join(os.path.dirname(__file__), "nba_jugadores")

MERCADOS = {
    "PTS": ("pts",),
    "REB": ("reb",),
    "AST": ("ast",),
    "PRA": ("pts", "reb", "ast"),
    "P+R": ("pts", "reb"),
    "P+A": ("pts", "ast"),
    "R+A": ("reb", "ast"),
}


# Calibracion v2 (PREREGISTRO_calibracion_v2.md, ajustada en 2024-25): desvio = a * sqrt(media de M2).
# Evaluada en 2023-24: pasan PRA, P+A y R+A; el resto queda como informativo (no pasa).
CALIBRACION_A = {"PTS": 4.5, "REB": 2.4, "AST": 2.0, "PRA": 3.3, "P+R": 3.9, "P+A": 3.6, "R+A": 2.5}
MERCADOS_VALIDADOS = {"PRA", "P+A", "R+A"}


@lru_cache(maxsize=1)
def cargar_jugadores() -> pd.DataFrame:
    partes = [pd.read_csv(f) for f in sorted(glob.glob(os.path.join(DIR_JUGADORES, "*.csv")))]
    df = pd.concat(partes, ignore_index=True)
    df["fecha"] = pd.to_datetime(df["fecha"])
    return df.sort_values(["fecha", "game_id"]).reset_index(drop=True)


def estadistica(df: pd.DataFrame, mercado: str) -> pd.Series:
    return df[list(MERCADOS[mercado])].sum(axis=1)


def normalizar_std(std, minimo: float = 1.0) -> float:
    if std is None or pd.isna(std) or std <= 0:
        return minimo
    return max(float(std), minimo)


def prob_over(media: float, std: float, linea: float) -> float:
    """P(X > linea) con X ~ normal(media, std): lo que estima el Monte Carlo del original."""
    std = normalizar_std(std, 1.0)
    return 0.5 * math.erfc((linea - media) / (std * math.sqrt(2)))


def predecir_minutos(minutos_nuevo_primero: np.ndarray) -> float:
    ultimos = np.asarray(minutos_nuevo_primero[:10], dtype=float)
    pesos = np.arange(10, 0, -1)[: len(ultimos)]
    return float(np.average(ultimos, weights=pesos))


def detectar_tendencia(stat_nuevo_primero: np.ndarray) -> float:
    s = np.asarray(stat_nuevo_primero, dtype=float)
    m10 = s.mean()
    if m10 == 0:
        return 1.0
    dif = (s[:3].mean() - m10) / m10
    if dif > 0.10:
        return 1.08
    if dif < -0.10:
        return 0.92
    return 1.0


def prediccion_rf(u10: pd.DataFrame, stat: np.ndarray) -> float:
    from sklearn.ensemble import RandomForestRegressor

    X = u10[["minutos", "pts", "reb", "ast"]].to_numpy(dtype=float)
    modelo = RandomForestRegressor(n_estimators=200, random_state=42)
    modelo.fit(X, stat)
    return float(modelo.predict(X[0:1])[0])


def proyectar(u10: pd.DataFrame, mercado: str, variante: str = "M2") -> tuple[float, float]:
    """Media y desvio para la normal. u10 = ultimos 10 jugados, el mas nuevo PRIMERO.

    M0: media y desvio de los ultimos 10.
    M1: original (estadistico + RF, tendencia, promedio con la media historica).
    M2: original sin RF.
    CAL: media de M2 con desvio calibrado a * sqrt(media) (CALIBRACION_A).
    """
    stat = estadistica(u10, mercado).to_numpy(dtype=float)
    media10 = float(stat.mean())
    std10 = normalizar_std(float(np.std(stat, ddof=1)) if len(stat) > 1 else 0.0, 1.0)
    if variante == "M0":
        return media10, std10
    minutos = u10["minutos"].to_numpy(dtype=float)
    if minutos.sum() == 0:
        return media10, std10
    estadistico = stat.sum() / minutos.sum() * predecir_minutos(minutos)
    if variante == "M1":
        pred = (estadistico + prediccion_rf(u10, stat)) / 2
    else:
        pred = estadistico
    pred *= detectar_tendencia(stat)
    media = (pred + media10) / 2
    if variante == "CAL":
        return media, CALIBRACION_A[mercado] * math.sqrt(max(media, 0.0))
    return media, std10


def ultimos_jugados(df_jugador: pd.DataFrame, antes_de, n: int = 10) -> pd.DataFrame:
    """Ultimos n partidos del jugador antes de la fecha, el mas nuevo primero."""
    previos = df_jugador[df_jugador["fecha"] < pd.Timestamp(antes_de)]
    return previos.iloc[::-1].head(n)


def analizar_jugador(id_jugador: int, mercado: str, linea: float, fecha=None, variante: str = "CAL") -> dict | None:
    df = cargar_jugadores()
    dj = df[df["id_jugador"] == id_jugador]
    fecha = fecha or (dj["fecha"].max() + pd.Timedelta(days=1))
    u10 = ultimos_jugados(dj, fecha)
    if len(u10) < 10:
        return None
    media, std = proyectar(u10, mercado, variante)
    p = prob_over(media, std, linea)
    return {"mercado": mercado, "linea": linea, "media": round(float(media), 2), "desvio": round(float(std), 2),
            "prob_over": round(p, 4), "prob_under": round(1 - p, 4), "variante": variante,
            "validado": variante == "CAL" and mercado in MERCADOS_VALIDADOS}
