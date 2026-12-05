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

**Picks publicados en el video** (lista del usuario, 3 partidos × 3 picks),
contra el resultado real:

| Partido | Pick | Modelo | ¿Salió? |
|---|---|---|---|
| Olympiakos vs Milan (2-4) | Más de 1,5 goles | 78% | ✅ |
| | Milan o empate | 65% | ✅ |
| | Ambos marcan | 56% | ✅ |
| Plzen vs Benfica (4-0) | Benfica o empate | 73% | ❌ |
| | Más de 2,5 goles | 66% | ✅ |
| | Ambos marcan | 64% | ❌ |
| Brighton vs Craiova (4-0) | Brighton o empate | 77% | ✅ |
| | Más de 2,5 goles | 56% | ✅ |
| | Ambos marcan | 55% | ❌ |

**Total: 6 de 9 (67%).** El modelo prometía, en promedio, 66%. Por mercado:
goles (más de) 3 de 3, resultado 2 de 3, ambos marcan 1 de 3.
**Apuesta del usuario, ganada:** ambos marcan en Olympiakos–Milan + más de
2,5 goles en Plzen–Benfica.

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
