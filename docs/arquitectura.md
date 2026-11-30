# Arquitectura de G13

G13 separa el banco de simulación, el procesamiento de imagen, el criterio de inspección, la operación mecánica y el análisis experimental. La simulación y el estudio comparten las mismas piezas y decisiones; el material visual de presentación es una capa aparte.

## Vista general

```mermaid
flowchart LR
    C[config/estudio.toml] --> CLI[inspeccion.__main__]
    CLI --> ST[estudios.ejecutar]
    ST --> DATA[datos: semillas y lotes]
    DATA --> SC[escena: MuJoCo]
    SC --> IMG[imagen RGB reproducible]
    IMG --> PERT[perturbar: iluminación, desenfoque y ruido]
    PERT --> V[vision: localizar, recortar y normalizar]
    V --> DET[detectores: puntuaciones]
    DET --> CAL[calibracion: umbral conforme]
    V --> DR[deriva: monitor de condiciones]
    CAL --> INS[inspector: aceptar / rechazar / revisar]
    DR --> INS
    INS --> EST[estacion: cinta y empujador]
    ST --> ANA[estadistica: hipótesis e intervalos]
    EST --> ANA
    ANA --> JSON[estudio.json]
    JSON --> FIG[figuras]
    JSON --> WEB[interfaz web local]
```

## Capas y responsabilidades

| Capa | Módulos | Responsabilidad |
| --- | --- | --- |
| Configuración y comandos | `config.py`, `__main__.py` | Cargar valores fijados, distinguir ejecución rápida de confirmatoria y despachar comandos. |
| Geometría y escena | `cotas.py`, `escena.py` | Compartir dimensiones, crear MuJoCo, sortear piezas, defectos, luces y capturas reproducibles. |
| Datos | `datos.py` | Separar por semillas los conjuntos de ajuste, calibración, prueba, deriva, tamaño de defecto y turno. |
| Visión e iluminación | `vision.py`, `iluminacion.py` | Localizar y alinear la pieza, construir vistas canónicas, generar perturbaciones y estimar el campo de luz. |
| Detección | `detectores.py` | Puntuar anomalías con diferencia, modelo estadístico por píxel y bosque supervisado. |
| Calibración y deriva | `calibracion.py`, `deriva.py` | Fijar umbrales conformes con piezas buenas separadas y detectar cambios en las condiciones de imagen. |
| Decisión y acción | `inspector.py`, `estacion.py` | Combinar corrección, detector, umbral y monitor; aceptar, rechazar o retener; ejecutar el bucle mecánico simulado. |
| Estudio y análisis | `estudios.py`, `estadistica.py` | Recoger resultados pareados, evaluar las hipótesis, intervalos, pruebas, eficiencia y curvas POD. |
| Presentación de evidencia | `figuras.py`, `media.py` | Generar figuras analíticas, mapas y vídeo a partir de los datos o la simulación. |
| Interfaz web | `web.servidor`, `web.simulador`, `web/static/` | Exponer operación local, controles, imagen, estado e historial mediante el comando `python -m inspeccion web`. |
| Registro | `historial.py` | Guardar cada ejecución y sus fallos en `salidas/historial/`, de forma atómica. |
| Intercambio de diseño | `exportar.py` | Escribir cotas, cámaras, luces y trayectorias en `diseno/datos/`. |
| Coste de cómputo | `rendimiento.py` | Medir ajuste, latencia y memoria en el equipo que lo ejecuta. |
| Datos para otro equipo | `entrenamiento.py` | Exportar recortes etiquetados con semillas de desarrollo y sus huellas. |

## Flujo de una pieza

1. `datos` asigna la pieza a un conjunto y una semilla. `escena` sortea sus propiedades y obtiene una imagen RGB.
2. Para las condiciones perturbadas, `iluminacion.perturbar` modifica esa misma imagen. El render base no cambia, por lo que las comparaciones son pareadas.
3. `vision` localiza la pieza, crea un recorte alineado y lo normaliza con la corrección seleccionada.
4. El monitor puntúa el recorte sin normalizar. Si detecta deriva, el inspector retiene la pieza para revisión.
5. Si las condiciones son utilizables, el detector puntúa la vista canónica y compara la puntuación con el umbral calibrado. La orden pasa a la estación simulada.
6. `estudios` guarda las decisiones y `estadistica` calcula los resultados del protocolo; `figuras` presenta esos resultados sin volver a ejecutar la simulación.

Una imagen ilegible no se convierte en una aceptación. Según esté activo el monitor, la decisión es retener para revisión o rechazar.

## Fuentes de verdad y artefactos

- `config/estudio.toml` fija tamaños, semillas, correcciones y perturbaciones; `docs/preregistro.md` fija pregunta, hipótesis y criterios.
- `datos.TRAMOS` define los rangos de semillas; `escena.Pieza` y `cotas.py` fijan los parámetros geométricos usados por la simulación.
- `docs/evidencia/estudio.json` será la salida confirmatoria; un archivo con `reducido=true` pertenece al desarrollo y no se combina con ella.
- La escena MuJoCo genera la geometría que usa el experimento. El CAD de FreeCAD es preliminar; el acabado técnico y visual en Blender se completa en una pasada de diseño posterior, descrita en `diseno/ENCARGO.md`.
- Las imágenes de MuJoCo prueban el comportamiento simulado. Un render de Blender ilustra diseño y presentación; no constituye una prueba de funcionamiento.

## Separación entre función y diseño visual

La cartera se desarrollará en dos pasadas. En la primera se cierra la función, el protocolo, el código, los resultados y la interfaz mínima necesaria. Se conserva solo la geometría CAD imprescindible para que la simulación y las medidas sean correctas. Los métodos visuales que forman parte de la pregunta científica —por ejemplo, percepción o reconstrucción 3D— sí se implementan en esa primera pasada.

Una vez funcionales los proyectos, se realiza la pasada de diseño con un modelo de IA más capaz para detallar CAD, preparar escenas Blender, renders técnicos y presentación de interfaces. Cada mejora se guarda como una versión adicional. La geometría visual no sustituye la geometría de colisión ni cambia masas, inercias o resultados; cualquier cambio mecánico requiere repetir las verificaciones funcionales antes de adoptarlo.
