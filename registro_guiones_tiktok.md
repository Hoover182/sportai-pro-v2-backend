# Registro de guiones de TikTok y sus resultados

Cada guion se anota **antes** de los partidos, con los picks tal como se
publicaron. Después se completa con el resultado real (verificado con
api-football). Sirve para medir cómo le va al contenido, aparte del backtest.

---

## Video 1 — jueves 26/11/2026

Partidos y resultados reales (api-football):

| Partido | Resultado | Goles | Ambos marcan | Corners | Tarjetas |
|---|---|---|---|---|---|
| Olympiakos vs AC Milan (Europa League) | **2-4** | 6 | Sí | 7 | 5 |
| Plzen vs Benfica (Europa League) | **4-0** | 4 | No | 14 | 2 |
| Brighton vs U. Craiova (Conference) | **4-0** | 4 | No | 9 | 5 |
| León vs Cruz Azul (Liga MX, cuartos) | **0-4** | 4 | No | 9 | 3 |

Picks del guion que armé (`guion_tiktok_jueves_26nov.md`, versión con todos
los mercados), con lo que dio el modelo:

| Pick | Modelo | ¿Salió? |
|---|---|---|
| Olympiakos–Milan: más de 1,5 goles | 78% | ✅ |
| Olympiakos–Milan: ambos marcan | 56% | ✅ |
| Plzen–Benfica: Benfica o empate | 73% | ❌ (ganó Plzen 4-0) |
| Plzen–Benfica: más de 2,5 goles | 66% | ✅ |
| Brighton–Craiova: Brighton o empate | 77% | ✅ |
| León–Cruz Azul: ambos marcan | 76% | ❌ (0-4) |

**Según el usuario:** el video publicó **9 picks (3 por partido, en 3
partidos) y salieron 6**. El usuario **ganó su apuesta**: ambos marcan en
Olympiakos–Milan + más de 2,5 goles en Plzen–Benfica. Falta la lista exacta
de los 9 picks del video, para anotarlos uno por uno.

---

## Video 2 — domingo 29/11/2026 (`guion_tiktok_domingo_29nov_final.md`)

| Pick | Modelo | Cuota Betano | ¿Salió? |
|---|---|---|---|
| Feyenoord–Ajax: Ajax o empate (error de cuota) | 70% | 1,70 | |
| Feyenoord–Ajax: más de 4,5 corners de Feyenoord | 80% | 1,44 | |
| Feyenoord–Ajax: Nacho Ferri 1+ tiro al arco | 65% | 1,26 | |
| Dortmund–Leverkusen: Dortmund o empate | 76% | 1,40 | |
| Dortmund–Leverkusen: más de 8,5 corners | 69% | 1,52 | |
| Dortmund–Leverkusen: Schick 1+ tiro al arco | 64% | 1,35 | |
| Porto–Sporting: Sporting o empate (error de cuota) | 63% | 1,90 | |
| Porto–Sporting: más de 7,5 corners | 70% | 1,47 | |
| Porto–Sporting: Luis Suárez 1+ tiro al arco | 53% | 1,29 | |
| **La mía:** Ajax o empate + Dortmund o empate | 53% | 2,38 | |
