# Historial de cambios

Los cambios del proyecto se registran aquí por versión. Las fechas de los resultados experimentales se conservan también en los artefactos y documentos de estudio.

## [Sin publicar] — versión de desarrollo 0.3.0

### Añadido

- Arquitectura modular para simulación, visión, detección, calibración, deriva, operación, análisis estadístico e interfaz web local.
- Estudio preregistrado de cinco réplicas, con particiones por semillas y resultados confirmatorios archivados.
- Interfaz web local y comandos para ejecutar el estudio, generar figuras, producir una memoria, operar la estación simulada y abrir el visor.
- Documentación de arquitectura, protocolo, decisiones, discusión y límites del modelo simulado.
- Guía de operación y casos de uso por perfil, con recorridos para la interfaz, la evidencia experimental y la estación.
- Vídeo guía subtitulado de casos de uso y scripts para regenerar una demostración MuJoCo y el montaje explicativo sin sobrescribir la evidencia confirmatoria.
- Historial en disco de ejecuciones y fallos, visible en la interfaz.
- Órdenes `exportar` (datos para CAD y Blender) y `rendimiento` (coste de cómputo).
- Encargo de diseño autocontenido en `diseno/` y capturas de la interfaz.
- Licencia MIT.
- Orden `datos-entrenamiento` y `entrenamiento/PENDIENTE.md` para el detector profundo que se entrenará en otro equipo.

### Cambiado

- El vídeo de la estación se graba a 1920 × 1080; las imágenes de inspección no cambian.
- Pestañas navegables con teclado y enlazables por dirección; deslizadores con nombre accesible.
- La preparación de la interfaz informa de su avance y puede interrumpirse al cerrar.

### Corregido

- Dos ejecuciones iniciadas en el mismo instante del reloj ya no escriben en el mismo fichero de historial.
- Enlace roto, subtítulos adelantados, un rótulo equivocado en el vídeo guía y el guion de vídeo que no arrancaba.

### Resultados

- El estudio confirmó H1, H3, H4 y H5 según sus criterios preregistrados; H2 no alcanzó el efecto mínimo establecido.
- Las cifras corresponden al simulador. No se ha validado una cámara, cinta o actuador físicos.

### Pendiente

- CAD de fabricación y escena Blender de presentación en la pasada visual posterior.
