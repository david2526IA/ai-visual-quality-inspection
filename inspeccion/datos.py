"""Conjuntos de piezas y reparto de semillas.

La separación entre ajuste, calibración y prueba se garantiza por construcción: cada
conjunto ocupa un tramo propio de semillas dentro de su réplica, y cada réplica su
propio bloque. ``tests/test_datos.py`` comprueba que no hay solapes.
"""

from collections.abc import Callable

import numpy as np

from .escena import DEFECTOS, Escena, Pieza, sortear_pieza
from .vision import PiezaNoEncontrada, recortar

NO_VISTO = "rebaba"  # defecto que el detector supervisado no ve durante el ajuste
DEFECTOS_VISTOS = tuple(d for d in DEFECTOS if d != NO_VISTO)

# Desplazamiento de cada conjunto dentro del bloque de una réplica.
TRAMOS = {
    "ajuste": 0,
    "calibracion": 100_000,
    "prueba": 200_000,
    "deriva_referencia": 300_000,
    "deriva_calibracion": 400_000,
    "pod": 500_000,
    "estacion": 600_000,
    "demostracion": 700_000,
}
ANCHO_TRAMO = 100_000


def semilla_base(config: dict, replica: int, conjunto: str) -> int:
    """Primera semilla de un conjunto en una réplica confirmatoria."""
    diseno = config["diseno"]
    return diseno["semilla_confirmatoria"] + replica * diseno["salto_entre_replicas"] + TRAMOS[conjunto]


def lote(base: int, buenas: int, por_defecto: int = 0, defectos: tuple[str, ...] = DEFECTOS) -> list[Pieza]:
    """Piezas consecutivas desde ``base``: primero las buenas y después cada defecto.

    Raises:
        ValueError: si el lote no cabe en su tramo de semillas.
    """
    clases: list[str | None] = [None] * buenas + [d for d in defectos for _ in range(por_defecto)]
    if len(clases) > ANCHO_TRAMO:
        raise ValueError("el lote invadiría el tramo siguiente")
    return [sortear_pieza(base + i, d) for i, d in enumerate(clases)]


def lote_por_tamano(base: int, defecto: str, rango_mm: tuple[float, float], piezas: int) -> list[Pieza]:
    """Piezas con un defecto de tamaño repartido uniformemente en escala logarítmica.

    La escala logarítmica concentra muestras en los tamaños pequeños, que es donde la
    probabilidad de detección cambia.
    """
    rng = np.random.default_rng([base, 5])
    tamanos = np.exp(rng.uniform(np.log(rango_mm[0]), np.log(rango_mm[1]), piezas))
    return [sortear_pieza(base + i, defecto, tamano=float(t)) for i, t in enumerate(tamanos)]


def fotografiar(
    escena: Escena, piezas: list[Pieza], al_fotografiar: Callable[[], None] | None = None
) -> list[np.ndarray]:
    """Imágenes crudas de un lote, en el mismo orden.

    Args:
        escena: escena en la que se fotografían las piezas.
        piezas: piezas del lote.
        al_fotografiar: se llama después de cada imagen; sirve para mostrar el avance o
            para interrumpir un lote largo lanzando una excepción.
    """
    imagenes = []
    for pieza in piezas:
        imagenes.append(escena.fotografiar(pieza))
        if al_fotografiar is not None:
            al_fotografiar()
    return imagenes


def recortar_lote(imagenes: list[np.ndarray]) -> list[np.ndarray | None]:
    """Recortes alineados; ``None`` donde no se localiza la pieza (contará como rechazo)."""
    recortes: list[np.ndarray | None] = []
    for imagen in imagenes:
        try:
            recortes.append(recortar(imagen))
        except PiezaNoEncontrada:
            recortes.append(None)
    return recortes
