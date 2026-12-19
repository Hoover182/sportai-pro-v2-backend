# Pre-registro: reglas de contexto ("lógica del partido") — 19/12/2026

Pedido de Hoover (19/12, por la sesión de chat): "Sí, que lo arme" — capa de sentido común con reglas escritas, cada una
con su prueba antes de entrar al barrido. Rama feat/tiros-prereg; nada a main, producción ni picks publicados.
Congelado ANTES de correr cualquier cálculo de estas reglas.

## Base común

- Predicciones del modelo ya guardadas (walk-forward, sin mirar el futuro): `pred_ga_2025h2.csv` = **elección**
  (jul-dic 2025), `pred_ga_2026.csv` = **evaluación** (ene-oct 2026). Filas sin error; resultado y liga de
  `datos_tiros_eea826c.csv` (goles a 90', estado FT/AET/PEN como en analizar.py).
- Cada regla es una marca binaria por equipo y partido y **un solo parámetro β**: los goles esperados del equipo marcado
  se multiplican por e^β y los de su rival por e^(−β) (β < 0 = el equipo rinde menos).
- Probabilidades: Poisson independiente con mu_local y mu_visitante del archivo. La **referencia** es esa misma cuenta con
  β = 0 (así la regla se compara contra el mismo modelo, no contra otro).
- **Ajuste de β:** máxima verosimilitud de Poisson sobre los goles reales, solo partidos marcados de la elección.
- **Se cierra sin evaluar** si β tiene el signo contrario al que dice la regla o |β| < 0,03.
- **Evaluación (una corrida):** partidos marcados de 2026. Métrica: Brier 1X2 (3 vías) + Brier de más de 2,5 goles.
  **Entra** si la mejora media es > 0 con IC 90 % (bootstrap por partido, 2.000, semilla 20261219) con límite inferior
  > 0 y al menos 150 partidos marcados. Si entra, se aplica en el barrido como corrección del MOD; si no, no se usa.

## Reglas que se prueban

- **R1 Cansancio:** el equipo juega su tercer partido (o más) en 7 días (cuenta este partido; fechas de todas las
  competiciones en `datos_tiros_eea826c.csv`). Signo esperado β < 0.
- **R2 Goleador fuera:** el máximo goleador del equipo en los 365 días previos (datos de jugadores, `datos_jug_jugadores_795b9b6.csv`,
  mínimo 4 goles) **no es titular**. Se usa la alineación (se publica ~1 h antes: la regla corre solo con alineación
  confirmada). Partidos sin datos de jugadores del equipo: sin marca. Signo esperado β < 0.
- **R3 Copa y favorito:** partido de copa (regex de copas de tiros_equipo.py más champions/europa/conference) y el equipo
  es favorito del modelo (p de ganar ≥ 0,60): rota y rinde menos. Signo esperado β < 0.

## Reglas que hoy no se pueden probar (por qué)

- **Arquero titular fuera:** la base tiene pocos cambios de arquero; se intenta en marzo si hay ≥150 casos.
- **Ya clasificado / sin nada en juego:** hace falta la tabla de posiciones fecha a fecha y saber cuántos clasifican por
  liga; no está en los datos.
- **Instancia (final, vuelta, decisivo):** la ronda (`league.round`) no se guarda en los datos históricos; solo existe en las
  cuotas del día. Sigue como revisión a mano.
- **Estilo (uno se cierra y el otro ataca → corners del que ataca):** la posesión existe completa recién desde ago-2026;
  no alcanza para elegir y evaluar por separado. Se prueba en marzo con ago-2026 a feb-2027.

## Coherencia de combinadas (sin prueba, es lógica)

Antes de armar combinadas o soñadoras: dos selecciones del mismo partido no pueden contradecirse (más X / menos Y con
Y ≤ X en el mismo mercado; "ambos marcan: sí" con "equipo menos de 0,5"; "ambos: no" con los dos equipos más de 0,5;
resultado de un equipo con hándicap del otro que lo excluye) y se avisa si dependen del mismo hecho (p. ej. más de 2,5
goles y ambos marcan). Hoy las soñadoras ya llevan una selección por partido; el filtro queda para cuando no.
