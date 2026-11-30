# Ficha de datos — G13

**Versión del generador:** 0.3.0  
**Tipo:** datos sintéticos generados bajo demanda; no se usa un dataset externo.  
**Resultado archivado:** [`evidencia/estudio.json`](evidencia/estudio.json).

## Procedencia y contenido

El código construye placas y defectos geométricos y obtiene imágenes de la cámara cenital simulada en MuJoCo. Las clases son pieza buena, arañazo, mancha, taladro ausente y rebaba. El material es liso y de color uniforme; no hay fotografías industriales, datos de clientes ni información personal.

Cada pieza se genera de forma determinista a partir de una semilla. Posición, giro, tolerancias, color, iluminación y defecto varían según la configuración. Las perturbaciones de gradiente, foco, desenfoque y ruido se aplican después a la misma captura base, lo que permite comparar correcciones en condiciones pareadas sin volver a generar la escena.

## Particiones confirmatorias

El estudio tiene cinco réplicas con bloques independientes. Dentro de cada réplica:

| Partición | Composición | Uso |
| --- | --- | --- |
| Ajuste | 400 buenas + 100 de cada defecto visto (arañazo, mancha y taladro ausente) | Ajustar detectores; el supervisado recibe etiquetas |
| Calibración del detector | 500 buenas distintas | Fijar umbrales con α = 0,02 |
| Prueba | 500 buenas + 125 de cada uno de los cuatro defectos | Evaluación reservada; 1.000 piezas por réplica |
| Referencia y calibración de deriva | Dos lotes separados de 500 piezas buenas | Ajustar el monitor y su umbral con α = 0,01 |
| POD | 400 piezas por defecto medido, con tamaños muestreados en escala logarítmica | Curvas de probabilidad de detección para arañazo, mancha y rebaba |

La prueba confirmatoria suma 5.000 piezas en las cinco réplicas. La rebaba se excluye del ajuste supervisado y se usa como clase no vista para evaluar generalización. Los límites de tamaño, las semillas, el diseño y las condiciones exactas se conservan en [`config/estudio.toml`](../config/estudio.toml) y [`docs/preregistro.md`](preregistro.md).

## Semillas y reproducibilidad

`datos.TRAMOS` asigna a ajuste, calibración, prueba, referencia de deriva, calibración de deriva, POD, estación y demostración desplazamientos de 100.000 semillas dentro de cada réplica. La semilla de desarrollo es 90.000.000 y no comparte bloques con el confirmatorio, que empieza en 20.000.000 y avanza un millón por réplica. `tests/` comprueba que los tramos no se solapan.

El modo `--rapido` reduce tamaños y usa semillas de desarrollo; sus resultados llevan `reducido=true` y no se combinan con resultados confirmatorios. El archivo confirmatorio contiene resultados agregados, configuración y entorno, no las imágenes crudas de las 5.000 piezas.

## Transformaciones y limitaciones

- La localización y el recorte producen una vista canónica antes del detector.
- Las correcciones de iluminación se aplican al recorte alineado; el monitor de deriva analiza el recorte sin corregir.
- Las perturbaciones digitales no simulan óptica real ni cambios de reflectancia, sombras, textura o ruido del sensor.
- Solo se estudia una placa, una cámara cenital y una escena. No hay prueba de transferencia a otra geometría ni a hardware físico.
- El número de imágenes no equivale a observaciones independientes fuera del simulador: las piezas comparten la misma geometría, materiales y lógica de generación.

## Almacenamiento, privacidad y licencia

No se incluyen archivos de imagen cruda por pieza. Las salidas agregadas, figuras y resultados se guardan en `docs/evidencia/`; los artefactos temporales de operación, en `salidas/`, que queda fuera del control de versiones. No se requieren claves ni servicios externos.

No se incorporan conjuntos ni anotaciones de terceros. El código y los artefactos generados se publican con licencia [MIT](../LICENSE).
