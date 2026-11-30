# Registro de decisiones y desviaciones

Cambios y concreciones respecto al [preregistro](preregistro.md), con su momento. Las tres primeras entradas se escribieron **antes** de ejecutar las semillas confirmatorias.

## 27/11/2026 · antes del estudio confirmatorio

1. **H3, «compatible con la Beta teórica».** El preregistro no fijaba cómo medirlo. Se concreta así: el percentil 95 de la tasa de falsos rechazos en los remuestreos debe estar a 0,5 puntos o menos del percentil 95 teórico. Como cada prueba tiene un número finito de piezas, la referencia teórica es la distribución Beta-Binomial, que es la Beta vista a través de un muestreo finito.

2. **Monitor de deriva con pocas piezas.** En un ensayo con semillas de desarrollo se vio que, con menos de 99 piezas de calibración y alfa = 1 %, el umbral conforme es infinito y el monitor no avisa nunca. Se añadió un error explícito. El estudio confirmatorio usa 500 piezas y no le afecta.

3. **Debilidad detectada en el criterio de H4.** Con semillas de desarrollo, el monitor retuvo todas las piezas bajo cualquier perturbación. El criterio preregistrado (piezas buenas rechazadas) puede cumplirse reteniéndolo todo. **El criterio no se cambia.** Se informará junto a él la proporción retenida, que es el coste en disponibilidad, y la conclusión sobre H4 deberá leerse con esa cifra.

## Arquitectura

| Decisión | Motivo |
| --- | --- |
| Perturbaciones sobre la imagen y no en la escena | Todos los métodos ven las mismas piezas (comparación pareada) y no se vuelve a renderizar. Coste: no hay sombras ni reflejos |
| Umbral conforme en lugar de un cuantil | Garantía de muestra finita sobre los falsos rechazos |
| Monitor sobre el recorte sin corregir | La corrección borraría justo la señal que indica que algo cambió |
| El supervisado se evalúa solo en condiciones nominales | Cuesta unas diez veces más y las hipótesis sobre iluminación usan el detector principal |
| Semillas por tramos y réplicas | La separación de datos se puede comprobar con una prueba |
| Sin PyTorch en esta etapa | El estudio es reproducible en un portátil; PaDiM y PatchCore quedan para la GPU de 24 GB |

## Cambios respecto a las etapas exploratorias

La orden `evaluar` y el módulo `experimento` se sustituyeron por `estudio`, `datos` e `inspector`. Los datos de aquellas etapas se conservan en `evidencia/historico/`; el código que los produjo no quedó registrado en git y no se puede volver a ejecutar tal cual.

## 27/11/2026 · ensayo reducido del estudio actual

Se ejecutó `python -m inspeccion estudio --rapido` con las semillas de desarrollo. El resultado íntegro está en [`evidencia/desarrollo/estudio-rapido-20261127.json`](evidencia/desarrollo/estudio-rapido-20261127.json) y lleva `reducido=true`; no es confirmatorio ni se usa para afirmar ninguna hipótesis.

H2 no alcanzó el criterio fijado en el piloto: la corrección cuadrática redujo los falsos rechazos 28,3 puntos en `foco:0.8`, frente a los 50 exigidos. La homomórfica redujo 65 puntos en esa muestra, pero no sustituye a la corrección preregistrada ni cambia el criterio. La corrección plana con monitor retuvo todas las piezas buenas bajo ese foco; por ello H4 no demuestra disponibilidad útil aunque se cumpla su umbral de rechazo. Se conservan hipótesis y criterios sin cambios. Antes del confirmatorio se revisará el coste y la interpretación de retener piezas, sin seleccionar el método por el resultado reducido.

## 27/11/2026 · Claude: cronología del estudio confirmatorio

Corrige la frase «Antes del confirmatorio se revisará…» del apartado anterior. El estudio confirmatorio se lanzó el 27/11 a las 11:36:57, antes de escribirse ese apartado (11:41). Se ejecuta con el código y la configuración cargados al lanzarlo, cuyas huellas se registraron entonces y seguían iguales a las 11:46. No se ha cambiado hipótesis, criterio ni método a la vista del piloto. La interpretación del coste de retener piezas se discutirá con los resultados, como ya anunciaba la entrada 3 escrita antes del lanzamiento.

## 27/11/2026 · Claude: solapamiento con otra ejecución

El otro asistente informó de que ejecutó una suite con render y el ensayo reducido mientras arrancaba el confirmatorio (el ensayo terminó a las 11:38). Las piezas se generan a partir de semillas, así que la carga simultánea no cambia qué se evalúa. Solo podría alterar los tiempos de decisión, que se midieron al final de la primera réplica, hacia las 11:42, después de terminar ese ensayo. El ensayo reducido escribió en `salidas/estudio-rapido.json` y no en los ficheros del confirmatorio.

## 27/11/2026 · Claude: cambios posteriores al estudio confirmatorio

El estudio terminó a las 12:10 con las huellas del código intactas. Después se cambiaron: el tema oscuro y etiquetas de las figuras, el formato de la memoria, textos y caché de la interfaz web y avisos de estilo (`ruff`), incluidos saltos de línea en la descripción de la escena. Ninguna hipótesis, criterio ni dato cambió. Comprobación: el estudio reducido, repetido con el código final, dio resultados idénticos a los del ensayo de las 11:37 en detectores, iluminación, cobertura, deriva, eficiencia, POD, estación e hipótesis. H4 cumple su criterio, pero se informa como sin utilidad demostrada porque el monitor retiene el 100 % de las piezas buenas.

## 27/11/2026 · Claude: preparación interrumpible de la interfaz y formato

La preparación del simulador web informa ahora de su avance y se puede abandonar entre fotografías o entre ajustes (`al_fotografiar` en `datos.fotografiar`, `al_avanzar` en `inspector.preparar_banco`; ambos opcionales). También se aplicó `ruff format` y se completaron las anotaciones de tipo. No cambia ningún método, semilla ni criterio. Comprobación: el estudio reducido repetido dio 3827 valores iguales al anterior salvo latencias, duración y fecha. Las huellas de código registradas con el confirmatorio corresponden a la versión previa a estos cambios.

La interfaz sigue preparando el banco con la configuración completa (2200 fotografías, unos 50 s en el portátil) para que la demostración use detectores y umbrales del mismo tamaño que los estudiados. Se descartó usar la configuración reducida.

**29/11/2026 · Claude: cierre de la fase 1.** Se añaden el historial en disco, la exportación para diseño, la medición de rendimiento y las capturas. El búfer de render de la escena pasa de 1280 × 720 a 1920 × 1080 para el vídeo: la huella de 40 imágenes de la cámara de inspección es idéntica antes y después, así que el estudio no se repite. El encargo de diseño pasa a `diseno/ENCARGO.md`. Las huellas de código registradas con el confirmatorio corresponden al código cargado al lanzarlo; esa versión exacta no está en ningún commit, porque el historial de git empieza con los cambios posteriores ya descritos.
