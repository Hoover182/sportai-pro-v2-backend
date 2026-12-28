# Pre-registro: lista A = picks de cuota 1,50-1,60 con buen porcentaje del modelo calibrado (28/12/2026, antes de medir)

Pedido de Hoover 28/12: "lista de picks de cuota 1,50-1,60 con buen porcentaje del modelo calibrado: armarla, medirla con el
historial y dejarla registrada hacia adelante como la lista A". Idea principal: lo más probable; la cuota solo marca el tramo.
Sin stake, no se publica hasta que pase.

La lista general de `PREREGISTRO_lista_A_adelante.md` (top 10 con cuota >= 1,25) no llegó a registrar ningún día:
pasa a llamarse **lista G** (`lista_G_adelante.csv`), mismas reglas, y se registra junto con esta.

## Lista A (fija)
- Fuente: `picks_probables.csv` del día (p_pick = modelo calibrado M3s + tope por historial + coherencia de líneas).
- Cuota Betano entre 1,50 y 1,60 (incluidas). Fuera córners, copas y picks sin cuota.
- **p_pick >= 0,70.** Un pick por partido (el de mayor p_pick). Del día, hasta 10 de mayor p_pick.
- Se registra con `registrar_lista_A.py <carpeta>` antes del primer partido; nunca se reescribe un día.

## Medición con el historial (una sola corrida, `bt_lista_A_150_160.py`)
- Barridos 14-28/12 (mismos que bt_filtros), p_pick recalculado igual que picks_probables (sin la capa de estilos, que no cambia p).
- Se informa: picks, acierto, prob media prometida, IC 90 % bootstrap por día (2000) de acierto - prometido, ROI con cuota Betano,
  y por grupo. Variantes solo informativas (no eligen la lista): umbral 0,66 y 0,75; sin tope por historial; y exigir además
  Pinnacle justo >= 0,62.
- Fugas que se declaran: M3s y el tope por historial se ajustaron con datos que se solapan con diciembre; el histórico es optimista.

## Hacia adelante
- Meta 100 picks liquidados a 90'. **Pasa** si el extremo superior del IC 90 % de (acierto - prometido) >= 0 y la diferencia
  puntual >= -3 pts. Si pasa, se propone a Hoover publicarla; si no, se dice qué grupos fallan.
- La cuota se anota como guía; el ROI se informa pero no entra al criterio.

## Resultado del histórico (28/12, una corrida, `resultados_lista_A_150_160.json`)
- **Lista A (p_pick >= 0,70): 43 liquidados en 10 días, acierto 51,2 % contra 74,8 % prometido** (Pinnacle justo 62,7 %).
  IC 90 % de acierto - prometido: [-30,5; -19,1] pts. ROI con Betano -21 % (IC [-32; -14]). **No pasa en el histórico.**
- Variantes: 0,66 → 50 % de 50; 0,75 → 50 % de 14; sin tope por historial → 50 % de 56; con Pinnacle >= 0,62 → 52,9 % de 34. Ninguna salva.
- Toda la banda 1,50-1,60 (sin córners ni copas, 431 liquidados): acierto 60,8 %, Pinnacle justo 62,3 %, modelo 58,3 %.
  Por tramo del modelo: <60 → 63,6 %; 60-70 → 60,4 %; 70-80 → 51,9 % (54); 80-90 → 1 de 3.
- Lectura: en esta banda, cuando el modelo se despega del mercado hacia arriba, acierta MENOS. El que acierta es el mercado.
- Igual se registra hacia adelante como pidió Hoover (sin stake ni publicación); el criterio no cambia.
