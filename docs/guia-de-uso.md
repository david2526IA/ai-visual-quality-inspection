# Guía de uso

Esta guía acompaña el [vídeo de casos de uso](uso/videos/guia-casos-g13.mp4) y está pensada para ingeniería, calidad, integración y formación. Todo el flujo opera sobre una estación MuJoCo simulada.

## Preparación

Requisitos: Python 3.11 y las dependencias fijadas en `requirements-dev.txt`. Desde la raíz del repositorio, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

En Linux:

```bash
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

Las instrucciones completas de dependencias, pruebas, CAD y comandos están en el [README](../README.md).

## Interfaz web

### Arranque

```powershell
.\.venv\Scripts\python.exe -m inspeccion web
```

Abre `http://127.0.0.1:8013`. El primer arranque prepara los detectores, umbrales y monitor usando los tamaños completos; en el portátil medido tarda unos 49–53 segundos. Espera a que el estado indique **Lista**. El avance se muestra en la página. Para cerrar, vuelve a la terminal y pulsa `Ctrl+C`.

### Flujo de demostración controlada

1. En **En directo**, pulsa **Pausar** si la línea ya está ejecutándose.
2. Elige un detector y una corrección de iluminación. Activa o desactiva el monitor según el escenario que quieras explicar.
3. En **Pieza que entra**, selecciona **Siempre buena**, **Arañazo**, **Mancha**, **Taladro ausente** o **Rebaba**. Para el ejemplo aleatorio, deja **Al azar**.
4. Para el ejemplo de deriva, elige una perturbación como **Foco radial** y sube su intensidad. Los controles indican que el cambio se aplica a la pieza siguiente.
5. Pulsa **Una pieza** para avanzar paso a paso. Repite con piezas buenas y defectuosas.
6. Lee la orden y el motivo. Compara la imagen de **Cámara**, la **Vista corregida** y el **Mapa de anomalía**. Revisa puntuación/umbral, deriva/umbral, latencia y destino mecánico.
7. Abre **Historial** y activa **Mostrar solo errores y retenidas** para aislar falsos rechazos, escapes y piezas en revisión.
8. Usa **Reiniciar** para limpiar el turno antes de grabar otra demostración.

### Qué significan las órdenes

| Orden | Significado en la simulación | Acción mecánica simulada |
| --- | --- | --- |
| **Aceptar** | La puntuación no supera el umbral calibrado y no hay deriva que obligue a abstenerse. | La pieza sigue a la bandeja de aceptadas. |
| **Rechazar** | La puntuación supera el umbral, o la imagen no se pudo interpretar y no hay monitor. | El empujador la dirige a rechazo. |
| **Retener y revisar** | El monitor detecta condiciones fuera de su calibración o el monitor activo no permite decidir ante una imagen ilegible. | La pieza queda retenida y la línea simulada se detiene. |

El umbral se calibró con piezas buenas reservadas para apuntar a un 2 % de falsos rechazos. No es una garantía bajo cualquier cambio de cámara, iluminación, geometría o material. El monitor es conservador: en el estudio retuvo todas las piezas buenas bajo foco; esa protección implica pérdida de disponibilidad.

### Pestañas de la aplicación

- **En directo:** escena, controles, indicadores de turno, última decisión y explicación visual.
- **Estudio:** hipótesis preregistradas, resultados archivados, tablas por condición y figuras. Es una lectura del resultado guardado; no inicia por sí sola otro experimento.
- **Historial:** decisiones de la sesión actual, con filtro de errores y retenciones, y las 20 ejecuciones guardadas más recientes con sus fallos y semillas.
- **Acerca de:** flujo interno y límites de validez.

## Consultar el experimento sin volver a ejecutarlo

Empieza por estos artefactos versionados:

1. [Preregistro](preregistro.md): hipótesis y criterios definidos antes del confirmatorio.
2. [Protocolo](protocolo.md): escena, particiones, comparadores y métricas.
3. [Resultado JSON](evidencia/estudio.json): datos agregados, configuración y entorno.
4. [Discusión](discusion.md): lectura de los efectos, intervalos y limitaciones.
5. [Figuras](evidencia/figuras/) y [memoria PDF](memoria.pdf): material visual y resumen técnico.

El confirmatorio terminó con cinco réplicas y 5.000 piezas de prueba. H1, H3, H4 y H5 cumplieron sus criterios; H2 no alcanzó el efecto mínimo establecido. No mezcles el ensayo reducido de `docs/evidencia/desarrollo/` con el confirmatorio.

## Comandos de operación local

Desde la raíz del checkout:

```powershell
# Procesa 20 piezas y guarda un resumen del turno en salidas/.
.\.venv\Scripts\python.exe -m inspeccion estacion --detector estadistico --correccion plano --piezas 20

# Genera el vídeo técnico y el mosaico de cámara/vista/mapa.
# El comando regenerará docs/evidencia/estacion.mp4 y detecciones.png.
.\.venv\Scripts\python.exe -m inspeccion grabar --detector estadistico --correccion plano

# Exporta cotas y trayectorias para el diseño, y mide el coste de cómputo.
.\.venv\Scripts\python.exe -m inspeccion exportar
.\.venv\Scripts\python.exe -m inspeccion rendimiento

# Abre una ventana interactiva de MuJoCo.
.\.venv\Scripts\python.exe -m inspeccion visor --detector estadistico --correccion plano --piezas 10
```

`grabar` requiere FFmpeg en `PATH`. Escribe en `docs/evidencia/` tres ficheros: `estacion.mp4` (1920 × 1080), `estacion-rechazo.png` y `detecciones.png`; guarda una copia del material anterior antes de regenerarlo si necesitas conservar una versión concreta.

Para generar las versiones demostrativas de esta guía sin sobrescribir la evidencia confirmatoria, usa los scripts de `docs/uso/`:

```powershell
# Prepara el detector con el banco completo y graba en docs/uso/videos/estacion.mp4.
.\.venv\Scripts\python.exe docs/uso/generar_video_estacion.py

# Combina ese vídeo con las figuras confirmatorias y subtítulos en español.
.\.venv\Scripts\python.exe docs/uso/generar_video.py
```

La preparación captura 2.200 imágenes para conservar el tamaño del modelo y los umbrales de la estación. El vídeo guía dura unos 68 segundos, está en 1920 × 1080 y 30 fps, lleva subtítulos quemados y se distribuye también con el fichero SRT; no incluye locución. El segundo script requiere FFmpeg con los filtros de subtítulos `libass` y usa figuras archivadas, sin volver a ejecutar el estudio.

## Regenerar resultados y figuras

Las figuras y la memoria se regeneran a partir del JSON archivado:

```powershell
.\.venv\Scripts\python.exe -m inspeccion figuras --datos docs/evidencia/estudio.json
.\.venv\Scripts\python.exe -m inspeccion memoria --datos docs/evidencia/estudio.json
```

El comando `python -m inspeccion estudio` ejecuta **un nuevo confirmatorio** y escribe el fichero predeterminado `docs/evidencia/estudio.json`. No lo uses para consultar la evidencia ni lo lances durante otra ejecución. El diseño tarda bastante y no es necesario para la demostración web; sigue el [preregistro](preregistro.md) y conserva la salida anterior antes de repetirlo.

## Alcance y uso seguro

La aplicación se sirve en la interfaz local y opera sobre piezas, cámara, cinta y empujador simulados. No la conectes a maquinaria. Antes de extrapolar un resultado a un proceso real harían falta, como mínimo, hardware identificado, datos representativos, validación independiente, límites de seguridad y aprobación de calidad. Consulta los [casos de uso y límites](casos-de-uso.md).
