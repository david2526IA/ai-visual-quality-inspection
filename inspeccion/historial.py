"""Registro en disco de las ejecuciones de la estación y de sus fallos.

Cada ejecución (una sesión de la interfaz entre dos reinicios, o un turno lanzado desde
la línea de órdenes) es un fichero JSON independiente. Se reescribe tras cada pieza, de
modo que un cierre brusco no pierde lo ya procesado.
"""

import itertools
import json
import os
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path

from .estacion import Ciclo, resumen

CARPETA = Path(__file__).resolve().parent.parent / "salidas" / "historial"
EJECUCIONES_VISIBLES = 20  # las más recientes que se devuelven por defecto
# El reloj de Windows puede dar el mismo instante a dos llamadas seguidas: un contador
# deshace el empate y conserva el orden, y el número de proceso separa dos programas.
_ORDEN = itertools.count()


def es_fallo(ciclo: Ciclo) -> bool:
    """Cierto si la pieza no acabó donde le correspondía por su estado real.

    Una pieza retenida también cuenta: no se ha clasificado y exige intervención.
    """
    return ciclo.destino != ("aceptadas" if ciclo.defecto is None else "rechazadas")


class Ejecucion:
    """Acumula las piezas de una ejecución y las guarda."""

    def __init__(self, origen: str, carpeta: Path = CARPETA) -> None:
        """Prepara una ejecución nueva; no escribe nada hasta la primera pieza.

        Args:
            origen: ``"web"`` o ``"estacion"``.
            carpeta: dónde se guardan los ficheros.
        """
        inicio = datetime.now()
        self.origen = origen
        self.inicio = inicio.isoformat(timespec="seconds")
        self.ruta = carpeta / f"{inicio:%Y%m%d-%H%M%S-%f}-{next(_ORDEN):06d}-{os.getpid()}-{origen}.json"
        self._ciclos: list[Ciclo] = []
        self._inspectores: list[str] = []
        self._perturbaciones: list[str] = []
        self._fallos: list[dict] = []

    def anotar(self, ciclo: Ciclo, inspector: str, perturbacion: str = "ninguna") -> None:
        """Añade una pieza y reescribe el fichero.

        Args:
            ciclo: resultado de la pieza.
            inspector: nombre del inspector que decidió.
            perturbacion: descripción del fallo provocado, o ``"ninguna"``.

        Raises:
            OSError: si no se puede escribir.
        """
        self._ciclos.append(ciclo)
        if inspector not in self._inspectores:
            self._inspectores.append(inspector)
        if perturbacion not in self._perturbaciones:
            self._perturbaciones.append(perturbacion)
        if es_fallo(ciclo):
            self._fallos.append(
                {
                    "numero": len(self._ciclos),
                    "semilla": ciclo.semilla,  # permite reproducir la pieza
                    "defecto": ciclo.defecto,
                    "orden": ciclo.orden,
                    "destino": ciclo.destino,
                    "inspector": inspector,
                    "perturbacion": perturbacion,
                }
            )
        self._guardar()

    def datos(self) -> dict:
        """Contenido serializable de la ejecución."""
        return {
            "origen": self.origen,
            "inicio": self.inicio,
            "fin": datetime.now().isoformat(timespec="seconds"),
            "inspectores": self._inspectores,
            "perturbaciones": self._perturbaciones,
            "resumen": resumen(self._ciclos),
            "fallos": self._fallos,
        }

    def _guardar(self) -> None:
        """Escritura atómica: nunca queda un fichero a medias."""
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(self.datos(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temporal, self.ruta)


def listar(carpeta: Path = CARPETA, maximo: int = EJECUCIONES_VISIBLES) -> Sequence[dict]:
    """Ejecuciones guardadas, de la más reciente a la más antigua.

    Los ficheros ilegibles o incompletos se omiten: un registro dañado no debe impedir
    consultar los demás.
    """
    ejecuciones: list[dict] = []
    for ruta in sorted(carpeta.glob("*.json"), reverse=True):  # el nombre empieza por la fecha
        if len(ejecuciones) >= maximo:
            break
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(datos, dict) and {"inicio", "resumen", "fallos"} <= datos.keys():
            ejecuciones.append(datos)
    return ejecuciones
