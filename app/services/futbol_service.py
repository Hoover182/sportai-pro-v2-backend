def _safe(v):
    try:
        f = float(v)
        return 0.0 if f != f else round(f, 2)
    except:
        return 0.0


def _safe_o(v):
    """Como _safe, pero None (no 0.0) cuando no hay valor: NaN/None es
    "sin dato", no una proyeccion de cero. Mismo redondeo si hay valor."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if f != f else round(f, 2)

import os
JUGADORES_DATA_DIR = os.path.join(os.path.dirname(__file__), "jugadores_data")
import sys
import json
import time
import pandas as pd
from datetime import datetime

# Cache en memoria con TTL para los endpoints que recorren TODOS los
# partidos del dia llamando a simular() uno por uno (Monte Carlo +
# Dixon-Coles + xG + ajuste de liga por cada partido) -- sin esto, cada
# request recalculaba de cero para los ~70+ partidos del dia, bloqueando
# el unico worker de Uvicorn (uvicorn corre sin --workers) el tiempo
# suficiente como para que Render matara la instancia pensando que no
# respondia. 5 minutos de TTL: nuevos partidos/resultados tardan como
# maximo eso en reflejarse, imperceptible para el usuario.
_CACHE_TTL_SEGUNDOS = 300
_cache_resultados = {}


def _obtener_o_calcular_cacheado(clave, fn_calculo):
    ahora = time.time()
    cacheado = _cache_resultados.get(clave)
    if cacheado is not None and (ahora - cacheado["timestamp"]) < _CACHE_TTL_SEGUNDOS:
        return cacheado["data"]
    resultado = fn_calculo()
    _cache_resultados[clave] = {"data": resultado, "timestamp": ahora}
    return resultado

# Apuntar al CSV correcto
CSV_PATH = os.path.join(os.path.dirname(__file__), "futbol_partidos.csv")

# Agregar services al path para imports
sys.path.insert(0, os.path.dirname(__file__))

from data_loader import (
    cargar_partidos_csv as _cargar_csv,
    obtener_equipo_por_nombre,
    filtrar_ligas_validas,
    obtener_partidos_hoy_futbol,
    obtener_partidos_rango_futbol,
    _cargar_ligas_auto_detectadas,
)
from football_model import (
    estadisticas_equipo_ultimos10,
    ultimos_enfrentamientos_directos,
    ajustar_medias_con_rival,
    obtener_partidos_equipo,
    obtener_liga_partido,
    n_efectivo_estimacion,
    tiene_datos_suficientes,
)
from simulator import simular_partido_futbol, probabilidad_linea_personalizada, tarjetas_esperadas_por_parejez, _muestrear_conteo
from value_bet import edge_ratio
from elo_ranking import cargar_elo_ratings, peso_elo_confianza, asegurar_elo
import estilo_juego as ESTILO
import numpy as np

LIGAS_IDS = {
    "Champions League": (2, None),
    "Europa League": (3, None),
    "Conference League": (848, None),
    "Premier League": (39, None),
    "La Liga": (140, None),
    "Serie A": (135, None),
    "Bundesliga": (78, None),
    "Ligue 1": (61, None),
    "Primeira Liga": (94, None),
    "Eredivisie": (88, None),
    "MLS": (253, 2026),
    "Liga MX": (262, None),
    "Copa Libertadores": (13, 2026),
    "Copa Sudamericana": (11, 2026),
    "Liga Profesional Argentina": (128, 2026),
    "Brasileirao": (71, 2026),
    "Liga Colombia": (239, 2026),
    "Liga Pro Ecuador": (242, 2026),
    "Primera Division Chile": (265, 2026),
    "Primera Division Uruguay": (268, 2026),
    "Primera Division Peru": (281, 2026),
    "Primera Division Venezuela": (299, 2026),
    "Primera Division Bolivia": (344, 2026),
    "Division Profesional Paraguay": (250, 2026),
    "Liga MX": (262, None),
    "MLS": (253, 2026),
    "Copa Argentina": (130, 2026),
    "Copa Chile": (267, 2026),
    "Copa Colombia": (241, 2026),
    "Copa Uruguay": (270, 2026),
    "Copa do Brasil": (73, 2026),
    "Recopa Sudamericana": (541, 2026),
    "Mundial 2026": (1, 2026),
}

# Lista completa de ligas trackeadas, para el selector "Mis Competiciones"
# -- misma lista que LIGAS en api_to_csv.py / LIGAS_CONOCIDAS en
# scripts/check_sync.py (una sola fuente real, pero repetida como
# constante literal en los 3 lados a proposito: son 3 propositos
# distintos -- que se descarga, que se considera "conocido" al
# sincronizar, y que se puede elegir seguir -- no vale la pena la
# complejidad de importar entre repos por esto).
LIGAS_DISPONIBLES = [
    "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1", "Primeira Liga",
    "Eredivisie", "Pro League Belgica", "Super Lig Turquia", "Champions League",
    "Europa League", "Conference League", "FA Cup", "Copa del Rey", "Coppa Italia",
    "DFB Pokal", "Coupe de France", "Taça de Portugal", "KNVB Beker", "Copa Belgica",
    "Turkiye Kupasi", "Premier League Egipto", "Copa Egipto", "Pro League Arabia",
    "MLS", "Liga MX", "Liga Profesional Argentina", "Brasileirao", "Liga Colombia",
    "Primera Division Chile", "Primera Division Uruguay", "Primera Division Peru",
    "Liga Pro Ecuador", "Primera Division Venezuela", "Primera Division Bolivia",
    "Division Profesional Paraguay", "Copa Libertadores", "Copa Sudamericana",
    "Recopa Sudamericana", "Copa Argentina", "Copa do Brasil", "Copa Chile",
    "Copa Colombia", "Copa Uruguay", "Mundial 2026",
    # 5 supercopas que ya estaban en LIGAS de analista-futbol desde una
    # sesion anterior pero nunca se agregaron aca -- el mismo paso manual
    # que se esta arreglando ahora se habia olvidado una vez ya. Ver
    # conversacion de diseno (unificacion de fondo via JSON generado por
    # check_sync.py queda para otra ronda, esto es el fix manual mientras
    # tanto).
    "Community Shield", "Trophée des Champions", "Super Cup Italia",
    "Super Cup Espana", "Super Cup Alemania",
    # 18 competencias nuevas agregadas a LIGAS_VALIDAS/LIGAS de
    # analista-futbol en esta sesion (ver conversacion de diseno).
    "EFL Cup Inglaterra", "Liga 3 Portugal", "Taça da Liga Portugal",
    "2. Lig Turquia", "Super Cup Turquia", "Division 1 Arabia Saudita",
    "King Cup Arabia Saudita", "Super Cup Arabia Saudita",
    "Liga de Expansion MX", "Primera Nacional Argentina",
    "Primera C Argentina", "Serie D Brasil", "Supercopa do Brasil",
    "Superliga Colombia", "Super Cup Chile", "Super Copa Uruguay",
    "Copa de la Division Profesional Bolivia", "Supercopa de Ecuador",
]


def get_ligas_disponibles():
    return LIGAS_DISPONIBLES


ORDEN_COMPETENCIAS = [
    "Champions League", "Europa League", "Conference League",
    "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
    "Primeira Liga", "Eredivisie", "MLS", "Liga MX",
    "Copa Libertadores", "Copa Sudamericana",
    "Liga Profesional Argentina", "Brasileirao",
    "Liga Colombia", "Liga Pro Ecuador",
]

from collections import namedtuple

Candidato = namedtuple("Candidato", ["nombre", "prob", "mercado", "equipo"])

# Mercados ocultos (29/10/2026). El backtest retrospectivo de 2026
# (scripts/backtest_futbol en feat/backtest-futbol) mostro que Over/Under de
# goles y ambos marcan no le ganan a la frecuencia de la liga y prometen de
# mas cuando dan 70%+. Se esconden de la app hasta que un arreglo con su
# propio pre-registro pase el retrospectivo. Para volver a mostrarlos, vaciar
# estas tuplas. El 1X2 y los handicaps siguen (salen de la misma grilla, pero
# el 1X2 si paso el backtest).
#
# Tarjetas (06/11/2026, PREREGISTRO_multiplicador_tarjetas.md): aun con el
# multiplicador a la mitad, el Over 4.5 de tarjetas queda peor que la tasa de
# la liga de forma demostrada (Brier 0,2380 contra 0,2320, IC90 de la mejora
# [-0,0100; -0,0017]). Se esconde el O/U total y por equipo, con la
# proyeccion. Las tarjetas de jugadores salen de otro modelo y siguen.
#
# Corners (08/11/2026, PREREGISTRO_multiplicador_corners.md,
# resultados_corners.json): el multiplicador queda como esta, pero el Over 9.5
# no le gana a la tasa de la liga (C5: Brier 0,2482 contra 0,2478, IC90 de la
# mejora [-0,0022; +0,0013]) y promete de mas con 70%+ (C4: 73,5% prometido,
# 60,1% real). Se esconde el O/U total y por equipo, con las proyecciones; en
# su lugar /partido manda el promedio de la liga (promedio_liga["corners"]).
#
# Tiros y atajadas (14/11/2026, PREREGISTRO_tiros_atajadas.md,
# resultados_tiros.json): nueve series, cada una decide sola.
# - Los tres TOTALES del partido empatan con la tasa de la liga (C5): tiros al
#   arco O8.5 mejora -0,0013 IC90 [-0,0036; +0,0009]; tiros totales O24.5
#   -0,0003 [-0,0036; +0,0030]; atajadas O5.5 -0,0019 [-0,0042; +0,0004]. Se
#   esconde el O/U y la proyeccion del total; /partido manda el promedio de la
#   liga (promedio_liga["tiros_arco"/"tiros_total"/"atajadas"]).
# - Atajadas POR EQUIPO prometen de mas con 70%+ (C4: local 74,5% -> 54,9%,
#   visitante 76,4% -> 66,8%): se esconden sin reemplazo. Con eso atajadas
#   queda oculto entero (por eso va en MERCADOS_OCULTOS).
# - Tiros al arco y tiros totales POR EQUIPO pasan C5 y C4: siguen, tambien
#   en Top Picks. Por eso esos dos van en TOTALES_OCULTOS (solo el total).
#
# Correccion de tiros del local (17/11/2026, PREREGISTRO_tiros_localia.md,
# resultados_tiros_localia.json; ver CORRECCION_LOCAL_TIROS_* mas abajo): con
# la correccion, el TOTAL de tiros totales O24.5 pasa C5 (+0,0037 IC90
# [+0,0011; +0,0064]) y C4, y vuelve a mostrarse (O/U, proyeccion, Top Picks,
# value bets, analisis IA). El total de tiros al arco sigue empatando con la
# liga (+0,0003 [-0,0020; +0,0026]): sigue oculto. OJO MARZO: la evidencia es
# de 2026, NO independiente de la hipotesis, y mas floja desde abr-2026
# (+0,0030 [-0,0003; +0,0064]). Si la confirmacion con datos nuevos no lo
# respalda (mismo C5), tiros_total_ou vuelve a TOTALES_OCULTOS.
# Correccion de tiros del equipo LOCAL (PREREGISTRO_tiros_localia.md,
# congelado 74e9dfa; resultados_tiros_localia.json). El modelo se quedaba
# corto con los tiros del local. La magnitud se midio SOLO en jul-dic 2025
# (media de real - proyeccion del local: arco +0,19 IC90 [0,11; 0,27], tiros
# +0,58 [0,43; 0,73]; c = 1 elegido en esa misma eleccion). En la evaluacion
# 2026 mejora el Brier del local contra el modelo sin correccion (arco
# +0,0028 IC90 [0,0020; 0,0034], tiros +0,0047 [0,0035; 0,0059]) y las series
# del local siguen pasando C5 y C4. Se suma a la media del local despues de
# ajustar_medias_con_rival y antes de los topes; el visitante no se toca y se
# muestrea con el mismo azar que sin correccion (ver simular_partido_futbol,
# media_tiros_*_a_azar). Revisar en la confirmacion de marzo 2027.
CORRECCION_LOCAL_TIROS_ARCO = 0.19
CORRECCION_LOCAL_TIROS_TOTAL = 0.58

MERCADOS_OCULTOS = frozenset({"ambos_marcan", "goles_ou", "tarjetas_ou", "corners_ou", "atajadas_ou"})   # ids de Candidato (total y por equipo)
TOTALES_OCULTOS = frozenset({"tiros_arco_ou"})   # ids de Candidato: solo el total (equipo None)
CLAVES_OCULTAS_PARTIDO = ("prob_ambos_marcan", "goles_proj", "goles_ou",
                          "goles_ou_local", "goles_ou_visitante", "goles_1t",
                          "tarjetas_proj", "tarjetas_local_proj", "tarjetas_visitante_proj",
                          "tarjetas_ou", "tarjetas_ou_local", "tarjetas_ou_visitante",
                          "corners_proj", "corners_local_proj", "corners_visitante_proj",
                          "corners_ou", "corners_ou_local", "corners_ou_visitante",
                          "tiros_arco_proj", "tiros_arco_ou",
                          "atajadas_proj", "atajadas_local_proj", "atajadas_visitante_proj",
                          "atajadas_ou", "atajadas_ou_local", "atajadas_ou_visitante")
ANALISIS_OCULTOS = ("ambos_marcan", "goles", "tarjetas", "corners",
                    "tiros_arco", "atajadas_local", "atajadas_visitante")     # claves de analisis_ia
# Lo que el frontend no muestra (secciones de /partido). Se manda en la
# respuesta para que la seccion se esconda aunque el campo pueda venir null
# por otro motivo (equipo sin datos suficientes -> "Sin datos").
SECCIONES_OCULTAS = tuple(sorted(m.replace("_ou", "") for m in MERCADOS_OCULTOS))
# Secciones donde solo se oculta el total: el frontend muestra el promedio de
# la liga en la vista "total" y deja las vistas por equipo.
SECCIONES_TOTAL_OCULTO = tuple(sorted(m.replace("_ou", "") for m in TOTALES_OCULTOS))


def _candidato_oculto(c):
    """True si el candidato no puede salir en Top Picks ni combinadas."""
    return c.mercado in MERCADOS_OCULTOS or (c.mercado in TOTALES_OCULTOS and c.equipo is None)

# Factor del multiplicador de tarjetas (presion/agresividad/clasico):
# m' = 1 + FACTOR * (m - 1). Elegido 0,5 en jul-dic 2025 y evaluado en 2026
# (PREREGISTRO_multiplicador_tarjetas.md, resultados_tarjetas.json): el Over
# 4.5 mejora de 0,2497 a 0,2380 de Brier y el sesgo baja de +1,04 a +0,66
# tarjetas por partido. 1.0 = multiplicador original sin backtest.
FACTOR_MULTIPLICADOR_TARJETAS = 0.5
"""Un candidato a pick de Top3, con la familia YA explicita en vez de
derivada del texto de `nombre` (ver conversacion de diseno, Bloque 4):
- nombre: string de display, SIN CAMBIOS -- sigue siendo la clave que usa
  _resolver_cuota_mercado() contra cuotas_cache.json, no se puede tocar.
- mercado: id canonico del mercado (ej. "corners_ou", "resultado_local"),
  igual sin importar la linea -- reemplaza la heuristica de "ultima
  palabra del nombre" que tenia _familia_mercado().
- equipo: None (total/categorico) | "local" | "visitante". Bloque 4 no
  agrega ningun candidato con equipo != None todavia (eso es Bloque 5+),
  pero la familia ya queda preparada como (mercado, equipo) explicito,
  no como un string a parsear -- necesario para que un futuro "Over 2.5
  corners del Sevilla" (equipo="local") y "Over 8.5 corners" (equipo=
  None, total) queden en familias DISTINTAS a proposito (ver mas abajo),
  en vez de colisionar por compartir la palabra final "corners"."""

GRUPOS_EXCLUYENTES = [
    {"resultado_local", "resultado_visitante"},
]
"""Generaliza el viejo OPUESTOS a GRUPOS en vez de PARES -- un grupo de
N mercados reemplaza los N*(N-1) pares que haria falta enumerar a mano
(necesario porque con equipos y lineas de por medio, enumerar pares
explota). Solo hace falta declarar un grupo cuando dos outcomes
mutuamente excluyentes NO comparten `mercado` id -- los mercados Over/
Under (goles_ou, corners_ou, etc.) ya se bloquean entre si solos porque
comparten el mismo `mercado` sin importar la linea (ver
_mercados_bloqueados_por() y la conversacion de diseno sobre por que
esto vuelve innecesario un OPUESTOS por cada linea).

Unica entrada necesaria hoy: resultado_local/visitante son mercados
DISTINTOS (no comparten `mercado` id, a diferencia de goles/corners) y
sin este grupo podrian en teoria aparecer juntos -- en la practica es
matematicamente imposible (prob_local + prob_visitante <= 100%, no
pueden estar ambos >=60% al mismo tiempo), pero se declara igual para
preservar exactamente la proteccion que ya tenia el viejo OPUESTOS
["Gana local"]. doble_oportunidad_1x/x2 NO entran en ningun grupo a
proposito: prob_1x + prob_x2 SI puede superar 100% (el empate se cuenta
en los dos), asi que pueden coexistir de verdad hoy -- agruparlos seria
un cambio de comportamiento real, no cosmetico (ver conversacion de
diseno)."""


LINEAS_EQUIPO_CANDIDATOS = {
    ("goles", "local"): (0.5, 1.5),
    ("goles", "visitante"): (0.5, 1.5),
    ("corners", "local"): (4.5, 5.5),
    ("corners", "visitante"): (3.5, 4.5),
    ("tarjetas", "local"): (1.5, 2.5),
    ("tarjetas", "visitante"): (1.5, 2.5),
    ("tiros_arco", "local"): (3.5, 4.5),
    ("tiros_arco", "visitante"): (3.5, 4.5),
    ("tiros_total", "local"): (12.5, 13.5),
    ("tiros_total", "visitante"): (10.5, 11.5),
    ("atajadas", "local"): (1.5, 2.5),
    ("atajadas", "visitante"): (2.5, 3.5),
}
"""2 lineas por (mercado, lado) para los candidatos por equipo (Bloque 6):
mediana real del CSV (FT/AET/PEN) +/-0.5 por lado, separando local/
visitante (mismas tablas del Bloque 2/3, ver LINEAS_*_EQUIPO en
simulator.py). NO es el mismo criterio que las lineas TOTAL de mas abajo
(mediana-1.5/-0.5): probado primero con ese mismo margen y descartado --
la mediana por equipo es la mitad de la del total, así que mediana-1.5
caia casi en el piso de la tabla (ej. "Over 0.5 atajadas" con 88% de
probabilidad promedio medido en partidos reales, candidato casi seguro,
sin valor informativo). Centrado en la mediana da candidatos con
probabilidad real de incertidumbre (ej. "Over 1.5 atajadas" ~69% promedio).
Verificado en regresion de 185+ partidos reales (partidos-rango, 14 dias).

mercado id reusa el mismo string que la version total (ej. "corners_ou")
-- equipo="local"/"visitante" ya alcanza para que sea una familia
distinta via _mercados_bloqueados_por() (Bloque 4), sin necesitar un id
nuevo."""

SIM_KEY_EQUIPO = {
    "goles": "goles_ou",
    "corners": "corners_ou",
    "tarjetas": "tarjetas_ou",
    "tiros_arco": "tiros_arco_ou",
    "tiros_total": "tiros_total_ou",
    "atajadas": "atajadas_ou",
}

NOMBRE_MERCADO_EQUIPO = {
    "goles": "goles",
    "corners": "corners",
    "tarjetas": "tarjetas",
    "tiros_arco": "tiros al arco",
    "tiros_total": "tiros totales",
    "atajadas": "atajadas",
}


def _candidatos_equipo(sim, local, visitante):
    """Genera los candidatos por equipo (Bloque 6) para calcular_top3()/
    calcular_picks_combinados(): 6 mercados x 2 equipos x 2 lineas x
    over/under = 48 candidatos por partido, leyendo directo de las
    tablas _local/_visitante que ya calcula simulator.py (Bloque 3),
    sin recalcular nada. Guard con sim.get() en vez de indexado directo
    porque tiros_arco_ou_local/tiros_total_ou_local/atajadas_ou_local
    (y sus pares _visitante) pueden venir None del mismo modo que sus
    equivalentes TOTAL (ver comentario en calcular_top3)."""
    nuevos = []
    for (mercado, lado), (linea_baja, linea_alta) in LINEAS_EQUIPO_CANDIDATOS.items():
        key = SIM_KEY_EQUIPO[mercado] + ("_local" if lado == "local" else "_visitante")
        tabla = sim.get(key)
        if not tabla:
            continue
        equipo_nombre = local if lado == "local" else visitante
        equipo_tag = "local" if lado == "local" else "visitante"
        for linea in (linea_baja, linea_alta):
            if linea not in tabla:
                continue
            nuevos.append(Candidato(
                f"Over {linea} {NOMBRE_MERCADO_EQUIPO[mercado]} ({equipo_nombre})",
                tabla[linea]["over"], SIM_KEY_EQUIPO[mercado], equipo_tag,
            ))
            nuevos.append(Candidato(
                f"Under {linea} {NOMBRE_MERCADO_EQUIPO[mercado]} ({equipo_nombre})",
                tabla[linea]["under"], SIM_KEY_EQUIPO[mercado], equipo_tag,
            ))
    return nuevos


def _mercados_bloqueados_por(mercado):
    """Todos los `mercado` que quedan bloqueados si `mercado` ya fue
    usado: el propio mercado siempre, mas cualquier otro que comparta
    grupo excluyente con el (ver GRUPOS_EXCLUYENTES)."""
    bloqueados = {mercado}
    for grupo in GRUPOS_EXCLUYENTES:
        if mercado in grupo:
            bloqueados |= grupo
    return bloqueados


LIGAS_NIVEL_1 = [
    "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1", "Primeira Liga",
    "Eredivisie", "Pro League Belgica", "Premier League Egipto", "Pro League Arabia",
    "Super Lig Turquia", "Liga Profesional Argentina", "Brasileirao", "Liga Colombia",
    "Primera Division Chile", "Primera Division Uruguay", "Primera Division Peru",
    "Liga Pro Ecuador", "Primera Division Venezuela", "Primera Division Bolivia",
    "Division Profesional Paraguay", "Liga MX", "MLS",
]

_cache_equipos_nivel1 = None

def obtener_equipos_nivel1(df):
    """Devuelve el set de equipos que juegan en ligas de Primera division.
    Incluye tanto LIGAS_NIVEL_1 (lista fija) como las ligas auto-detectadas
    por el backfill de equipos desconocidos en copas internacionales (ver
    ligas_auto_detectadas.json) -- mismo criterio de union que ya usa
    filtrar_ligas_validas() en data_loader.py, sin duplicar logica. Se
    cachea en memoria porque el CSV no cambia dentro del mismo proceso."""
    global _cache_equipos_nivel1
    if _cache_equipos_nivel1 is not None:
        return _cache_equipos_nivel1
    ligas_n1 = set(LIGAS_NIVEL_1) | set(_cargar_ligas_auto_detectadas().values())
    equipos = set()
    for liga in ligas_n1:
        sub = df[df["liga"] == liga]
        equipos.update(sub["equipo_local"].unique())
        equipos.update(sub["equipo_visitante"].unique())
    _cache_equipos_nivel1 = equipos
    return equipos


import unicodedata

_cache_equipos_todos = None
_cache_equipos_exactos = None


def _normalizar_nombre(nombre):
    """Quita tildes y pasa a minusculas para comparacion tolerante."""
    sin_tildes = unicodedata.normalize('NFKD', nombre).encode('ascii', 'ignore').decode('ascii')
    return sin_tildes.lower().strip()


def resolver_nombre_equipo(df, nombre_input):
    """Resuelve un nombre de equipo (posiblemente sin tilde o con mayusculas
    distintas) al nombre exacto tal como esta guardado en el CSV.
    Devuelve (nombre_resuelto, hubo_correccion_aproximada).
    Si no encuentra nada ni por aproximacion, devuelve (nombre_input, False)."""
    global _cache_equipos_todos, _cache_equipos_exactos
    if _cache_equipos_todos is None:
        equipos = set(df["equipo_local"].dropna().unique()) | set(df["equipo_visitante"].dropna().unique())
        # Dos nombres distintos pueden normalizar igual (ej. "Leon"/"Leon" con
        # tilde). Antes ganaba el ultimo en iterar el set, que cambia entre
        # procesos (hash aleatorio de strings): el mismo input resolvia a un
        # equipo u otro segun el arranque. Ahora gana el nombre con mas
        # partidos en el CSV (desempate por nombre), siempre el mismo.
        partidos = pd.concat([df["equipo_local"], df["equipo_visitante"]]).value_counts()
        _cache_equipos_todos = {
            _normalizar_nombre(eq): eq
            for eq in sorted(equipos, key=lambda e: (int(partidos.get(e, 0)), e))
        }
        _cache_equipos_exactos = equipos

    nombre_normalizado = _normalizar_nombre(nombre_input)
    exacto = _cache_equipos_todos.get(nombre_normalizado)
    # Un input que ya es, letra por letra, un nombre real del CSV nunca se
    # reemplaza por otro que solo normaliza igual.
    if nombre_input in _cache_equipos_exactos:
        exacto = nombre_input

    # El match "exacto" es TOTALMENTE confiable cuando el input ya
    # coincide letra por letra (salvo mayusculas) con el nombre real --
    # ahi no hay nada que revisar. El caso riesgoso es cuando ese match
    # solo existe porque sacar tildes/diacriticos igualo dos nombres que
    # en realidad tienen letras distintas -- ej. "Velez" (arg.) normaliza
    # igual que "Velež" (con ž, club bosnio NK Velez Mostar), porque
    # _normalizar_nombre() borra la "ž" igual que borraria un acento
    # comun, aunque el input nunca tuvo esa letra.
    exacto_sin_normalizar = exacto is not None and exacto.lower() == nombre_input.lower()

    if exacto is not None and not exacto_sin_normalizar:
        # Coincidencia por PREFIJO de palabra completa (ej. "Velez" ->
        # "Velez Sarsfield") tiene prioridad sobre esa clase de match
        # "exacto" fragil -- es la forma coloquial habitual de acortar
        # un nombre oficial (se suele decir "Velez" en vez de "Velez
        # Sarsfield", igual que "Racing" por "Racing Club"), mas
        # confiable que una coincidencia cruzada entre paises que solo
        # aparece por normalizar. Solo se aplica si el candidato por
        # prefijo es UNICO -- si hay mas de uno (ej. "Racing" matchea a
        # "Racing Club", "Racing Montevideo" Y "Racing Santander" a la
        # vez) la ambiguedad real no se resuelve aca, cae al match
        # exacto de siempre.
        candidatos_prefijo = sorted({
            nombre for clave, nombre in _cache_equipos_todos.items()
            if clave.startswith(nombre_normalizado + " ")
        })
        if len(candidatos_prefijo) == 1:
            return candidatos_prefijo[0], True

    if exacto is not None:
        return exacto, False

    from difflib import get_close_matches
    candidatos = get_close_matches(nombre_normalizado, _cache_equipos_todos.keys(), n=1, cutoff=0.80)
    if candidatos:
        nombre_resuelto = _cache_equipos_todos[candidatos[0]]
        return nombre_resuelto, True

    return nombre_input, False


def categoria_equipo(nombre, equipos_nivel1):
    """Devuelve 'Primera' si el equipo juega habitualmente en una liga top,
    o 'Categoria menor' si solo aparece en copas (posible Segunda/Tercera/amateur)."""
    return "Primera" if nombre in equipos_nivel1 else "Categoria menor"


# H2H con cualquier competicion oficial (2026-10-09). El filtro de
# LIGAS_VALIDAS sigue para todo lo demas (forma, promedios, liga del
# partido), pero un cruce entre los dos equipos cuenta aunque haya sido en
# una liga que no seguimos: caso Malaga-Espanyol, cuyos cruces de 2020 y
# 2021 en Segunda Division (guardados con el nombre crudo "Segunda
# División") se descartaban y la nota decia "hace 8 anos" por el de 2018.
# Solo se excluyen amistosos y torneos de exhibicion/pretemporada.
LIGAS_EXHIBICION = {
    "International Champions Cup", "Premier League - Summer Series",
    "The Atlantic Cup", "Torneo Amistoso de Verano",
}


def es_amistoso(liga):
    texto = str(liga).lower()
    return "friendl" in texto or "amistos" in texto or str(liga) in LIGAS_EXHIBICION


# id(df devuelto por cargar_df) -> (weakref a ese df, filas para el H2H de
# la misma lectura del CSV). _h2h() la usa solo si recibe ESE df; con
# cualquier otro (tests con datos sinteticos, subconjuntos) el H2H sale
# del df que recibe, como antes.
_FUENTE_H2H = {}


def _registrar_fuente_h2h(df, df_crudo):
    import weakref
    for clave in [k for k, (ref, _) in _FUENTE_H2H.items() if ref() is None]:
        del _FUENTE_H2H[clave]
    amistosas = {liga for liga in df_crudo["liga"].dropna().unique() if es_amistoso(liga)}
    terminado_sin_goles = (df_crudo["estado"].isin(["FT", "AET", "PEN"])
                           & (df_crudo["goles_local"].isna() | df_crudo["goles_visitante"].isna()))
    fuente = df_crudo[~df_crudo["liga"].isin(amistosas) & ~terminado_sin_goles]
    _FUENTE_H2H[id(df)] = (weakref.ref(df), fuente)


def _h2h(df, local, visitante, n):
    registro = _FUENTE_H2H.get(id(df))
    fuente = registro[1] if registro and registro[0]() is df else df
    return ultimos_enfrentamientos_directos(fuente, local, visitante, n=n)


def cargar_df():
    import os
    original = os.getcwd()
    os.chdir(os.path.dirname(__file__))
    df = _cargar_csv()
    os.chdir(original)
    if not df.empty:
        df_crudo = df
        df = filtrar_ligas_validas(df_crudo)
        _registrar_fuente_h2h(df, df_crudo)
        # Elo recalculado desde el CSV cuando cambia el archivo (ver
        # elo_ranking.asegurar_elo); antes era una foto fija del 24/08.
        try:
            st = os.stat(CSV_PATH)
            clave_csv = (st.st_mtime_ns, st.st_size)
        except OSError:
            clave_csv = (len(df_crudo), str(df_crudo["fecha"].max()))
        asegurar_elo(df, clave_csv)
    return df


def get_temporada(liga_nombre):
    hoy = datetime.now()
    temporada_europea = hoy.year if hoy.month >= 8 else hoy.year - 1
    if liga_nombre in LIGAS_IDS:
        liga_id, temporada_fija = LIGAS_IDS[liga_nombre]
        temporada = temporada_fija if temporada_fija else temporada_europea
        return liga_id, temporada
    return None, temporada_europea


def _media_finita(x):
    """Mismo criterio que simulator._media_valida (numero finito, no None)."""
    try:
        return x is not None and bool(np.isfinite(x))
    except TypeError:
        return False


def simular(df, local, visitante):
    local_resuelto, corr_local = resolver_nombre_equipo(df, local)
    visitante_resuelto, corr_visitante = resolver_nombre_equipo(df, visitante)
    if corr_local:
        print(f"AVISO: '{local}' no coincide exacto, usando '{local_resuelto}' (correccion aproximada)")
    if corr_visitante:
        print(f"AVISO: '{visitante}' no coincide exacto, usando '{visitante_resuelto}' (correccion aproximada)")
    local, visitante = local_resuelto, visitante_resuelto

    # Semilla fija por partido+fecha, para que la simulacion de Poisson
    # de el mismo resultado sin importar cuantas veces se llame a simular()
    # el mismo dia (evita que la lista de partidos y el detalle del
    # partido muestren porcentajes ligeramente distintos entre si).
    # Usa hashlib en vez de hash() nativo porque hash() de strings no es
    # determinista entre reinicios del proceso (Render duerme por inactividad).
    try:
        import numpy as np
        import hashlib
        partido_pendiente = df[
            (df["equipo_local"] == local) & (df["equipo_visitante"] == visitante) &
            (df["estado"] == "NS")
        ]
        if not partido_pendiente.empty:
            fecha_partido = str(partido_pendiente.iloc[0]["fecha"])[:10]
        else:
            fecha_partido = "sin-fecha"
        texto_semilla = local + "|" + visitante + "|" + fecha_partido
        hash_bytes = hashlib.md5(texto_semilla.encode("utf-8")).digest()
        semilla = int.from_bytes(hash_bytes[:4], byteorder="big") % (2**31)
        np.random.seed(semilla)
    except Exception:
        pass

    # Liga del partido que se esta analizando (partido programado > liga
    # domestica mas frecuente del equipo > ultimo jugado como ultimo
    # recurso -- ver obtener_liga_partido). Se calcula una sola vez y se
    # comparte con las stats de ambos equipos (incluida la ventana por
    # condicion local/visitante, que la usa para no mezclar copas u
    # otra division) y con los filtros de presion/agresividad, en vez
    # de adivinar la liga por separado con la primera fila que aparezca
    # para el equipo local (podia no ser su liga domestica actual).
    liga_partido = obtener_liga_partido(df, local, visitante)

    stats_a = estadisticas_equipo_ultimos10(df, local, liga=liga_partido, condicion="local")
    stats_b = estadisticas_equipo_ultimos10(df, visitante, liga=liga_partido, condicion="visitante")
    if stats_a is None or stats_b is None:
        return None, None, None
    from liga_ranking import niveles_referencia
    stats_a["nivel_referencia"], stats_b["nivel_referencia"] = niveles_referencia(
        stats_a.get("liga_referencia"), stats_b.get("liga_referencia"), local, visitante, liga_partido
    )
    h2h = _h2h(df, local, visitante, n=5)

    # ---- Filtros adicionales de tarjetas (arbitro, presion, agresividad, clasico) ----
    try:
        from modelo_presion import calcular_tabla, calcular_presion, calcular_indice_agresividad, es_clasico
        tabla_liga = calcular_tabla(df, liga_partido)

        presion_local = calcular_presion(tabla_liga, local)
        presion_visitante = calcular_presion(tabla_liga, visitante)
        presion_promedio = (presion_local + presion_visitante) / 2

        agresividad_local, _ = calcular_indice_agresividad(df, local, liga_partido)
        agresividad_visitante, _ = calcular_indice_agresividad(df, visitante, liga_partido)
        agresividad_promedio = (agresividad_local + agresividad_visitante) / 2

        clasico = es_clasico(local, visitante)

        # Multiplicador combinado: base 1.0, cada factor puede sumar hasta +25%
        multiplicador_tarjetas = 1.0
        multiplicador_tarjetas += presion_promedio * 0.15
        multiplicador_tarjetas += agresividad_promedio * 0.10
        # NOTA: peso de clasico calibrado para futbol sudamericano (mas fisico).
        # Si se agregan ligas europeas, este peso deberia ser mas bajo alli,
        # ya que los derbis europeos tienden a menos tarjetas que los sudamericanos.
        if clasico:
            multiplicador_tarjetas += 0.35
        multiplicador_tarjetas = min(multiplicador_tarjetas, 1.5)
        multiplicador_tarjetas = 1 + FACTOR_MULTIPLICADOR_TARJETAS * (multiplicador_tarjetas - 1)

        # ---- Multiplicador de corners basado en intensidad ofensiva reciente ----
        from modelo_presion import calcular_indice_intensidad_ofensiva
        intensidad_local, _ = calcular_indice_intensidad_ofensiva(df, local, liga_partido)
        intensidad_visitante, _ = calcular_indice_intensidad_ofensiva(df, visitante, liga_partido)
        intensidad_promedio = (intensidad_local + intensidad_visitante) / 2
        # Base 1.0, hasta +/-20% segun que tan ofensivos vienen ambos equipos
        multiplicador_corners = 0.9 + (intensidad_promedio * 0.3)
        multiplicador_corners = max(0.8, min(multiplicador_corners, 1.3))

    except Exception:
        multiplicador_tarjetas = 1.0
        multiplicador_corners = 1.0
    goles_a, goles_b, corners_a, corners_b, tarjetas_a, tarjetas_b, tiros_arco_a, tiros_arco_b, tiros_total_a, tiros_total_b, atajadas_a, atajadas_b = ajustar_medias_con_rival(
        stats_a, stats_b, h2h, equipo_local=local, equipo_visitante=visitante
    )
    # Correccion de tiros del local (ver CORRECCION_LOCAL_TIROS_*). Las medias
    # sin corregir viajan aparte para muestrear al local con el mismo azar.
    tiros_arco_a_azar = tiros_total_a_azar = None
    if all(_media_finita(x) for x in (tiros_arco_a, tiros_arco_b, tiros_total_a, tiros_total_b)):
        tiros_arco_a_azar, tiros_total_a_azar = tiros_arco_a, tiros_total_a
        tiros_arco_a = tiros_arco_a + CORRECCION_LOCAL_TIROS_ARCO
        tiros_total_a = tiros_total_a + CORRECCION_LOCAL_TIROS_TOTAL
    # Sin multiplicador de goles por intensidad ofensiva (x0,95..x1,05, entro el
    # 04/08/2026 sin backtest): PREREGISTRO_multiplicador_goles.md, 07/11/2026.
    # Sacarlo cambia el Brier del 1X2 en -0,0006 (IC90 [-0,0008; -0,0004],
    # dentro de +-0,0010) y el 1X2 sigue pasando C1. La intensidad se sigue
    # usando para corners.
    # tarjetas_a + tarjetas_b ya es el mismo total que devolvia
    # ajustar_medias_con_rival() antes del split (Bloque 2 de Fase 2) --
    # el clip de 1.5-8.0 se aplico sobre la suma antes de repartir, ver
    # ajustar_medias_con_rival(). media_tarjetas_a se pasa ademas a
    # simular_partido_futbol() SOLO para el reparto proporcional final
    # (tarjetas_local_proj/tarjetas_visitante_proj), no cambia el
    # muestreo del total (Opcion A, ver conversacion de diseno).
    tarjetas = tarjetas_a + tarjetas_b

    # Confianza (k) en cada promedio para la mezcla Gamma-Poisson -- ver
    # n_efectivo_estimacion() y la conversacion de calibracion. Goles usa
    # n_partidos/n_partidos_condicion (siempre disponibles); corners/
    # tarjetas usan n_partidos_stats/n_partidos_condicion (solo partidos
    # con esos datos reales). El muestreo de tarjetas sigue siendo sobre
    # el TOTAL combinado (Opcion A, ver ajustar_medias_con_rival()), asi
    # que k_tarjetas usa la muestra mas chica de los dos equipos (el
    # eslabon mas debil determina cuanto ensanchar) igual que siempre.
    k_goles_a = n_efectivo_estimacion(stats_a["n_partidos"], stats_a["n_partidos_condicion"])
    k_goles_b = n_efectivo_estimacion(stats_b["n_partidos"], stats_b["n_partidos_condicion"])
    k_corners_a = n_efectivo_estimacion(stats_a["n_partidos_stats"], stats_a["n_partidos_condicion"])
    k_corners_b = n_efectivo_estimacion(stats_b["n_partidos_stats"], stats_b["n_partidos_condicion"])
    k_tarjetas = min(k_corners_a, k_corners_b)
    # Atajadas: mismo k que corners/tiros -- misma llamada de n_partidos_
    # stats (partidos con stats reales), atajadas es subconjunto de esas
    # filas (ver backfill, requeria corners_local ya poblado).
    k_atajadas_a = k_corners_a
    k_atajadas_b = k_corners_b

    # Elo casero -- SOLO influye en prob_local/prob_empate/prob_visitante
    # (ver elo_ranking.py y simular_partido_futbol). Si el equipo no tiene
    # rating todavia (archivo no generado, o equipo nunca visto), queda
    # en None y simular_partido_futbol() simplemente no aplica el ajuste.
    elo_ratings = cargar_elo_ratings()
    elo_local = elo_ratings.get(local, {}).get("rating")
    elo_visitante = elo_ratings.get(visitante, {}).get("rating")
    peso_elo = peso_elo_confianza(
        elo_ratings.get(local, {}).get("n_partidos"),
        elo_ratings.get(visitante, {}).get("n_partidos"),
    )

    sim = simular_partido_futbol(
        goles_a, goles_b,
        stats_a["std_goles_favor"], stats_b["std_goles_favor"],
        corners_a, corners_b, tarjetas,
        tiros_arco_a, tiros_arco_b, tiros_total_a, tiros_total_b,
        media_tarjetas_a=tarjetas_a,
        media_atajadas_a=atajadas_a, media_atajadas_b=atajadas_b,
        k_goles_a=k_goles_a, k_goles_b=k_goles_b,
        k_corners_a=k_corners_a, k_corners_b=k_corners_b,
        k_tarjetas=k_tarjetas,
        # Mismo k que corners -- ambos vienen de n_partidos_stats (misma
        # llamada a la API que trae corners/tarjetas/tiros juntos, ver
        # conversacion de diseno del Bloque 1).
        k_tiros_arco_a=k_corners_a, k_tiros_arco_b=k_corners_b,
        k_tiros_total_a=k_corners_a, k_tiros_total_b=k_corners_b,
        media_tiros_arco_a_azar=tiros_arco_a_azar, media_tiros_total_a_azar=tiros_total_a_azar,
        k_atajadas_a=k_atajadas_a, k_atajadas_b=k_atajadas_b,
        elo_local=elo_local, elo_visitante=elo_visitante, peso_elo=peso_elo,
    )

    # Ajuste H2H directo para Ambos Marcan - el modelo derivado de Poisson
    # puede diferir bastante del patron real de este cruce especifico
    # (ej. equipos que historicamente no se hacen goles entre si aunque
    # sean ofensivos contra otros rivales). Mismo peso_h2h con antiguedad
    # que ya se usa para goles/corners/tarjetas.
    try:
        import numpy as np
        if not h2h.empty:
            n_h2h_am = len(h2h)
            peso_h2h_am = min(0.15 + (n_h2h_am - 1) * 0.05, 0.30)
            fecha_mas_reciente_am = pd.to_datetime(h2h["fecha"]).max()
            if fecha_mas_reciente_am.tzinfo is not None:
                ahora_am = pd.Timestamp.now(tz=fecha_mas_reciente_am.tzinfo)
            else:
                ahora_am = pd.Timestamp.now()
            anios_am = (ahora_am - fecha_mas_reciente_am).days / 365.25
            mult_antiguedad_am = np.interp(anios_am, [0, 1, 2, 3], [1.0, 0.9, 0.7, 0.5])
            peso_h2h_am = peso_h2h_am * mult_antiguedad_am

            h2h_goles = h2h[h2h["goles_local"].notna() & h2h["goles_visitante"].notna()]
            if not h2h_goles.empty:
                ambos_marcan_h2h = ((h2h_goles["goles_local"] > 0) & (h2h_goles["goles_visitante"] > 0)).mean()
                peso_base_am = 1 - peso_h2h_am
                sim["prob_ambos_marcan"] = sim["prob_ambos_marcan"] * peso_base_am + ambos_marcan_h2h * peso_h2h_am
    except Exception:
        pass

    # Aplicar el multiplicador de arbitro/presion/agresividad/clasico a las tarjetas
    if multiplicador_tarjetas != 1.0 and "tarjetas_totales_proj" in sim:
        sim["tarjetas_totales_proj"] = sim["tarjetas_totales_proj"] * multiplicador_tarjetas
        # Mismo factor a la proyeccion por equipo (Bloque 2 de Fase 2) --
        # sin esto, tarjetas_local_proj + tarjetas_visitante_proj dejaba
        # de sumar tarjetas_totales_proj apenas el multiplicador no daba
        # exactamente 1.0 (la enorme mayoria de los partidos). Multiplicar
        # ambos por el mismo factor preserva la identidad Y el reparto
        # proporcional que ya se habia calculado.
        if sim.get("tarjetas_local_proj") is not None:
            sim["tarjetas_local_proj"] = sim["tarjetas_local_proj"] * multiplicador_tarjetas
        if sim.get("tarjetas_visitante_proj") is not None:
            sim["tarjetas_visitante_proj"] = sim["tarjetas_visitante_proj"] * multiplicador_tarjetas
        if "tarjetas_ou" in sim:
            media_ajustada = max(sim["tarjetas_totales_proj"], 0.1)
            # Mismo k_tarjetas que ya uso simular_partido_futbol() para
            # tarjetas_ou -- sin esto, este resampleo pisaba la mezcla
            # Gamma-Poisson con un Poisson puro, anulando la correccion
            # de calibracion en la enorme mayoria de partidos (el
            # multiplicador casi nunca da exactamente 1.0).
            #
            # Guardar/restaurar el estado del RNG alrededor de este
            # remuestreo -- mismo patron que ya se uso para tiros en
            # simular_partido_futbol() (ver ese comentario). El numero de
            # llamadas internas que hace _muestrear_conteo() a np.random
            # depende del VALOR de media_ajustada (Poisson con distinto
            # lambda consume una cantidad de bits variable), asi que un
            # cambio legitimo en el multiplicador de presion/tarjetas
            # (ej. el fix de calcular_tabla()) corria en silencio la
            # posicion del stream para el remuestreo de corners_ou de
            # abajo Y para el Monte Carlo de goles_1t en
            # get_analisis_partido() -- confirmado en vivo: sus valores de
            # entrada (corners_totales_proj, medias de goles_1t) no
            # cambiaban, solo el numero puntual del remuestreo.
            _rng_state_pre_tarjetas_ou = np.random.get_state()
            valores_sim = _muestrear_conteo(media_ajustada, k_tarjetas, 10000)
            np.random.set_state(_rng_state_pre_tarjetas_ou)
            for linea_ou in list(sim["tarjetas_ou"].keys()):
                sim["tarjetas_ou"][linea_ou] = {
                    "over": float(np.mean(valores_sim > linea_ou)),
                    "under": float(np.mean(valores_sim < linea_ou)),
                }

            # Tarjetas por equipo (Bloque 5): re-repartir con la MISMA
            # muestra ya resampleada de arriba (valores_sim) -- sin esto,
            # tarjetas_ou_local/visitante quedarian con el reparto de
            # ANTES del multiplicador de presion/tarjetas, inconsistente
            # con tarjetas_totales_proj/tarjetas_ou ya actualizados unas
            # lineas arriba. El ratio local/total no lo cambia el
            # reescalado uniforme (misma razon por la que tarjetas_local_
            # proj/visitante_proj arriba solo se multiplicaron por el
            # factor en vez de recalcularse), asi que se puede leer
            # directo de los proj ya reescalados.
            if sim.get("tarjetas_ou_local") is not None and sim["tarjetas_totales_proj"] > 0:
                peso_tarjetas_local_resampleo = sim["tarjetas_local_proj"] / sim["tarjetas_totales_proj"]
                _rng_state_pre_tarjetas_equipo_ou = np.random.get_state()
                tarjetas_a_resim = np.random.binomial(valores_sim, peso_tarjetas_local_resampleo)
                tarjetas_b_resim = valores_sim - tarjetas_a_resim
                np.random.set_state(_rng_state_pre_tarjetas_equipo_ou)
                for linea_ou in list(sim["tarjetas_ou_local"].keys()):
                    sim["tarjetas_ou_local"][linea_ou] = {
                        "over": float(np.mean(tarjetas_a_resim > linea_ou)),
                        "under": float(np.mean(tarjetas_a_resim < linea_ou)),
                    }
                for linea_ou in list(sim["tarjetas_ou_visitante"].keys()):
                    sim["tarjetas_ou_visitante"][linea_ou] = {
                        "over": float(np.mean(tarjetas_b_resim > linea_ou)),
                        "under": float(np.mean(tarjetas_b_resim < linea_ou)),
                    }

    # Aplicar el multiplicador de intensidad ofensiva a los corners
    if multiplicador_corners != 1.0 and "corners_totales_proj" in sim:
        sim["corners_totales_proj"] = sim["corners_totales_proj"] * multiplicador_corners
        # Mismo factor a la proyeccion por equipo (mismo criterio que ya
        # se aplica a tarjetas mas arriba) -- sin esto, corners_local_proj
        # + corners_visitante_proj dejaba de sumar corners_totales_proj
        # apenas el multiplicador no daba exactamente 1.0 (la enorme
        # mayoria de los partidos). Gap real de Bloque 3 (esas dos claves
        # y las tablas por equipo de mas abajo no se tocaban aca, quedaban
        # inconsistentes con el total ya ajustado) -- corregido en Bloque 5.
        if sim.get("corners_local_proj") is not None:
            sim["corners_local_proj"] = sim["corners_local_proj"] * multiplicador_corners
        if sim.get("corners_visitante_proj") is not None:
            sim["corners_visitante_proj"] = sim["corners_visitante_proj"] * multiplicador_corners
        if "corners_ou" in sim:
            media_ajustada_c = max(sim["corners_totales_proj"], 0.1)
            # Mismo criterio que arriba -- k combinado (el mas chico de
            # los dos equipos) ya que este resampleo trabaja sobre el
            # total combinado, no por separado local/visitante. Mismo
            # guardado/restauracion de RNG que el bloque de tarjetas_ou
            # de arriba, y por la misma razon.
            _rng_state_pre_corners_ou = np.random.get_state()
            valores_sim_c = _muestrear_conteo(media_ajustada_c, min(k_corners_a, k_corners_b), 10000)
            np.random.set_state(_rng_state_pre_corners_ou)
            for linea_ou in list(sim["corners_ou"].keys()):
                sim["corners_ou"][linea_ou] = {
                    "over": float(np.mean(valores_sim_c > linea_ou)),
                    "under": float(np.mean(valores_sim_c < linea_ou)),
                }

            # Corners por equipo (gap de Bloque 3, corregido aca): a
            # diferencia de tarjetas (que reparte un unico total con una
            # Binomial), corners_a/corners_b siempre fueron independientes
            # entre si desde su muestreo original en simulator.py -- asi
            # que se re-muestrean cada uno por separado con su propia
            # media ya ajustada y su propio k, en vez de derivarlos del
            # resampleo del total de arriba (valores_sim_c). Propio
            # guardado/restauracion de RNG, separado del de arriba.
            if sim.get("corners_ou_local") is not None:
                media_ajustada_local = max(sim["corners_local_proj"], 0.1)
                media_ajustada_visit = max(sim["corners_visitante_proj"], 0.1)
                _rng_state_pre_corners_equipo_ou = np.random.get_state()
                valores_sim_local = _muestrear_conteo(media_ajustada_local, k_corners_a, 10000)
                valores_sim_visit = _muestrear_conteo(media_ajustada_visit, k_corners_b, 10000)
                np.random.set_state(_rng_state_pre_corners_equipo_ou)
                for linea_ou in list(sim["corners_ou_local"].keys()):
                    sim["corners_ou_local"][linea_ou] = {
                        "over": float(np.mean(valores_sim_local > linea_ou)),
                        "under": float(np.mean(valores_sim_local < linea_ou)),
                    }
                for linea_ou in list(sim["corners_ou_visitante"].keys()):
                    sim["corners_ou_visitante"][linea_ou] = {
                        "over": float(np.mean(valores_sim_visit > linea_ou)),
                        "under": float(np.mean(valores_sim_visit < linea_ou)),
                    }

    # Estilo de juego (posesion del rival y pases propios) sobre remates, tiros al arco,
    # goles y corners por equipo. Solo lo que paso su prueba (ver estilo.py). Si falla, sin cambios.
    try:
        sim, _ = ESTILO.ajustar_sim(sim, df, local, visitante)
    except Exception as e:  # noqa: BLE001
        print(f"estilo: sin ajuste para {local} - {visitante}: {e}")

    return sim, stats_a, stats_b


CUOTAS_CACHE_PATH = os.path.join(os.path.dirname(__file__), "cuotas_cache.json")
_cache_cuotas = None


def _cargar_cuotas_cache():
    """Cuotas reales de Betano/1xBet por fixture_id, armadas por
    actualizar_cuotas_cache() en el cron (api_to_csv.py) -- nunca se
    llama a la API de cuotas en vivo desde un request de usuario. Cache
    en memoria sin TTL, mismo criterio que _cache_ranking_fifa: el archivo solo cambia una vez al dia. Se usa
    SOLO como filtro de disponibilidad real en calcular_top3() (Regla 3),
    no para ordenar -- el criterio de orden sigue siendo probabilidad."""
    global _cache_cuotas
    if _cache_cuotas is not None:
        return _cache_cuotas
    if not os.path.exists(CUOTAS_CACHE_PATH):
        _cache_cuotas = {}
        return _cache_cuotas
    try:
        with open(CUOTAS_CACHE_PATH, "r", encoding="utf-8") as f:
            _cache_cuotas = json.load(f)
    except Exception:
        _cache_cuotas = {}
    return _cache_cuotas


DATOS_META_PATH = os.path.join(os.path.dirname(__file__), "datos_meta.json")


def get_meta():
    """Cuando se sincronizaron por ultima vez futbol_partidos.csv y
    cuotas_cache.json desde analista-futbol (ver sync-check.yml). Ese
    archivo lo escribe el workflow en el mismo commit que actualiza los
    datos -- NO usar mtime de los CSV/JSON aca: git checkout en cada
    deploy de Render pisa el mtime real con la hora del deploy."""
    if not os.path.exists(DATOS_META_PATH):
        return {"datos_actualizados_en": None}
    try:
        with open(DATOS_META_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"datos_actualizados_en": None}


CASAS_CUOTAS = ("1xBet", "Betano")  # orden de preferencia/fallback por defecto
                                     # -- primera opcion a probar, despues
                                     # se recorre el resto en este orden.
                                     # Mismas 2 casas que ya trackea
                                     # analista_futbol/api_to_csv.py.


def _es_formato_nuevo_cuotas(entry):
    """cuotas_cache.json paso de {mercado: cuota} (promedio, sin casa) a
    {casa: {mercado: cuota}} (cuota real de cada casa por separado, ver
    conversacion de diseno). Distingue el formato mirando si los VALORES
    del entry son dicts (nuevo) o numeros (viejo) -- soporta ambos
    durante la transicion (el cron de analista_futbol y el deploy de
    este backend no se sincronizan el mismo dia, ver check_sync.py)."""
    return any(isinstance(v, dict) for v in entry.values())


def _resolver_cuota_mercado(entry, mercado, casa_preferida="1xBet"):
    """Cuota real de UN mercado (ej. "Over 2.5 goles"), con fallback por
    partido: si casa_preferida no cubre este mercado en este partido
    puntual, prueba las demas casas en el orden de CASAS_CUOTAS. Nunca
    oculta de que casa salio -- devuelve (cuota, fuente_real).
    fuente_real=None si no hay cobertura real en ninguna casa, o si el
    dato viene del formato viejo (plano, sin casa) durante la transicion."""
    if not entry:
        return None, None
    if not _es_formato_nuevo_cuotas(entry):
        valor = entry.get(mercado)
        return (valor, None) if valor is not None else (None, None)
    orden = (casa_preferida,) + tuple(c for c in CASAS_CUOTAS if c != casa_preferida)
    for casa in orden:
        valor = entry.get(casa, {}).get(mercado)
        if valor is not None:
            return valor, casa
    return None, None


def _resolver_1x2_casa(entry, casa_preferida="1xBet"):
    """Como _resolver_cuota_mercado(), pero para 1X2 completo: las 3 patas
    (local/empate/visitante) tienen que salir de LA MISMA casa -- mezclar
    "local de Betano" con "empate de 1xBet" deja de ser un mercado
    coherente (cada casa arma su propia distribucion de probabilidad
    entre los 3 resultados). Devuelve (cuota_local, cuota_empate,
    cuota_visitante, fuente_real), con fuente_real=None si ninguna casa
    cubre las 3 patas completas (o si es formato viejo)."""
    if not entry:
        return None, None, None, None
    if not _es_formato_nuevo_cuotas(entry):
        if all(k in entry for k in ("Gana local", "Empate", "Gana visitante")):
            return entry["Gana local"], entry["Empate"], entry["Gana visitante"], None
        return None, None, None, None
    orden = (casa_preferida,) + tuple(c for c in CASAS_CUOTAS if c != casa_preferida)
    for casa in orden:
        datos = entry.get(casa)
        if datos and all(k in datos for k in ("Gana local", "Empate", "Gana visitante")):
            return datos["Gana local"], datos["Empate"], datos["Gana visitante"], casa
    return None, None, None, None


def _calcular_cuotas_1x2(fixture_id, prob_local, prob_empate, prob_visitante, casa_preferida="1xBet"):
    """Cuota Local/Empate/Visitante para las barras de 'Partidos de hoy' --
    SIEMPRE devuelve una cuota, real o aproximada, nunca None (pedido
    explicito: el usuario quiere ver un numero de cuota siempre, con un
    badge que distinga el origen).

    - Real: si alguna casa (empezando por casa_preferida, con fallback
      automatico por partido a las demas en CASAS_CUOTAS) cubre las 3
      lineas de Match Winner para este fixture. fuente_real dice de que
      casa salio realmente; casa_solicitada es la que se pidio;
      es_fallback es True cuando la casa usada no es la solicitada --
      el frontend nunca tiene que adivinar de donde salio la cuota.
    - Aproximada: si ninguna casa cubre este fixture, se calcula con la
      formula inversa de la probabilidad ya ajustada del modelo
      (cuota = 1 / probabilidad), mismo criterio que
      calcular_value_bet_manual().

    En los dos casos las cuotas se vuelven a convertir a probabilidad
    implicita (1 / cuota) y se normalizan para que sumen 100 -- las cuotas
    reales solas suman mas de 100% por el margen de la casa, y esto
    mantiene el mismo pipeline para real y aproximada en vez de dos
    caminos distintos (ver conversacion de diseno)."""
    try:
        fixture_id_str = str(int(fixture_id)) if fixture_id is not None and pd.notna(fixture_id) else None
    except (TypeError, ValueError):
        fixture_id_str = None
    entry = _cargar_cuotas_cache().get(fixture_id_str) if fixture_id_str else None

    cuota_local, cuota_empate, cuota_visitante, fuente_real = _resolver_1x2_casa(entry, casa_preferida)

    if cuota_local is not None:
        origen = "real"
    else:
        origen = "aproximada"
        cuota_local = round(1 / max(prob_local / 100, 0.001), 2)
        cuota_empate = round(1 / max(prob_empate / 100, 0.001), 2)
        cuota_visitante = round(1 / max(prob_visitante / 100, 0.001), 2)

    imp_local = 1 / cuota_local
    imp_empate = 1 / cuota_empate
    imp_visitante = 1 / cuota_visitante
    total = imp_local + imp_empate + imp_visitante
    factor = 100 / total if total > 0 else 0

    return {
        "cuota_local": cuota_local,
        "cuota_empate": cuota_empate,
        "cuota_visitante": cuota_visitante,
        "cuota_origen": origen,
        "casa_solicitada": casa_preferida,
        "fuente_real": fuente_real,
        "es_fallback": bool(fuente_real and fuente_real != casa_preferida),
        "prob_local": round(imp_local * factor, 1),
        "prob_empate": round(imp_empate * factor, 1),
        "prob_visitante": round(imp_visitante * factor, 1),
    }


def _ou_con_cuotas(ou_sim, sufijo, fixture_id, casa_preferida="1xBet"):
    """Bloque Over/Under de un mercado total (goles/corners/tarjetas) con la
    cuota REAL de cada linea al lado de la probabilidad del modelo:
    {linea: {over, under, over_cuota, under_cuota, fuente_real, es_fallback}}.

    Las dos patas de una linea salen de LA MISMA casa (misma razon que
    _resolver_1x2_casa: cada casa arma su propio margen entre Over y
    Under). Empieza por casa_preferida y prueba las demas en el orden de
    CASAS_CUOTAS. Sin cobertura real -> over_cuota/under_cuota/fuente_real
    en None (nunca una cuota aproximada, a diferencia de cuotas_1x2). Solo
    las lineas que cuotas_cache.json realmente trae (ver
    MAPEO_MERCADOS_CUOTAS en analista_futbol) resuelven una cuota; el resto
    queda en None sin necesidad de una lista de lineas aca. Los campos
    over/under (probabilidad, en %) no cambian."""
    try:
        fixture_id_str = str(int(fixture_id)) if fixture_id is not None and pd.notna(fixture_id) else None
    except (TypeError, ValueError):
        fixture_id_str = None
    entry = _cargar_cuotas_cache().get(fixture_id_str) if fixture_id_str else None
    orden = (casa_preferida,) + tuple(c for c in CASAS_CUOTAS if c != casa_preferida)

    resultado = {}
    for linea, v in ou_sim.items():
        over_cuota = under_cuota = fuente_real = None
        if entry and _es_formato_nuevo_cuotas(entry):
            for casa in orden:
                datos = entry.get(casa) or {}
                o = datos.get(f"Over {linea} {sufijo}")
                u = datos.get(f"Under {linea} {sufijo}")
                if o is not None and u is not None:
                    over_cuota, under_cuota, fuente_real = o, u, casa
                    break
        resultado[str(linea)] = {
            "over": round(v["over"] * 100, 1),
            "under": round(v["under"] * 100, 1),
            "over_cuota": over_cuota,
            "under_cuota": under_cuota,
            "fuente_real": fuente_real,
            "es_fallback": bool(fuente_real and fuente_real != casa_preferida),
        }
    return resultado


TEAM_IDS_PATH = os.path.join(os.path.dirname(__file__), "cache_team_ids.json")
_cache_team_ids = None


def _cargar_team_ids():
    """Nombre de equipo -> id de api-football, sincronizado desde
    analista-futbol por check_sync.py/GitHub Actions (ver
    app/services/cache_team_ids.json) -- nunca se resuelve en vivo desde
    un request de usuario, mismo criterio que _cargar_cuotas_cache().
    Puede no tener un equipo puntual todavia si el cache de origen
    (513 equipos a la fecha de este comentario) no llego a resolverlo."""
    global _cache_team_ids
    if _cache_team_ids is not None:
        return _cache_team_ids
    if not os.path.exists(TEAM_IDS_PATH):
        _cache_team_ids = {}
        return _cache_team_ids
    try:
        with open(TEAM_IDS_PATH, "r", encoding="utf-8") as f:
            _cache_team_ids = json.load(f)
    except Exception:
        _cache_team_ids = {}
    return _cache_team_ids


def _logo_equipo(nombre):
    """URL del escudo real del equipo (CDN publico de api-football, no
    necesita API key ni gasta cuota). None si el equipo todavia no tiene
    id cacheado -- el frontend cae al circulo de iniciales en ese caso."""
    team_id = _cargar_team_ids().get(nombre)
    return f"https://media.api-sports.io/football/teams/{team_id}.png" if team_id else None


ESTADOS_FINALIZADOS_FORMA = ("FT", "AET", "PEN")  # PEN = empate en el marcador
                                                    # de 90/120' definido por penales;
                                                    # el gol de la tanda no esta en el
                                                    # CSV, así que cuenta como empate
                                                    # para "forma" -- mismo criterio
                                                    # que usan la mayoria de apps


def _ultimos_resultados_equipo(df, equipo, n=5):
    """Ultimos n resultados (W/D/L) de un equipo contra CUALQUIER rival, para
    la fila de 'ultimos 5' de la tarjeta de partido en Inicio -- no confundir
    con ultimos_enfrentamientos_directos() (esa es H2H entre 2 equipos
    puntuales). Devuelve del mas antiguo al mas reciente (izquierda->derecha
    cronologico, mismo criterio que el mockup aprobado)."""
    finalizados = df[df["estado"].isin(ESTADOS_FINALIZADOS_FORMA)]
    partidos = finalizados[
        (finalizados["equipo_local"] == equipo) | (finalizados["equipo_visitante"] == equipo)
    ].sort_values("fecha", ascending=False).head(n)
    resultados = []
    for _, row in partidos.iterrows():
        if row["equipo_local"] == equipo:
            gf, gc = row["goles_local"], row["goles_visitante"]
        else:
            gf, gc = row["goles_visitante"], row["goles_local"]
        if pd.isna(gf) or pd.isna(gc):
            continue
        resultados.append("W" if gf > gc else ("L" if gf < gc else "D"))
    resultados.reverse()
    return resultados


def _obtener_fixture_id_pendiente(df, local, visitante):
    """Fixture_id del proximo partido NS entre estos dos equipos (o el mas
    reciente si no hay ninguno pendiente) -- mismo criterio de preferencia
    que _obtener_ajuste_ia(), para buscar la cuota real del partido que se
    va a jugar, no de un cruce historico viejo."""
    try:
        fila = df[(df["equipo_local"] == local) & (df["equipo_visitante"] == visitante)]
        if fila.empty:
            return None
        pendientes = fila[fila["estado"] == "NS"]
        fila_ordenada = (pendientes if not pendientes.empty else fila).sort_values("fecha", ascending=False)
        fid = fila_ordenada.iloc[0].get("fixture_id")
        return int(fid) if pd.notna(fid) else None
    except Exception:
        return None


CUOTA_MINIMA_DISPONIBILIDAD = 1.15  # por debajo de esto, "practicamente
                                     # sin pago" -- se descarta igual que
                                     # si no hubiera cuota

PROB_TECHO_INFORMATIVO = 0.92
"""Red de seguridad adicional (Bloque 7): un candidato con prob >= esto
se descarta de Top3/picks combinados sin importar mercado o si es
total/por equipo -- "obvio", no aporta informacion real aunque el
modelo lo calcule bien. Valor elegido con datos reales, no adivinado:
medido sobre el pool completo de produccion (185+ partidos, ver
regresion del Bloque 6) -- la distribucion de probabilidad de los
candidatos NO tiene un salto/codo natural (gradiente suave: p90=81.4%,
p95=84.4%, p99=89.6%), asi que no hay un punto "correcto" objetivo;
92% cae justo por encima de p95-p97, recorta solo el 3-5% mas extremo
de la cola sin tocar picks de alta confianza genuina (80-88%).
Probado en la misma regresion CON este techo (y hasta con 85%, mas
agresivo): 0/185 partidos quedan con menos de 3 picks -- ~24.5
candidatos con prob>=60% por partido en promedio, sobra profundidad,
no hace falta ningun fallback."""

RANGO_PICK3_BAJO = 0.65
RANGO_PICK3_ALTO = 0.78
"""Pick #3 de Top3 (Bloque 8): en vez del 3er candidato mas probable,
el de mayor probabilidad dentro de [RANGO_PICK3_BAJO, RANGO_PICK3_ALTO]
-- picks #1 y #2 siguen siendo los 2 mas probables (la base solida),
pick #3 pasa a ser deliberadamente mas incierto en vez de "casi tan
seguro como los otros dos". Rango elegido con datos reales, no
adivinado: medido sobre el pool completo de produccion (185 partidos,
partidos-rango 14 dias) -- el pick #3 de HOY (3er mas probable) ya
tiene mediana 78.2% (p25=75.1%, p75=81.6%), el techo del Bloque 7 ya
lo venia moderando de por si, pero el p75 muestra que 1 de cada 4
partidos segia siendo bastante confiado. 65-78% probado contra 5
rangos alternativos (65-75%, 68-80%, 60-75%, 65-80%, 70-80%): el que
da 0/185 fallback y deja el pick#3 resultante (mediana 76.0%)
claramente por debajo de los picks #1/#2 (mediana 85.7%/81.3%) sin
acercarse al piso de 60% (ruido puro, sin informacion real)."""


def calcular_top3(sim, fixture_id, stats_a=None, stats_b=None, equipo_local=None, equipo_visitante=None):
    """Top3 por PROBABILIDAD PURA del modelo -- criterio original, sin la
    verificacion de disponibilidad real (Betano/1xBet) que se agrego
    despues y se volvio a sacar (ver conversacion). Tres reglas sobre la
    lista ordenada por probabilidad:

    1. Orden por probabilidad descendente (igual que siempre).
    2. Sin mercados repetidos: cada candidato trae su `mercado`/`equipo`
       explicitos (ver Candidato, Bloque 4) en vez de derivarlos del
       texto de `nombre` -- dos candidatos con el mismo (mercado, equipo)
       no pueden entrar juntos ('Over 1.5 tarjetas' y 'Over 2.5 tarjetas'
       son la misma apuesta de fondo con distinta linea), y
       GRUPOS_EXCLUYENTES cubre los pocos casos donde dos outcomes
       mutuamente excluyentes NO comparten `mercado` id (ej. resultado_
       local/visitante) -- generaliza el viejo OPUESTOS sin enumerar
       pares a mano.
    3. Sin "sabor" repetido (Bloque 6): ademas de la regla 2 (familia
       exacta por (mercado, equipo)), un segundo set (`sabores_usados`)
       bloquea repetir el mismo `mercado` sin importar equipo -- evita
       que "Over 8.5 corners" (total) y "Over 4.5 corners (Equipo)"
       convivan en el mismo Top3 aunque tecnicamente sean familias
       distintas. Es una regla de PRESENTACION, no cambia la definicion
       de familia del Bloque 4 (que sigue siendo correcta para lo que
       resuelve: excluir apuestas de fondo iguales). Sin este cap,
       medido en 185+ partidos reales: 62-71% de los Top3 mostraban 2-3
       picks del mismo mercado base (ej. 3 picks de tarjetas en un
       partido) -- con el cap, 0/186 en la misma regresion, sin dejar
       ningun Top3 con menos de 3 picks (siempre hay suficientes sabores
       distintos con prob >=60%).
    4. Sin candidatos "obvios" (Bloque 7): PROB_TECHO_INFORMATIVO (92%)
       -- un candidato con probabilidad >= eso se salta sin importar
       mercado ni equipo, sin marcar familia/sabor como usados (misma
       logica que "sin cuota real" de la regla del picks combinados).
       Ver docstring de PROB_TECHO_INFORMATIVO para como se elegio el
       valor con datos reales. Medido en la misma regresion de 185+
       partidos: nunca deja un Top3 con menos de 3 picks (probado
       hasta con 85%, mas agresivo que 92%).
    5. Pick #3 deliberadamente incierto (Bloque 8): picks #1 y #2 son
       los 2 candidatos mas probables (igual que las reglas 1-4 de
       arriba). Pick #3 YA NO es el 3er mas probable -- es el de mayor
       probabilidad dentro de [RANGO_PICK3_BAJO, RANGO_PICK3_ALTO]
       (65-78%) que no choque familia/sabor con los picks #1/#2. Ver
       docstring de RANGO_PICK3_BAJO para como se elegio el rango con
       datos reales. Fallback si ningun candidato cae en el rango
       (choca con familia/sabor de los picks 1-2, o el partido no
       tiene candidatos ahi): cae al 3er mas probable, igual que el
       comportamiento pre-Bloque-8 -- medido en la misma regresion de
       185 partidos, el fallback se activa en 0/185 con este rango.

    equipo_local/equipo_visitante: nombres reales de los equipos, solo
    para el DISPLAY de los candidatos por equipo (Bloque 6) -- si no se
    pasan (compatibilidad), simplemente no se agregan esos candidatos,
    Top3 sigue funcionando igual que antes del Bloque 6.

    La cuota (via cuotas_cache.json) se sigue adjuntando a cada pick como
    dato informativo, pero YA NO filtra ni descarta candidatos -- puede
    venir None si no hay cuota real para esa linea. Todo el mecanismo de
    verificacion de disponibilidad (CUOTA_MINIMA_DISPONIBILIDAD,
    _cargar_cuotas_cache()) queda intacto sin usarse para el filtro, por
    si se retoma mas adelante.

    Cada pick trae ademas "fuente_real" (de que casa salio la cuota,
    resuelta por partido via _resolver_cuota_mercado() con fallback
    automatico a la otra casa si casa_preferida no cubre ese mercado
    puntual) -- nunca se oculta de donde salio, aunque dos partidos
    distintos del mismo Top Picks terminen mostrando casas distintas.

    Y "siguiente" (nota de Top Picks): el mejor candidato que quedo afuera
    del Top3 y cuanto le saco el pick ({mercado, prob, margen, franja}, o
    None si no quedo ninguno elegible). Informativo: no cambia que picks
    salen. Ver el comentario junto a _siguiente() mas abajo."""
    stats_ok = tiene_datos_suficientes(stats_a) and tiene_datos_suficientes(stats_b)
    candidatos = [
        Candidato("Gana local", sim["prob_local"], "resultado_local", None),
        Candidato("Empate", sim["prob_empate"], "resultado_empate", None),
        Candidato("Gana visitante", sim["prob_visitante"], "resultado_visitante", None),
        Candidato("1X (Local o Empate)", sim["prob_1x"], "doble_oportunidad_1x", None),
        Candidato("X2 (Empate o Visitante)", sim["prob_x2"], "doble_oportunidad_x2", None),
        Candidato("Ambos marcan", sim["prob_ambos_marcan"], "ambos_marcan", None),
        Candidato("Over 1.5 goles", sim["goles_ou"][1.5]["over"], "goles_ou", None),
        Candidato("Under 1.5 goles", sim["goles_ou"][1.5]["under"], "goles_ou", None),
        Candidato("Over 2.5 goles", sim["goles_ou"][2.5]["over"], "goles_ou", None),
        Candidato("Under 2.5 goles", sim["goles_ou"][2.5]["under"], "goles_ou", None),
        Candidato("Over 3.5 goles", sim["goles_ou"][3.5]["over"], "goles_ou", None),
        Candidato("Under 3.5 goles", sim["goles_ou"][3.5]["under"], "goles_ou", None),
    ]
    if stats_ok:
        candidatos += [
            Candidato("Over 7.5 corners", sim["corners_ou"][7.5]["over"], "corners_ou", None),
            Candidato("Under 7.5 corners", sim["corners_ou"][7.5]["under"], "corners_ou", None),
            Candidato("Over 8.5 corners", sim["corners_ou"][8.5]["over"], "corners_ou", None),
            Candidato("Under 8.5 corners", sim["corners_ou"][8.5]["under"], "corners_ou", None),
            Candidato("Over 2.5 tarjetas", sim["tarjetas_ou"][2.5]["over"], "tarjetas_ou", None),
            Candidato("Under 2.5 tarjetas", sim["tarjetas_ou"][2.5]["under"], "tarjetas_ou", None),
            Candidato("Over 3.5 tarjetas", sim["tarjetas_ou"][3.5]["over"], "tarjetas_ou", None),
            Candidato("Under 3.5 tarjetas", sim["tarjetas_ou"][3.5]["under"], "tarjetas_ou", None),
        ]
        # Tiros/atajadas (Bloque 1): mismo patron que corners/tarjetas de
        # arriba, pero con guard defensivo -- a diferencia de corners_ou/
        # tarjetas_ou (siempre presentes), tiros_arco_ou/tiros_total_ou/
        # atajadas_ou pueden venir None de simulator.py para otros callers
        # que no pasan esas medias (ver simular_partido_futbol()). En el
        # camino real de simular() de este archivo siempre vienen, este
        # guard es solo para no asumirlo.
        tiros_arco_ou = sim.get("tiros_arco_ou")
        if tiros_arco_ou:
            candidatos += [
                Candidato("Over 6.5 tiros al arco", tiros_arco_ou[6.5]["over"], "tiros_arco_ou", None),
                Candidato("Under 6.5 tiros al arco", tiros_arco_ou[6.5]["under"], "tiros_arco_ou", None),
                Candidato("Over 7.5 tiros al arco", tiros_arco_ou[7.5]["over"], "tiros_arco_ou", None),
                Candidato("Under 7.5 tiros al arco", tiros_arco_ou[7.5]["under"], "tiros_arco_ou", None),
            ]
        tiros_total_ou = sim.get("tiros_total_ou")
        if tiros_total_ou:
            candidatos += [
                Candidato("Over 23.5 tiros totales", tiros_total_ou[23.5]["over"], "tiros_total_ou", None),
                Candidato("Under 23.5 tiros totales", tiros_total_ou[23.5]["under"], "tiros_total_ou", None),
                Candidato("Over 24.5 tiros totales", tiros_total_ou[24.5]["over"], "tiros_total_ou", None),
                Candidato("Under 24.5 tiros totales", tiros_total_ou[24.5]["under"], "tiros_total_ou", None),
            ]
        atajadas_ou = sim.get("atajadas_ou")
        if atajadas_ou:
            candidatos += [
                Candidato("Over 4.5 atajadas", atajadas_ou[4.5]["over"], "atajadas_ou", None),
                Candidato("Under 4.5 atajadas", atajadas_ou[4.5]["under"], "atajadas_ou", None),
                Candidato("Over 5.5 atajadas", atajadas_ou[5.5]["over"], "atajadas_ou", None),
                Candidato("Under 5.5 atajadas", atajadas_ou[5.5]["under"], "atajadas_ou", None),
            ]

        if equipo_local and equipo_visitante:
            candidatos += _candidatos_equipo(sim, equipo_local, equipo_visitante)

    candidatos = [c for c in candidatos if not _candidato_oculto(c)]
    candidatos = sorted(candidatos, key=lambda c: c.prob, reverse=True)

    # fixture_id puede llegar como numpy.float64 (columnas del CSV con NaN
    # en otro lado se vuelven float64 aunque este valor puntual sea un id
    # entero) -- str() directo da "1549744.0" y nunca matchea la clave
    # "1549744" del JSON. Normalizar a int primero.
    try:
        fixture_id_str = str(int(fixture_id)) if fixture_id is not None and pd.notna(fixture_id) else None
    except (TypeError, ValueError):
        fixture_id_str = None
    cuotas_partido = _cargar_cuotas_cache().get(fixture_id_str, {}) if fixture_id_str else {}

    resultado = []
    usados = set()
    familias_usadas = set()
    sabores_usados = set()  # Bloque 6, ver regla 3 del docstring

    # Picks #1 y #2 (Bloque 8): los 2 mas probables, igual que siempre
    # (reglas 1-4), pero tope 2 en vez de 3 -- el pick #3 se resuelve
    # aparte mas abajo con su propio criterio.
    for c in candidatos:
        if c.prob < 0.60:
            break
        if c.prob >= PROB_TECHO_INFORMATIVO:
            continue  # Bloque 7: demasiado "obvio", se salta sin marcar familia/sabor
        bloqueados = {(m, c.equipo) for m in _mercados_bloqueados_por(c.mercado)}
        if c.nombre in usados or bloqueados & familias_usadas or c.mercado in sabores_usados:
            continue
        cuota, fuente_real = _resolver_cuota_mercado(cuotas_partido, c.nombre)  # informativo, ya no filtra (ver docstring)
        resultado.append({"mercado": c.nombre, "prob": round(c.prob * 100, 1), "cuota": cuota, "fuente_real": fuente_real})
        usados.add(c.nombre)
        familias_usadas |= bloqueados
        sabores_usados.add(c.mercado)
        if len(resultado) == 2:
            break

    # Pick #3 (Bloque 8): el de mayor probabilidad dentro del rango
    # moderado, sin chocar familia/sabor con los picks #1/#2.
    # `candidatos` ya viene ordenado desc, asi que el primero que
    # entre en el rango y no choque es el de mayor prob dentro de el.
    pick3 = None
    for c in candidatos:
        if c.prob > RANGO_PICK3_ALTO:
            continue
        if c.prob < RANGO_PICK3_BAJO:
            break  # ordenado desc -- ya no hay candidatos utiles debajo
        bloqueados = {(m, c.equipo) for m in _mercados_bloqueados_por(c.mercado)}
        if c.nombre in usados or bloqueados & familias_usadas or c.mercado in sabores_usados:
            continue
        pick3 = c
        break

    if pick3 is None:
        # Fallback: ningun candidato en rango (choque de familia/sabor
        # con los picks 1-2, o el partido no tiene nada ahi) -- cae al
        # 3er mas probable, mismo comportamiento que antes del Bloque 8.
        for c in candidatos:
            if c.prob < 0.60:
                break
            if c.prob >= PROB_TECHO_INFORMATIVO:
                continue
            bloqueados = {(m, c.equipo) for m in _mercados_bloqueados_por(c.mercado)}
            if c.nombre in usados or bloqueados & familias_usadas or c.mercado in sabores_usados:
                continue
            pick3 = c
            break

    pick3_en_rango = pick3 is not None and RANGO_PICK3_BAJO <= pick3.prob <= RANGO_PICK3_ALTO
    if pick3 is not None:
        cuota, fuente_real = _resolver_cuota_mercado(cuotas_partido, pick3.nombre)
        resultado.append({"mercado": pick3.nombre, "prob": round(pick3.prob * 100, 1), "cuota": cuota, "fuente_real": fuente_real})
        usados.add(pick3.nombre)
        familias_usadas |= {(m, pick3.equipo) for m in _mercados_bloqueados_por(pick3.mercado)}
        sabores_usados.add(pick3.mercado)

    # Siguiente candidato (nota de Top Picks): el mejor que quedo AFUERA
    # del Top3, con las mismas reglas del puesto y sin repetir la apuesta
    # de fondo de ningun pick ya mostrado (familia/sabor de los 3). Picks
    # #1/#2 compiten en [60%, techo); el #3 en su franja 65-78% -- contra
    # todos los de afuera su margen saldria negativo, porque se elige con
    # otra regla. Si el #3 cayo al fallback, compite como #1/#2. None si
    # no queda ningun candidato elegible (partidos con pocos mercados).
    def _siguiente(bajo, alto):
        for c in candidatos:
            if c.nombre in usados or not (bajo <= c.prob <= alto):
                continue
            if c.prob >= PROB_TECHO_INFORMATIVO:
                continue
            bloqueados = {(m, c.equipo) for m in _mercados_bloqueados_por(c.mercado)}
            if bloqueados & familias_usadas or c.mercado in sabores_usados:
                continue
            return c
        return None

    siguiente_general = _siguiente(0.60, 1.0)
    siguiente_pick3 = _siguiente(RANGO_PICK3_BAJO, RANGO_PICK3_ALTO) if pick3_en_rango else siguiente_general
    for i, pick in enumerate(resultado):
        s = siguiente_pick3 if i == 2 else siguiente_general
        pick["siguiente"] = None if s is None else {
            "mercado": s.nombre,
            "prob": round(s.prob * 100, 1),
            # margen sobre los valores YA redondeados que ve el usuario
            "margen": round(pick["prob"] - round(s.prob * 100, 1), 1),
            # [bajo, alto] si compitio dentro de la franja del pick #3
            "franja": [round(RANGO_PICK3_BAJO * 100, 1), round(RANGO_PICK3_ALTO * 100, 1)]
                      if i == 2 and pick3_en_rango else None,
        }

    return resultado


def calcular_picks_combinados(sim, fixture_id, stats_a=None, stats_b=None, equipo_local=None, equipo_visitante=None):
    """Hermana de calcular_top3(), para la pantalla de Inicio nueva
    ("Top 10 picks del dia" filtrado por Mis Competiciones) -- NO
    reemplaza ni modifica calcular_top3(), que sigue siendo probabilidad
    pura para todo lo que ya la usa.

    Mismas 2 reglas de candidatos/familia, MAS el criterio combinado que
    se saco de calcular_top3(): un candidato solo entra si tiene
    probabilidad >= 60% Y Betano o 1xBet tienen esa linea con cuota >=
    CUOTA_MINIMA_DISPONIBILIDAD. Si no hay cuota real, se SALTA el
    candidato sin marcar su familia como usada (la familia sigue libre
    para una linea distinta que si tenga cuota).

    Sin tope de cantidad -- el orquestador global
    (_calcular_top10_mis_competiciones) es el que corta en 10 despues de
    juntar los picks de todos los partidos filtrados y ordenar por
    probabilidad.

    Hallazgo del Bloque 6 (candidatos por equipo): por el filtro de
    cuota real de arriba, los candidatos por equipo casi no aparecen en
    "Top 10 mis competiciones" todavia -- cuotas_cache.json no tiene
    ninguna linea para los nombres de mercado nuevos (nunca vistos por
    el scraper de Betano/1xBet), asi que el candidato pierde el filtro
    de cuota casi siempre aunque tenga probabilidad >=60%. Confirmado
    en vivo: 0 picks por equipo en una muestra real de 10 resultados de
    esta funcion, contra 28/55 en calcular_top3() (que no exige cuota)
    para los mismos partidos. No es un bug de esta funcion ni del
    Bloque 6 -- es simplemente que el scraper de cuotas todavia no
    cubre estos mercados. Se resuelve solo apenas haya cobertura real,
    sin tocar este codigo."""
    stats_ok = tiene_datos_suficientes(stats_a) and tiene_datos_suficientes(stats_b)
    candidatos = [
        Candidato("Gana local", sim["prob_local"], "resultado_local", None),
        Candidato("Empate", sim["prob_empate"], "resultado_empate", None),
        Candidato("Gana visitante", sim["prob_visitante"], "resultado_visitante", None),
        Candidato("1X (Local o Empate)", sim["prob_1x"], "doble_oportunidad_1x", None),
        Candidato("X2 (Empate o Visitante)", sim["prob_x2"], "doble_oportunidad_x2", None),
        Candidato("Ambos marcan", sim["prob_ambos_marcan"], "ambos_marcan", None),
        Candidato("Over 1.5 goles", sim["goles_ou"][1.5]["over"], "goles_ou", None),
        Candidato("Under 1.5 goles", sim["goles_ou"][1.5]["under"], "goles_ou", None),
        Candidato("Over 2.5 goles", sim["goles_ou"][2.5]["over"], "goles_ou", None),
        Candidato("Under 2.5 goles", sim["goles_ou"][2.5]["under"], "goles_ou", None),
        Candidato("Over 3.5 goles", sim["goles_ou"][3.5]["over"], "goles_ou", None),
        Candidato("Under 3.5 goles", sim["goles_ou"][3.5]["under"], "goles_ou", None),
    ]
    if stats_ok:
        candidatos += [
            Candidato("Over 7.5 corners", sim["corners_ou"][7.5]["over"], "corners_ou", None),
            Candidato("Under 7.5 corners", sim["corners_ou"][7.5]["under"], "corners_ou", None),
            Candidato("Over 8.5 corners", sim["corners_ou"][8.5]["over"], "corners_ou", None),
            Candidato("Under 8.5 corners", sim["corners_ou"][8.5]["under"], "corners_ou", None),
            Candidato("Over 2.5 tarjetas", sim["tarjetas_ou"][2.5]["over"], "tarjetas_ou", None),
            Candidato("Under 2.5 tarjetas", sim["tarjetas_ou"][2.5]["under"], "tarjetas_ou", None),
            Candidato("Over 3.5 tarjetas", sim["tarjetas_ou"][3.5]["over"], "tarjetas_ou", None),
            Candidato("Under 3.5 tarjetas", sim["tarjetas_ou"][3.5]["under"], "tarjetas_ou", None),
        ]
        # Tiros/atajadas (Bloque 1): mismo patron que corners/tarjetas de
        # arriba, pero con guard defensivo -- a diferencia de corners_ou/
        # tarjetas_ou (siempre presentes), tiros_arco_ou/tiros_total_ou/
        # atajadas_ou pueden venir None de simulator.py para otros callers
        # que no pasan esas medias (ver simular_partido_futbol()). En el
        # camino real de simular() de este archivo siempre vienen, este
        # guard es solo para no asumirlo.
        tiros_arco_ou = sim.get("tiros_arco_ou")
        if tiros_arco_ou:
            candidatos += [
                Candidato("Over 6.5 tiros al arco", tiros_arco_ou[6.5]["over"], "tiros_arco_ou", None),
                Candidato("Under 6.5 tiros al arco", tiros_arco_ou[6.5]["under"], "tiros_arco_ou", None),
                Candidato("Over 7.5 tiros al arco", tiros_arco_ou[7.5]["over"], "tiros_arco_ou", None),
                Candidato("Under 7.5 tiros al arco", tiros_arco_ou[7.5]["under"], "tiros_arco_ou", None),
            ]
        tiros_total_ou = sim.get("tiros_total_ou")
        if tiros_total_ou:
            candidatos += [
                Candidato("Over 23.5 tiros totales", tiros_total_ou[23.5]["over"], "tiros_total_ou", None),
                Candidato("Under 23.5 tiros totales", tiros_total_ou[23.5]["under"], "tiros_total_ou", None),
                Candidato("Over 24.5 tiros totales", tiros_total_ou[24.5]["over"], "tiros_total_ou", None),
                Candidato("Under 24.5 tiros totales", tiros_total_ou[24.5]["under"], "tiros_total_ou", None),
            ]
        atajadas_ou = sim.get("atajadas_ou")
        if atajadas_ou:
            candidatos += [
                Candidato("Over 4.5 atajadas", atajadas_ou[4.5]["over"], "atajadas_ou", None),
                Candidato("Under 4.5 atajadas", atajadas_ou[4.5]["under"], "atajadas_ou", None),
                Candidato("Over 5.5 atajadas", atajadas_ou[5.5]["over"], "atajadas_ou", None),
                Candidato("Under 5.5 atajadas", atajadas_ou[5.5]["under"], "atajadas_ou", None),
            ]

        if equipo_local and equipo_visitante:
            candidatos += _candidatos_equipo(sim, equipo_local, equipo_visitante)

    candidatos = [c for c in candidatos if not _candidato_oculto(c)]
    candidatos = sorted(candidatos, key=lambda c: c.prob, reverse=True)

    try:
        fixture_id_str = str(int(fixture_id)) if fixture_id is not None and pd.notna(fixture_id) else None
    except (TypeError, ValueError):
        fixture_id_str = None
    cuotas_partido = _cargar_cuotas_cache().get(fixture_id_str, {}) if fixture_id_str else {}

    resultado = []
    usados = set()
    familias_usadas = set()
    sabores_usados = set()  # Bloque 6, misma regla 3 que calcular_top3()
    for c in candidatos:
        if c.prob < 0.60:
            break
        if c.prob >= PROB_TECHO_INFORMATIVO:
            continue  # Bloque 7: demasiado "obvio", se salta sin marcar familia/sabor
        bloqueados = {(m, c.equipo) for m in _mercados_bloqueados_por(c.mercado)}
        if c.nombre in usados or bloqueados & familias_usadas or c.mercado in sabores_usados:
            continue
        # Bug fix: cuotas_partido esta anidado por casa desde que se migro
        # el formato de cuotas_cache.json (ver _resolver_cuota_mercado(),
        # ya usada por calcular_top3() desde el commit 01ebf95) -- un
        # lookup plano cuotas_partido.get(c.nombre) nunca matchea porque
        # las claves de primer nivel ahora son nombres de casa ("1xBet",
        # "Betano"), no nombres de mercado. Esta funcion se quedo con el
        # lookup viejo cuando se hizo esa migracion (bug preexistente,
        # confirmado que ya estaba asi antes de los Bloques 1-5 de hoy),
        # asi que TODO candidato fallaba este filtro sin importar si
        # habia cuota real disponible -- "Top picks del dia" quedaba
        # vacio para el 100% de los partidos.
        cuota, _fuente_real = _resolver_cuota_mercado(cuotas_partido, c.nombre)
        if not cuota or cuota < CUOTA_MINIMA_DISPONIBILIDAD:
            continue  # sin disponibilidad real -- se salta, la familia y el sabor siguen libres
        resultado.append({"mercado": c.nombre, "prob": round(c.prob * 100, 1), "cuota": cuota})
        usados.add(c.nombre)
        familias_usadas |= bloqueados
        sabores_usados.add(c.mercado)
    return resultado


def get_top10_mis_competiciones(ligas_elegidas):
    return _calcular_top10_mis_competiciones(tuple(ligas_elegidas) if ligas_elegidas else None)


def _calcular_top10_mis_competiciones(ligas_elegidas):
    """Top 10 picks del dia, filtrado por las ligas que el usuario eligio
    en Mis Competiciones, con el criterio COMBINADO (calcular_picks_
    combinados). Distinto del /top-picks general: ese usa calcular_top3
    (probabilidad pura, sin filtro de ligas, sin tope global). Sin cache
    -- el resultado depende de que ligas mando cada usuario, no es un
    calculo unico por dia como el resto de _obtener_o_calcular_cacheado."""
    df = cargar_df()
    if df.empty:
        return []
    partidos = obtener_partidos_hoy_futbol(df)
    if partidos.empty:
        return []
    if ligas_elegidas:
        partidos = partidos[partidos["liga"].isin(ligas_elegidas)]
    if partidos.empty:
        return []

    resultados = []
    for _, row in partidos.iterrows():
        local = row["equipo_local"]
        visitante = row["equipo_visitante"]
        liga = row["liga"]
        fixture_id = row.get("fixture_id")
        try:
            sim, stats_a, stats_b = simular(df, local, visitante)
        except Exception:
            continue
        if sim is None:
            continue
        for pick in calcular_picks_combinados(sim, fixture_id, stats_a, stats_b, local, visitante):
            resultados.append({
                "liga": liga,
                "partido": f"{local} vs {visitante}",
                "mercado": pick["mercado"],
                "prob": pick["prob"],
                "cuota": pick["cuota"],
            })
    resultados.sort(key=lambda x: x["prob"], reverse=True)
    return resultados[:10]


def _normalizar_casa(casa):
    """Normaliza la casa pedida por query param (?casa=betano, ?casa=1xbet,
    case-insensitive) al nombre canonico que usa cuotas_cache.json. None
    o cualquier valor no reconocido cae al default (primera de
    CASAS_CUOTAS)."""
    if not casa:
        return CASAS_CUOTAS[0]
    casa_lower = casa.strip().lower()
    for candidata in CASAS_CUOTAS:
        if candidata.lower() == casa_lower:
            return candidata
    return CASAS_CUOTAS[0]


def get_partidos_hoy(casa=None):
    casa = _normalizar_casa(casa)
    return _obtener_o_calcular_cacheado(f"partidos_hoy_{casa}", lambda: _calcular_partidos_hoy(casa))


def _calcular_partidos_hoy(casa="1xBet"):
    df = cargar_df()
    if df.empty:
        return []
    partidos = obtener_partidos_hoy_futbol(df)
    if partidos.empty:
        return []
    resultado = []
    ligas_en_datos = partidos["liga"].unique().tolist()
    ligas_ordenadas = [l for l in ORDEN_COMPETENCIAS if l in ligas_en_datos]
    ligas_ordenadas += [l for l in ligas_en_datos if l not in ORDEN_COMPETENCIAS]
    for liga in ligas_ordenadas:
        partidos_liga = partidos[partidos["liga"] == liga]
        for _, row in partidos_liga.iterrows():
            fecha = str(row["fecha"].date()) if hasattr(row["fecha"], "date") else str(row["fecha"])[:10]
            hora = str(row["fecha"].time())[:5] if hasattr(row["fecha"], "time") else ""
            local = row["equipo_local"]
            visitante = row["equipo_visitante"]
            prob_local = prob_empate = prob_visitante = None
            ajuste_ia = None
            try:
                sim, stats_a, stats_b = simular(df, local, visitante)
                if sim is not None:
                    prob_local = round(sim["prob_local"] * 100, 1)
                    prob_empate = round(sim["prob_empate"] * 100, 1)
                    prob_visitante = round(sim["prob_visitante"] * 100, 1)
                    ajuste_info = _obtener_ajuste_ia(df, local, visitante)
                    if ajuste_info:
                        aj_l = ajuste_info.get("ajuste_local", 0)
                        aj_v = ajuste_info.get("ajuste_visitante", 0)
                        pl = prob_local + aj_l
                        pv = prob_visitante + aj_v
                        pe = prob_empate
                        total = pl + pe + pv
                        if total > 0:
                            factor = 100 / total
                            pl, pe, pv = pl * factor, pe * factor, pv * factor
                        prob_local = round(max(1, min(98, pl)), 1)
                        prob_visitante = round(max(1, min(98, pv)), 1)
                        prob_empate = round(max(1, 100 - prob_local - prob_visitante), 1)
                        ajuste_ia = ajuste_info
            except Exception:
                pass

            cuota_local = cuota_empate = cuota_visitante = cuota_origen = None
            casa_solicitada = fuente_real = None
            es_fallback = False
            cuotas_1x2 = None
            if prob_local is not None:
                # No pisar prob_local/prob_empate/prob_visitante con la
                # probabilidad IMPLICITA de la cuota -- esos campos son
                # la fuente unica de verdad (modelo + ajuste IA) y tienen
                # que coincidir con /futbol/partido, que nunca los pisa
                # (ver comentario en get_analisis_partido). Antes de este
                # fix, esta pantalla mostraba la implicita del mercado
                # mientras el detalle del mismo partido mostraba la del
                # modelo -- mismo nombre de campo, dos numeros distintos.
                # La implicita queda anidada en cuotas_1x2, mismo shape
                # que ya usa /futbol/partido.
                cuotas_1x2 = _calcular_cuotas_1x2(row.get("fixture_id"), prob_local, prob_empate, prob_visitante, casa_preferida=casa)
                cuota_local = cuotas_1x2["cuota_local"]
                cuota_empate = cuotas_1x2["cuota_empate"]
                cuota_visitante = cuotas_1x2["cuota_visitante"]
                cuota_origen = cuotas_1x2["cuota_origen"]
                casa_solicitada = cuotas_1x2["casa_solicitada"]
                fuente_real = cuotas_1x2["fuente_real"]
                es_fallback = cuotas_1x2["es_fallback"]

            resultado.append({
                "liga": liga,
                "local": local,
                "visitante": visitante,
                "fecha": fecha,
                "hora": hora,
                "logo_local": _logo_equipo(local),
                "logo_visitante": _logo_equipo(visitante),
                "prob_local": prob_local,
                "prob_empate": prob_empate,
                "prob_visitante": prob_visitante,
                "cuota_local": cuota_local,
                "cuota_empate": cuota_empate,
                "cuota_visitante": cuota_visitante,
                "cuota_origen": cuota_origen,
                "casa_solicitada": casa_solicitada,
                "fuente_real": fuente_real,
                "es_fallback": es_fallback,
                "cuotas_1x2": cuotas_1x2,
                "forma_local": _ultimos_resultados_equipo(df, local),
                "forma_visitante": _ultimos_resultados_equipo(df, visitante),
                "ajuste_ia": ajuste_ia,
            })
    return resultado


def get_partidos_rango(dias=4, casa=None):
    casa = _normalizar_casa(casa)
    return _obtener_o_calcular_cacheado(f"partidos_rango_{dias}_{casa}", lambda: _calcular_partidos_rango(dias, casa))


def _calcular_partidos_rango(dias=4, casa="1xBet"):
    import pytz
    df = cargar_df()
    if df.empty:
        return []
    partidos = obtener_partidos_rango_futbol(df, dias=dias)
    if partidos.empty:
        return []

    hoy = pd.Timestamp.now(tz="America/Bogota").normalize()
    resultado = []
    ligas_en_datos = partidos["liga"].unique().tolist()
    ligas_ordenadas = [l for l in ORDEN_COMPETENCIAS if l in ligas_en_datos]
    ligas_ordenadas += [l for l in ligas_en_datos if l not in ORDEN_COMPETENCIAS]

    for liga in ligas_ordenadas:
        partidos_liga = partidos[partidos["liga"] == liga]
        for _, row in partidos_liga.iterrows():
            fecha_normalizada = row["fecha"].normalize() if hasattr(row["fecha"], "normalize") else None
            dia_offset = (fecha_normalizada - hoy).days if fecha_normalizada is not None else 0

            fecha = str(row["fecha"].date()) if hasattr(row["fecha"], "date") else str(row["fecha"])[:10]
            hora = str(row["fecha"].time())[:5] if hasattr(row["fecha"], "time") else ""
            local = row["equipo_local"]
            visitante = row["equipo_visitante"]
            prob_local = prob_empate = prob_visitante = None
            ajuste_ia = None
            try:
                sim, stats_a, stats_b = simular(df, local, visitante)
                if sim is not None:
                    prob_local = round(sim["prob_local"] * 100, 1)
                    prob_empate = round(sim["prob_empate"] * 100, 1)
                    prob_visitante = round(sim["prob_visitante"] * 100, 1)
                    ajuste_info = _obtener_ajuste_ia(df, local, visitante)
                    if ajuste_info:
                        aj_l = ajuste_info.get("ajuste_local", 0)
                        aj_v = ajuste_info.get("ajuste_visitante", 0)
                        pl = prob_local + aj_l
                        pv = prob_visitante + aj_v
                        pe = prob_empate
                        total = pl + pe + pv
                        if total > 0:
                            factor = 100 / total
                            pl, pe, pv = pl * factor, pe * factor, pv * factor
                        prob_local = round(max(1, min(98, pl)), 1)
                        prob_visitante = round(max(1, min(98, pv)), 1)
                        prob_empate = round(max(1, 100 - prob_local - prob_visitante), 1)
                        ajuste_ia = ajuste_info
            except Exception:
                pass

            cuota_local = cuota_empate = cuota_visitante = cuota_origen = None
            casa_solicitada = fuente_real = None
            es_fallback = False
            cuotas_1x2 = None
            if prob_local is not None:
                # No pisar prob_local/prob_empate/prob_visitante con la
                # probabilidad IMPLICITA de la cuota -- esos campos son
                # la fuente unica de verdad (modelo + ajuste IA) y tienen
                # que coincidir con /futbol/partido, que nunca los pisa
                # (ver comentario en get_analisis_partido). Antes de este
                # fix, esta pantalla mostraba la implicita del mercado
                # mientras el detalle del mismo partido mostraba la del
                # modelo -- mismo nombre de campo, dos numeros distintos.
                # La implicita queda anidada en cuotas_1x2, mismo shape
                # que ya usa /futbol/partido.
                cuotas_1x2 = _calcular_cuotas_1x2(row.get("fixture_id"), prob_local, prob_empate, prob_visitante, casa_preferida=casa)
                cuota_local = cuotas_1x2["cuota_local"]
                cuota_empate = cuotas_1x2["cuota_empate"]
                cuota_visitante = cuotas_1x2["cuota_visitante"]
                cuota_origen = cuotas_1x2["cuota_origen"]
                casa_solicitada = cuotas_1x2["casa_solicitada"]
                fuente_real = cuotas_1x2["fuente_real"]
                es_fallback = cuotas_1x2["es_fallback"]

            resultado.append({
                "liga": liga,
                "local": local,
                "visitante": visitante,
                "fecha": fecha,
                "hora": hora,
                "dia_offset": dia_offset,
                "logo_local": _logo_equipo(local),
                "logo_visitante": _logo_equipo(visitante),
                "prob_local": prob_local,
                "prob_empate": prob_empate,
                "prob_visitante": prob_visitante,
                "cuota_local": cuota_local,
                "cuota_empate": cuota_empate,
                "cuota_visitante": cuota_visitante,
                "cuota_origen": cuota_origen,
                "casa_solicitada": casa_solicitada,
                "fuente_real": fuente_real,
                "es_fallback": es_fallback,
                "cuotas_1x2": cuotas_1x2,
                "forma_local": _ultimos_resultados_equipo(df, local),
                "forma_visitante": _ultimos_resultados_equipo(df, visitante),
                "ajuste_ia": ajuste_ia,
            })
    return resultado


def get_top_picks():
    return _obtener_o_calcular_cacheado("top_picks", _calcular_top_picks)


def _calcular_top_picks():
    df = cargar_df()
    if df.empty:
        return []
    # Sin partidos hoy: vacio. Antes caia a los 20 partidos terminados mas
    # recientes y los mostraba como picks (ver obtener_partidos_hoy_futbol).
    partidos = obtener_partidos_hoy_futbol(df)
    if partidos.empty:
        return []
    resultados = []
    for _, row in partidos.iterrows():
        local = row["equipo_local"]
        visitante = row["equipo_visitante"]
        liga = row["liga"]
        fixture_id = row.get("fixture_id")
        sim, stats_a, stats_b = simular(df, local, visitante)
        if sim is None:
            continue
        top3 = calcular_top3(sim, fixture_id, stats_a, stats_b, local, visitante)
        if not top3:
            continue
        for pick in top3:
            resultados.append({
                "liga": liga,
                "partido": f"{local} vs {visitante}",
                "mercado": pick["mercado"],
                "prob": pick["prob"],
            })
    resultados.sort(key=lambda x: x["prob"], reverse=True)
    return resultados


def _obtener_ajuste_ia(df, local, visitante):
    """Busca el ajuste cualitativo de IA para este partido si existe.
    Prioriza el partido mas reciente (o el pendiente NS) para evitar
    traer el ajuste de un enfrentamiento historico viejo entre los mismos equipos."""
    try:
        fila = df[(df["equipo_local"] == local) & (df["equipo_visitante"] == visitante)]
        if fila.empty:
            return None
        # Preferir partidos pendientes (NS), si no hay, tomar el mas reciente por fecha
        pendientes = fila[fila["estado"] == "NS"]
        if not pendientes.empty:
            fila_ordenada = pendientes.sort_values("fecha", ascending=False)
        else:
            fila_ordenada = fila.sort_values("fecha", ascending=False)
        r = fila_ordenada.iloc[0]
        if "ajuste_ia_local" not in r.index or pd.isna(r.get("ajuste_ia_local")):
            return None
        return {
            "ajuste_local": float(r["ajuste_ia_local"]),
            "ajuste_visitante": float(r["ajuste_ia_visitante"]),
            "explicacion": str(r["ajuste_ia_explicacion"]) if not pd.isna(r.get("ajuste_ia_explicacion")) else "",
        }
    except Exception:
        return None


def _calcular_goles_1t(df, local, visitante):
    """Calcula proyecciones y Over/Under del primer tiempo para el partido."""
    try:
        s_local = stats_goles_1t(df, local)
        s_visit = stats_goles_1t(df, visitante)
        if s_local is None or s_visit is None:
            return None
        # Media de goles 1T: ataque propio + defensa rival
        media_local = (s_local["goles_favor_1t"] + s_visit["goles_contra_1t"]) / 2
        media_visit = (s_visit["goles_favor_1t"] + s_local["goles_contra_1t"]) / 2
        sim_1t = simular_goles_1t(media_local, media_visit)
        return {
            "proj": f"{sim_1t['goles_local_proj_1t']:.2f} - {sim_1t['goles_visitante_proj_1t']:.2f}",
            "ou": sim_1t["ou"],
            "ambos_marcan_1t": sim_1t["ambos_marcan_1t"],
            "media_local_gf_1t": round(s_local["goles_favor_1t"], 2),
            "media_local_gc_1t": round(s_local["goles_contra_1t"], 2),
            "media_visit_gf_1t": round(s_visit["goles_favor_1t"], 2),
            "media_visit_gc_1t": round(s_visit["goles_contra_1t"], 2),
        }
    except Exception:
        return None


def stats_goles_1t(df, equipo, n=10):
    """Calcula el promedio de goles a favor y en contra en el primer tiempo."""
    import numpy as np
    from football_model import obtener_partidos_equipo
    partidos = obtener_partidos_equipo(df, equipo, n=n)
    gf_1t = []
    gc_1t = []
    for _, r in partidos.iterrows():
        if "goles_local_1t" not in r.index:
            continue
        if str(r["goles_local_1t"]) in ["nan", "None"]:
            continue
        es_local = r["equipo_local"] == equipo
        if es_local:
            gf = r["goles_local_1t"]
            gc = r["goles_visitante_1t"]
        else:
            gf = r["goles_visitante_1t"]
            gc = r["goles_local_1t"]
        try:
            gf_1t.append(float(gf))
            gc_1t.append(float(gc))
        except Exception:
            continue
    if len(gf_1t) < 2:
        return None
    return {
        "goles_favor_1t": float(np.mean(gf_1t)),
        "goles_contra_1t": float(np.mean(gc_1t)),
        "n_partidos": len(gf_1t),
    }


def simular_goles_1t(media_local, media_visitante, iteraciones=10000):
    """Simula goles del primer tiempo con Poisson y devuelve probabilidades Over/Under."""
    import numpy as np
    media_local = max(float(media_local), 0.05)
    media_visitante = max(float(media_visitante), 0.05)
    goles_local = np.random.poisson(media_local, iteraciones)
    goles_visitante = np.random.poisson(media_visitante, iteraciones)
    total = goles_local + goles_visitante
    resultado = {}
    for linea in [0.5, 1.5, 2.5]:
        resultado[str(linea)] = {
            "over": round(float(np.mean(total > linea)) * 100, 1),
            "under": round(float(np.mean(total < linea)) * 100, 1),
        }
    # Ambos marcan en 1T
    ambos_1t = round(float(np.mean((goles_local > 0) & (goles_visitante > 0))) * 100, 1)
    return {
        "ou": resultado,
        "ambos_marcan_1t": ambos_1t,
        "goles_local_proj_1t": round(float(np.mean(goles_local)), 2),
        "goles_visitante_proj_1t": round(float(np.mean(goles_visitante)), 2),
    }


def _obtener_estado_real_partido(df, local, visitante):
    """Si el kickoff programado ya paso, consulta el estado EN VIVO via
    api-football en vez de confiar en el "estado" del CSV (que solo se
    refresca una vez al dia via el cron y puede quedar mostrando "NS"
    mientras el partido ya esta en juego o termino). Gateado por hora de
    kickoff para no gastar cuota en partidos que todavia no empezaron.
    Devuelve (estado_real, goles_local_real, goles_visitante_real), con
    None en los 3 si no aplica o no se pudo verificar."""
    try:
        partido_row = df[
            ((df["equipo_local"] == local) & (df["equipo_visitante"] == visitante)) |
            ((df["equipo_local"] == visitante) & (df["equipo_visitante"] == local))
        ].sort_values("fecha", ascending=False)
        if partido_row.empty:
            return None, None, None
        fila = partido_row.iloc[0]
        fixture_id = fila.get("fixture_id")
        if fixture_id is None or pd.isna(fixture_id):
            return None, None, None
        fixture_id = int(fixture_id)

        kickoff = fila["fecha"]
        if pd.isna(kickoff):
            return None, None, None
        from datetime import timezone
        if kickoff > datetime.now(timezone.utc):
            return None, None, None  # todavia no empieza, no gastar cuota

        import requests as _requests
        from player_model import API_KEY as _PM_API_KEY, BASE_URL as _PM_BASE_URL
        headers = {"x-apisports-key": _PM_API_KEY}
        resp = _requests.get(f"{_PM_BASE_URL}/fixtures", headers=headers, params={"id": fixture_id}, timeout=10)
        resp_list = resp.json().get("response", [])
        if not resp_list:
            return None, None, None
        f = resp_list[0]
        estado_real = f["fixture"]["status"]["short"]
        gl = f["goals"]["home"]
        gv = f["goals"]["away"]
        return estado_real, gl, gv
    except Exception:
        return None, None, None


ESTADOS_TERMINALES = ("FT", "AET", "PEN")

_cache_detalle_post_partido = {}


def _formatear_alineaciones(lineups):
    resultado = []
    for equipo in lineups:
        resultado.append({
            "equipo": equipo["team"]["name"],
            "formacion": equipo.get("formation"),
            "titulares": [
                {
                    "nombre": j["player"]["name"],
                    "dorsal": j["player"].get("number"),
                    "posicion": j["player"].get("pos"),
                    "grid": j["player"].get("grid"),
                }
                for j in equipo.get("startXI", [])
            ],
            "suplentes": [
                {
                    "nombre": j["player"]["name"],
                    "dorsal": j["player"].get("number"),
                    "posicion": j["player"].get("pos"),
                }
                for j in equipo.get("substitutes", [])
            ],
        })
    return resultado


def _formatear_eventos(events):
    return [
        {
            "minuto": e.get("time", {}).get("elapsed"),
            "extra": e.get("time", {}).get("extra"),
            "equipo": e.get("team", {}).get("name"),
            "tipo": e.get("type"),
            "detalle": e.get("detail"),
            "jugador": (e.get("player") or {}).get("name"),
            "asistencia": (e.get("assist") or {}).get("name"),
        }
        for e in events
    ]


def _formatear_estadisticas_partido(statistics):
    resultado = []
    for equipo in statistics:
        stats = {s.get("type"): s.get("value") for s in equipo.get("statistics", [])}
        resultado.append({
            "equipo": equipo["team"]["name"],
            "posesion": stats.get("Ball Possession"),
            "tiros_total": stats.get("Total Shots"),
            "tiros_arco": stats.get("Shots on Goal"),
            "corners": stats.get("Corner Kicks"),
            "tarjetas_amarillas": stats.get("Yellow Cards"),
            "tarjetas_rojas": stats.get("Red Cards"),
            "faltas": stats.get("Fouls"),
            "pases_totales": stats.get("Total passes"),
            "pases_precisos": stats.get("Passes accurate"),
            "precision_pases": stats.get("Passes %"),
        })
    return resultado


def _formatear_jugadores_partido(players):
    resultado = []
    for equipo in players:
        equipo_nombre = equipo["team"]["name"]
        for j in equipo.get("players", []):
            stat = (j.get("statistics") or [{}])[0] or {}
            games = stat.get("games") or {}
            rating_raw = games.get("rating")
            try:
                rating = round(float(rating_raw), 1) if rating_raw else None
            except (TypeError, ValueError):
                rating = None
            passes = stat.get("passes") or {}
            tackles = stat.get("tackles") or {}
            precision_raw = passes.get("accuracy")
            try:
                precision_pases = int(precision_raw) if precision_raw is not None else None
            except (TypeError, ValueError):
                precision_pases = None
            resultado.append({
                "equipo": equipo_nombre,
                "nombre": j["player"]["name"],
                "posicion": games.get("position"),
                "titular": games.get("substitute") is False,
                "minutos": games.get("minutes"),
                "rating": rating,
                "goles": (stat.get("goals") or {}).get("total") or 0,
                "asistencias": (stat.get("goals") or {}).get("assists") or 0,
                "tarjetas_amarillas": (stat.get("cards") or {}).get("yellow") or 0,
                "tarjetas_rojas": (stat.get("cards") or {}).get("red") or 0,
                "pases_totales": passes.get("total") or 0,
                "pases_clave": passes.get("key") or 0,
                "precision_pases": precision_pases,
                "atajadas": (stat.get("goals") or {}).get("saves") or 0,
                "entradas": tackles.get("total") or 0,
                "intercepciones": tackles.get("interceptions") or 0,
                "bloqueos": tackles.get("blocks") or 0,
            })
    return resultado


def _formatear_info_partido(fixture_data):
    """jornada/arbitro/estadio desde /fixtures?id= -- jornada vive en
    league.round (no en fixture), estadio cae a venue.city cuando
    venue.name es null (pasa en algunas ligas/estadios sin ese dato
    cargado en api-football, confirmado en vivo con Copa do Brasil)."""
    if not fixture_data:
        return {"jornada": None, "arbitro": None, "estadio": None}
    fx = fixture_data[0]
    venue = fx.get("fixture", {}).get("venue") or {}
    return {
        "jornada": fx.get("league", {}).get("round"),
        "arbitro": fx.get("fixture", {}).get("referee"),
        "estadio": venue.get("name") or venue.get("city"),
    }


_cache_jornada_pre_partido = {}


def _obtener_jornada_pre_partido(fixture_id):
    """Jornada (league.round) para un partido que TODAVIA NO SE JUGO --
    confirmado en vivo contra 4 fixtures NS reales que api-football
    devuelve el campo igual que para partidos terminados (es metadata de
    calendario, no un resultado). Una sola llamada liviana a /fixtures?id=
    (no las 5 de _cargar_detalle_post_partido, que trae ademas
    alineaciones/eventos/stats que no existen todavia para un partido sin
    jugar). Cache en memoria sin TTL por fixture_id: la jornada tampoco
    cambia antes del kickoff, mismo criterio que el post-partido."""
    if fixture_id is None:
        return None
    if fixture_id in _cache_jornada_pre_partido:
        return _cache_jornada_pre_partido[fixture_id]
    try:
        import requests as _requests
        from player_model import API_KEY as _PM_API_KEY, BASE_URL as _PM_BASE_URL
        headers = {"x-apisports-key": _PM_API_KEY}
        resp = _requests.get(f"{_PM_BASE_URL}/fixtures", headers=headers, params={"id": fixture_id}, timeout=15)
        fixture_data = resp.json().get("response", [])
        jornada = _formatear_info_partido(fixture_data)["jornada"]
    except Exception:
        # No cachear un fallo transitorio de red/API -- solo se cachea un
        # resultado real (incluido None si la API respondio pero sin
        # league.round), para que un proximo request pueda reintentar.
        return None
    _cache_jornada_pre_partido[fixture_id] = jornada
    return jornada


def _cargar_detalle_post_partido(fixture_id, df):
    """Alineaciones, linea de tiempo, estadisticas de equipo, stats
    individuales e info general de un partido YA TERMINADO -- 5 llamadas
    a api-football (fixtures/lineups, fixtures/statistics,
    fixtures/events, fixtures/players, fixtures), cacheadas en memoria
    SIN TTL por fixture_id: un partido terminado es un dato inmutable, la
    primera vez que alguien pide el detalle paga las 5 llamadas,
    cualquier vista posterior de ese mismo partido es gratis. Nunca se
    llama para un partido que no termino -- el gate esta en
    get_detalle_post_partido(). fecha/hora salen del CSV (df) que
    get_detalle_post_partido ya tiene cargado, sin llamada adicional a la
    API."""
    if fixture_id in _cache_detalle_post_partido:
        return _cache_detalle_post_partido[fixture_id]
    try:
        import requests as _requests
        from player_model import API_KEY as _PM_API_KEY, BASE_URL as _PM_BASE_URL
        headers = {"x-apisports-key": _PM_API_KEY}

        def _get(endpoint, param="fixture"):
            resp = _requests.get(f"{_PM_BASE_URL}/{endpoint}", headers=headers, params={param: fixture_id}, timeout=15)
            return resp.json().get("response", [])

        lineups = _get("fixtures/lineups")
        statistics = _get("fixtures/statistics")
        events = _get("fixtures/events")
        players = _get("fixtures/players")
        fixture_data = _get("fixtures", param="id")

        jugadores = _formatear_jugadores_partido(players)
        con_rating = [j for j in jugadores if j["rating"] is not None]
        mejor_jugador = max(con_rating, key=lambda j: j["rating"]) if con_rating else None

        fila = df[df["fixture_id"] == fixture_id]
        if not fila.empty:
            fecha_dt = fila.iloc[0]["fecha"]
            fecha = str(fecha_dt.date()) if hasattr(fecha_dt, "date") else str(fecha_dt)[:10]
            hora = str(fecha_dt.time())[:5] if hasattr(fecha_dt, "time") else ""
        else:
            fecha = hora = None

        detalle = {
            "fixture_id": fixture_id,
            "fecha": fecha,
            "hora": hora,
            **_formatear_info_partido(fixture_data),
            "alineaciones": _formatear_alineaciones(lineups),
            "eventos": _formatear_eventos(events),
            "estadisticas": _formatear_estadisticas_partido(statistics),
            "jugadores": jugadores,
            "mejor_jugador": mejor_jugador,
            # True cuando api-football devuelve vacio ese bloque para un
            # partido ya terminado -- cobertura real incompleta del
            # proveedor (confirmado caso por caso, no es un descarte
            # nuestro), varia por liga/ronda. El frontend usa esto para
            # avisar en vez de mostrar la seccion vacia sin explicacion.
            "cobertura_incompleta": {
                "alineaciones": not lineups,
                "eventos": not events,
                "estadisticas": not statistics,
                "jugadores": not players,
            },
        }
        _cache_detalle_post_partido[fixture_id] = detalle
        return detalle
    except Exception:
        return None


def get_fixture_id_partido(local_input, visitante_input):
    """fixture_id que usan /partido y /partido-detalle para este cruce
    (mismo _obtener_fixture_id_pendiente), para /picks-registrados por
    nombres. Consultar por fixture_id directo es preferible: evita la
    ambiguedad de nombres y de revanchas."""
    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"
    local = obtener_equipo_por_nombre(df, local_input)
    visitante = obtener_equipo_por_nombre(df, visitante_input)
    if local is None:
        return None, f"Equipo no encontrado: {local_input}"
    if visitante is None:
        return None, f"Equipo no encontrado: {visitante_input}"
    fixture_id = _obtener_fixture_id_pendiente(df, local, visitante)
    if fixture_id is None:
        return None, "No se encontro el partido"
    return fixture_id, None


def get_detalle_post_partido(local_input, visitante_input):
    """Detalle completo de un partido YA TERMINADO -- alineaciones,
    eventos, estadisticas y jugadores. Gateado por estado terminal
    (FT/AET/PEN): prioriza estado_real (chequeo en vivo, igual que el
    banner) y si no esta disponible (kickoff todavia no paso, o fallo la
    consulta), cae al "estado" que ya tiene el CSV via el cron diario."""
    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"
    local = obtener_equipo_por_nombre(df, local_input)
    visitante = obtener_equipo_por_nombre(df, visitante_input)
    if local is None:
        return None, f"Equipo no encontrado: {local_input}"
    if visitante is None:
        return None, f"Equipo no encontrado: {visitante_input}"

    fixture_id = _obtener_fixture_id_pendiente(df, local, visitante)
    if fixture_id is None:
        return None, "No se encontro el partido"

    # Si el detalle ya esta en cache, el partido ya se confirmo terminado
    # en una llamada anterior -- un partido terminado no puede
    # "des-terminarse", asi que no hace falta pagar el chequeo en vivo de
    # estado_real (1 request) de nuevo cada vez que alguien lo pide.
    if fixture_id in _cache_detalle_post_partido:
        return _cache_detalle_post_partido[fixture_id], None

    estado_real, _, _ = _obtener_estado_real_partido(df, local, visitante)
    if estado_real is None:
        fila = df[df["fixture_id"] == fixture_id]
        estado_real = fila.iloc[0]["estado"] if not fila.empty else None

    if estado_real not in ESTADOS_TERMINALES:
        return None, "El partido todavia no termino"

    detalle = _cargar_detalle_post_partido(fixture_id, df)
    if detalle is None:
        return None, "No se pudo obtener el detalle del partido"
    return detalle, None


def _hechos_para_analisis(df, local, visitante, stats_a, stats_b):
    """Datos reales para los bullets del Analisis IA (analisis_mercados.py)
    que la respuesta de /partido no trae armados: forma general y por
    condicion (local en casa / visitante afuera), % con gol de ambos,
    H2H resumido y cuantos partidos recientes tienen stats de corners/
    tarjetas/tiros. Solo partidos terminados (obtener_partidos_equipo y
    ultimos_enfrentamientos_directos ya filtran FT/AET/PEN)."""
    from analisis_mercados import MIN_PARTIDOS

    def _con_dato(filas, col_l, col_v, exigir_positivo):
        ok = filas[col_l].notna() & filas[col_v].notna()
        if exigir_positivo:
            ok &= (filas[col_l].fillna(0) + filas[col_v].fillna(0)) > 0
        return ok

    def _equipo(equipo, stats, condicion):
        historial = obtener_partidos_equipo(df, equipo, n=10 ** 6)
        ultimos10 = historial.head(10)
        ultimos5 = historial.head(5)
        v = e = d = 0
        for _, r in ultimos5.iterrows():
            es_local = r["equipo_local"] == equipo
            gf = r["goles_local"] if es_local else r["goles_visitante"]
            gc = r["goles_visitante"] if es_local else r["goles_local"]
            v += gf > gc; e += gf == gc; d += gf < gc
        n5 = len(ultimos5)
        col = "equipo_local" if condicion == "local" else "equipo_visitante"
        cond = historial[historial[col] == equipo].head(5)
        if condicion == "local":
            cv = int((cond["goles_local"] > cond["goles_visitante"]).sum())
        else:
            cv = int((cond["goles_visitante"] > cond["goles_local"]).sum())
        btts = int(((ultimos10["goles_local"] > 0) & (ultimos10["goles_visitante"] > 0)).sum())
        # Margen de victoria (handicap) y atajadas propias con dato real
        # (analisis_mercados: hcp_europeo / atajadas por equipo).
        gan = gan2 = 0
        atajadas = []
        con_atajadas = _con_dato(ultimos10, "atajadas_local", "atajadas_visitante", True)
        for (_, r), ok_at in zip(ultimos10.iterrows(), con_atajadas):
            es_local = r["equipo_local"] == equipo
            dif = (r["goles_local"] - r["goles_visitante"]) * (1 if es_local else -1)
            gan += dif > 0; gan2 += dif >= 2
            if ok_at:
                atajadas.append(float(r["atajadas_local"] if es_local else r["atajadas_visitante"]))
        return {
            "n_total": len(historial),
            "pocos_datos": bool(stats.get("pocos_datos")) or len(historial) < MIN_PARTIDOS,
            "forma5": {"v": int(v), "e": int(e), "d": int(d), "n": n5,
                       "ppg": round((3 * v + e) / n5, 2) if n5 else None},
            "condicion": {"v": cv, "n": len(cond)},
            "btts": {"x": btts, "n": len(ultimos10)},
            "n_ventana": len(ultimos10),
            "n_corners": int(_con_dato(ultimos10, "corners_local", "corners_visitante", True).sum()),
            "n_tarjetas": int(_con_dato(ultimos10, "tarjetas_local", "tarjetas_visitante", False).sum()),
            "n_tiros_arco": int(_con_dato(ultimos10, "tiros_arco_local", "tiros_arco_visitante", True).sum()),
            "n_tiros_total": int(_con_dato(ultimos10, "tiros_total_local", "tiros_total_visitante", True).sum()),
            "margen": {"gan": int(gan), "gan2": int(gan2), "n": len(ultimos10)},
            "n_atajadas": len(atajadas),
            "atajadas_prom": round(sum(atajadas) / len(atajadas), 1) if atajadas else None,
        }

    h2h = _h2h(df, local, visitante, n=10)
    g = e = p = 0
    for _, r in h2h.iterrows():
        es_local = r["equipo_local"] == local
        gf = r["goles_local"] if es_local else r["goles_visitante"]
        gc = r["goles_visitante"] if es_local else r["goles_local"]
        g += gf > gc; e += gf == gc; p += gf < gc
    con_corners = h2h[_con_dato(h2h, "corners_local", "corners_visitante", True)] if not h2h.empty else h2h
    con_tarjetas = h2h[_con_dato(h2h, "tarjetas_local", "tarjetas_visitante", False)] if not h2h.empty else h2h
    ultima = h2h["fecha"].max() if not h2h.empty else None
    hl = _equipo(local, stats_a, "local")
    hv = _equipo(visitante, stats_b, "visitante")

    # Cruces uno por uno para la nota de Top Picks (analisis_mercados.
    # armar_notas_top3): el dato del MERCADO del pick en cada cruce, total
    # o de un equipo. Ventana mas larga que el h2h de arriba (que no se
    # toca, alimenta analisis_ia) para encontrar hasta 5 cruces con dato
    # aunque los mas recientes no lo tengan. Mismo criterio de "tiene el
    # dato" que _con_dato(): corners/tiros 0-0 = sin registro.
    def _par(r, col, exigir_positivo):
        vl, vv = r[f"{col}_local"], r[f"{col}_visitante"]
        if pd.isna(vl) or pd.isna(vv) or (exigir_positivo and vl + vv <= 0):
            return None
        return [int(vl), int(vv)]

    cruces = _h2h(df, local, visitante, n=20)
    h2h_cruces = []
    for _, r in cruces.iterrows():
        fecha = pd.Timestamp(r["fecha"])
        ahora = pd.Timestamp.now(tz=fecha.tzinfo)
        h2h_cruces.append({
            "fecha": str(fecha)[:10],
            "dias": int((ahora - fecha).days),
            "local": r["equipo_local"],
            "visitante": r["equipo_visitante"],
            "goles": [int(r["goles_local"]), int(r["goles_visitante"])],
            "corners": _par(r, "corners", True),
            "tarjetas": _par(r, "tarjetas", False),
            "tiros_arco": _par(r, "tiros_arco", True),
            "tiros_total": _par(r, "tiros_total", True),
        })
    return {
        "local": hl,
        "visitante": hv,
        "pocos_datos": hl["pocos_datos"] or hv["pocos_datos"],
        "h2h_cruces": h2h_cruces,
        "h2h": {
            "n": len(h2h), "g": int(g), "e": int(e), "p": int(p),
            "btts": int(((h2h["goles_local"] > 0) & (h2h["goles_visitante"] > 0)).sum()) if not h2h.empty else 0,
            "goles_prom": round(float((h2h["goles_local"] + h2h["goles_visitante"]).mean()), 1) if not h2h.empty else None,
            "n_corners": len(con_corners),
            "corners_prom": round(float((con_corners["corners_local"] + con_corners["corners_visitante"]).mean()), 1) if len(con_corners) else None,
            "n_tarjetas": len(con_tarjetas),
            "tarjetas_prom": round(float((con_tarjetas["tarjetas_local"] + con_tarjetas["tarjetas_visitante"]).mean()), 1) if len(con_tarjetas) else None,
            "ultima_fecha": str(ultima)[:10] if ultima is not None else None,
            "ultimo_antiguo": bool(ultima is not None and (pd.Timestamp.now(tz=ultima.tzinfo) - ultima).days > 365),
        },
    }


# ---------------------------------------------------------------- promedio de la liga
# Misma regla que la referencia R1 de los backtests
# (scripts/backtest_futbol/analizar.py, Frecuencias): partidos terminados de
# la misma liga en los ultimos 365 dias, goles a 90', minimo 50 partidos.
# Diferencia a proposito: copas, torneos internacionales y amistosos no
# muestran nada (en el backtest caian al promedio global), y tampoco las
# ligas con menos de 50 partidos.
PROMEDIO_LIGA_DIAS = 365
PROMEDIO_LIGA_MIN_PARTIDOS = 50
COMPETICIONES_INTERNACIONALES = {"Champions League", "Europa League", "Conference League", "Copa Libertadores",
                                 "Copa Sudamericana", "Recopa Sudamericana", "Mundial 2026"}
PALABRAS_COPA = ("copa", "cup", "pokal", "taça", "taca", "beker", "kupasi", "coppa", "coupe",
                 "shield", "trophée", "trophee", "supercopa", "super cup", "superliga colombia")


def es_liga_regular(liga):
    """False para amistosos, copas nacionales e internacionales (misma
    clasificacion que tipo_competicion de analizar.py)."""
    if liga is None or (isinstance(liga, float) and pd.isna(liga)):
        return False
    if es_amistoso(liga) or liga in COMPETICIONES_INTERNACIONALES:
        return False
    return not any(p in str(liga).lower() for p in PALABRAS_COPA)


def _liga_del_partido(df, fixture_id):
    """Liga del partido pendiente (NS) que se esta analizando. None si no hay
    un partido por jugarse: el promedio es de la competicion de ESE partido."""
    if fixture_id is None:
        return None
    try:
        fila = df[(df["fixture_id"] == fixture_id) & (df["estado"] == "NS")]
        return fila["liga"].iloc[0] if not fila.empty else None
    except Exception:
        return None


def promedio_liga_goles(df, liga, ahora=None):
    """Tasa de Over 2.5 y de ambos marcan en la liga (ultimos 365 dias, goles
    a 90'). None si es copa/amistoso o hay menos de 50 partidos."""
    if not es_liga_regular(liga):
        return None
    ahora = ahora if ahora is not None else pd.Timestamp.now(tz="UTC")
    try:
        sub = df[(df["liga"] == liga) & df["estado"].isin(("FT", "AET", "PEN"))]
        t = sub["fecha"].dt.tz_convert("UTC")
        sub = sub[(t >= ahora - pd.Timedelta(days=PROMEDIO_LIGA_DIAS)) & (t < ahora)]
        # goles a 90': goles_90_* si estan; si no, goles_* solo en FT (en
        # AET/PEN los goles finales incluyen la prorroga)
        if "goles_90_local" in sub.columns:
            tiene90 = sub["goles_90_local"].notna() & sub["goles_90_visitante"].notna()
            gl90, gv90 = sub["goles_90_local"], sub["goles_90_visitante"]
        else:
            tiene90 = pd.Series(False, index=sub.index)
            gl90 = gv90 = pd.Series(float("nan"), index=sub.index)
        ft = (sub["estado"] == "FT") & sub["goles_local"].notna() & sub["goles_visitante"].notna()
        gl = gl90.where(tiene90, sub["goles_local"].where(ft))
        gv = gv90.where(tiene90, sub["goles_visitante"].where(ft))
        ok = gl.notna() & gv.notna()
        gl, gv = gl[ok].astype(float), gv[ok].astype(float)
        n = int(ok.sum())
    except Exception:
        return None
    if n < PROMEDIO_LIGA_MIN_PARTIDOS:
        return None
    over = float(((gl + gv) > 2.5).mean()) * 100
    ambos = float(((gl > 0) & (gv > 0)).mean()) * 100
    return {
        "liga": liga,
        "over25": round(over, 1), "under25": round(100 - over, 1),
        "ambos_si": round(ambos, 1), "ambos_no": round(100 - ambos, 1),
        "n_partidos": n, "dias": PROMEDIO_LIGA_DIAS,
        "corners": _promedio_liga_corners(sub),
        "tiros_arco": _promedio_liga_stat(sub, "tiros_arco", 8.5),
        "atajadas": _promedio_liga_stat(sub, "atajadas", 5.5),
    }


def _promedio_liga_corners(sub):
    """Over/Under 9.5 corners de la liga sobre los mismos partidos (liga,
    365 dias, terminados), pero solo los que tienen stats (corners total > 0):
    la misma regla que R1 de corners en PREREGISTRO_multiplicador_corners.md.
    None con menos de 50 partidos con stats."""
    try:
        co = sub["corners_local"].fillna(0) + sub["corners_visitante"].fillna(0)
        co = co[co > 0]
    except Exception:
        return None
    if len(co) < PROMEDIO_LIGA_MIN_PARTIDOS:
        return None
    over = float((co > 9.5).mean()) * 100
    return {"over95": round(over, 1), "under95": round(100 - over, 1), "n_partidos": int(len(co))}


def _promedio_liga_stat(sub, columna, linea):
    """Over/Under `linea` del total del partido de `columna` (tiros_arco,
    tiros_total, atajadas) en la liga, sobre los mismos partidos que el resto
    (liga, 365 dias, terminados), solo con stats verificadas (corners total
    > 0) y con los dos datos: la misma regla que R1 en
    PREREGISTRO_tiros_atajadas.md. None con menos de 50 partidos."""
    try:
        con_stats = (sub["corners_local"].fillna(0) + sub["corners_visitante"].fillna(0)) > 0
        x = sub[f"{columna}_local"] + sub[f"{columna}_visitante"]
        x = x[con_stats & sub[f"{columna}_local"].notna() & sub[f"{columna}_visitante"].notna()]
    except Exception:
        return None
    if len(x) < PROMEDIO_LIGA_MIN_PARTIDOS:
        return None
    over = float((x > linea).mean()) * 100
    return {"linea": linea, "over": round(over, 1), "under": round(100 - over, 1), "n_partidos": int(len(x))}


def get_analisis_partido(local_input, visitante_input, casa=None):
    casa_normalizada = _normalizar_casa(casa)
    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"
    equipos_n1 = obtener_equipos_nivel1(df)
    local = obtener_equipo_por_nombre(df, local_input)
    visitante = obtener_equipo_por_nombre(df, visitante_input)
    if local is None:
        return None, f"Equipo no encontrado: {local_input}"
    if visitante is None:
        return None, f"Equipo no encontrado: {visitante_input}"
    sim, stats_a, stats_b = simular(df, local, visitante)
    if sim is None:
        return None, "No hay datos suficientes para simular"
    try:
        liga_series = df[
            (df["equipo_local"] == local) | (df["equipo_visitante"] == local)
        ]["liga"]
        liga = liga_series.iloc[0] if not liga_series.empty else "Desconocida"
    except Exception:
        liga = "Desconocida"
    fixture_id_pendiente = _obtener_fixture_id_pendiente(df, local, visitante)
    top3 = calcular_top3(sim, fixture_id_pendiente, stats_a, stats_b, local, visitante)
    estado_real, goles_local_real, goles_visitante_real = _obtener_estado_real_partido(df, local, visitante)
    ultimos_local = []
    ultimos_visitante = []
    try:
        pl = obtener_partidos_equipo(df, local, n=20)
        for _, r in pl.iterrows():
            gl = int(r["goles_local"])
            gv = int(r["goles_visitante"])
            es_local = r["equipo_local"] == local
            gf = gl if es_local else gv
            gc = gv if es_local else gl
            # Calcular el valor real primero y chequear NaN sobre ESE valor
            # (antes siempre chequeaba la columna "_local" aunque es_local
            # fuera False, dando el resultado equivocado), y usar None en
            # vez de 0 cuando el dato genuinamente falta (mismo patron que
            # construir_fila()/api_to_csv.py y _stats_n_equipo()).
            _corners_val = r["corners_local"] if es_local else r["corners_visitante"]
            _tarjetas_val = r["tarjetas_local"] if es_local else r["tarjetas_visitante"]
            _tiros_arco_val = r["tiros_arco_local"] if es_local else r["tiros_arco_visitante"]
            _tiros_total_val = r["tiros_total_local"] if es_local else r["tiros_total_visitante"]
            ultimos_local.append({
                "fecha": str(r["fecha"])[:10],
                "rival": r["equipo_visitante"] if es_local else r["equipo_local"],
                "resultado": f"{gl}-{gv}",
                "ganado": gf > gc,
                "empate": gf == gc,
                "corners": int(_corners_val) if pd.notna(_corners_val) else None,
                "tarjetas": int(_tarjetas_val) if pd.notna(_tarjetas_val) else None,
                "tiros_arco": int(_tiros_arco_val) if pd.notna(_tiros_arco_val) else None,
                "tiros_total": int(_tiros_total_val) if pd.notna(_tiros_total_val) else None,
                  "goles_favor_1t": int(r["goles_local_1t"] if es_local else r["goles_visitante_1t"]) if "goles_local_1t" in r.index and str(r["goles_local_1t"]) not in ["nan","None"] else None,
                  "goles_contra_1t": int(r["goles_visitante_1t"] if es_local else r["goles_local_1t"]) if "goles_visitante_1t" in r.index and str(r["goles_visitante_1t"]) not in ["nan","None"] else None,
                  "goles_favor_2t": int(r["goles_local_2t"] if es_local else r["goles_visitante_2t"]) if "goles_local_2t" in r.index and str(r["goles_local_2t"]) not in ["nan","None"] else None,
                  "goles_contra_2t": int(r["goles_visitante_2t"] if es_local else r["goles_local_2t"]) if "goles_visitante_2t" in r.index and str(r["goles_visitante_2t"]) not in ["nan","None"] else None,
                  "tarjetas_favor_1t": int(r["tarjetas_local_1t"] if es_local else r["tarjetas_visitante_1t"]) if "tarjetas_local_1t" in r.index and str(r["tarjetas_local_1t"]) not in ["nan","None"] else None,
                  "tarjetas_favor_2t": int(r["tarjetas_local_2t"] if es_local else r["tarjetas_visitante_2t"]) if "tarjetas_local_2t" in r.index and str(r["tarjetas_local_2t"]) not in ["nan","None"] else None,
                  "liga_partido": str(r["liga"]) if "liga" in r.index else "",
                "categoria_rival": categoria_equipo(r["equipo_visitante"] if r["equipo_local"] == local else r["equipo_local"], equipos_n1),
            })
    except Exception:
        pass
    try:
        pv = obtener_partidos_equipo(df, visitante, n=20)
        for _, r in pv.iterrows():
            gl = int(r["goles_local"])
            gv = int(r["goles_visitante"])
            es_local = r["equipo_local"] == visitante
            gf = gl if es_local else gv
            gc = gv if es_local else gl
            _corners_val = r["corners_local"] if es_local else r["corners_visitante"]
            _tarjetas_val = r["tarjetas_local"] if es_local else r["tarjetas_visitante"]
            _tiros_arco_val = r["tiros_arco_local"] if es_local else r["tiros_arco_visitante"]
            _tiros_total_val = r["tiros_total_local"] if es_local else r["tiros_total_visitante"]
            ultimos_visitante.append({
                "fecha": str(r["fecha"])[:10],
                "rival": r["equipo_visitante"] if es_local else r["equipo_local"],
                "resultado": f"{gf}-{gc}",
                "ganado": gf > gc,
                "empate": gf == gc,
                "corners": int(_corners_val) if pd.notna(_corners_val) else None,
                "tarjetas": int(_tarjetas_val) if pd.notna(_tarjetas_val) else None,
                "tiros_arco": int(_tiros_arco_val) if pd.notna(_tiros_arco_val) else None,
                "tiros_total": int(_tiros_total_val) if pd.notna(_tiros_total_val) else None,
                "goles_favor_1t": int(r["goles_local_1t"] if es_local else r["goles_visitante_1t"]) if "goles_local_1t" in r.index and str(r["goles_local_1t"]) not in ["nan","None"] else None,
                "goles_contra_1t": int(r["goles_visitante_1t"] if es_local else r["goles_local_1t"]) if "goles_visitante_1t" in r.index and str(r["goles_visitante_1t"]) not in ["nan","None"] else None,
                "goles_favor_2t": int(r["goles_local_2t"] if es_local else r["goles_visitante_2t"]) if "goles_local_2t" in r.index and str(r["goles_local_2t"]) not in ["nan","None"] else None,
                "goles_contra_2t": int(r["goles_visitante_2t"] if es_local else r["goles_local_2t"]) if "goles_visitante_2t" in r.index and str(r["goles_visitante_2t"]) not in ["nan","None"] else None,
                "tarjetas_favor_1t": int(r["tarjetas_local_1t"] if es_local else r["tarjetas_visitante_1t"]) if "tarjetas_local_1t" in r.index and str(r["tarjetas_local_1t"]) not in ["nan","None"] else None,
                "tarjetas_favor_2t": int(r["tarjetas_local_2t"] if es_local else r["tarjetas_visitante_2t"]) if "tarjetas_local_2t" in r.index and str(r["tarjetas_local_2t"]) not in ["nan","None"] else None,
                "liga_partido": str(r["liga"]) if "liga" in r.index else "",
                "categoria_rival": categoria_equipo(r["equipo_visitante"] if r["equipo_local"] == visitante else r["equipo_local"], equipos_n1),
            })
    except Exception:
        pass

    # Aplicar ajuste cualitativo de IA si existe (lesiones, forma, contexto)
    ajuste_ia_info = _obtener_ajuste_ia(df, local, visitante)
    prob_local_final = sim["prob_local"] * 100
    prob_empate_final = sim["prob_empate"] * 100
    prob_visitante_final = sim["prob_visitante"] * 100

    if ajuste_ia_info:
        aj_local = ajuste_ia_info.get("ajuste_local", 0)
        aj_visit = ajuste_ia_info.get("ajuste_visitante", 0)
        prob_local_final = prob_local_final + aj_local
        prob_visitante_final = prob_visitante_final + aj_visit
        # Mantener el empate igual y renormalizar para que sume 100
        total = prob_local_final + prob_empate_final + prob_visitante_final
        if total > 0:
            factor = 100 / total
            prob_local_final = prob_local_final * factor
            prob_empate_final = prob_empate_final * factor
            prob_visitante_final = prob_visitante_final * factor
        # Evitar valores fuera de rango
        prob_local_final = max(1, min(98, prob_local_final))
        prob_visitante_final = max(1, min(98, prob_visitante_final))
        prob_empate_final = max(1, 100 - prob_local_final - prob_visitante_final)

    # Cuotas reales Betano/1xBet para el mercado 1X2 -- mismo mecanismo
    # que ya usan /partidos-hoy y /partidos-rango (_calcular_cuotas_1x2,
    # con fallback automatico a la otra casa si casa_preferida no cubre
    # este fixture puntual). A diferencia de esos 2 endpoints, ACA no
    # reemplaza prob_local/prob_empate/prob_visitante de la raiz (que
    # siguen siendo las del modelo con ajuste IA) -- queda anidado,
    # informativo, al lado del campo "cuotas" existente (the-odds-api,
    # sin tocar). Reutiliza fixture_id_pendiente, ya resuelto arriba para
    # calcular_top3().
    cuotas_1x2 = _calcular_cuotas_1x2(
        fixture_id_pendiente, prob_local_final, prob_empate_final, prob_visitante_final,
        casa_preferida=casa_normalizada,
    )

    resultado = {
        "local": local,
        "visitante": visitante,
        "fixture_id": fixture_id_pendiente,
        "liga": liga,
        "jornada": _obtener_jornada_pre_partido(fixture_id_pendiente),
        "estado_real": estado_real,
        "goles_local_real": goles_local_real,
        "goles_visitante_real": goles_visitante_real,
        "prob_local": round(prob_local_final, 1),
        "prob_empate": round(prob_empate_final, 1),
        "prob_visitante": round(prob_visitante_final, 1),
        "prob_local_original": round(sim["prob_local"] * 100, 1),
        "prob_empate_original": round(sim["prob_empate"] * 100, 1),
        "prob_visitante_original": round(sim["prob_visitante"] * 100, 1),
        "prob_1x": round(sim["prob_1x"] * 100, 1),
        "prob_x2": round(sim["prob_x2"] * 100, 1),
        "prob_12": round(sim["prob_12"] * 100, 1),
        "prob_hcp_local_m1": round(sim["prob_hcp_local_m1"] * 100, 1),
        "prob_hcp_empate_m1": round(sim["prob_hcp_empate_m1"] * 100, 1),
        "prob_hcp_visit_m1": round(sim["prob_hcp_visit_m1"] * 100, 1),
        "prob_hcp_local_p1": round(sim["prob_hcp_local_p1"] * 100, 1),
        "prob_hcp_empate_p1": round(sim["prob_hcp_empate_p1"] * 100, 1),
        "prob_hcp_visit_p1": round(sim["prob_hcp_visit_p1"] * 100, 1),
        "prob_hcp_local_m2": round(sim["prob_hcp_local_m2"] * 100, 1),
        "prob_hcp_empate_m2": round(sim["prob_hcp_empate_m2"] * 100, 1),
        "prob_hcp_visit_m2": round(sim["prob_hcp_visit_m2"] * 100, 1),
        "prob_hcp_local_p2": round(sim["prob_hcp_local_p2"] * 100, 1),
        "prob_hcp_empate_p2": round(sim["prob_hcp_empate_p2"] * 100, 1),
        "prob_hcp_visit_p2": round(sim["prob_hcp_visit_p2"] * 100, 1),
        "prob_hcp_local_m3": round(sim["prob_hcp_local_m3"] * 100, 1),
        "prob_hcp_empate_m3": round(sim["prob_hcp_empate_m3"] * 100, 1),
        "prob_hcp_visit_m3": round(sim["prob_hcp_visit_m3"] * 100, 1),
        "prob_hcp_local_p3": round(sim["prob_hcp_local_p3"] * 100, 1),
        "prob_hcp_empate_p3": round(sim["prob_hcp_empate_p3"] * 100, 1),
        "prob_hcp_visit_p3": round(sim["prob_hcp_visit_p3"] * 100, 1),
        "handicap_asiatico": {
            str(linea): {
                "tipo": v["tipo"],
                "cubre": round(v["cubre"] * 100, 1),
                "push": round(v["push"] * 100, 1),
                "no_cubre": round(v["no_cubre"] * 100, 1),
            }
            for linea, v in sim["handicap_asiatico"].items()
        },
        "prob_ambos_marcan": round(sim["prob_ambos_marcan"] * 100, 1),
        "goles_proj": f"{sim['goles_local_proj']:.2f} - {sim['goles_visitante_proj']:.2f}",
        "corners_proj": round(sim["corners_totales_proj"], 2),
        "corners_local_proj": round(sim["corners_local_proj"], 2),
        "corners_visitante_proj": round(sim["corners_visitante_proj"], 2),
        "tarjetas_proj": round(sim["tarjetas_totales_proj"], 2),
        "tarjetas_local_proj": _safe(sim.get("tarjetas_local_proj")),
        "tarjetas_visitante_proj": _safe(sim.get("tarjetas_visitante_proj")),
        "tiros_arco_proj": _safe_o(sim.get("tiros_arco_totales_proj")),
        "tiros_arco_local_proj": _safe_o(sim.get("tiros_arco_local_proj")),
        "tiros_arco_visitante_proj": _safe_o(sim.get("tiros_arco_visitante_proj")),
        "tiros_total_proj": _safe_o(sim.get("tiros_total_totales_proj")),
        "tiros_total_local_proj": _safe_o(sim.get("tiros_total_local_proj")),
        "tiros_total_visitante_proj": _safe_o(sim.get("tiros_total_visitante_proj")),
        "atajadas_proj": _safe_o(sim.get("atajadas_totales_proj")),
        "atajadas_local_proj": _safe_o(sim.get("atajadas_local_proj")),
        "atajadas_visitante_proj": _safe_o(sim.get("atajadas_visitante_proj")),
        "cuotas_1x2": cuotas_1x2,
        # goles/corners/tarjetas: ademas de la probabilidad del modelo,
        # cuota real Betano/1xBet por linea (null si la linea no tiene
        # cobertura) -- ver _ou_con_cuotas(). Lo mismo para tiros al arco y
        # tiros totales mas abajo. atajadas_ou NO: ninguna casa ofrece el
        # total de atajadas del partido (solo por arquero).
        "goles_ou": _ou_con_cuotas(sim["goles_ou"], "goles", fixture_id_pendiente, casa_normalizada),
        "corners_ou": _ou_con_cuotas(sim["corners_ou"], "corners", fixture_id_pendiente, casa_normalizada),
        "tarjetas_ou": _ou_con_cuotas(sim["tarjetas_ou"], "tarjetas", fixture_id_pendiente, casa_normalizada),
        "tiros_arco_ou": _ou_con_cuotas(sim.get("tiros_arco_ou") or {}, "tiros al arco", fixture_id_pendiente, casa_normalizada),
        "tiros_total_ou": _ou_con_cuotas(sim.get("tiros_total_ou") or {}, "tiros totales", fixture_id_pendiente, casa_normalizada),
        "atajadas_ou": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("atajadas_ou") or {}).items()
        },
        # OVER/UNDER POR EQUIPO (Bloque 3) -- goles_ou_local/visitante y
        # corners_ou_local/visitante siempre vienen (mismo dato que ya
        # arma simular_partido_futbol() siempre); tiros/atajadas por
        # equipo usan el mismo guard defensivo que ya usan sus totales
        # (pueden venir None si el partido no tiene esas medias).
        "goles_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in sim["goles_ou_local"].items()
        },
        "goles_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in sim["goles_ou_visitante"].items()
        },
        "corners_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in sim["corners_ou_local"].items()
        },
        "corners_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in sim["corners_ou_visitante"].items()
        },
        "tiros_arco_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tiros_arco_ou_local") or {}).items()
        },
        "tiros_arco_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tiros_arco_ou_visitante") or {}).items()
        },
        "tiros_total_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tiros_total_ou_local") or {}).items()
        },
        "tiros_total_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tiros_total_ou_visitante") or {}).items()
        },
        "atajadas_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("atajadas_ou_local") or {}).items()
        },
        "atajadas_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("atajadas_ou_visitante") or {}).items()
        },
        # Tarjetas por equipo (Bloque 5) -- reparto Binomial sobre el
        # total ya validado, no reparto proporcional de la media.
        "tarjetas_ou_local": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tarjetas_ou_local") or {}).items()
        },
        "tarjetas_ou_visitante": {
            str(k): {"over": round(v["over"]*100,1), "under": round(v["under"]*100,1)}
            for k, v in (sim.get("tarjetas_ou_visitante") or {}).items()
        },
        "goles_1t": _calcular_goles_1t(df, local, visitante),
        "ajuste_ia": _obtener_ajuste_ia(df, local, visitante),
        "top3": top3,
        "ultimos_local": ultimos_local,
        "ultimos_visitante": ultimos_visitante,
        "h2h": [
            {
                "fecha": str(r["fecha"])[:10],
                "equipo_local": r["equipo_local"],
                "equipo_visitante": r["equipo_visitante"],
                "goles_local": int(r["goles_local"]),
                "goles_visitante": int(r["goles_visitante"]),
            }
            for _, r in _h2h(df, local, visitante, n=10).sort_values("fecha", ascending=False).iterrows()
        ],
        "stats_local_5": _stats_n_equipo(df, local, 5),
        "stats_local_10": _stats_n_equipo(df, local, 10),
        "stats_visitante_5": _stats_n_equipo(df, visitante, 5),
        "stats_visitante_10": _stats_n_equipo(df, visitante, 10),
        "cuotas": get_cuotas_partido(local, visitante, liga),
        "stats_local_temporada": _stats_temporada_actual(df, local),
        "stats_visitante_temporada": _stats_temporada_actual(df, visitante),
        "stats_local": {
            "goles_favor": round(stats_a["goles_favor"], 2),
            "goles_contra": round(stats_a["goles_contra"], 2),
            "corners_favor": round(stats_a["corners_favor"], 2),
            "corners_contra": round(stats_a["corners_contra"], 2),
            "tarjetas_favor": round(stats_a["tarjetas_favor"], 2),
            "tiros_arco_favor": _safe(stats_a.get("tiros_arco_favor")),
            "tiros_total_favor": _safe(stats_a.get("tiros_total_favor")),
            "victorias": stats_a["victorias"],
            "empates": stats_a["empates"],
            "derrotas": stats_a["derrotas"],
            "n_partidos": stats_a["n_partidos"],
        },
        "stats_visitante": {
            "goles_favor": round(stats_b["goles_favor"], 2),
            "goles_contra": round(stats_b["goles_contra"], 2),
            "corners_favor": round(stats_b["corners_favor"], 2),
            "corners_contra": round(stats_b["corners_contra"], 2),
            "tarjetas_favor": round(stats_b["tarjetas_favor"], 2),
            "tiros_arco_favor": _safe(stats_b.get("tiros_arco_favor")),
            "tiros_total_favor": _safe(stats_b.get("tiros_total_favor")),
            "victorias": stats_b["victorias"],
            "empates": stats_b["empates"],
            "derrotas": stats_b["derrotas"],
            "n_partidos": stats_b["n_partidos"],
        },
    }
    # Sin datos suficientes en alguno de los dos equipos (ver
    # tiene_datos_suficientes): los mercados de stats se devuelven en null
    # en vez de mostrar proyecciones armadas con constantes de respaldo o
    # con partidos de hace mas de un ano. Va antes del analisis IA para que
    # ese texto tambien diga "sin datos" en esos mercados. El frontend ya
    # muestra "Sin datos suficientes" con null.
    resultado["mercados_stats_disponibles"] = (
        tiene_datos_suficientes(stats_a) and tiene_datos_suficientes(stats_b)
    )
    if not resultado["mercados_stats_disponibles"]:
        for clave_stats in CLAVES_MERCADOS_STATS:
            resultado[clave_stats] = None
    # Mercados ocultos (ver MERCADOS_OCULTOS): null, y el frontend no
    # muestra la seccion.
    for clave_oculta in CLAVES_OCULTAS_PARTIDO:
        resultado[clave_oculta] = None
    resultado["mercados_ocultos"] = list(SECCIONES_OCULTAS)
    resultado["totales_ocultos"] = list(SECCIONES_TOTAL_OCULTO)
    # Promedio historico de la liga para O/U 2.5 y ambos marcan: se muestra
    # en lugar del pronostico oculto, como dato de la liga y no del partido.
    # Campo aparte: no entra en top picks, value bets, tracking, analisis IA
    # ni en el contexto del chat.
    resultado["promedio_liga"] = promedio_liga_goles(df, _liga_del_partido(df, fixture_id_pendiente))
    # Analisis IA por mercado (texto por reglas, analisis_mercados.py):
    # se arma sobre ESTA misma respuesta para que cada numero del texto
    # coincida con el que muestra la tarjeta. Clave de variante =
    # fixture_id (semilla fija por partido y mercado). Si falla, la
    # respuesta sale igual, sin analisis_ia.
    hechos = None
    try:
        from analisis_mercados import armar_analisis_ia
        hechos = _hechos_para_analisis(df, local, visitante, stats_a, stats_b)
        clave = fixture_id_pendiente if fixture_id_pendiente is not None else f"{local}|{visitante}"
        resultado["analisis_ia"] = armar_analisis_ia(resultado, hechos, clave, ocultos=ANALISIS_OCULTOS)
    except Exception as e:
        print(f"AVISO analisis_ia: {type(e).__name__}: {e}")
        resultado["analisis_ia"] = None
    # Nota por pick de Top3: proyeccion + bullet del analisis de su mercado
    # + margen sobre el siguiente candidato (ver armar_notas_top3). Sin
    # hechos (fallo el bloque de arriba) todas quedan en None.
    if hechos is not None:
        from analisis_mercados import armar_notas_top3
        armar_notas_top3(resultado, hechos)
    else:
        for pick in top3:
            pick["nota"] = None
    return resultado, None


# Claves de get_analisis_partido() que se anulan cuando algun equipo no
# tiene datos suficientes (ver tiene_datos_suficientes).
CLAVES_MERCADOS_STATS = tuple(
    f"{mercado}_{sufijo}"
    for mercado in ("corners", "tarjetas", "tiros_arco", "tiros_total", "atajadas")
    for sufijo in ("proj", "local_proj", "visitante_proj", "ou", "ou_local", "ou_visitante")
)

MERCADOS_VALIDOS = ("goles", "corners", "tarjetas")
LADOS_VALIDOS = ("over", "under")


def _armar_analisis_reglas_fijas(mercado, linea, lado, probabilidad_modelo,
                                  local, visitante, sim, stats_a, stats_b, h2h):
    """Texto automatico (sin IA, sin costo) que explica el calculo del
    value bet con los datos reales que ya usa el modelo -- forma
    reciente, H2H si hay, xG si hay cobertura. Nunca inventa un dato: si
    algo no esta disponible, esa frase se omite en vez de rellenarla."""
    partes = []

    if mercado == "corners":
        proyeccion = sim["corners_totales_proj"]
        partes.append(f"El modelo proyecta {proyeccion:.1f} corners totales para este partido.")
        partes.append(
            f"{local} promedia {stats_a['corners_favor']:.1f} corners a favor en sus "
            f"últimos {stats_a['n_partidos']} partidos, mientras {visitante} concede "
            f"{stats_b['corners_contra']:.1f} en promedio."
        )
        h2h_stats = h2h.dropna(subset=["corners_local", "corners_visitante"]) if not h2h.empty else h2h
        if not h2h_stats.empty:
            total_h2h = (h2h_stats["corners_local"] + h2h_stats["corners_visitante"]).mean()
            partes.append(
                f"En los últimos {len(h2h_stats)} enfrentamientos directos con datos de corners, "
                f"el total promedió {total_h2h:.1f}."
            )

    elif mercado == "goles":
        proyeccion = sim["goles_local_proj"] + sim["goles_visitante_proj"]
        partes.append(
            f"El modelo proyecta {proyeccion:.2f} goles totales "
            f"({local} {sim['goles_local_proj']:.2f}, {visitante} {sim['goles_visitante_proj']:.2f})."
        )
        partes.append(
            f"{local} promedia {stats_a['goles_favor']:.1f} goles a favor y "
            f"{stats_a['goles_contra']:.1f} en contra en sus últimos {stats_a['n_partidos']} partidos; "
            f"{visitante} promedia {stats_b['goles_favor']:.1f} a favor y {stats_b['goles_contra']:.1f} en contra."
        )
        if not h2h.empty:
            total_h2h = (h2h["goles_local"] + h2h["goles_visitante"]).mean()
            partes.append(
                f"En los últimos {len(h2h)} enfrentamientos directos, el total de goles promedió {total_h2h:.1f}."
            )
        if stats_a.get("n_partidos_xg", 0) >= 3 or stats_b.get("n_partidos_xg", 0) >= 3:
            partes.append(
                "Se usaron datos reales de expected goals (xG) de los últimos partidos de "
                "ambos equipos para afinar este número."
            )

    elif mercado == "tarjetas":
        proyeccion = sim["tarjetas_totales_proj"]
        partes.append(f"El modelo proyecta {proyeccion:.2f} tarjetas totales.")
        partes.append(
            f"{local} promedia {stats_a['tarjetas_favor']:.1f} tarjetas por partido y "
            f"{visitante} promedia {stats_b['tarjetas_favor']:.1f}."
        )
        try:
            tarjetas_parejez = tarjetas_esperadas_por_parejez(sim["goles_local_proj"], sim["goles_visitante_proj"])
            base_sin_parejez = (stats_a["tarjetas_favor"] + stats_b["tarjetas_favor"]) / 2
            if tarjetas_parejez - base_sin_parejez > 0.15:
                partes.append("Como este partido se proyecta parejo, el modelo ajusta el promedio de tarjetas levemente hacia arriba.")
            elif base_sin_parejez - tarjetas_parejez > 0.15:
                partes.append("Como este partido se proyecta con un favorito claro, el modelo ajusta el promedio de tarjetas levemente hacia abajo.")
        except Exception:
            pass
        h2h_stats = h2h.dropna(subset=["tarjetas_local", "tarjetas_visitante"]) if not h2h.empty else h2h
        if not h2h_stats.empty:
            total_h2h = (h2h_stats["tarjetas_local"] + h2h_stats["tarjetas_visitante"]).mean()
            partes.append(
                f"En los últimos {len(h2h_stats)} enfrentamientos directos con datos de tarjetas, "
                f"el total promedió {total_h2h:.1f}."
            )

    posicion = "por debajo" if linea < proyeccion else "por encima"
    lado_texto = "Over" if lado == "over" else "Under"
    partes.append(
        f"La línea que pusiste ({linea:g}) está {posicion} de la proyección del modelo, "
        f"por eso te da {round(probabilidad_modelo * 100, 1)}% de probabilidad para {lado_texto}."
    )

    for stats, nombre in ((stats_a, local), (stats_b, visitante)):
        if stats.get("pocos_datos"):
            partes.append(
                f"Ojo: {nombre} tiene poco historial disponible ({stats['n_partidos']} partidos), "
                "así que parte de esta proyección viene del promedio general de su liga."
            )

    return " ".join(partes)


def calcular_value_bet_manual(local_input, visitante_input, mercado, linea, lado, cuota):
    """Value betting manual: el usuario elige un mercado (goles/corners/
    tarjetas), mete una linea PUNTUAL (no tiene que ser una de las fijas
    que ya mostramos, ej. 8.5) y la cuota real de su casa de apuestas, y
    esto le dice si nuestra probabilidad calculada le da "valor" frente
    a esa cuota.

    Reutiliza simular() tal cual (mismo pipeline que get_analisis_partido:
    H2H, ajuste de liga, multiplicadores de presion/agresividad/clasico/
    intensidad ofensiva) y lee goles_local_proj/goles_visitante_proj/
    corners_totales_proj/tarjetas_totales_proj del resultado -- son los
    mismos numeros ya ajustados que alimentan goles_ou/corners_ou/
    tarjetas_ou en el resto de la app, asi que la probabilidad para
    cualquier linea personalizada queda consistente con lo que el
    usuario ya ve ahi."""
    if mercado not in MERCADOS_VALIDOS:
        return None, f"Mercado no valido: {mercado!r} (usar goles, corners o tarjetas)"
    if f"{mercado}_ou" in MERCADOS_OCULTOS:
        return None, f"El mercado de {mercado} esta oculto temporalmente mientras se recalibra"
    if lado not in LADOS_VALIDOS:
        return None, f"Lado no valido: {lado!r} (usar over o under)"
    try:
        linea = float(linea)
    except (TypeError, ValueError):
        return None, f"Linea invalida: {linea!r}"
    try:
        cuota = float(cuota)
    except (TypeError, ValueError):
        return None, f"Cuota invalida: {cuota!r}"
    if cuota <= 1.0:
        return None, "La cuota tiene que ser mayor a 1.0"

    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"
    local = obtener_equipo_por_nombre(df, local_input)
    visitante = obtener_equipo_por_nombre(df, visitante_input)
    if local is None:
        return None, f"Equipo no encontrado: {local_input}"
    if visitante is None:
        return None, f"Equipo no encontrado: {visitante_input}"

    sim, stats_a, stats_b = simular(df, local, visitante)
    if sim is None:
        return None, "No hay datos suficientes para simular"
    if mercado != "goles" and not (tiene_datos_suficientes(stats_a) and tiene_datos_suficientes(stats_b)):
        return None, f"No hay datos suficientes de {mercado} de estos equipos para calcular este mercado"
    h2h = _h2h(df, local, visitante, n=5)

    # Misma confianza (k) que ya usa simular() para goles_ou/corners_ou/
    # tarjetas_ou -- sin esto, una linea personalizada mostraria una
    # probabilidad mas extrema (Poisson puro) que la que el usuario ya
    # ve en las lineas fijas del mismo partido para el mismo mercado.
    k_goles_a = n_efectivo_estimacion(stats_a["n_partidos"], stats_a["n_partidos_condicion"])
    k_goles_b = n_efectivo_estimacion(stats_b["n_partidos"], stats_b["n_partidos_condicion"])
    k_corners_a = n_efectivo_estimacion(stats_a["n_partidos_stats"], stats_a["n_partidos_condicion"])
    k_corners_b = n_efectivo_estimacion(stats_b["n_partidos_stats"], stats_b["n_partidos_condicion"])

    probabilidad_modelo = probabilidad_linea_personalizada(
        mercado, linea, lado,
        media_goles_a=sim["goles_local_proj"],
        media_goles_b=sim["goles_visitante_proj"],
        media_corners_total=sim["corners_totales_proj"],
        media_tarjetas_total=sim["tarjetas_totales_proj"],
        k_goles_a=k_goles_a, k_goles_b=k_goles_b,
        k_corners=min(k_corners_a, k_corners_b),
        k_tarjetas=min(k_corners_a, k_corners_b),
    )

    probabilidad_implicita = 1 / cuota
    edge_porcentual = edge_ratio(probabilidad_modelo, cuota) * 100
    cuota_minima_valor = 1 / probabilidad_modelo if probabilidad_modelo > 0 else None

    analisis_reglas_fijas = _armar_analisis_reglas_fijas(
        mercado, linea, lado, probabilidad_modelo, local, visitante, sim, stats_a, stats_b, h2h
    )

    return {
        "local": local,
        "visitante": visitante,
        "mercado": mercado,
        "linea": linea,
        "lado": lado,
        "cuota": cuota,
        "probabilidad_modelo": round(probabilidad_modelo * 100, 1),
        "probabilidad_implicita": round(probabilidad_implicita * 100, 1),
        "edge_porcentual": round(edge_porcentual, 1),
        "analisis_reglas_fijas": analisis_reglas_fijas,
        "tiene_valor": probabilidad_modelo > probabilidad_implicita,
        "cuota_minima_valor": round(cuota_minima_valor, 2) if cuota_minima_valor else None,
    }, None


def explicar_value_bet_ia(local_input, visitante_input, mercado, linea, lado, cuota):
    """Explicacion opcional con IA (Claude Haiku) de un calculo de value
    bet manual ya hecho -- el usuario la pide explicitamente con un
    boton aparte, no se genera sola. Vuelve a calcular todo server-side
    (no confia en numeros que mande el frontend) para tener datos
    frescos + el texto de reglas fijas, y le pide a la IA que lo
    explique en lenguaje natural sin recalcular ni cambiar ningun
    numero. System prompt propio y corto -- no el del chat general
    (ese trae reglas de jugadores/1T-2T/rivales de categoria menor que
    no aplican aca y solo agregarian ruido)."""
    resultado, error = calcular_value_bet_manual(local_input, visitante_input, mercado, linea, lado, cuota)
    if error:
        return None, error

    df = cargar_df()
    liga_series = df[
        (df["equipo_local"] == resultado["local"]) | (df["equipo_visitante"] == resultado["local"])
    ]["liga"] if not df.empty else None
    liga = liga_series.iloc[0] if liga_series is not None and not liga_series.empty else "Desconocida"

    contexto = f"""PARTIDO: {resultado['local']} vs {resultado['visitante']} ({liga})
MERCADO: {resultado['mercado']} - Linea {resultado['linea']} - Lado: {resultado['lado']}
CUOTA INGRESADA: {resultado['cuota']}
PROBABILIDAD DEL MODELO: {resultado['probabilidad_modelo']}%
PROBABILIDAD IMPLICITA DE LA CUOTA: {resultado['probabilidad_implicita']}%
EDGE: {resultado['edge_porcentual']}%
TIENE VALOR: {"si" if resultado['tiene_valor'] else "no"}
CUOTA MINIMA PARA QUE HAYA VALOR: {resultado['cuota_minima_valor']}

ANALISIS DE DATOS QUE USO EL MODELO:
{resultado['analisis_reglas_fijas']}

Explica este resultado en lenguaje natural."""

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))
        system = (
            "Sos un asistente que explica en lenguaje natural y conversacional un calculo de "
            "value betting ya hecho por un modelo estadistico. NO recalcules nada, NO cambies "
            "ningun numero -- todos los datos que necesitas estan en el contexto. Tu trabajo es "
            "explicar con tus palabras, en 2 a 4 oraciones, por que el modelo llego a esa "
            "probabilidad y que significa el edge en terminos simples para alguien que no es "
            "estadistico. No uses jerga tecnica (Poisson, distribucion, Dixon-Coles, etc) ni "
            "markdown ni asteriscos. Nunca digas 'apostar' ni 'no apostar' -- termina siempre "
            "con una frase tipo 'los datos respaldan/no respaldan esta cuota', sin dar una orden "
            "directa. Cerra siempre con: Esto es un analisis estadistico, no una garantia - el "
            "resultado real de un partido puede diferir. Responde en espanol, maximo 120 palabras."
        )
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=300,
            system=system,
            messages=[{"role": "user", "content": contexto}],
        )
        return response.content[0].text, None
    except Exception as e:
        return None, str(e)


def get_historial_jugador(equipo_input, jugador_nombre, n=5):
    """Devuelve el desglose real (partido por partido) de un jugador especifico,
    buscando en los ultimos n partidos de su equipo."""
    import requests as _requests
    from player_model import obtener_historial_jugador, API_KEY as _PM_API_KEY, BASE_URL as _PM_BASE_URL

    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"
    equipo = obtener_equipo_por_nombre(df, equipo_input)
    if equipo is None:
        return None, f"Equipo no encontrado: {equipo_input}"

    try:
        liga_series = df[
            (df["equipo_local"] == equipo) | (df["equipo_visitante"] == equipo)
        ]["liga"]
        liga = liga_series.iloc[0] if not liga_series.empty else None
    except Exception:
        liga = None
    if not liga:
        return None, "Liga no encontrada"
    liga_id, temporada = get_temporada(liga)
    if not liga_id:
        return None, f"No se pudo resolver liga_id para {liga}"

    try:
        headers = {"x-apisports-key": _PM_API_KEY}
        resp_team = _requests.get(f"{_PM_BASE_URL}/teams", headers=headers, params={"search": equipo})
        data_team = resp_team.json()
        if not data_team.get("response"):
            return None, "Equipo no encontrado en la API"
        LIGA_PAIS = {
            "Liga Profesional Argentina": "Argentina", "Brasileirao": "Brazil",
            "Brasileirao Serie A": "Brazil", "Liga Colombia": "Colombia",
            "Primera Division Chile": "Chile", "Primera Division Uruguay": "Uruguay",
            "Primera Division Peru": "Peru", "Liga Pro Ecuador": "Ecuador",
            "Primera Division Venezuela": "Venezuela", "Primera Division Bolivia": "Bolivia",
            "Division Profesional Paraguay": "Paraguay", "Liga MX": "Mexico", "MLS": "USA",
            "Copa Argentina": "Argentina", "Copa Chile": "Chile", "Copa Colombia": "Colombia",
            "Copa Uruguay": "Uruguay", "Copa do Brasil": "Brazil",
        }
        pais_esperado = LIGA_PAIS.get(liga)
        candidatos_team = data_team["response"]
        team_id = None
        if pais_esperado:
            for c in candidatos_team:
                if c["team"]["country"] == pais_esperado:
                    team_id = c["team"]["id"]
                    break
        if team_id is None:
            team_id = candidatos_team[0]["team"]["id"]

        # Buscar un rango amplio de fixtures del equipo (no solo n), porque el
        # jugador puede no haber participado en varios partidos recientes
        # (lesion, suspension, no convocado). Se sigue buscando hacia atras
        # hasta encontrar n partidos REALES donde el jugador jugo.
        RANGO_BUSQUEDA = max(n * 4, 20)
        resp_fixtures = _requests.get(
            f"{_PM_BASE_URL}/fixtures", headers=headers,
            params={"team": team_id, "season": temporada, "last": RANGO_BUSQUEDA}
        )
        data_fixtures = resp_fixtures.json()
        fixture_ids = [f["fixture"]["id"] for f in data_fixtures.get("response", [])]
        if not fixture_ids:
            return [], None

        historial = obtener_historial_jugador(jugador_nombre, fixture_ids, n=n, rango_busqueda=RANGO_BUSQUEDA)
        return historial, None
    except Exception as e:
        return None, str(e)


def buscar_jugador_general(query, limite=20):
    """Busca jugadores por nombre en los equipos ya descargados localmente.
    Devuelve lista de coincidencias con nombre, equipo, posicion y stats basicas."""
    import json as _json
    q = query.lower().strip()
    if len(q) < 2:
        return []

    resultados = []
    if not os.path.exists(JUGADORES_DATA_DIR):
        return []

    for archivo in os.listdir(JUGADORES_DATA_DIR):
        if not archivo.endswith(".json") or archivo.startswith("fixture_"):
            continue
        try:
            with open(os.path.join(JUGADORES_DATA_DIR, archivo), "r", encoding="utf-8") as f:
                data = _json.load(f)
        except Exception:
            continue

        equipo_nombre = data.get("equipo", "")
        for jraw in data.get("jugadores", []):
            info = jraw.get("player", {})
            nombre = info.get("name", "")
            if q not in nombre.lower():
                continue
            stats_list = jraw.get("statistics", [])
            stats = stats_list[0] if stats_list else {}
            games = stats.get("games", {}) or {}
            resultados.append({
                "nombre": nombre,
                "equipo": equipo_nombre,
                "posicion": games.get("position", "") or "",
                "partidos": games.get("appearences", 0) or 0,
                "foto": info.get("photo", ""),
            })
            if len(resultados) >= limite:
                return resultados
    return resultados


def get_jugadores_partido(local_input, visitante_input):
    """Devuelve jugadores agrupados por equipo: 5 atacantes y 5 defensivos por equipo."""
    from player_model import obtener_jugadores_partido, obtener_fixture_id

    df = cargar_df()
    if df.empty:
        return None, "No hay datos disponibles"

    local = obtener_equipo_por_nombre(df, local_input)
    visitante = obtener_equipo_por_nombre(df, visitante_input)
    if local is None:
        return None, f"Equipo no encontrado: {local_input}"
    if visitante is None:
        return None, f"Equipo no encontrado: {visitante_input}"

    # Buscar liga del partido
    try:
        liga_series = df[
            ((df["equipo_local"] == local) & (df["equipo_visitante"] == visitante)) |
            ((df["equipo_local"] == visitante) & (df["equipo_visitante"] == local))
        ]["liga"]
        if liga_series.empty:
            liga_series = df[
                (df["equipo_local"] == local) | (df["equipo_visitante"] == local)
            ]["liga"]
        liga = liga_series.iloc[0] if not liga_series.empty else None
    except Exception:
        liga = None

    if not liga:
        return None, "Liga no encontrada para el partido"

    liga_id, temporada = get_temporada(liga)
    if not liga_id:
        return None, f"No se pudo resolver liga_id para {liga}"

    # Buscar fixture_id en el CSV o via API
    fixture_id = None
    try:
        partido_row = df[
            ((df["equipo_local"] == local) & (df["equipo_visitante"] == visitante)) |
            ((df["equipo_local"] == visitante) & (df["equipo_visitante"] == local))
        ].sort_values("fecha", ascending=False)
        if not partido_row.empty and "fixture_id" in partido_row.columns:
            fid = partido_row.iloc[0]["fixture_id"]
            if fid and not pd.isna(fid):
                fixture_id = int(fid)
    except Exception:
        pass

    if not fixture_id:
        try:
            fecha_partido = datetime.now().strftime("%Y-%m-%d")
            fixture_id = obtener_fixture_id(liga_id, temporada, local, visitante, fecha_partido, df)
        except Exception as e:
            return None, f"No se pudo obtener fixture_id: {e}"

    if not fixture_id:
        return None, "Fixture no encontrado en la API"

    try:
        data = obtener_jugadores_partido(fixture_id, liga_id, temporada, nombre_local=local, nombre_visitante=visitante)
    except Exception as e:
        return None, str(e)

    if not data:
        return None, "Sin datos de jugadores para este partido"

    # Devolver dict estructurado: {local: {atacantes, defensivos}, visitante: {atacantes, defensivos}}
    equipos_ordenados = {}
    for nombre_equipo, secciones in data.items():
        equipos_ordenados[nombre_equipo] = secciones

    return {
        "liga": liga,
        "local": local,
        "visitante": visitante,
        "equipos": equipos_ordenados,
    }, None


def _stats_n_equipo(df, equipo, n):
    import numpy as np
    from football_model import obtener_partidos_equipo
    try:
        ps = obtener_partidos_equipo(df, equipo, n=n)
        if ps.empty:
            return None
        gf_list, gc_list, cf_list, tf_list, ta_list = [], [], [], [], []
        v = e = d = 0
        for _, r in ps.iterrows():
            es_local = r["equipo_local"] == equipo
            # NaN es "truthy" en Python, asi que "valor or 0" NO lo reemplaza
            # por 0 -- hay que chequear pd.notna() explicitamente. Los goles
            # casi nunca faltan, pero se protegen igual por consistencia.
            gf_val = r["goles_local"] if es_local else r["goles_visitante"]
            gc_val = r["goles_visitante"] if es_local else r["goles_local"]
            gf = float(gf_val) if pd.notna(gf_val) else 0.0
            gc = float(gc_val) if pd.notna(gc_val) else 0.0
            gf_list.append(gf); gc_list.append(gc)
            if gf > gc: v += 1
            elif gf == gc: e += 1
            else: d += 1

            # Corners/tarjetas/tiros al arco: partidos sin stats detalladas
            # en la API quedan en NaN (ver construir_fila() en api_to_csv.py).
            # Se excluyen del promedio en vez de contarlos como 0 real, y se
            # excluyen por metrica individual (no la fila entera) porque un
            # partido puede tener corners pero no tarjetas, o viceversa.
            cf_val = r["corners_local"] if es_local else r["corners_visitante"]
            tf_val = r["tarjetas_local"] if es_local else r["tarjetas_visitante"]
            ta_val = r["tiros_arco_local"] if es_local else r["tiros_arco_visitante"]
            if pd.notna(cf_val): cf_list.append(float(cf_val))
            if pd.notna(tf_val): tf_list.append(float(tf_val))
            if pd.notna(ta_val): ta_list.append(float(ta_val))
        return {
            "goles_favor": round(float(np.mean(gf_list)), 2) if gf_list else 0,
            "goles_contra": round(float(np.mean(gc_list)), 2) if gc_list else 0,
            "corners_favor": round(float(np.mean(cf_list)), 2) if cf_list else 0,
            "tarjetas_favor": round(float(np.mean(tf_list)), 2) if tf_list else 0,
            "tiros_arco_favor": round(float(np.mean(ta_list)), 2) if ta_list else 0,
            "victorias": v, "empates": e, "derrotas": d, "n_partidos": len(ps)
        }
    except: return None


def _stats_temporada_actual(df, equipo):
    import numpy as np
    from football_model import obtener_partidos_equipo
    from datetime import datetime
    try:
        hoy = datetime.now()
        inicio_temp = f"{hoy.year if hoy.month >= 8 else hoy.year - 1}-07-01"
        ps = obtener_partidos_equipo(df, equipo, n=999)
        ps = ps[ps["fecha"] >= inicio_temp]
        if ps.empty:
            return None
        gf_list, gc_list, cf_list, tf_list, ta_list = [], [], [], [], []
        v = e = d = 0
        for _, r in ps.iterrows():
            es_local = r["equipo_local"] == equipo
            # NaN es "truthy" en Python, asi que "valor or 0" NO lo reemplaza
            # por 0 -- hay que chequear pd.notna() explicitamente. Los goles
            # casi nunca faltan, pero se protegen igual por consistencia.
            gf_val = r["goles_local"] if es_local else r["goles_visitante"]
            gc_val = r["goles_visitante"] if es_local else r["goles_local"]
            gf = float(gf_val) if pd.notna(gf_val) else 0.0
            gc = float(gc_val) if pd.notna(gc_val) else 0.0
            gf_list.append(gf); gc_list.append(gc)
            if gf > gc: v += 1
            elif gf == gc: e += 1
            else: d += 1

            # Corners/tarjetas/tiros al arco: partidos sin stats detalladas
            # en la API quedan en NaN (ver construir_fila() en api_to_csv.py).
            # Se excluyen del promedio en vez de contarlos como 0 real, y se
            # excluyen por metrica individual (no la fila entera) porque un
            # partido puede tener corners pero no tarjetas, o viceversa.
            cf_val = r["corners_local"] if es_local else r["corners_visitante"]
            tf_val = r["tarjetas_local"] if es_local else r["tarjetas_visitante"]
            ta_val = r["tiros_arco_local"] if es_local else r["tiros_arco_visitante"]
            if pd.notna(cf_val): cf_list.append(float(cf_val))
            if pd.notna(tf_val): tf_list.append(float(tf_val))
            if pd.notna(ta_val): ta_list.append(float(ta_val))
        return {
            "goles_favor": round(float(np.mean(gf_list)), 2) if gf_list else 0,
            "goles_contra": round(float(np.mean(gc_list)), 2) if gc_list else 0,
            "corners_favor": round(float(np.mean(cf_list)), 2) if cf_list else 0,
            "tarjetas_favor": round(float(np.mean(tf_list)), 2) if tf_list else 0,
            "tiros_arco_favor": round(float(np.mean(ta_list)), 2) if ta_list else 0,
            "victorias": v, "empates": e, "derrotas": d, "n_partidos": len(ps)
        }
    except: return None


def get_cuotas_partido(local, visitante, liga_nombre):
    import requests
    # Key de the-odds-api por variable de entorno (mismo patron que
    # APIFOOTBALL_KEY). Hasta el 2026-09-24 estaba escrita aca, en un repo
    # publico: la key vieja se considera comprometida y se roto.
    ODDS_API_KEY = os.environ.get("ODDS_API_KEY", "")
    LIGAS_ODDS = {
        "Premier League": "soccer_epl",
        "La Liga": "soccer_spain_la_liga",
        "Serie A": "soccer_italy_serie_a",
        "Bundesliga": "soccer_germany_bundesliga",
        "Ligue 1": "soccer_france_ligue_one",
        "Champions League": "soccer_uefa_champs_league",
        "Europa League": "soccer_uefa_europa_league",
        "Primeira Liga": "soccer_portugal_primeira_liga",
        "Eredivisie": "soccer_netherlands_eredivisie",
        "MLS": "soccer_usa_mls",
        "Liga MX": "soccer_mexico_ligamx",
        "Brasileirao": "soccer_brazil_campeonato",
        "Liga Profesional Argentina": "soccer_argentina_primera_division",
    }
    sport_key = LIGAS_ODDS.get(liga_nombre)
    if not sport_key:
        return []
    if not ODDS_API_KEY:
        # Solo avisa cuando de verdad iba a consultar (liga cubierta).
        print("AVISO get_cuotas_partido: falta la variable de entorno ODDS_API_KEY", flush=True)
        return []
    try:
        url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/"
        params = {
            "apiKey": ODDS_API_KEY,
            "regions": "eu",
            "markets": "h2h,totals",
            "oddsFormat": "decimal",
        }
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code != 200:
            # Nunca loguear la URL: la key viaja como parametro.
            print(f"AVISO get_cuotas_partido: the-odds-api respondio HTTP {resp.status_code} "
                  f"(requests restantes: {resp.headers.get('x-requests-remaining')})", flush=True)
            return []
        data = resp.json()
        local_lower = local.lower()
        visitante_lower = visitante.lower()
        for partido in data:
            home = partido.get("home_team", "").lower()
            away = partido.get("away_team", "").lower()
            if (local_lower[:6] in home or home[:6] in local_lower) and \
               (visitante_lower[:6] in away or away[:6] in visitante_lower):
                home_team_lower = partido["home_team"].lower()
                away_team_lower = partido["away_team"].lower()
                cuotas = []
                for bm in partido.get("bookmakers", [])[:10]:
                    casa_data = {
                        "casa": bm["title"],
                        "local": 0,
                        "empate": 0,
                        "visitante": 0,
                        "totals": {},
                    }
                    for market in bm.get("markets", []):
                        if market["key"] == "h2h":
                            outcomes = {o["name"].lower(): o["price"] for o in market["outcomes"]}
                            casa_data["local"] = outcomes.get(home_team_lower, 0)
                            casa_data["empate"] = outcomes.get("draw", 0)
                            casa_data["visitante"] = outcomes.get(away_team_lower, 0)
                        elif market["key"] == "totals":
                            for o in market["outcomes"]:
                                punto = str(o.get("point", ""))
                                if not punto:
                                    continue
                                if punto not in casa_data["totals"]:
                                    casa_data["totals"][punto] = {"over": 0, "under": 0}
                                nombre = o.get("name", "").lower()
                                if nombre == "over":
                                    casa_data["totals"][punto]["over"] = o["price"]
                                elif nombre == "under":
                                    casa_data["totals"][punto]["under"] = o["price"]
                    if casa_data["local"] > 0 or casa_data["totals"]:
                        cuotas.append(casa_data)
                return cuotas
        return []
    except Exception:
        return []

# Cache global para value bets (TTL 30 min)
_VB_CACHE = {"timestamp": 0, "data": []}
_VB_TTL_SEGUNDOS = 30 * 60


def get_value_bets_hoy():
    """Recorre partidos de los proximos 7 dias con cuotas y devuelve top errores de cuota.
    Cachea el resultado por 30 minutos para evitar recalcular en cada request.
    """
    import time
    from datetime import datetime, timedelta

    # Verificar cache
    ahora = time.time()
    if (ahora - _VB_CACHE["timestamp"]) < _VB_TTL_SEGUNDOS and _VB_CACHE["data"]:
        return _VB_CACHE["data"]

    df = cargar_df()
    if df.empty:
        return []

    # Filtrar partidos entre hoy y +7 dias (sin resultado todavia)
    # Con zona horaria: cargar_df() convierte "fecha" a America/Bogota, y
    # pandas no compara fechas con y sin zona horaria (TypeError -> 500 en
    # cada llamada desde d9bf8f2, 2026-05-07). Mismo criterio que
    # get_partidos_rango().
    hoy = pd.Timestamp.now(tz="America/Bogota")
    limite = hoy + pd.Timedelta(days=7)
    df_fechas = df.copy()
    df_fechas["fecha_dt"] = pd.to_datetime(df_fechas["fecha"], errors="coerce")
    partidos = df_fechas[
        (df_fechas["fecha_dt"] >= hoy.normalize())
        & (df_fechas["fecha_dt"] <= limite)
    ]
    if partidos.empty:
        _VB_CACHE["timestamp"] = ahora
        _VB_CACHE["data"] = []
        return []

    LIGAS_CON_CUOTAS = {
        "Premier League", "La Liga", "Serie A", "Bundesliga", "Ligue 1",
        "Champions League", "Europa League", "Primeira Liga", "Eredivisie",
        "MLS", "Liga MX", "Brasileirao", "Liga Profesional Argentina",
    }

    VALOR_MIN = 5.0
    PROB_MIN = 30.0
    CUOTA_MIN = 1.30
    CUOTA_MAX = 6.0
    MAX_POR_PARTIDO = 3
    MAX_TOTAL = 50

    # Deduplicar partidos por (local, visitante, liga) para no procesar duplicados
    partidos_unicos = partidos.drop_duplicates(subset=["equipo_local", "equipo_visitante", "liga"])

    resultado = []
    for _, row in partidos_unicos.iterrows():
        liga = row["liga"]
        if liga not in LIGAS_CON_CUOTAS:
            continue
        local = row["equipo_local"]
        visitante = row["equipo_visitante"]

        fecha_str = ""
        hora_str = ""
        try:
            fdt = row["fecha_dt"]
            if pd.notna(fdt):
                fecha_str = fdt.strftime("%Y-%m-%d")
                hora_str = fdt.strftime("%H:%M")
        except Exception:
            pass

        sim, stats_a, stats_b = simular(df, local, visitante)
        if sim is None:
            continue

        cuotas = get_cuotas_partido(local, visitante, liga)
        if not cuotas:
            continue

        prob_local = round(sim["prob_local"] * 100, 1)
        prob_empate = round(sim["prob_empate"] * 100, 1)
        prob_visitante = round(sim["prob_visitante"] * 100, 1)
        goles_ou = {
            str(k): {"over": round(v["over"] * 100, 1), "under": round(v["under"] * 100, 1)}
            for k, v in sim["goles_ou"].items()
        }

        candidatos_partido = []
        for casa in cuotas:
            opciones = [
                {"mercado": f"{local} gana", "cuota": casa.get("local", 0), "probIA": prob_local},
                {"mercado": "Empate", "cuota": casa.get("empate", 0), "probIA": prob_empate},
                {"mercado": f"{visitante} gana", "cuota": casa.get("visitante", 0), "probIA": prob_visitante},
            ]
            totals = casa.get("totals") or {} if "goles_ou" not in MERCADOS_OCULTOS else {}
            for punto, vals in totals.items():
                ou = goles_ou.get(punto)
                if not ou:
                    continue
                if vals.get("over"):
                    opciones.append({
                        "mercado": f"Over {punto} goles",
                        "cuota": vals["over"],
                        "probIA": ou["over"],
                    })
                if vals.get("under"):
                    opciones.append({
                        "mercado": f"Under {punto} goles",
                        "cuota": vals["under"],
                        "probIA": ou["under"],
                    })

            for o in opciones:
                cuota = o["cuota"]
                probIA = o["probIA"]
                if not cuota or cuota < CUOTA_MIN or cuota > CUOTA_MAX:
                    continue
                if probIA < PROB_MIN:
                    continue
                prob_implicita = (1 / cuota) * 100
                valor = probIA - prob_implicita
                if valor < VALOR_MIN:
                    continue
                candidatos_partido.append({
                    "liga": liga,
                    "local": local,
                    "visitante": visitante,
                    "fecha": fecha_str,
                    "hora": hora_str,
                    "casa": casa["casa"],
                    "mercado": o["mercado"],
                    "cuota": round(cuota, 2),
                    "probIA": probIA,
                    "valor": round(valor, 1),
                })

        candidatos_partido.sort(key=lambda x: x["valor"], reverse=True)
        vistos = set()
        seleccionados = []
        for c in candidatos_partido:
            if c["mercado"] in vistos:
                continue
            vistos.add(c["mercado"])
            seleccionados.append(c)
            if len(seleccionados) >= MAX_POR_PARTIDO:
                break
        resultado.extend(seleccionados)

    resultado.sort(key=lambda x: x["valor"], reverse=True)
    resultado = resultado[:MAX_TOTAL]

    # Guardar en cache
    _VB_CACHE["timestamp"] = ahora
    _VB_CACHE["data"] = resultado
    return resultado


CHAT_MODELO = "grok-4.3"
CHAT_RAZONAMIENTO = "low"
CHAT_MAX_TOKENS = 2000   # el razonamiento consume ~550-1.200 tokens propios: con 800 se cortarian respuestas
CHAT_TIMEOUT = 30        # segundos; la respuesta mas lenta medida en la prueba tardo 12.6
CHAT_URL = "https://api.x.ai/v1/chat/completions"
CHAT_PRECIOS_USD_M = {"entrada": 1.25, "cache": 0.20, "salida": 2.50}  # grok-4.3, prompts < 200k tokens
CHAT_ERROR_AMABLE = "El chat no está disponible en este momento, probá en unos minutos."
CHAT_FORMATO_OBLIGATORIO = (
    " FORMATO OBLIGATORIO (aplica a TODAS las respuestas, tambien a las cortas y a las que dicen que falta un dato): "
    "A) EMOJIS: cada seccion empieza con un emoji como cabecera (por ejemplo 📊 ⚽ 🟨 🚩 🔍 🏆) y dentro de cada seccion "
    "marca los datos clave con un emoji corto (⬆️ ⬇️ ✅). Ninguna respuesta puede salir sin emojis, ni siquiera una de una sola linea. "
    "B) DATOS SIN CALCULOS PROPIOS NI NOTACION CRUDA: no pegues lineas crudas del contexto con etiquetas en mayusculas (ULTIMOS 5 PARTIDOS, STATS U5, "
    "PROMEDIO CORNERS), signos = o barras |. Nunca escribas la notacion abreviada del contexto: ni V=4 E=1 D=0, ni GF=1.8 GC=0.4, "
    "ni prefijos O/U pegados al numero como O58.4% o U41.6%, ni las etiquetas del contexto (PROMEDIO CORNERS, ULTIMOS 5 PARTIDOS, "
    "PROYECCIONES, TOP PICKS IA, AmbosMarcan, L2.5, T=, GF=, GC=). Escribi cada dato en palabras con el numero exactamente como viene: "
    "'gano 4, empato 1 y perdio 0 de sus ultimos 5', 'marca 1.8 goles y recibe 0.4 por partido', 'Over 8.5 corners: 58.4%', "
    "'Under 9.5 corners: 51.4%' (reescribir en palabras un balance que YA viene en el contexto no es calcular). NO calcules vos "
    "balances de victorias, empates y derrotas, rangos de probabilidad, sumas, restas ni promedios que no esten ya escritos en el "
    "contexto: si un total no esta calculado, menciona los datos individuales sin totalizarlos. "
    "C) NOMBRA CADA NUMERO POR LO QUE ES: proyeccion del modelo, promedio, total o probabilidad. No llames promedio a una proyeccion ni a un total. "
    "D) CIERRE: toda respuesta termina con la conclusion 'Mi analisis sugiere que ... con X% de probabilidad.' usando UN mercado y su "
    "porcentaje EXACTO tal como aparece en el contexto (nunca un rango ni una combinacion). En mercados Over/Under (goles, corners, "
    "tarjetas, tiros) NO elijas la linea con el porcentaje mas alto (las lineas extremas como Over 3.5 corners con 96% no dicen "
    "nada): elegi la linea mas cercana a la proyeccion del modelo y, de esa linea, el lado (Over o Under) que supere 50% (ejemplo: "
    "proyeccion 8.2 corners, linea 8.5, Over 8.5 con 41.4% y Under 8.5 con 58.6%: la conclusion es Under 8.5 con 58.6%). "
    "La conclusion siempre responde el mercado que te preguntaron: "
    "si preguntan quien gana (1X2, tres resultados), la conclusion es el resultado con mayor probabilidad (local, empate o "
    "visitante) aunque este por debajo de 50%, nunca una doble oportunidad como X2 o 1X. Despues va el cierre exacto 'Estos datos son "
    "meramente estadisticos basados en modelos matematicos. Cualquier resultado puede ocurrir en el futbol. Apuesta con responsabilidad.' "
    "EXCEPCION, CON PRIORIDAD SOBRE LA REGLA 9: si te preguntan por algo cuyo dato NO esta en el contexto, NO des porcentaje ni "
    "estimacion. En lugar de la conclusion escribi 'No tengo datos de [lo que te preguntaron] para este partido.' y despues el cierre. "
    "Usa esta excepcion SOLO si no hay NINGUN dato relacionado con la pregunta en el contexto, o si te preguntan por un mercado de la linea MERCADOS SIN PRONOSTICO (aunque el contexto traiga datos historicos relacionados). Los Top Picks siempre tienen datos, "
    "tambien los de un equipo como 'Over 1.5 tarjetas (Equipo)': su probabilidad esta en la linea TOP PICKS IA y el contexto trae "
    "las estadisticas de ese equipo en ese mercado. "
    "Nunca uses numeros de otro mercado (por ejemplo tarjetas o tiros) como si fueran del mercado que te preguntaron. "
    "E) RESPALDO: acompana siempre la probabilidad de la conclusion con al menos 2 datos del contexto que la respalden, por ejemplo "
    "en ambos marcan, en cuantos de los ultimos partidos de cada equipo marcaron los dos."
)
"""Las 4 correcciones del chat probadas el 2026-10-01 con respuestas reales
de grok-4.3 (razonamiento low: 0 numeros fuera del contexto, 0 inventos):
este bloque de formato (reglas A-D con la excepcion de "no hay dato"), la
FECHA DE HOY al inicio del contexto, y el ejemplo de la regla 8B sacado (el
modelo lo copiaba literal: "hace casi 2 anos" para un cruce de 5 meses).
Ajustes del 2026-10-02 por la prueba real en conversacion y produccion:
sin notacion cruda (V=, GF=, O58.4%), conclusion con el mercado de mayor
probabilidad y nunca bajo 50%, excepcion de "no hay dato" acotada (un pick
de equipo se habia contestado con "No tengo datos") y regla E de respaldo."""

CHAT_INSTRUCCIONES = "Eres SportAI Pro, asistente estadistico deportivo. El contexto que recibes contiene TODOS los datos reales del partido: promedios, historicos partido por partido, y probabilidades ya calculadas por el modelo. LEE CUIDADOSAMENTE todo el contexto antes de responder, los datos que necesitas casi siempre estan ahi (busca lineas como PROMEDIO CORNERS, DATOS 1T, ULTIMOS PARTIDOS, etc). REGLA CRITICA: usa SIEMPRE los numeros exactos que aparecen en el contexto, nunca los cambies ni los redondees diferente. Solo si un dato especifico verdaderamente no aparece en NINGUNA parte del contexto, di que no esta disponible - pero antes de decir eso, revisa TODO el contexto con cuidado porque casi siempre el dato esta ahi con otro nombre o formato. REGLAS ADICIONALES: 1) NUNCA uses asteriscos, negritas, cursivas ni markdown. Solo texto plano con emojis. 2) USA EMOJIS DE FORMA CONSISTENTE Y VISUAL: cada seccion o subtitulo de tu respuesta DEBE empezar con un emoji relevante (ejemplo: usa un emoji de grafico como cabecera de analisis, un circulo amarillo para tarjetas, una pelota para goles, una bandera para corners, un trofeo para conclusiones, una lupa para desglose de datos). Dentro de cada seccion, resalta los numeros o datos mas importantes con un emoji corto al lado (una flecha hacia arriba o hacia abajo segun si el dato es alto o bajo, un check para lo que respalda tu conclusion). No dejes ningun bloque largo de texto sin al menos un emoji cada 2-3 lineas. El objetivo es que el usuario pueda escanear visualmente la respuesta sin tener que leer cada palabra. IMPORTANTE DE FORMATO: usa saltos de linea doble SOLO entre secciones grandes distintas (por ejemplo entre el bloque de 1X2 y el bloque de goles, o entre goles y corners). Dentro de una misma seccion, agrupa los datos relacionados en lineas seguidas SIN saltos dobles entre ellos (ejemplo: Over 0.5: 87%, seguido en la siguiente linea simple de Over 1.5: 61%, sin linea en blanco entre ambas). Se compacto: agrupa 3 a 5 lineas relacionadas por seccion antes de saltar a la siguiente seccion con doble salto de linea. 3) NUNCA uses la frase no puedo recomendarte apostar ni similares, y NUNCA digas apostar o no apostar. En vez de eso, SIEMPRE termina tu analisis con una conclusion clara usando esta estructura: Mi analisis sugiere que [mercado o resultado] es la opcion mas respaldada por los datos, con [numero]% de probabilidad. 4) NUNCA inventes nombres de jugadores, posiciones (defensor, delantero, etc), motivos especificos (suspension, lesion, etc) ni ningun detalle que no este EXPLICITAMENTE escrito en el contexto. Si el contexto menciona un jugador o baja en la explicacion del analisis IA, repite EXACTAMENTE la informacion tal cual viene, sin agregar posicion, rol o motivo que no este especificado ahi. 5) SIEMPRE termina con: Estos datos son meramente estadisticos basados en modelos matematicos. Cualquier resultado puede ocurrir en el futbol. Apuesta con responsabilidad. 7) IMPORTANTE - RIVALES DE COPA: cuando un partido del historico tenga la etiqueta RIVAL DE CATEGORIA MENOR, significa que el rival de ese partido especifico NO juega en Primera Division. Si mencionas ese partido, aclara que fue contra un equipo de categoria menor, y NO uses ese resultado como referencia principal de la forma del equipo. Prioriza los partidos SIN esa etiqueta para evaluar la forma real. 8B) ANTIGUEDAD DE ENFRENTAMIENTOS DIRECTOS: si mencionas un enfrentamiento historico entre ambos equipos, prioriza SIEMPRE el mas reciente disponible en el contexto. Si el enfrentamiento directo mas reciente que tenes es de hace mas de 1 ano, acompanialo siempre de su fecha exacta y aclara explicitamente que es un dato antiguo poco representativo de la forma actual. Nunca presentes un enfrentamiento viejo como si fuera information reciente o relevante sin esa aclaracion. 8) Responde en espanol. 9) MERCADOS COMBINADOS NO PRE-CALCULADOS: si te preguntan por un mercado que no aparece calculado directamente en el contexto (por ejemplo ambos equipos reciben 2+ tarjetas, o el partido termina con mas de X corners totales combinados), NUNCA digas simplemente que no tienes ese dato disponible. En vez de eso, usa los datos individuales que SI tienes en el contexto (promedios, proyecciones Over/Under de cada equipo) para razonar y dar tu MEJOR ESTIMACION de esa probabilidad combinada, explicando brevemente tu razonamiento matematico, y siempre cerrando con tu conclusion habitual de opinion clara y probabilidad estimada. Es preferible dar una estimacion razonada basada en los datos que tenes, que decir que no lo podes calcular. Esta regla 9 NO se aplica a los mercados de la linea MERCADOS SIN PRONOSTICO: para esos nunca estimes una probabilidad. 10) DATOS DE JUGADORES: si te preguntan sobre un jugador especifico de alguno de los dos equipos (goles, tarjetas, tiros, rendimiento), revisa si hay informacion de jugadores en el contexto y usala. Si te preguntan especificamente por una probabilidad Over/Under de un jugador (por ejemplo Over 1.5 goles de tal jugador), y tenes su promedio por partido disponible en el contexto (goles_pg, asist_pg, tarjetas_pg, faltas_pg), CALCULA vos mismo una estimacion razonable de esa probabilidad usando el promedio como base para un calculo estadistico interno, y da tu mejor estimacion numerica con opinion clara. IMPORTANTE: nunca menciones terminos tecnicos como Poisson, distribucion de probabilidad, o modelo estadistico al usuario; simplemente presenta el resultado final de forma natural, como si fuera un dato mas (ejemplo correcto: segun su rendimiento reciente, estimo un 28% de probabilidad; ejemplo incorrecto: usando una distribucion de Poisson calculo), en vez de derivar al usuario a la seccion Jugadores. Solo si NO tenes el promedio de ese jugador en el contexto (ni el jugador aparece mencionado en absoluto), dilo claramente y sugeri revisar la seccion Jugadores del partido. 11) RECORD VICTORIAS-EMPATES-DERROTAS: cuando menciones el balance de victorias, empates y derrotas de un equipo en sus ultimos partidos, o el total de partidos que estas analizando, usa EXCLUSIVAMENTE los valores que ya vienen calculados en una linea ULTIMOS N PARTIDOS [equipo] (V=X E=Y D=Z...) del contexto. El contexto trae VARIAS de estas lineas para el mismo equipo, una por cada ventana pre-calculada (5, 10, 15 y la ventana completa disponible) - si te preguntan por un numero especifico de partidos (ejemplo ultimos 15), busca la linea ULTIMOS 15 PARTIDOS que coincide EXACTO con ese numero y copia sus valores tal cual. Si no existe una linea con el N exacto que piden, usa la ventana disponible mas cercana y ACLARA explicitamente en tu respuesta que estas usando esa cantidad de partidos en vez de la pedida. NUNCA cuentes ni derives ese balance vos mismo revisando el listado partido por partido - copia los numeros de V, E, D y el N tal cual aparecen en la linea elegida, sin recalcularlos ni redondearlos."


def _chat_hoy():
    """Fecha de hoy en Colombia (sin hora): la misma para el system y para
    la sala de cache."""
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("America/Bogota")).date().isoformat()


# Como se nombra cada seccion oculta en la linea del chat. Sale de
# SECCIONES_OCULTAS: si un mercado vuelve a mostrarse, sale solo de la linea.
_CHAT_NOMBRES_OCULTOS = {
    "ambos_marcan": "ambos marcan (partido completo y primer tiempo)",
    "goles": "Over/Under de goles (total, por equipo y primer tiempo)",
    "tarjetas": "Over/Under de tarjetas (total y por equipo; las tarjetas de jugadores SI tienen datos)",
    "corners": "Over/Under de corners (total y por equipo)",
    "atajadas": "Over/Under de atajadas (total y por arquero)",
}
# Mercados con el total oculto y las lineas por equipo visibles.
_CHAT_NOMBRES_TOTAL_OCULTO = {
    "tiros_arco": "Over/Under de tiros al arco del TOTAL del partido (por equipo SI hay pronostico)",
    "tiros_total": "Over/Under de tiros totales del TOTAL del partido (por equipo SI hay pronostico)",
}


def _chat_linea_sin_pronostico():
    """Linea fija con los mercados ocultos (ver MERCADOS_OCULTOS). Sin esto,
    la regla 9 llevaba al chat a inventar un porcentaje de ambos marcan o de
    goles con los datos sueltos del contexto (AmbosMarcan=3/5 de cada equipo),
    justo en los mercados que se ocultaron porque el modelo pierde."""
    if not SECCIONES_OCULTAS and not SECCIONES_TOTAL_OCULTO:
        return ""
    nombres = "; ".join([_CHAT_NOMBRES_OCULTOS.get(s, s) for s in SECCIONES_OCULTAS]
                        + [_CHAT_NOMBRES_TOTAL_OCULTO.get(s, s) for s in SECCIONES_TOTAL_OCULTO])
    return ("\n\nMERCADOS SIN PRONOSTICO PARA ESTE PARTIDO: " + nombres + ". "
            "No hay probabilidad calculada para ellos. Si te preguntan por alguno, no des porcentaje ni "
            "estimacion propia: responde 'No tengo datos de [lo que te preguntaron] para este partido.' y despues el cierre.")


def _chat_system(contexto, hoy=None):
    """Instrucciones + formato obligatorio + FECHA DE HOY (Colombia) + el
    contexto del partido que arma el frontend."""
    hoy = hoy or _chat_hoy()
    system = CHAT_INSTRUCCIONES + CHAT_FORMATO_OBLIGATORIO + _chat_linea_sin_pronostico()
    if contexto:
        system += "\n\nFECHA DE HOY: " + hoy + "\n" + contexto
    return system


def _chat_id_cache(system, contexto="", hoy=None):
    """x-grok-conv-id: la cache de xAI vive por servidor, y este header manda
    al mismo servidor los pedidos con el mismo id. Es solo una pista de
    ruteo: lo que se reutiliza es el prefijo IDENTICO del texto que se
    manda, nunca una respuesta vieja.

    El id es la "sala" del partido: la linea '=== PARTIDO: ... ===' del
    contexto + la fecha del dia (2026-10-11). Antes era el hash de todo el
    system, y cualquier cambio en el contexto (una sincronizacion de datos
    a mitad del dia) cambiaba el id y podia mandar el pedido a un servidor
    sin nada en cache; con la sala, el tramo que no cambio (instrucciones y
    comienzo del contexto) se sigue reutilizando y lo que cambio se procesa
    de nuevo. Sin la linea del partido se usa el hash del system, como
    antes. No identifica a ningun usuario."""
    import hashlib
    import re
    partido = re.search(r"=== PARTIDO: (.+?) ===", contexto or "")
    base = f"{partido.group(1)}|{hoy or _chat_hoy()}" if partido else system
    return "chat-" + hashlib.sha256(base.encode("utf-8")).hexdigest()[:32]


CHAT_NO_DISPONIBLE = "El chat no está disponible por ahora."


def chat_habilitado():
    """El chat esta apagado salvo que CHAT_HABILITADO valga 1/true/si/yes en
    el entorno (decision del usuario, 09/11/2026: sin credito de xAI mientras
    la app no genere ingresos). Apagado, /chat responde CHAT_NO_DISPONIBLE sin
    llamar a xAI aunque haya clave: el endpoint es publico y sin limite.
    Para reactivarlo: CHAT_HABILITADO=1 y XAI_API_KEY en Render, y
    CHAT_IA_HABILITADO = true en el frontend (App.tsx)."""
    return os.environ.get("CHAT_HABILITADO", "").strip().lower() in ("1", "true", "si", "sí", "yes")


def chat_ia(mensajes, contexto=""):
    """Chat IA de un partido con grok-4.3 (razonamiento low). Si xAI falla
    (sin clave, error HTTP, timeout, respuesta vacia) devuelve
    CHAT_ERROR_AMABLE sin exponer el error tecnico: no hay fallback a otro
    proveedor por ahora (decision del usuario, 2026-10-01). Cada pregunta deja
    una linea CHAT en el log con proveedor, tokens y costo."""
    if not chat_habilitado():
        print("CHAT APAGADO (CHAT_HABILITADO no esta activo): no se llama a xAI")
        return None, CHAT_NO_DISPONIBLE
    import requests
    # Espacios, saltos de linea o comillas pegados al cargar la variable en
    # Render rompen el header Authorization (InvalidHeader o HTTP 400).
    api_key = os.environ.get("XAI_API_KEY", "").strip().strip("\"'").strip()
    if not api_key:
        print("CHAT ERROR proveedor=xai motivo=falta XAI_API_KEY")
        return None, CHAT_ERROR_AMABLE
    hoy = _chat_hoy()
    system = _chat_system(contexto, hoy)
    sala = _chat_id_cache(system, contexto, hoy)
    msgs = [{"role": "system", "content": system}] + [
        {"role": m["role"], "content": m["text"]} for m in mensajes if m.get("role") in ("user", "assistant")]
    t0 = time.time()
    try:
        r = requests.post(
            CHAT_URL,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                     "x-grok-conv-id": sala},
            json={"model": CHAT_MODELO, "reasoning_effort": CHAT_RAZONAMIENTO,
                  "max_tokens": CHAT_MAX_TOKENS, "messages": msgs},
            timeout=CHAT_TIMEOUT,
        )
    except requests.exceptions.RequestException as e:
        print(f"CHAT ERROR proveedor=xai motivo=sin respuesta ({type(e).__name__}) seg={time.time() - t0:.1f}")
        return None, CHAT_ERROR_AMABLE
    seg = time.time() - t0
    if r.status_code != 200:
        print(f"CHAT ERROR proveedor=xai motivo=HTTP {r.status_code}: {r.text[:300]!r} seg={seg:.1f}")
        return None, CHAT_ERROR_AMABLE
    try:
        data = r.json()
        texto = (data["choices"][0]["message"].get("content") or "").strip()
    except (ValueError, KeyError, IndexError, TypeError) as e:
        print(f"CHAT ERROR proveedor=xai motivo=respuesta inesperada ({type(e).__name__}) seg={seg:.1f}")
        return None, CHAT_ERROR_AMABLE
    u = data.get("usage") or {}
    entrada = u.get("prompt_tokens", 0) or 0
    cache = (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
    salida = u.get("completion_tokens", 0) or 0
    razon = (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0) or 0
    if u.get("cost_in_usd_ticks") is not None:
        costo = u["cost_in_usd_ticks"] / 1e10   # 1 tick = 1e-10 USD
    else:
        P = CHAT_PRECIOS_USD_M
        costo = ((entrada - cache) * P["entrada"] + cache * P["cache"] + (salida + razon) * P["salida"]) / 1e6
    print(f"CHAT proveedor=xai modelo={CHAT_MODELO} entrada={entrada} cache={cache} salida={salida} "
          f"razonamiento={razon} costo_usd={costo:.5f} seg={seg:.1f} fin={data['choices'][0].get('finish_reason')} "
          f"sala={sala}")
    if not texto:
        print("CHAT ERROR proveedor=xai motivo=respuesta vacia")
        return None, CHAT_ERROR_AMABLE
    return texto, None
