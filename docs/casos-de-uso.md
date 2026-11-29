# Casos de uso de G13

G13 es una estación **experimental y simulada** para aprender, comparar y auditar decisiones de inspección visual. Sirve para estudiar qué ocurre cuando una pieza es buena o defectuosa, cuando cambia la iluminación y cuando el sistema deja de tener evidencia suficiente para decidir. No es un producto certificado ni debe conectarse a una línea física.

## Recorrido audiovisual

- [Vídeo guía: casos de uso de G13](uso/videos/guia-casos-g13.mp4) · recorrido subtitulado por la estación, la comparación de detectores, la iluminación, la calibración y la deriva.
- [Subtítulos y transcripción](uso/videos/guia-casos-g13.es.srt).
- [Vídeo de la estación simulada](evidencia/estacion.mp4) · secuencia de una pieza buena y cuatro defectos.
- [Mosaico de detecciones](evidencia/detecciones.png) · cámara, vista alineada y mapa de anomalía.

El vídeo guía combina el vídeo de la simulación y las figuras confirmatorias archivadas. No contiene locución; los subtítulos incluyen el guion completo. Para interpretar tamaños de efecto e intervalos, prevalecen el JSON y la discusión científica, no los rótulos del vídeo.

## Para quién y para qué

| Perfil | Pregunta práctica | Caso de uso | Resultado que debe revisar |
| --- | --- | --- | --- |
| Ingeniería de visión | ¿Qué detector separa mejor estas piezas sintéticas? | Comparar diferencia, estadístico y bosque supervisado sobre particiones reservadas. | Recall, falsos rechazos e intervalos por clase; la rebaba es un defecto no visto durante el ajuste supervisado. |
| Ingeniería de proceso | ¿Cuánto afecta el cambio de luz o foco? | Comparar correcciones global, plana, cuadrática y homomórfica bajo perturbaciones pareadas. | Figura de iluminación y errores por condición; H2 no alcanzó el efecto mínimo preregistrado. |
| Calidad y validación | ¿Cómo fijar el umbral sin ajustarlo mirando el test? | Calibrar en piezas buenas reservadas y evaluar después en una partición distinta. | Cobertura observada, intervalo de Wilson y umbral conforme; el control nominal depende de que se mantengan las condiciones de calibración. |
| Integración de sistemas | ¿Qué debería hacer una línea cuando la imagen sale de distribución? | Activar el monitor de deriva y revisar la orden `retener y revisar`. | Tasa de rechazos erróneos y porcentaje retenido. Bajo foco el monitor retuvo todas las buenas en el estudio; protege frente a decisiones inciertas a costa de disponibilidad. |
| Formación y demostración | ¿Cómo se transforma una imagen en una acción mecánica? | Ejecutar una pieza cada vez y observar cámara, vista corregida, puntuación, decisión y destino. | [Vídeo](evidencia/estacion.mp4), [mosaico](evidencia/detecciones.png) y panel En directo de la interfaz web. |
| Investigación reproducible | ¿Se sostienen las comparaciones con réplicas y semillas nuevas? | Consultar el estudio confirmatorio ya ejecutado y sus resultados archivados. | [Preregistro](preregistro.md), [protocolo](protocolo.md), [datos](evidencia/estudio.json), [discusión](discusion.md) y [memoria](memoria.pdf). |

## Flujos recomendados

### 1. Demostración de una inspección

1. Arrancar la [interfaz local](guia-de-uso.md#interfaz-web).
2. En **En directo**, seleccionar una clase conocida o dejar la selección aleatoria.
3. Pulsar **Una pieza** para inspeccionar paso a paso.
4. Leer la decisión y su motivo; comparar cámara, vista corregida y mapa de anomalía.
5. Comprobar si el destino mecánico coincide con la orden: aceptadas, rechazadas o retenida.

Este flujo sirve para entender el sistema y revisar escenarios. No estima por sí solo el rendimiento: para eso se usan las particiones y métricas del estudio.

### 2. Investigar una perturbación de iluminación

1. Pausar la línea antes de cambiar el escenario.
2. Elegir gradiente, foco, desenfoque o ruido y una intensidad.
3. Procesar piezas con y sin monitor; registrar qué orden entrega el sistema y si la pieza termina aceptada, rechazada o retenida.
4. Abrir **Historial** y filtrar errores y retenciones; las ejecuciones anteriores quedan en la misma pestaña.
5. Contrastar lo observado con las comparaciones pareadas de [la discusión](discusion.md).

La perturbación es digital y controlada. No reproduce una óptica, reflejo, sombra, textura o sensor físico.

### 3. Revisar el confirmatorio

Consultar el artefacto existente y las figuras antes de plantear otra ejecución. El comando `python -m inspeccion estudio` inicia un nuevo confirmatorio y escribe sobre el resultado predeterminado; no es necesario para abrir la aplicación ni para leer los resultados archivados. El procedimiento de regeneración está descrito en la [guía de uso](guia-de-uso.md#regenerar-resultados-y-figuras).

El confirmatorio concluyó con cinco réplicas y 5.000 piezas de prueba. H1, H3, H4 y H5 cumplen los criterios preregistrados; H2 no alcanza el efecto mínimo. H4 no se presenta como utilidad operacional demostrada: bajo foco, el monitor retuvo el 100 % de las buenas.

## Lo que G13 todavía no representa

- No valida una cámara, cinta, empujador ni PLC reales.
- No estima rendimiento en otras geometrías, materiales o plantas.
- No cubre defectos industriales variados ni cambios de proceso no simulados.
- No sustituye validación metrológica, análisis de riesgos o aprobación de calidad.
- El detector de diferencia obtuvo recall 0,51 para rebaba; los otros dos alcanzaron 1,00 en este banco simulado. La rebaba no aparece en el ajuste supervisado. Estos resultados no demuestran transferencia a piezas o defectos reales.

## Material relacionado

- [Guía de uso de la interfaz y los comandos](guia-de-uso.md).
- [Protocolo del experimento](protocolo.md) y [preregistro](preregistro.md).
- [Ficha del modelo](ficha-modelos.md) y [ficha de datos](ficha-datos.md).
- [Arquitectura](arquitectura.md), [discusión](discusion.md) y [memoria científica](memoria.pdf).
