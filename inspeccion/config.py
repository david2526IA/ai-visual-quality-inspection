"""Carga la configuración del estudio desde ``config/estudio.toml``."""

from pathlib import Path

import tomllib

RUTA_PREDETERMINADA = Path(__file__).resolve().parent.parent / "config" / "estudio.toml"

# Secciones que el estudio necesita; si falta una, se avisa antes de gastar tiempo.
SECCIONES = ("diseno", "tamanos", "calibracion", "detectores", "perturbaciones", "pod", "eficiencia", "estacion")


def cargar(ruta: Path | None = None) -> dict:
    """Lee la configuración.

    Args:
        ruta: fichero TOML; por defecto, el preregistrado.

    Raises:
        ValueError: si falta alguna sección.
    """
    ruta = ruta or RUTA_PREDETERMINADA
    with ruta.open("rb") as fichero:
        datos = tomllib.load(fichero)
    ausentes = [s for s in SECCIONES if s not in datos]
    if ausentes:
        raise ValueError(f"Faltan secciones en {ruta}: {', '.join(ausentes)}")
    return datos


def reducida(config: dict) -> dict:
    """Versión pequeña para pruebas y demostraciones rápidas. Sus cifras no se informan.

    Usa las semillas de desarrollo, de modo que nunca toca las confirmatorias.
    """
    copia = {seccion: dict(valores) for seccion, valores in config.items()}
    copia["diseno"].update(replicas=1, semilla_confirmatoria=copia["diseno"]["semilla_desarrollo"])
    copia["tamanos"].update(
        ajuste_buenas=60, ajuste_por_defecto=20, calibracion_buenas=120, prueba_buenas=60, prueba_por_defecto=15
    )
    copia["calibracion"].update(remuestreos=200)
    copia["perturbaciones"] = {"gradiente": [0.2], "foco": [0.8], "desenfoque": [1.2], "ruido": [4.0]}
    copia["pod"].update(piezas_por_defecto=60)
    copia["eficiencia"].update(piezas_buenas=[10, 50])
    copia["estacion"].update(piezas=12)
    return copia
