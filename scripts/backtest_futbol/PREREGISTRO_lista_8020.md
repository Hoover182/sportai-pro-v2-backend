# Pre-registro: "lista 80-20" (80 % Pinnacle + 20 % modelo) como sistema aparte (21/12/2026)

Hoover (21/12): "que solo sea un sistema aparte, una prueba" y que en cada analisis se le diga la lista 80-20 o la nuestra.
No reemplaza ni cambia el sistema actual ("nuestra lista" = barrido con F1-F10). Escrito antes de ver datos nuevos.

## Regla de la lista 80-20
- p_mix = 0,8 x Pinnacle sin margen (misma linea, o derivada de su 1X2 + goles) + 0,2 x modelo (MOD, sin correccion).
- Solo filas con Pinnacle y modelo. Mercados que Pinnacle no cotiza (remates, tiros al arco, jugadores): la lista 80-20
  no saca picks.
- Filtros: cuota 1,50-3,00 (F1), sin copa ni partido decisivo (F2), mercado usable (F3), historial no en ALERTA (F7),
  estilo no contradice fuerte (F8), p_mix >= 0,55 y valor p_mix x cuota >= 1,00. (F4-F6, F9, F10 son de nuestra lista.)
## Registro y medidas
- Desde el analisis del 22/12, partidos no empezados: cada pick de cualquiera de las dos listas va a
  analisis_probabilidades/prueba_8020.csv con la lista a la que pertenece (puede estar en las dos).
- Por lista y por mercado: n, acierto, ganancia a stake 1, CLV contra el cierre sin margen de Pinnacle (cierres y
  cierres/extra) donde exista.
## Lectura
- Fin de semana (28/12): solo informe descriptivo, con el numero de picks; sin concluir.
- Comparacion formal una sola vez cuando cada lista tenga >= 60 picks con resultado, o el 28/02/2027: diferencia de CLV
  medio con IC90 bootstrap (2.000, semilla 2026). La lista con mejor CLV (IC90 de la diferencia sin cruzar 0) es la mejor;
  si cruza 0, empate. Cual usar lo decide Hoover.
