# Ficha de modelos — G13

**Versión del código:** 0.3.0  
**Uso:** inspección de piezas sintéticas en MuJoCo.  
**Evidencia:** [resultado confirmatorio](evidencia/estudio.json), [discusión](discusion.md) y [protocolo](protocolo.md).

## Uso previsto y límites

Los detectores asignan una puntuación de anomalía a una imagen alineada de una placa de 60 × 40 × 8 mm. Se comparan dentro de este simulador para medir detección de defectos y falsas alarmas bajo perturbaciones controladas. No son modelos certificados para control de calidad industrial, no se han ajustado con imágenes reales y no deben controlar maquinaria física.

## Modelos incluidos

| Modelo | Datos de ajuste | Salida | Papel en el estudio |
| --- | --- | --- | --- |
| `diferencia` | Solo piezas buenas; patrón mediano píxel a píxel | Área de la mayor región que supera el umbral de diferencia | Referencia clásica |
| `estadistico` | Solo piezas buenas; media y desviación por píxel | Media de los 25 valores z más altos, después de suavizado | Detector principal y baseline estadístico |
| `supervisado` | Piezas buenas y defectos vistos; bosque de 300 árboles | Probabilidad estimada de defecto | Comparador supervisado; la rebaba se reserva como defecto no visto |

Todos reciben la vista canónica en escala de gris y comparten el contrato `puntuar`, `puntuar_lote` y `mapa`. El umbral de aceptación no forma parte del detector: se calibra aparte con piezas buenas reservadas mediante `umbral_conforme`, con α = 0,02 para el detector principal. El monitor de deriva es un componente independiente, calibrado con α = 0,01.

### Implementación y parámetros relevantes

- **Diferencia:** primero calcula la mediana píxel a píxel de las imágenes buenas y después suaviza ese patrón con σ = 1; gradiente de borde excluido con un umbral de 0,5 y dilatación 5 × 5; píxel anómalo si la diferencia supera 0,12; la puntuación es el área de la mayor región conectada después de apertura morfológica.
- **Estadístico:** media y desviación por píxel de imágenes suavizadas con σ = 1; desviación local dilatada 3 × 3 y suelo de 0,025; puntuación = promedio de los 25 píxeles más anómalos tras suavizado del mapa con σ = 1,5.
- **Supervisado:** `RandomForestClassifier` de scikit-learn con 300 árboles, `min_samples_leaf=2`, `n_jobs=1` y semilla fijada por réplica. Usa 26 rasgos derivados de percentiles, máximos y áreas conectadas de los mapas de diferencia y z (13 por mapa).
- Las dependencias directas y sus versiones exactas están en [`requirements.txt`](../requirements.txt); la estructura y parámetros se implementan en [`inspeccion/detectores.py`](../inspeccion/detectores.py).

## Datos de entrenamiento y evaluación

Las imágenes se generan en MuJoCo con geometría y materiales sintéticos. Cada réplica ajusta detectores con 400 piezas buenas y 100 ejemplos de cada defecto visto; calibra con 500 piezas buenas diferentes y evalúa con 500 buenas y 125 de cada uno de los cuatro defectos. Las particiones usan bloques de semillas disjuntos. La ficha de datos detalla composición, generación y exclusiones.

El modelo supervisado no recibe ejemplos de rebaba durante el ajuste. Los otros detectores no usan etiquetas para ajustar su puntuación. Los umbrales se fijan solo con el conjunto de calibración y no se retocan a partir de la prueba.

## Coste de cómputo

Medido el 2026-11-29 en Windows 11 (compilación 26200), procesador Intel64 Family 6 Model 183 Stepping 1, GenuineIntel (24 núcleos lógicos), Python 3.11.15. Todo el cálculo de los detectores es en CPU; la GPU solo renderiza. Corrección `plano`, 700 piezas de ajuste y 200 decisiones.

| Detector | Ajuste (mediana de 3) | Decisión, mediana | Decisión, p95 |
| --- | --- | --- | --- |
| `diferencia` | 0,17 s | 10,6 ms | 14,1 ms |
| `estadistico` | 0,10 s | 8,9 ms | 11,4 ms |
| `supervisado` | 1,70 s | 25,0 ms | 34,7 ms |

La preparación completa de una corrección, con sus capturas, tardó 38,8 s y el proceso alcanzó 677 MiB de memoria residente. El tiempo de ajuste excluye la captura y la alineación; el del supervisado excluye además el ajuste de los otros dos, cuyos mapas reutiliza. La decisión incluye alineación, monitor, corrección y puntuación, sin el render.

Las latencias del estudio confirmatorio (100 imágenes, otro día) fueron: `diferencia` 7,1 ms, `estadistico` 6,3 ms, `supervisado` 13,4 ms. Difieren porque dependen de la carga del equipo; ninguna es una garantía de tiempo real. Datos en [`evidencia/rendimiento.json`](evidencia/rendimiento.json); se regeneran con `python -m inspeccion rendimiento`.

## Resultados y advertencias

En el confirmatorio de cinco réplicas, el detector estadístico superó al de diferencia en 12,48 puntos de recall (H1). Esa ventaja agregada no implica que gane para todo defecto: la [discusión](discusion.md) informa diferencias por clase y las curvas POD. La corrección de iluminación y el monitor pueden cambiar la tasa de falsas alarmas y la disponibilidad; los resultados están en el artefacto completo.

El estudio mide el comportamiento del banco simulado. La luz, el enfoque y el ruido se aplican digitalmente; no se validaron lente, sensor, materiales, reflejos ni variación de fabricación. No se publican pesos serializados: el bosque se vuelve a entrenar desde código y semillas.

## Gobernanza

No hay pesos externos ni modelos descargados. El código y los artefactos generados se publican con licencia [MIT](../LICENSE).
