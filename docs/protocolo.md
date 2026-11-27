# Protocolo experimental

Este documento resume cómo se ejecuta el estudio actual. La versión normativa de las hipótesis y sus criterios es [`preregistro.md`](preregistro.md); los parámetros exactos y las semillas están en [`../config/estudio.toml`](../config/estudio.toml). Si hubiera una diferencia, prevalecen el preregistro y la configuración fijada antes de la evaluación confirmatoria.

## Pregunta y alcance

El estudio evalúa si una estación simulada puede detectar defectos, controlar la tasa de falsas alarmas en condiciones conocidas y reconocer cambios de iluminación que invaliden esa calibración. El experimento se ejecuta en MuJoCo y genera tanto las piezas como las imágenes.

Los resultados caracterizan este banco simulado. No estiman el rendimiento de una cámara, una cinta o un actuador físicos.

## Diseño y separación de datos

La configuración fija cinco réplicas independientes. Cada réplica recibe un bloque de semillas propio; dentro del bloque, ajuste, calibración, prueba, referencia del monitor, calibración del monitor, defectos de tamaño controlado y turno ocupan tramos separados. La función `semilla_base` y las constantes de `datos.TRAMOS` son la implementación de ese reparto.

En cada réplica:

1. Se ajustan los detectores con 400 piezas buenas y 100 piezas por defecto conocido. La rebaba se reserva como defecto no visto para el detector supervisado.
2. Se calibran los umbrales con 500 piezas buenas distintas.
3. Se evalúan 500 piezas buenas y 125 por cada defecto, sin reutilizarlas para ajustar el modelo ni el umbral.
4. Se reserva un conjunto diferente para ajustar y calibrar el monitor de deriva.
5. Se generan ensayos adicionales para eficiencia por tamaño de muestra, curvas de probabilidad de detección y el turno en bucle cerrado.

Las cantidades, límites de tamaño, niveles de perturbación y semillas confirmatorias exactas están en `config/estudio.toml`. El modo `--rapido` reduce cantidades y usa las semillas de desarrollo; su salida debe llevar `reducido=true` y no se usa para probar hipótesis.

## Piezas, imágenes y comparaciones

Cada pieza es reproducible a partir de su semilla. La escena sortea posición, giro, iluminación, color, tolerancias, motas y defecto. Los defectos sintéticos son arañazo, mancha, taladro ausente y rebaba; arañazo, mancha y rebaba admiten un tamaño fijado para el análisis de POD.

Se renderiza una imagen base por pieza. Los cambios de iluminación, desenfoque y ruido se aplican después a esa misma imagen. De este modo, detectores y correcciones se comparan sobre las mismas piezas y la misma escena; la comparación es pareada y evita renderizar de nuevo cada condición.

Las condiciones incluyen la nominal y los niveles definidos para gradiente, foco, desenfoque y ruido. La prueba cubre las cuatro correcciones configuradas: global, plana, cuadrática y homomórfica. Los detectores estadístico y de diferencia se evalúan en todas las condiciones; el supervisado se reserva a la condición nominal con la corrección de referencia, tal como define el estudio.

## Decisión y calibración

La imagen se localiza y se alinea en una vista canónica. La corrección de iluminación divide esa vista por una estimación del nivel del material. Los detectores producen una puntuación de anomalía; un umbral conforme, calibrado solo con piezas buenas aparte, decide si se acepta o rechaza.

El monitor analiza el recorte sin corregir, porque necesita conservar la señal que la normalización podría eliminar. Si la imagen no se parece a las condiciones de referencia, el inspector puede retener la pieza para revisión. Una pieza que no se localiza se cuenta como rechazo en el análisis de estudio; en operación con monitor se puede retener para no aceptar una imagen ilegible.

La garantía marginal del umbral conforme depende de que las puntuaciones de calibración y las de una pieza nueva sean intercambiables. Un cambio de iluminación puede romper ese supuesto; esa situación se mide por separado y no se interpreta como cobertura conforme válida.

## Variables y análisis

Las cinco hipótesis y sus umbrales de apoyo se fijaron en [`preregistro.md`](preregistro.md). El análisis incluye:

- recall, falsas alarmas, precisión y resultados por tipo de defecto, con intervalos de Wilson al 95 %;
- comparación pareada de detectores con McNemar exacto y ajuste de Holm;
- cobertura observada del umbral conforme y comparación con la distribución Beta-Binomial teórica, además de remuestreos;
- falsas alarmas y retenciones del monitor de deriva, informadas por separado;
- recall y falsas alarmas al variar el número de piezas buenas de ajuste;
- curvas de probabilidad de detección (POD) frente al tamaño, con ajuste logístico sobre el logaritmo del tamaño e intervalos;
- resultados del turno en bucle cerrado, incluyendo piezas aceptadas, rechazadas, retenidas o perdidas;
- latencia de decisión, indicando el equipo y sin incluir el tiempo de render.

Un resultado que no alcance el criterio preregistrado se informa como no apoyado. No se cambian hipótesis ni umbrales después de ver los resultados confirmatorios.

## Historia y resultado confirmatorio

Las etapas exploratorias anteriores se conservan en [`evidencia/historico/`](evidencia/historico/). El ensayo reducido se conserva en [`evidencia/desarrollo/`](evidencia/desarrollo/) y no es confirmatorio.

El estudio confirmatorio terminó el 27/11/2026 a las 12:10. El artefacto [`evidencia/estudio.json`](evidencia/estudio.json) registra `reducido=false`, las cinco réplicas y 5.000 piezas de prueba. Según los criterios fijados antes de la ejecución, H1, H3, H4 y H5 están apoyadas; H2 no alcanza el mínimo. La corrección cuadrática reduce los falsos rechazos bajo foco en 25,04 puntos, por debajo de los 50 puntos requeridos. El monitor evita rechazos erróneos en esa condición, pero retiene todas las piezas buenas, por lo que no conserva la disponibilidad de producción. Estas conclusiones describen el simulador. Las figuras, la memoria y la discusión se guardan en [`evidencia/figuras/`](evidencia/figuras/), [`memoria.pdf`](memoria.pdf) y [`discusion.md`](discusion.md); el resumen estadístico detallado debe leerse junto al artefacto JSON.

## Limitaciones

- La pieza y sus defectos son geometrías sintéticas sobre un material liso; no incluyen textura, reflejos ni sombras realistas.
- Las perturbaciones de cámara se aplican digitalmente sobre la imagen renderizada, no se simulan como óptica o iluminación física.
- La alineación presupone una sola pieza rectangular y un fondo oscuro.
- El transporte se aproxima mediante una fuerza que arrastra la pieza sobre una cinta fija; no se modela una cinta móvil real.
- El estudio de turno procesa piezas de una en una y no mide cadencia de una línea con varias piezas.
- El monitor puede retener piezas correctas; esa pérdida de disponibilidad debe presentarse junto a la reducción de rechazos erróneos.
- No se ha validado el rendimiento en hardware físico. La geometría CAD actual es preliminar y no se ha fabricado.
