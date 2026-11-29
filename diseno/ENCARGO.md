# Encargo de diseño de G13: CAD (Fusion o FreeCAD) y Blender

Documento autocontenido. Para encargarlo basta con entregar este repositorio y pedir:

> Lee `diseno/ENCARGO.md` y mejora la parte de CAD y Blender.

## Objetivo

Convertir una estación que hoy son formas simples simuladas en un **diseño mecánico fabricable** y en un **material visual de presentación**, sin cambiar el comportamiento físico ya medido.

El proyecto (simulación, detectores, estudio, interfaz y documentación) está hecho. Este encargo cubre solo lo que necesita Fusion, FreeCAD o Blender.

## Qué puedes tocar

| Puedes crear o cambiar | No se toca |
| --- | --- |
| `cad/`, `diseno/`, una carpeta nueva `blender/` | `inspeccion/`, `config/`, `docs/preregistro.md`, `docs/evidencia/` |
| Imágenes y vídeos de presentación, en `docs/presentacion/` | Las cifras y conclusiones del estudio |
| Las secciones de CAD y presentación del `README.md` | |

Si el diseño obliga a cambiar una cota, no la cambies por tu cuenta: descríbelo y pide aprobación. Cambiarla exige **repetir el estudio**.

## Material de partida

| Qué | Dónde |
| --- | --- |
| Cotas, única fuente de medidas (en metros) | `inspeccion/cotas.py` |
| Geometrías, cámaras, luces y movimiento (en mm), sin necesidad de ejecutar nada | `diseno/datos/escena_y_trayectorias.json` |
| CAD preliminar: pieza, pala y soporte de cámara | `cad/estacion_freecad.py`, `cad/estacion.FCStd`, `cad/estacion.step`, `cad/stl/` |
| Cómo se ve la simulación | `docs/evidencia/estacion.mp4`, `docs/evidencia/detecciones.png` |

Para regenerar el JSON tras un cambio aprobado: `python -m inspeccion exportar`.

## Datos de intercambio

Longitudes en mm, tiempos en s, cuaterniones `(w, x, y, z)` (el orden de Blender). X avanza con la cinta, Y va hacia la bandeja de rechazo y Z hacia arriba.

| Clave | Contenido |
| --- | --- |
| `cotas_mm` | Las cotas, ya convertidas a mm |
| `camaras` | `inspeccion` (la que ve el detector) y `general`; miran hacia su −Z, como en Blender |
| `luces` | Tres luces direccionales de la simulación; son orientativas para el render |
| `geometrias_fijas` | Todo lo que no es la pieza, en su posición inicial |
| `secuencias` | `buena_aceptada`, `defectuosa_expulsada` y `retenida_por_el_monitor` |

Cada secuencia trae `geometrias_de_la_pieza` (con el defecto, si lo hay) y `fotogramas` a 30 por segundo con la posición y el giro de la pieza, el desplazamiento del empujador hacia +Y y la orden.

Las medidas de las geometrías siguen a MuJoCo: son **semilados** en las cajas, radio y **semialtura** en los cilindros y **semiejes** en los elipsoides. La posición de cada geometría es relativa a su cuerpo (`world`, `empujador` o `pieza`). El cuerpo `empujador` está en `(empujador_x, empujador_reposo_y, cinta_cara_superior_z + alto_de_pala/2 + 1)`.

## Restricciones que no se pueden romper

| Elemento | Valor en mm |
| --- | --- |
| Pieza | 60 × 40 × 8; tres taladros de radio 4 en (−18, 10), (18, 10) y (18, −10) |
| Banda | de X −250 a 230; 120 de ancho; cara superior a Z 50 |
| Velocidad de banda | 100 mm/s |
| Cámara | cenital sobre X 0, a 250 sobre la banda; campo vertical de 26°, unos 115 × 115 sobre la banda |
| Empujador | centro en X 120; reposo en Y −85; carrera de 140 |
| Pala | 90 × 6 × 20, a 1 sobre la banda |

- Nada puede invadir el cono de visión de la cámara, tampoco la iluminación.
- Las mallas visuales no sustituyen a las colisiones ni a las masas de la simulación.

## Hardware sin confirmar

No se sabe qué cámara, actuador, motor o impresora habrá. Antes de modelar alojamientos, **pregunta**. Si no hay respuesta, usa envolventes marcadas como supuestos y deja las interfaces como parámetros.

## Entregables de CAD (Fusion o FreeCAD)

Elige una herramienta. FreeCAD permite regenerar todo por script desde la terminal; Fusion necesita la aplicación abierta y su API de Python se ejecuta dentro de ella.

1. Ensamblaje paramétrico: bastidor, rodillos y banda, motor, pórtico de cámara, iluminación difusa, empujador con su actuador, guías, bandejas y caja para ESP32.
2. Parámetros tomados de las cotas, sin medidas duplicadas a mano. En Fusion, parámetros de usuario cargados desde el JSON.
3. Holguras para impresión FDM, tornillería normalizada y orden de montaje posible.
4. Comprobación de interferencias en reposo y en todo el recorrido del empujador.
5. Fichero nativo (`.f3d`/`.f3z` o `.FCStd`), `STEP` del conjunto, `STL` por pieza imprimible, planos acotados en PDF y lista de materiales.
6. Comprobación visual en la interfaz gráfica: los documentos de FreeCAD creados sin interfaz pueden abrirse con las piezas ocultas.

## Entregables de Blender

1. Escena `.blend` generada por script a partir de las mallas del CAD y del JSON, con unidades métricas.
2. Materiales físicos para aluminio, banda, plástico impreso y electrónica.
3. Iluminación de estudio.
4. Portada, vista explosionada y detalle del empujador, a 1920 × 1080 como mínimo (preferible 3840 × 2160).
5. Vídeo 1080p a 30 fps, de 30 a 90 s: presentación y las tres secuencias del JSON, animadas con sus fotogramas.

En el portátil de desarrollo Blender no está en el `PATH`. El render final está previsto en el Linux con RTX 4090; Blender no publica binario oficial para la ASUS GX10.

## Criterios de aceptación

- [ ] El CAD se regenera desde cero sin errores, con los pasos escritos.
- [ ] Sólidos válidos, mallas cerradas y sin interferencias.
- [ ] Ninguna cota contradice `inspeccion/cotas.py`.
- [ ] El campo de la cámara está libre.
- [ ] La escena de Blender se regenera desde las mallas y el JSON.
- [ ] Las animaciones coinciden con las trayectorias exportadas.
- [ ] Cada imagen publicada indica que es un render y no una prueba de funcionamiento.
- [ ] Los supuestos de hardware aparecen listados.
- [ ] Se entrega en una rama con su pull request.

## Fuera de este encargo

Cámara, cinta y actuador reales. Como experimento opcional y aparte: renderizar en Cycles las piezas con defectos y medir cuánto cambian los detectores al pasar de MuJoCo a un render fotorrealista; requiere preregistro y semillas propias.
