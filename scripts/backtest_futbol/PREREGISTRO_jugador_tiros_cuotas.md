# Pre-registro: remates de jugador (2 o más) contra las cuotas de Bet365

**Congelado el 19/12/2026 con el OK de Hoover** ("Sí, apruébalos"). Mientras no pase, no se usa en ningún pick publicado.

## Lo que ya se sabe (mirado el 19/12, antes de congelar)
- **Fuente:** api-football, solo Bet365.
  - "Home/Away Player Shots", con valores "Nombre - N", son N o más remates del jugador. Contra el modelo, el orden coincide: correlación de 0,74 a 0,80 en 1+, 2+ y 3+.
  - "Away Player Shots On Target Total" (valores solo con el nombre) **no es "1+ al arco"**: la probabilidad media que implica es del 4 %. Queda **fuera** de este pre-registro.
- **Modelo:** J-tiros2 (2+ remates, PREREGISTRO_jugadores.md, k = 5) pasó C5/C4 de forma global (87.808 filas). Contra Bet365 queda bajo en los que más rematan: en los mismos 548 jugadores, casa 47 % (con margen) y modelo 22 %. Por ejemplo, Bruno Fernandes: modelo 45 %, casa 69 %, real en sus últimos 15: 73 %.
- **Datos:** hay identidades duplicadas de jugador ("Kai Havertz" / "K. Havertz") y jugadores asignados al equipo equivocado.

## Paso 0: arreglo de datos (antes de que empiece la prueba)
- **Unir identidades duplicadas** en jugadores_partidos.csv. Se unen dos player_id si:
  - jugaron en el mismo equipo (por fixture y condición),
  - tienen el mismo apellido normalizado (sin tildes, en minúsculas),
  - las iniciales del nombre son compatibles,
  - y nunca aparecen los dos en el mismo partido.
- **Qué se informa:** cuántos se unen. No se mira ningún resultado contra cuotas.
- **Control de plantel (jugadores_tiros.py):** un jugador cuenta solo si Bet365 lo lista en el mismo lado del partido.
- **Inicio de la prueba:** la fecha del commit del paso 0.

## Hipótesis H-J (una sola)
El modelo J-tiros2, con los datos del paso 0 y sin otros cambios, predice "2 o más remates" mejor que Bet365.

- **Muestra:** jugador-partido de ligas sin copa, con cuota Bet365 "Nombre - 2", titular confirmado y ≥ 60 minutos jugados (jugadores_partidos.csv). Snapshot diario de las cuotas y del modelo **antes** del partido, guardado con fecha.
- **Referencia de la casa:** el mercado es de un solo lado, así que no se le puede sacar el margen partido a partido. Se usa q = s · (1/cuota):
  - s se estima **solo con los primeros 300 casos** (s = tasa real / media de 1/cuota). Esos 300 casos **no entran** en la evaluación.
- **Evaluación:** los siguientes **1.500** casos. Brier(modelo) − Brier(q), con IC90 bootstrap por partido entero.
  - Si el IC90 queda debajo de 0, **pasa**: el modelo agrega información.
  - Si cruza el 0, **empata**: no pasa.
  - Si queda arriba de 0, **falla**.
- **Valor:** solo si H-J pasa. Picks con p_modelo × cuota ≥ 1,05 y cuota ≥ 1,30, juntando los siguientes **300** picks. Entra a los picks si el ROI tiene el IC90 por partido arriba de 0.

## Qué pasa con el resultado
- **Si pasa:** los remates de jugador entran al barrido. Se publican solo con el visto bueno de Hoover.
- **Si falla o empata:** siguen fuera de los picks, y solo se muestran como dato. No se prueban variantes sobre estos mismos casos.
