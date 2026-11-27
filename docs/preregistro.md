# Preregistro del estudio

Escrito el 27/11/2026, **antes** de ejecutar el estudio sobre las semillas confirmatorias. Los parámetros numéricos están en [`config/estudio.toml`](../config/estudio.toml).

## Pregunta

> ¿Puede una estación de inspección visual mantener acotada la tasa de falsos rechazos y reconocer cuándo debe dejar de decidir cuando cambia la iluminación?

Una línea que rechaza piezas buenas cuando cambia una lámpara es peor que una que se detiene y avisa. La pregunta separa tres problemas: detectar, calibrar y saber cuándo la calibración ya no vale.

## Conocimiento previo

Dos etapas exploratorias anteriores (conservadas en `evidencia/historico/`) mostraron que:

- los detectores estadístico y supervisado superaban al de diferencia, sobre todo en rebabas;
- un gradiente de luz hacía rechazar más del 80 % de las piezas buenas sin corrección plana;
- un foco radial hacía rechazar el 100 % de las buenas, con y sin corrección plana.

Por tanto H1 es una **replicación**. H2 a H5 son nuevas, aunque H2 y H4 nacen de ese fallo ya visto. La perturbación de foco usada aquí tiene niveles de intensidad definidos ahora y distintos de los anteriores.

## Hipótesis

| Id | Hipótesis | Criterio de apoyo, fijado de antemano |
| --- | --- | --- |
| H1 | En condiciones nominales, el detector estadístico, ajustado solo con piezas buenas, recupera más defectos que el de diferencia | Diferencia de recall de al menos 5 puntos y McNemar exacto significativo tras la corrección de Holm |
| H2 | Una corrección de iluminación cuadrática reduce los falsos rechazos con foco frente a la plana sin dañar el caso nominal | Con el foco de nivel 0,8: reducción de al menos 50 puntos; en nominal: falsos rechazos +1 punto como máximo y recall −1 punto como máximo |
| H3 | El umbral conforme con α = 2 % acota los falsos rechazos cuando calibración y prueba son intercambiables | Media sobre repeticiones ≤ α + 0,2 puntos y distribución compatible con la Beta teórica |
| H4 | Un monitor de deriva con un 1 % de falsas alarmas evita que los cambios de luz se conviertan en rechazos erróneos | Con foco de nivel 0,8 y corrección plana: menos del 5 % de piezas buenas rechazadas, contando aparte las retenidas |
| H5 | El detector estadístico necesita pocas piezas buenas | Con 50 piezas, su recall queda a 2 puntos o menos del obtenido con 400 |

Análisis descriptivo sin hipótesis: curvas de probabilidad de detección (POD) en función del tamaño del defecto, con a50, a90 y a90/95.

## Diseño

- **Réplicas:** 5, cada una con piezas independientes de ajuste, calibración y prueba.
- **Unidad de análisis:** la pieza. Las comparaciones entre métodos son pareadas porque todos ven las mismas piezas.
- **Detector principal** para H2 a H4: `estadistico`.
- **Corrección de referencia:** `plano`, la que quedó al final de la etapa exploratoria.
- **Calibración:** umbral conforme por partición, solo con piezas buenas.
- **Exclusiones:** ninguna. Una pieza que no se localiza cuenta como rechazada.

## Semillas

| Bloque | Primera semilla | Uso |
| --- | ---: | --- |
| desarrollo | 90 000 000 | Programar y depurar. Sus cifras no se informan |
| confirmatorio, réplica r | 20 000 000 + 1 000 000 · r | Resultados del estudio |

## Estadística

- Proporciones con intervalo de Wilson al 95 % sobre las piezas agrupadas, más el rango entre réplicas.
- Comparaciones pareadas con McNemar exacto y corrección de Holm dentro de cada hipótesis.
- POD con regresión logística sobre el logaritmo del tamaño; cota por el método delta.
- Un resultado que no cumpla el criterio se informa como **no apoyado**. No se cambian los criterios después.

## Desviaciones

Cualquier cambio posterior a este documento se anota en [`decisiones.md`](decisiones.md), con la fecha y el motivo.

## Qué no puede concluir este estudio

Todo ocurre en un simulador con defectos geométricos sobre un material liso. Los resultados comparan métodos bajo condiciones controladas; no estiman el rendimiento de una cámara real.
