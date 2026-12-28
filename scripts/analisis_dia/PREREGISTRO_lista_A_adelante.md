# Pre-registro: lista A sin córners, medida hacia adelante (28/12/2026, antes del primer registro)

Plan 27/12, punto 2. Idea principal de Hoover: predecir lo más probable; cuotas solo como guía. Sin stake, no se publica hasta que pase.

## Lista (fija)
- Fuente: `picks_probables.csv` de la vuelta diaria (calibración M3s + tope por historial + coherencia de líneas).
- Fuera: córners (todos), copas, picks con cuota Betano < 1,25.
- Un pick por partido: el de mayor `p_pick`. Del día, los 10 de mayor `p_pick` (desempate: cuota más alta).
- Se registra con `registrar_lista_A.py <carpeta>` ANTES del primer partido del día; nunca se reescribe un día ya registrado.

## Medición
- Se liquida con el resultado real a 90'. Meta: 150 picks liquidados (unas 3 semanas).
- **Pasa** si el acierto real menos la probabilidad media prometida tiene IC 90 % (bootstrap por día, 2000) con el extremo superior ≥ 0
  y la diferencia puntual ≥ -3 pts. Si pasa, se propone a Hoover publicarla en el canal; si no, se informa qué grupos fallan.
- La cuota se anota solo como guía (cuota Betano y Pinnacle justa); no entra al criterio.
