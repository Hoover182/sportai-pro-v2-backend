# Pre-registro: cruce de estilos (local en su perfil de local vs visitante en su perfil de visitante)

Fecha: 20/12/2026. Pedido de Hoover: "cuando dos equipos se enfrenten tambien es el analisis de como esos dos juegan, uno de local y otro de visitante".
Escrito y commiteado ANTES de correr nada.

## Que ya esta (no se toca)
Por equipo, x = (proporcion de pases media de los ultimos 10 partidos en la condicion de hoy, minimo 5 - 0,5) * 10.
xo = x del propio equipo en su condicion; xr = x del rival en su condicion.
- remates por equipo: -0,0511*xr + 0,0207*xo
- goles por equipo:   -0,1185*xr
- corners por equipo: -0,1148*xr
Estos terminos son aditivos: cada estilo cuenta por separado.

## Variable de cruce
K = xo * xr (interaccion). Mide el choque: positivo si los dos quieren la pelota (o los dos la ceden), negativo si uno domina y el otro cede.
Es lo unico que la parte aditiva no captura.

## Pruebas (una por mercado, sobre la base de arriba)
- C1 remates por equipo, lineas 9,5-13,5 (pred_loc)
- C2 goles por equipo, lineas 0,5-2,5 (pred_ga, Poisson sobre mu)
- C3 corners por equipo, lineas 2,5-6,5 (pred_co)
Base de cada prueba = los terminos que ya entraron; se estima un solo parametro theta para K.

## Reglas (iguales a estilo_v2, salvo el signo)
- Ajuste en jul-dic 2025 (archivos *_2025h2*), evaluacion en 2026 (archivos *_2026*), mismos filtros y datos (pases del futbol_partidos.csv del analista).
- Signo libre (no hay hipotesis de direccion); se cierra sin evaluar si |theta| < 0,005.
- Entra solo si mejora de Brier media por partido > 0 y el extremo bajo del IC90 (bootstrap 2.000, semilla 20261220) > 0, con >= 1.000 partidos de evaluacion; con menos, "sin decidir".
- Tres pruebas: se reportan las tres, sin correccion; lo que no pase queda cerrado hasta nuevo pre-registro.
- Lo que entre va al analisis del dia en la rama; nada a la app sin el si de Hoover.
