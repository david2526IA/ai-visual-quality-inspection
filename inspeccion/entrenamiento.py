"""Datos para entrenar en otro equipo un detector que no cabe en este proyecto todavía.

Exporta los recortes alineados de la pieza, con su clase y su semilla, para que un
detector profundo se desarrolle sobre exactamente la misma entrada que los actuales.
No hace falta MuJoCo en la máquina que entrena.

Solo se usan las **semillas de desarrollo**. Las de un estudio confirmatorio del
detector profundo se fijarán en su propio preregistro y no se pueden exportar desde
aquí, para que nadie las vea antes de tiempo (ver ``entrenamiento/PENDIENTE.md``).
"""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

import numpy as np

from . import __version__
from .datos import DEFECTOS_VISTOS, fotografiar, lote, recortar_lote, semilla_base
from .escena import DEFECTOS, Escena, Pieza
from .vision import RECORTE

CARPETA = Path(__file__).resolve().parent.parent / "salidas" / "datos-entrenamiento"
MANIFIESTO = "manifiesto.json"
SIN_DEFECTO = "buena"


def configuracion_de_desarrollo(config: dict) -> dict:
    """Copia de la configuración cuyas semillas son las de desarrollo."""
    copia = {seccion: dict(valores) for seccion, valores in config.items()}
    copia["diseno"]["semilla_confirmatoria"] = copia["diseno"]["semilla_desarrollo"]
    return copia


def particiones(config: dict) -> dict[str, list[Pieza]]:
    """Piezas de cada partición, con el mismo reparto que usa el estudio.

    ``ajuste`` lleva buenas y los defectos visibles para el supervisado; ``calibracion``,
    solo buenas; ``prueba``, buenas y los cuatro defectos.
    """
    propia = configuracion_de_desarrollo(config)
    n = propia["tamanos"]
    return {
        "ajuste": lote(semilla_base(propia, 0, "ajuste"), n["ajuste_buenas"], n["ajuste_por_defecto"], DEFECTOS_VISTOS),
        "calibracion": lote(semilla_base(propia, 0, "calibracion"), n["calibracion_buenas"]),
        "prueba": lote(semilla_base(propia, 0, "prueba"), n["prueba_buenas"], n["prueba_por_defecto"], DEFECTOS),
    }


def exportar_datos(
    escena: Escena, config: dict, carpeta: Path = CARPETA, al_avanzar: Callable[[str], None] | None = None
) -> Path:
    """Escribe un ``.npz`` por partición y un manifiesto con sus huellas.

    Cada fichero contiene ``recorte`` (uint8, N × alto × ancho, sin corregir la luz),
    ``clase``, ``semilla`` y ``legible``. Una pieza que no se localiza conserva su
    fila, con el recorte a cero y ``legible`` falso: en el estudio cuenta como rechazo.

    Args:
        escena: escena en la que se fotografían las piezas.
        config: configuración (ver :mod:`inspeccion.config`).
        carpeta: destino.
        al_avanzar: recibe el nombre de cada partición antes de generarla.

    Returns:
        La ruta del manifiesto.
    """
    carpeta.mkdir(parents=True, exist_ok=True)
    resumen = {}
    for nombre, piezas in particiones(config).items():
        if al_avanzar is not None:
            al_avanzar(f"{nombre}: {len(piezas)} piezas")
        recortes = recortar_lote(fotografiar(escena, piezas))
        vacio = np.zeros((RECORTE[1], RECORTE[0]), np.uint8)
        clases = np.array([p.defecto or SIN_DEFECTO for p in piezas])
        ruta = carpeta / f"{nombre}.npz"
        np.savez_compressed(
            ruta,
            recorte=np.stack([vacio if r is None else r for r in recortes]),
            clase=clases,
            semilla=np.array([p.semilla for p in piezas], dtype=np.int64),
            legible=np.array([r is not None for r in recortes]),
        )
        resumen[nombre] = {
            "fichero": ruta.name,
            "piezas": len(piezas),
            "por_clase": {str(c): int(n) for c, n in zip(*np.unique(clases, return_counts=True), strict=True)},
            "ilegibles": sum(r is None for r in recortes),
            "primera_semilla": piezas[0].semilla,
            "sha256": hashlib.sha256(ruta.read_bytes()).hexdigest(),
        }
    manifiesto = carpeta / MANIFIESTO
    manifiesto.write_text(
        json.dumps(
            {
                "version": __version__,
                "semillas": "desarrollo",
                "recorte_alto_ancho": [RECORTE[1], RECORTE[0]],
                "tamanos": config["tamanos"],
                "particiones": resumen,
            },
            indent=1,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return manifiesto
