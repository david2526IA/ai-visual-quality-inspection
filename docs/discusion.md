# Discusión

Redactada el 27/11/2026, después de ver los resultados. Lo que no estaba preregistrado se marca como **exploratorio**.

## Qué detector es mejor depende del defecto

El detector estadístico recupera 12,5 puntos más de defectos que el de diferencia (H1, replicación de lo visto en las etapas exploratorias). Casi toda la ventaja viene de las rebabas, donde la diferencia con la pieza patrón se queda en el 50,6 %. Las curvas POD matizan el resultado: **exploratorio**, en arañazos el orden se invierte y el detector clásico alcanza a90/95 con 0,47 mm de anchura, frente a 0,70 mm del estadístico y 0,63 mm del supervisado. En manchas los tres son prácticamente iguales, en torno a 2,6 a 2,7 mm de eje mayor.

El supervisado y el estadístico no discreparon en ninguna rebaba: ambos las detectaron todas. Ese empate está en el techo de la escala y no permite compararlos ante defectos no vistos.

## La corrección cuadrática ayuda, pero no lo suficiente

H2 **no queda apoyada**. Con foco de nivel 0,8 la corrección cuadrática reduce los falsos rechazos en 25,0 puntos, la mitad de lo exigido: sigue rechazando el 74,9 % de las piezas buenas. A intensidad moderada el efecto es grande (en foco 0,4 se pasa del 31,4 % al 9,9 %) y no tiene coste nominal apreciable.

**Exploratorio:** la corrección homomórfica, que no impone una forma a la iluminación, obtuvo los menores falsos rechazos en las condiciones severas: 4,4 % en gradiente 0,3, 6,0 % en foco 0,4 y 56,2 % en foco 0,8. Una explicación posible, no comprobada, es que el foco simulado satura y crea quiebros que un polinomio de bajo grado no representa. No puede presentarse como hallazgo confirmado: requiere un preregistro nuevo y semillas nuevas. Ninguna corrección resuelve el foco de nivel 1,6.

La normalización global, la de la primera etapa, ya falla con un gradiente de 0,1.

## El umbral conforme cumple su garantía, que es marginal

H3 queda apoyada. La media de falsos rechazos en las cinco réplicas fue 2,08 %, dentro del margen preregistrado sobre el 2 %, y el percentil 95 de los remuestreos coincidió con el teórico (3,6 %). Entre réplicas la tasa fue del 1,0 % al 3,8 %. La garantía promedia sobre muestras de calibración: **una instalación concreta puede quedar cerca del doble del objetivo** con 500 piezas de calibración.

## El monitor detecta cambios, no daños

H4 cumple su criterio y, aun así, **no demuestra que el monitor sea útil**. Con foco 0,8 no rechaza ninguna pieza buena porque las retiene todas. Lo mismo hace con cualquier perturbación ensayada, incluidas las que apenas afectan al detector: con un gradiente de 0,05 los falsos rechazos sin monitor eran del 2,1 % y el monitor retiene el 100 %. En bucle cerrado con foco retiene 200 piezas de 200. En condiciones nominales su tasa de alarma, 1,2 %, es compatible con el 1 % buscado.

No toda retención es inútil. **Exploratorio:** con un desenfoque de 2 píxeles los falsos rechazos son bajos, pero las defectuosas aceptadas suben del 0,6 % nominal al 4,5 % sin monitor. Ahí retener evita escapes. El problema es que el monitor no distingue ese caso de los inofensivos.

El error está en el diseño del criterio, que no penalizaba retener. Se advirtió antes de ejecutar el estudio y se mantuvo sin cambios. Un criterio útil debería exigir a la vez pocos rechazos erróneos en condiciones dañinas y pocas retenciones en condiciones inofensivas. Detectar que la distribución cambió es distinto de saber si el cambio perjudica, la distinción que ya señalan los estudios sobre cambio de distribución [5].

## Pocas piezas bastan para ajustar, pero no para calibrar

H5 queda apoyada: con 50 piezas buenas el detector estadístico pierde 0,12 puntos de recall frente a 400, y con 10 la curva sigue plana. El resultado refleja un material uniforme y no se debe extrapolar. Además, la calibración usó siempre 500 piezas buenas: **el coste en datos de este sistema está en calibrar, no en ajustar**.

## Amenazas a la validez

- **Realismo.** Defectos planos de color uniforme sobre un material sin textura ni reflejos. Varios resultados están cerca del 100 % y no separan métodos.
- **Perturbaciones.** Se aplican sobre la imagen, sin sombras ni cambios de brillo del material. La rampa y el foco son funciones sencillas que favorecen a las correcciones paramétricas.
- **Intervalos.** Los intervalos de Wilson agrupan piezas y no incluyen la variación entre ajustes; por eso se informa también el rango entre réplicas.
- **Curvas POD.** La logística no incluye el suelo de falsas alarmas, cercano al 2 %, y en manchas las frecuencias observadas se apartan de la curva entre 2 y 5 mm. Los valores a90/95 son orientativos.
- **Un solo escenario de pieza.** Una geometría, un tamaño y una cámara.
- **Latencia.** Medida en una máquina con otras tareas abiertas.

## Siguientes experimentos

- Preregistrar la corrección homomórfica frente a la cuadrática, con semillas nuevas y focos sin saturación.
- Rediseñar el monitor para predecir daño, con un criterio conjunto de rechazos y retenciones.
- Repetir con PaDiM y PatchCore [1, 2] en la RTX 4090.
- Combinar diferencia y estadístico, y evaluar la combinación en un estudio propio.
- Medir el salto a imágenes fotorrealistas y, cuando exista el equipo, a una cámara real.
