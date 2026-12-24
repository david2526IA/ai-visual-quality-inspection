# Estación de inspección visual con rechazo automático

**English summary.** A simulated industrial inspection station aligns metal parts, detects surface defects, calibrates rejection thresholds, and can hold production when image conditions drift. The preregistered study compares detectors and illumination correction methods with repeated, reproducible trials. All current results are simulated; no physical camera, conveyor, or actuator has been evaluated.

Una placa de 60 × 40 × 8 mm avanza por una cinta simulada en MuJoCo. Una cámara cenital captura la pieza, el inspector evalúa la imagen y un empujador deriva las defectuosas. Proyecto basado en la ficha **G13** de la guía de proyectos para GitHub.

> **Estado:** el estudio confirmatorio preregistrado terminó el 27/11/2026 a las 12:10. Se completaron las cinco réplicas y 5.000 piezas de prueba; el resultado íntegro está en [`docs/evidencia/estudio.json`](docs/evidencia/estudio.json). H1, H3, H4 y H5 cumplen sus criterios; H2 no. Los resultados son de simulación y no validan una línea física.
>
> **Sobre el preregistro:** es un documento de este repositorio, escrito antes de lanzar el confirmatorio. No está depositado en un registro externo y el historial de git empieza después, así que ese orden no puede verificarse desde fuera. Las desviaciones y los cambios posteriores están en [`docs/decisiones.md`](docs/decisiones.md).

## Pregunta y método

¿Puede la estación mantener una tasa acotada de falsos rechazos y detectar cuándo las condiciones de imagen han cambiado lo suficiente como para dejar de decidir?

El estudio compara tres detectores (`diferencia`, `estadistico` y `supervisado`), cuatro correcciones de iluminación (`global`, `plano`, `cuadratica` y `homomorfica`) y un monitor de deriva. La configuración preregistrada define cinco hipótesis, particiones por semillas, criterios de apoyo, intervalos de Wilson, comparaciones pareadas y análisis de probabilidad de detección.

- [Preregistro e hipótesis](docs/preregistro.md)
- [Protocolo y límites del simulador](docs/protocolo.md)
- [Arquitectura y flujo de decisión](docs/arquitectura.md)
- [Decisiones y desviaciones](docs/decisiones.md)
- [Ficha de modelos](docs/ficha-modelos.md)
- [Ficha de datos](docs/ficha-datos.md)
- [Casos de uso](docs/casos-de-uso.md)
- [Encargo de diseño: CAD y Blender](diseno/ENCARGO.md)
- [Entrenamiento pendiente: detector profundo](entrenamiento/PENDIENTE.md)
- [Guía de uso de la interfaz y los comandos](docs/guia-de-uso.md)
- [Vídeo guía subtitulado](docs/uso/videos/guia-casos-g13.mp4) · [transcripción SRT](docs/uso/videos/guia-casos-g13.es.srt)
- [Discusión del confirmatorio](docs/discusion.md)
- [Memoria científica](docs/memoria.pdf)
- [Figuras confirmatorias](docs/evidencia/figuras/)
- [Cómo citar el proyecto](CITATION.cff)
- [Historial de cambios](CHANGELOG.md)
- [Parámetros fijados](config/estudio.toml)
- [Evidencia histórica exploratoria](docs/evidencia/historico/)
- [Ensayo reducido de desarrollo](docs/evidencia/desarrollo/estudio-rapido-20261127.json)

El confirmatorio encontró una mejora de recall de 12,48 puntos para el detector estadístico frente al de diferencia (H1). La reducción de falsos rechazos con corrección cuadrática y foco fue de 25,04 puntos, por debajo de los 50 exigidos por H2, sin coste nominal medible en esta ejecución. El monitor evitó rechazos erróneos bajo foco, pero retuvo todas las piezas buenas de esa condición (H4): reduce el riesgo de decisión, a costa de parar la producción. H3 y H5 también cumplieron sus criterios. El ensayo reducido sigue archivado por separado y no se combina con el confirmatorio.

## Interfaz

![Vista en directo: simulación, indicadores, controles y explicación de la última decisión](docs/capturas/interfaz-directo.png)

![Pestaña de estudio: hipótesis preregistradas y resultados por condición](docs/capturas/interfaz-estudio.png)

Capturas de la aplicación en ejecución sobre la simulación. La pestaña **Historial** muestra las piezas de la sesión y las ejecuciones guardadas en `salidas/historial/`, con la semilla de cada fallo para reproducirlo.

## Casos de uso y demostración

G13 sirve, entre otras cosas, para entender el rechazo automático en la estación simulada, comparar detectores, estudiar perturbaciones de iluminación, revisar la calibración del umbral y observar cuándo el monitor retiene una pieza por deriva. Los procedimientos paso a paso y sus límites están en [Casos de uso](docs/casos-de-uso.md) y la [Guía de uso](docs/guia-de-uso.md).

[![Vista de las detecciones simuladas; abre el vídeo guía subtitulado de 68 segundos](docs/evidencia/detecciones.png)](docs/uso/videos/guia-casos-g13.mp4)

El [vídeo guía de casos de uso](docs/uso/videos/guia-casos-g13.mp4) combina la simulación MuJoCo con las figuras confirmatorias y lleva subtítulos en español; no tiene locución. También está disponible la [transcripción SRT](docs/uso/videos/guia-casos-g13.es.srt) y un [vídeo corto de la estación regenerado con el código actual](docs/uso/videos/estacion.mp4).

## Ejecutar

Requisitos: Python 3.11 y las dependencias fijadas en `requirements.txt`. Los comandos se ejecutan desde la raíz del repositorio en PowerShell.

```powershell
# Crea un entorno aislado.
python -m venv .venv

# Instala las dependencias fijadas.
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Instala las herramientas de desarrollo (incluye las dependencias de ejecución).
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# Ejecuta las pruebas de geometría, visión, calibración, detectores y bucle cerrado.
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# Revisa errores estáticos y formato, igual que el flujo de integración continua.
.\.venv\Scripts\python.exe -m ruff check inspeccion tests
.\.venv\Scripts\python.exe -m ruff format --check inspeccion tests

# Ejecuta el modo rápido con semillas de desarrollo; sus cifras no se informan.
.\.venv\Scripts\python.exe -m inspeccion estudio --rapido

# Ejecuta el estudio confirmatorio preregistrado de cinco réplicas.
.\.venv\Scripts\python.exe -m inspeccion estudio

# Regenera las figuras analíticas a partir del resultado confirmatorio archivado.
.\.venv\Scripts\python.exe -m inspeccion figuras --datos docs/evidencia/estudio.json

# Arranca la interfaz web local en http://127.0.0.1:8013.
.\.venv\Scripts\python.exe -m inspeccion web

# Procesa un turno simulado con un detector y una corrección elegidos.
.\.venv\Scripts\python.exe -m inspeccion estacion --detector estadistico --correccion plano --piezas 20

# Genera vídeo y mapa de anomalías; requiere FFmpeg.
.\.venv\Scripts\python.exe -m inspeccion grabar --detector estadistico --correccion plano

# Escribe geometría y trayectorias para el diseño en diseno/datos/.
.\.venv\Scripts\python.exe -m inspeccion exportar

# Mide tiempos de ajuste, latencia y memoria en este equipo.
.\.venv\Scripts\python.exe -m inspeccion rendimiento

# Exporta recortes etiquetados (semillas de desarrollo) para entrenar en otro equipo.
.\.venv\Scripts\python.exe -m inspeccion datos-entrenamiento --reducido

# Abre la simulación interactiva.
.\.venv\Scripts\python.exe -m inspeccion visor --detector estadistico --correccion plano --piezas 10
```

El comando `estudio` escribe `docs/evidencia/estudio.json`. Cada resultado incluye configuración y entorno. Las cifras de una ejecución `--rapido` quedan marcadas como desarrollo y nunca deben combinarse con las confirmatorias.

Al iniciar la interfaz se preparan los detectores y el monitor con los tamaños completos del proyecto; en el portátil comprobado esto tarda aproximadamente 49–53 segundos. La página informa del avance durante esa preparación.

## CAD y simulación

El generador de FreeCAD crea la placa, la pala y el soporte de cámara a partir de las cotas de la simulación. El diseño actual es preliminar: todavía no incluye alojamientos para un actuador o una cámara concretos, y no se ha fabricado.

```powershell
# Localiza las bibliotecas de FreeCAD 1.1.
$freecad = 'C:/Program Files/FreeCAD 1.1/bin'
$env:PYTHONPATH = $freecad

# Regenera el archivo editable, el STEP y los STL.
& "$freecad/python.exe" cad/estacion_freecad.py
```

El CAD detallado y el render de presentación en Blender quedan pendientes y están descritos en [`diseno/ENCARGO.md`](diseno/ENCARGO.md), que incluye la geometría y las trayectorias exportadas. Las imágenes de MuJoCo sirven como evidencia de simulación; no representan una prueba física.

## Qué falta

- CAD detallado y material de Blender, según [`diseno/ENCARGO.md`](diseno/ENCARGO.md).

## Extensiones posteriores

- Comparar con un detector profundo (PaDiM o PatchCore) en una RTX 4090, con preregistro propio: ver [lo preparado y lo que falta](entrenamiento/PENDIENTE.md).
- Ampliar los defectos y validar con cámara, cinta y actuador físicos son extensiones futuras; el alcance actual se limita al simulador.

## Licencia y reutilización

Código, documentación y material generado se publican con licencia [MIT](LICENSE). Las dependencias conservan sus propias licencias. La cita bibliográfica propuesta está en [`CITATION.cff`](CITATION.cff).

El repositorio se desarrolla desde el checkout porque el CLI guarda resultados y figuras junto al código. `pyproject.toml` centraliza la configuración de Ruff; la CI instala desde `requirements-dev.txt` y verifica el código sin GPU.

**Autor** [David (@david2526IA)](https://github.com/david2526IA)
