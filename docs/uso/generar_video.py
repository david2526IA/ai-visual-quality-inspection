"""Construye el vídeo subtitulado de casos G13 con FFmpeg y evidencia archivada."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CARPETA_VIDEO = RAIZ / "docs" / "uso" / "videos"
SUBTITULOS = CARPETA_VIDEO / "guia-casos-g13.es.srt"
SALIDA = CARPETA_VIDEO / "guia-casos-g13.mp4"
DURACION_VIDEO_ESTACION = 18.233333
DURACION_PORTADA = 4.0
DURACION_FIGURA = 7.0
DURACION_CIERRE = 4.0

SECUENCIA: tuple[tuple[Path, float | None], ...] = (
    (CARPETA_VIDEO / "estacion-rechazo.png", DURACION_PORTADA),
    (CARPETA_VIDEO / "estacion.mp4", DURACION_VIDEO_ESTACION),
    (RAIZ / "docs" / "evidencia" / "figuras" / "e1-detectores.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "figuras" / "e2-iluminacion.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "figuras" / "e3-cobertura.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "figuras" / "e4-deriva.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "figuras" / "e5-eficiencia.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "figuras" / "pod.png", DURACION_FIGURA),
    (RAIZ / "docs" / "evidencia" / "detecciones.png", DURACION_CIERRE),
)


def ejecutar(comando: list[str]) -> None:
    """Ejecuta FFmpeg y hace fallar la generación si una etapa no termina bien."""
    subprocess.run(comando, cwd=RAIZ, check=True)


def normalizar_imagen(ffmpeg: str, origen: Path, destino: Path, duracion: float) -> None:
    """Crea un segmento H.264 de duración fija a partir de una figura PNG."""
    filtro = (
        "scale=1750:730:force_original_aspect_ratio=decrease,"
        "pad=1920:780:(ow-iw)/2:(oh-ih)/2:color=0x111827,"
        "pad=1920:1080:0:0:color=0x111827,setsar=1,fps=30"
    )
    ejecutar(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-loop",
            "1",
            "-framerate",
            "30",
            "-i",
            str(origen),
            "-t",
            str(duracion),
            "-vf",
            filtro,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            str(destino),
        ]
    )


def normalizar_video(ffmpeg: str, origen: Path, destino: Path, duracion: float) -> None:
    """Ajusta el vídeo de MuJoCo a la resolución y cadencia del montaje."""
    filtro = (
        "scale=1750:730:force_original_aspect_ratio=decrease,"
        "pad=1920:780:(ow-iw)/2:(oh-ih)/2:color=0x111827,"
        "pad=1920:1080:0:0:color=0x111827,setsar=1,fps=30"
    )
    ejecutar(
        [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(origen),
            "-t",
            str(duracion),
            "-vf",
            filtro,
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "22",
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            str(destino),
        ]
    )


def montar() -> Path:
    """Genera el MP4 final sin modificar los vídeos ni figuras de evidencia."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("Instala FFmpeg y asegúrate de que ffmpeg esté disponible en PATH.")
    ausentes = [str(ruta) for ruta, _ in SECUENCIA if not ruta.is_file()]
    if not SUBTITULOS.is_file():
        ausentes.append(str(SUBTITULOS))
    if ausentes:
        raise FileNotFoundError("Faltan recursos para generar el vídeo:\n" + "\n".join(ausentes))

    CARPETA_VIDEO.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="g13-video-") as temporal:
        carpeta_temporal = Path(temporal)
        segmentos: list[Path] = []
        for indice, (origen, duracion) in enumerate(SECUENCIA):
            segmento = carpeta_temporal / f"segmento-{indice:02d}.mp4"
            if origen.suffix.lower() == ".png":
                assert duracion is not None
                normalizar_imagen(ffmpeg, origen, segmento, duracion)
            else:
                normalizar_video(ffmpeg, origen, segmento, DURACION_VIDEO_ESTACION)
            segmentos.append(segmento)

        lista = carpeta_temporal / "segmentos.txt"
        entradas = [f"file '{ruta.as_posix()}'" for ruta in segmentos]
        lista.write_text("\n".join(entradas) + "\n", encoding="utf-8")
        archivo_subtitulos = SUBTITULOS.relative_to(RAIZ).as_posix()
        filtro_subtitulos = (
            f"subtitles=filename={archivo_subtitulos}:"
            "force_style='FontName=Arial,FontSize=12,Outline=1,Shadow=1,MarginV=55'"
        )
        ejecutar(
            [
                ffmpeg,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(lista),
                "-vf",
                filtro_subtitulos,
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "medium",
                "-crf",
                "22",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "30",
                str(SALIDA),
            ]
        )
    return SALIDA


if __name__ == "__main__":
    print(montar())
