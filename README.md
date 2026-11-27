# Estación de inspección visual con rechazo automático

**English summary.** A simulated industrial inspection station aligns metal parts, detects surface defects, calibrates rejection thresholds, and can hold production when image conditions drift. The preregistered study compares detectors and illumination correction methods with repeated, reproducible trials. All current results are simulated; no physical camera, conveyor, or actuator has been evaluated.

Una placa de 60 × 40 × 8 mm avanza por una cinta simulada en MuJoCo. Una cámara cenital captura la pieza, el inspector evalúa la imagen y un empujador deriva las defectuosas. Proyecto basado en la ficha **G13** de la guía de proyectos para GitHub.

> **Estado:** el estudio confirmatorio preregistrado terminó el 27/11/2026 a las 12:10. Se completaron las cinco réplicas y 5.000 piezas de prueba; el resultado íntegro está en [`docs/evidencia/estudio.json`](docs/evidencia/estudio.json). H1, H3, H4 y H5 cumplen sus criterios; H2 no. Los resultados son de simulación y no validan una línea física.

## Pregunta y método

¿Puede la estación mantener una tasa acotada de falsos rechazos y detectar cuándo las condiciones de imagen han cambiado lo suficiente como para dejar de decidir?

El estudio compara tres detectores (`diferencia`, `estadistico` y `supervisado`), cuatro correcciones de iluminación (`global`, `plano`, `cuadratica` y `homomorfica`) y un monitor de deriva. La configuración preregistrada define cinco hipótesis, particiones por semillas, criterios de apoyo, intervalos de Wilson, comparaciones pareadas y análisis de probabilidad de detección.

- [Preregistro e hipótesis](docs/preregistro.md)
- [Protocolo y límites del simulador](docs/protocolo.md)
- [Arquitectura y flujo de decisión](docs/arquitectura.md)
- [Decisiones y desviaciones](docs/decisiones.md)
- [Discusión del confirmatorio](docs/discusion.md)
- [Memoria científica](docs/memoria.pdf)
- [Figuras confirmatorias](docs/evidencia/figuras/)
- [Cómo citar el proyecto](CITATION.cff)
- [Parámetros fijados](config/estudio.toml)
- [Evidencia histórica exploratoria](docs/evidencia/historico/)
- [Ensayo reducido de desarrollo](docs/evidencia/desarrollo/estudio-rapido-20261127.json)

El confirmatorio encontró una mejora de recall de 12,48 puntos para el detector estadístico frente al de diferencia (H1). La reducción de falsos rechazos con corrección cuadrática y foco fue de 25,04 puntos, por debajo de los 50 exigidos por H2, sin coste nominal medible en esta ejecución. El monitor evitó rechazos erróneos bajo foco, pero retuvo todas las piezas buenas de esa condición (H4): reduce el riesgo de decisión, a costa de parar la producción. H3 y H5 también cumplieron sus criterios. El ensayo reducido sigue archivado por separado y no se combina con el confirmatorio.

## Ejecutar

Requisitos: Python 3.11 y las dependencias fijadas en `requirements.txt`. Los comandos se ejecutan desde la raíz del repositorio en PowerShell.

```powershell
# Crea un entorno aislado.
python -m venv .venv

# Instala las dependencias fijadas.
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Ejecuta las pruebas de geometría, visión, calibración, detectores y bucle cerrado.
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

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

# Abre la simulación interactiva.
.\.venv\Scripts\python.exe -m inspeccion visor --detector estadistico --correccion plano --piezas 10
```

El comando `estudio` escribe `docs/evidencia/estudio.json`. Cada resultado incluye configuración y entorno. Las cifras de una ejecución `--rapido` quedan marcadas como desarrollo y nunca deben combinarse con las confirmatorias.

## CAD y simulación

El generador de FreeCAD crea la placa, la pala y el soporte de cámara a partir de las cotas de la simulación. El diseño actual es preliminar: todavía no incluye alojamientos para un actuador o una cámara concretos, y no se ha fabricado.

```powershell
# Localiza las bibliotecas de FreeCAD 1.1.
$freecad = 'C:/Program Files/FreeCAD 1.1/bin'
$env:PYTHONPATH = $freecad

# Regenera el archivo editable, el STEP y los STL.
& "$freecad/python.exe" cad/estacion_freecad.py
```

El render de presentación en Blender, con escena editable y vistas técnicas, queda pendiente. Las imágenes de MuJoCo sirven como evidencia de simulación; no representan una prueba física.

## Qué falta para cerrar G13

- Generar y revisar las tablas y figuras finales desde `estudio.json`, y ampliar la discusión con intervalos, variación entre réplicas y límites del monitor.
- Completar interfaz web local para visualizar cámara, decisiones, métricas, escenarios e historial.
- Preparar escena Blender de presentación a partir del CAD y conservar la trazabilidad con la geometría simulada.
- Ampliar el modelo de defectos y validar después con cámara, cinta y actuador físicos; hasta entonces el alcance es simulado.

## Licencia y reutilización

La licencia del repositorio está pendiente de elección explícita. Hasta que se añada un fichero `LICENSE`, no se concede aquí permiso adicional para redistribuir o modificar el código. La cita bibliográfica propuesta está en [`CITATION.cff`](CITATION.cff).
