"""Material visual generado desde la simulación: vídeo, capturas y visor interactivo.

Todo sale del render de MuJoCo, que sirve como evidencia de lo que hace el sistema.
Las imágenes fotorrealistas de presentación (Blender) son un trabajo aparte descrito
en ``diseno/ENCARGO.md``.
"""

import shutil
import subprocess
import time
from pathlib import Path

import cv2
import mujoco
import numpy as np

from .escena import DEFECTOS, Escena, Pieza, sortear_pieza
from .estacion import procesar
from .inspector import Decision, Inspector

ANCHO, ALTO, FPS = 1920, 1080, 30  # el máximo lo fija offwidth/offheight en la escena
ESCALA_ROTULO = ANCHO / 960  # el rótulo se diseñó sobre 960 píxeles de ancho
SEMILLA_MOSAICO = 500_000
SEMILLA_VIDEO = 600_000
AMARILLO = (255, 220, 0)


def guardar_png(ruta: Path, imagen_rgb: np.ndarray) -> None:
    """Guarda una imagen RGB. ``write_bytes`` admite rutas de Windows con acentos."""
    correcto, datos = cv2.imencode(ruta.suffix, cv2.cvtColor(imagen_rgb, cv2.COLOR_RGB2BGR))
    if not correcto:
        raise OSError(f"No se pudo codificar {ruta}")
    ruta.write_bytes(datos.tobytes())


def pintar_mapa(mapa: np.ndarray) -> np.ndarray:
    """Colorea un mapa de anomalía en [0, 1] con una escala secuencial."""
    color = cv2.applyColorMap((np.clip(mapa, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    return cv2.cvtColor(color, cv2.COLOR_BGR2RGB)


def pintar_vista(vista: np.ndarray) -> np.ndarray:
    """Vista canónica (material ≈ 1) como imagen gris."""
    return np.repeat(np.clip(vista * 190, 0, 255).astype(np.uint8)[..., None], 3, axis=2)


def mosaico(escena: Escena, inspector: Inspector, carpeta: Path) -> Path:
    """Una fila por clase: imagen de cámara, vista canónica y mapa de anomalía."""
    filas = []
    for i, defecto in enumerate((None, *DEFECTOS)):
        imagen = escena.fotografiar(sortear_pieza(SEMILLA_MOSAICO + i, defecto))
        d = inspector.decidir(imagen, explicar=True)
        if d.vista is None:
            raise RuntimeError(f"No se pudo explicar la pieza {defecto}: {d.motivo}")
        paneles = [
            cv2.resize(p, (452, 320), interpolation=cv2.INTER_NEAREST)
            for p in (pintar_vista(d.vista), pintar_mapa(d.mapa))
        ]
        fila = np.hstack([cv2.resize(imagen, (320, 320)), *paneles])
        cv2.putText(fila, f"{defecto or 'buena'} -> {d.orden}", (8, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, AMARILLO, 2)
        filas.append(fila)
    ruta = carpeta / "detecciones.png"
    guardar_png(ruta, np.vstack(filas))
    return ruta


def grabar(escena: Escena, inspector: Inspector, carpeta: Path) -> Path:
    """Vídeo de cinco piezas (una buena y cuatro defectuosas) con la orden sobreimpresa.

    Raises:
        RuntimeError: si falta ffmpeg o no puede escribir el vídeo.
    """
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("La grabación requiere ffmpeg en PATH")
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / "estacion.mp4"
    ffmpeg = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{ANCHO}x{ALTO}",
            "-r",
            str(FPS),
            "-i",
            "-",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            "23",
            str(ruta),
        ],
        stdin=subprocess.PIPE,
    )
    paso = escena.modelo.opt.timestep
    captura_guardada = False
    # Renderizador propio: así no se recrea el de la cámara de inspección en cada fotograma.
    video = mujoco.Renderer(escena.modelo, ALTO, ANCHO)
    try:
        for i, defecto in enumerate((None, *DEFECTOS)):
            pieza = sortear_pieza(SEMILLA_VIDEO + i, defecto)
            siguiente = [0.0]

            def fotograma(
                esc: Escena, decision: Decision | None, pieza: Pieza = pieza, siguiente: list = siguiente
            ) -> None:
                nonlocal captura_guardada
                if esc.datos.time + paso / 2 < siguiente[0]:
                    return
                siguiente[0] += 1 / FPS
                video.update_scene(esc.datos, camera="general")
                imagen = video.render().copy()
                orden = decision.orden if decision else "..."
                texto = f"pieza: {pieza.defecto or 'buena'}   orden: {orden}"
                cv2.putText(
                    imagen,
                    texto,
                    (round(20 * ESCALA_ROTULO), round(38 * ESCALA_ROTULO)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.85 * ESCALA_ROTULO,
                    (20, 20, 20),
                    round(2 * ESCALA_ROTULO),
                    cv2.LINE_AA,
                )
                if (
                    not captura_guardada
                    and orden == "rechazar"
                    and esc.datos.ctrl[0] > 0
                    and esc.datos.joint("empuje").qpos[0] > 0.06
                ):
                    guardar_png(carpeta / "estacion-rechazo.png", imagen)
                    captura_guardada = True
                ffmpeg.stdin.write(imagen.tobytes())

            procesar(escena, pieza, inspector, fotograma)
    finally:
        video.close()
        ffmpeg.stdin.close()
        if ffmpeg.wait() != 0:
            raise RuntimeError("ffmpeg no pudo escribir el vídeo")
    return ruta


def visor(escena: Escena, inspector: Inspector, piezas: list[Pieza]) -> None:
    """Visor interactivo de MuJoCo que reproduce la secuencia en tiempo real."""
    import mujoco.viewer

    with mujoco.viewer.launch_passive(escena.modelo, escena.datos) as ventana:
        for pieza in piezas:
            if not ventana.is_running():
                return
            reloj = [time.perf_counter()]

            def sincronizar(esc: Escena, _decision: Decision | None, reloj: list = reloj) -> None:
                if int(round(esc.datos.time / esc.modelo.opt.timestep)) % 8:
                    return
                ventana.sync()
                reloj[0] += 8 * esc.modelo.opt.timestep
                time.sleep(max(0.0, reloj[0] - time.perf_counter()))

            ciclo = procesar(escena, pieza, inspector, sincronizar)
            print(f"{pieza.defecto or 'buena':16s} orden={ciclo.orden:9s} destino={ciclo.destino}")
