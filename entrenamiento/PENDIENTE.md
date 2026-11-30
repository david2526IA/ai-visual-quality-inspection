# Entrenamiento pendiente: detector profundo (RTX 4090)

Estado: **sin empezar.** Están preparados los datos de desarrollo y el punto de integración. No hay código de entrenamiento, ni modelo elegido, ni resultados.

## Pregunta

¿Un detector de anomalías profundo mejora al estadístico en este banco, en especial donde el actual falla: cambios de iluminación (H2 no alcanzó su criterio) y defectos pequeños? Candidatos anotados en la [discusión](../docs/discusion.md): PaDiM y PatchCore.

## Referencias con las que se compara

Condiciones nominales del estudio confirmatorio, umbral conforme con α = 2 % ([datos](../docs/evidencia/estudio.json)):

| Detector | Defectos detectados | Buenas rechazadas |
| --- | --- | --- |
| Diferencia con patrón | 86,96 % | 1,60 % |
| Estadístico por píxel | 99,44 % | 2,08 % |
| Bosque aleatorio supervisado | 99,60 % | 1,68 % |

En nominal queda poco margen: la comparación útil está en las perturbaciones, en las curvas de probabilidad de detección y en el defecto no visto.

Métricas: las mismas del estudio (recall, falsos rechazos con intervalo, recall por defecto, POD y comportamiento bajo perturbaciones) y latencia de decisión medida en la máquina que se declare.

## Datos

```bash
# Prueba corta: 360 piezas con semillas de desarrollo.
python -m inspeccion datos-entrenamiento --reducido --salida salidas/datos-reducidos

# Tamaño completo de desarrollo: 2.200 piezas.
python -m inspeccion datos-entrenamiento
```

Se escriben `ajuste.npz`, `calibracion.npz`, `prueba.npz` y `manifiesto.json` con sus huellas. Cada fichero trae `recorte` (uint8, 136 × 192, pieza alineada y sin corregir la luz), `clase`, `semilla` y `legible`. La vista corregida se obtiene con `inspeccion.vision.normalizar`.

| Ejecución | Piezas | Disco | Tiempo en el portátil |
| --- | --- | --- | --- |
| Reducida | 360 | 3,8 MB, medido | 6 s, medido |
| Completa | 2.200 | unos 25 MB, estimación | menos de 1 min, estimación |

Para entrenar basta copiar la carpeta: no hace falta MuJoCo en la otra máquina. Con el mismo equipo, repetir la orden da los mismos arrays; entre máquinas distintas no se ha comprobado que el render coincida, así que conviene **exportar una vez y copiar**.

Estas semillas son de **desarrollo**. Sirven para programar y elegir; no para informar resultados.

## Prueba corta que ya pasa

```bash
python -m unittest tests.test_entrenamiento -v
```

Comprueba que las particiones no se solapan ni usan semillas confirmatorias, que la rebaba no entra en el ajuste y que los ficheros coinciden con sus huellas.

## Cómo se integra un detector

Una clase en `inspeccion/detectores.py` que cumpla la interfaz `Detector`: `nombre`, `escala_mapa`, `puntuar` o `puntuar_lote` sobre vistas canónicas y `mapa`. El umbral se calibra con `umbral_conforme` sobre piezas buenas reservadas, igual que los demás, y así reutiliza la evaluación existente.

## Falta antes de lanzar

1. Comprobar la máquina con `equipos/comprobar_equipo.py` (carpeta general de proyectos).
2. Elegir modelo y red base, revisar su licencia y **aprobar la descarga de pesos**.
3. Escribir el ajuste y la evaluación, con puntos de reanudación, y una prueba corta de ambos.
4. Preregistrar hipótesis y criterios con un bloque nuevo de semillas confirmatorias, distinto del usado en el estudio actual (a partir de 20.000.000) y del de desarrollo (a partir de 90.000.000).

La memoria, el disco del entorno y las horas se estimarán cuando esté fijado el modelo.
