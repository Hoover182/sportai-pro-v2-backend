# Pre-registro: córners con modelo + cuota de la casa (C2), 29/12/2026

## Por qué (diagnóstico, barridos liquidados 14-28/12, cuota casa >= 1,25, 1.830 líneas, 141 partidos)
- El modelo de córners promete de más justo donde se aparta de la casa:
  - modelo 3-10 pts arriba de la casa: acierta 34 % (modelo 46 %, casa 41 %);
  - 10-20 pts arriba: 35 % (modelo 58 %, casa 45 %);
  - modelo 10+ pts abajo de la casa: acierta 60 % (casa 57 %).
- Al elegir el córner más probable de cada partido, el modelo promete 66 % y acierta 57 %. En el tramo 70-80 promete 73 % y acierta 58 %. Esa es la brecha de ~15 pts de la alerta del 24/12.
- Brier (todas las líneas): modelo 0,2121, casa 0,2015. Pinnacle casi nunca trae córners a estas cuotas, así que B2 no los corrige.

## Ajuste (ya hecho, congelado en `calibracion_corners.json`)
- logit(p) = a·logit(MOD) + b·logit(1/cuota casa) + c, ajustado con 14-23/12: a = −0,222, b = 0,954, c = −0,155.
- Chequeo 24-28/12 (818 líneas; mirado después de ver el agregado, así que es exploratorio):
  - Brier: modelo 0,1732, casa recalibrada 0,1671, C2 0,1659.
  - C2 − modelo IC90 [−0,0173, +0,0014]; C2 − casa IC90 [−0,0028, +0,0001].
  - El córner más probable por partido según C2: promete 69 %, acierta 73 % (n 30).

## Evaluación formal hacia adelante (desde el 30/12, sin tocar a, b, c)
- `picks_probables.py` agrega la columna `p_corner_c2` en las líneas de córners (cuota Betano >= 1,25). No cambia p_pick ni las listas.
- Meta: 60 partidos con córners liquidados (o el 15/02/2027, lo que llegue antes).
- **Pasa** si (1) Brier C2 < Brier modelo con IC90 por partido entero bajo 0, y (2) en el córner más probable por partido según C2, el acierto real queda a no más de 5 pts por debajo de lo prometido (IC90 superior >= 0).
- Si pasa, se le propone a Hoover levantar la alerta de córners usando C2. Si no pasa, córners sigue en alerta.
- Sin stake, no se publica.
