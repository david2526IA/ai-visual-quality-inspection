# Encargo de diseño: FreeCAD y Blender para G13

Documento de partida para quien haga el diseño con un modelo más potente que Claude Sonnet. Se puede entregar tal cual.

## Objetivo

Convertir una estación que hoy son cajas simuladas en un **diseño mecánico fabricable** y en un **material visual de presentación**, sin cambiar el comportamiento físico ya medido.

## Punto de partida

| Qué | Dónde |
| --- | --- |
| Cotas, única fuente de medidas | `inspeccion/cotas.py` |
| Escena física | `inspeccion/escena.py` |
| CAD preliminar: pieza, pala y soporte de cámara | `cad/estacion_freecad.py`, `cad/estacion.FCStd`, `cad/estacion.step`, `cad/stl/` |
| Vídeo de la simulación | `docs/evidencia/estacion.mp4` (hay que regenerarlo con el código actual) |

Herramientas en el portátil: FreeCAD 1.1. Blender no está en el `PATH`; el render final se hace en el Linux con RTX 4090. Blender no publica binario oficial para la ASUS GX10.

## Restricciones que no se pueden romper

Medidas en milímetros. X avanza con la cinta, Y va hacia la bandeja de rechazo y Z hacia arriba.

| Elemento | Valor |
| --- | --- |
| Pieza | 60 × 40 × 8; tres taladros de radio 4 en (−18, 10), (18, 10) y (18, −10) |
| Banda | de X −250 a 230; 120 de ancho; cara superior a Z 50 |
| Velocidad de banda | 100 mm/s |
| Cámara | cenital sobre X 0, a 250 sobre la banda; campo vertical de 26°, unos 115 × 115 sobre la banda |
| Empujador | centro en X 120; reposo en Y −85; carrera de 140 |
| Pala | 90 × 6 × 20, a 1 sobre la banda |

- Nada puede invadir el cono de visión de la cámara, tampoco la iluminación.
- Si el diseño exige cambiar una cota, se cambia en `cotas.py`, se anota en `docs/decisiones.md` y **hay que repetir el estudio**.
- Las mallas visuales no sustituyen a las colisiones ni a las masas de la simulación.

## Hardware sin confirmar

No se sabe qué cámara, actuador, motor o impresora habrá. Antes de modelar alojamientos, preguntar. Si no hay respuesta, usar envolventes marcadas como supuestos y dejar las interfaces como parámetros.

## Entregables de FreeCAD

1. Ensamblaje paramétrico generado por script: bastidor, rodillos y banda, motor, pórtico de cámara, iluminación difusa, empujador con su actuador, guías, bandejas y caja para ESP32.
2. Hoja de parámetros enlazada con `cotas.py`, sin medidas duplicadas.
3. Holguras para impresión FDM, tornillería normalizada y orden de montaje posible.
4. Comprobación de interferencias en reposo y en todo el recorrido del empujador.
5. `FCStd`, `STEP`, `STL` por pieza, planos acotados en PDF y lista de materiales.
6. Comprobación en la interfaz gráfica de FreeCAD: los documentos creados sin interfaz pueden abrirse con las piezas ocultas.

## Entregables de Blender

1. Escena `.blend` generada por script a partir de las mallas del CAD, con unidades métricas.
2. Materiales físicos para aluminio, banda, plástico impreso y electrónica.
3. Iluminación de estudio.
4. Imagen de portada, vista explosionada y detalle del empujador, a 3840 × 2160 o 1920 × 1080 como mínimo.
5. Vídeo 1080p a 30 fps, de 30 a 90 s: presentación, una pieza buena, una defectuosa expulsada y una retenida por el monitor.
6. Las animaciones de la secuencia siguen las trayectorias de MuJoCo. **El exportador de trayectorias todavía no existe**; lo escribirá quien mantiene `inspeccion/` cuando el diseño lo pida, con un fichero por pieza: tiempo, pose de la pieza, posición del empujador y orden.

## Acabado de la interfaz

La interfaz web ya funciona (`python -m inspeccion web`). En esta fase se remata sin cambiar su comportamiento: jerarquía visual, tipografía, iconos, estados, transiciones, gráficas interactivas en la pestaña de estudio en lugar de imágenes, accesibilidad y capturas para el README. La base de estilos debe poder reutilizarse en los siguientes repositorios.

## Opcional: estudio de realismo

Renderizar en Cycles las piezas con defectos y medir cuánto cambian los detectores al pasar de MuJoCo a un render fotorrealista. Es un experimento nuevo: necesita preregistro y semillas propias.

## Criterios de aceptación

- [ ] El CAD se regenera desde cero con una orden y sin errores.
- [ ] Sólidos válidos, mallas cerradas y sin interferencias.
- [ ] Ninguna cota contradice `cotas.py`.
- [ ] El campo de la cámara está libre.
- [ ] La escena de Blender se regenera desde las mallas exportadas.
- [ ] Cada imagen del README indica que es un render.
- [ ] Los supuestos de hardware aparecen listados.
