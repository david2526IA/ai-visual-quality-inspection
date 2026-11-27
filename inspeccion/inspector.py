"""El inspector: convierte una imagen de la cámara en una orden para la línea.

Flujo de una decisión::

    imagen ──► localizar y recortar ──► ¿deriva? ──sí──► REVISAR (se retiene la pieza)
                                            │no
                                            ▼
                     corregir la luz ──► puntuar ──► ¿> umbral? ──► RECHAZAR / ACEPTAR

Ante cualquier duda (pieza ilegible) la orden nunca es aceptar.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

from .calibracion import umbral_conforme
from .datos import DEFECTOS_VISTOS, fotografiar, lote, recortar_lote, semilla_base
from .deriva import MonitorDeriva
from .detectores import Detector, Diferencia, Estadistico, Supervisado
from .escena import Escena
from .vision import PiezaNoEncontrada, normalizar, recortar

ACEPTAR, RECHAZAR, REVISAR = "aceptar", "rechazar", "revisar"
NOMBRES_DETECTORES = ("diferencia", "estadistico", "supervisado")
PUNTUACION_ILEGIBLE = float("inf")


def vistas_de(recortes: list[np.ndarray | None], correccion: str) -> list[np.ndarray | None]:
    """Vistas canónicas de varios recortes; ``None`` si no se puede obtener."""
    vistas: list[np.ndarray | None] = []
    for recorte in recortes:
        try:
            vistas.append(None if recorte is None else normalizar(recorte, correccion))
        except PiezaNoEncontrada:
            vistas.append(None)
    return vistas


def puntuar_vistas(detector: Detector, vistas: list[np.ndarray | None]) -> np.ndarray:
    """Puntúa un lote. Las piezas ilegibles reciben puntuación infinita (se rechazan)."""
    puntuaciones = np.full(len(vistas), PUNTUACION_ILEGIBLE)
    legibles = [i for i, v in enumerate(vistas) if v is not None]
    if legibles:
        puntuaciones[legibles] = detector.puntuar_lote(np.stack([vistas[i] for i in legibles]))
    return puntuaciones


def ajustar_detectores(vistas: list[np.ndarray], defectuosa: np.ndarray, semilla: int = 0) -> dict[str, Detector]:
    """Ajusta los tres detectores con las mismas vistas.

    Los dos primeros usan solo las buenas; el supervisado, todas.

    Args:
        vistas: vistas canónicas de ajuste, todas legibles.
        defectuosa: etiqueta booleana de cada vista.
        semilla: semilla del bosque aleatorio.
    """
    datos = np.stack(vistas)
    buenas = datos[~defectuosa]
    diferencia = Diferencia().ajustar(buenas)
    estadistico = Estadistico().ajustar(buenas)
    supervisado = Supervisado(diferencia, estadistico, semilla).ajustar(datos, defectuosa)
    return {d.nombre: d for d in (diferencia, estadistico, supervisado)}


@dataclass
class Decision:
    """Resultado de inspeccionar una pieza, con lo necesario para explicarlo."""

    orden: str  # ACEPTAR, RECHAZAR o REVISAR
    motivo: str
    puntuacion: float | None = None
    umbral: float | None = None
    deriva: float | None = None  # distancia del monitor, si está activo
    umbral_deriva: float | None = None
    vista: np.ndarray | None = None
    mapa: np.ndarray | None = None  # anomalía en [0, 1]
    latencia_ms: float = 0.0


@dataclass
class Inspector:
    """Combinación concreta de corrección, detector, umbral y monitor."""

    correccion: str
    detector: Detector
    umbral: float
    monitor: MonitorDeriva | None = None

    @property
    def nombre(self) -> str:
        """Nombre corto para informes."""
        return f"{self.detector.nombre}+{self.correccion}{'+monitor' if self.monitor else ''}"

    def decidir(self, imagen: np.ndarray, explicar: bool = False) -> Decision:
        """Inspecciona una imagen.

        Args:
            imagen: imagen RGB de la cámara de inspección.
            explicar: calcula también la vista y el mapa de anomalía (para la interfaz).
        """
        inicio = time.perf_counter()
        try:
            recorte = recortar(imagen)
            deriva = self.monitor.puntuar(recorte) if self.monitor else None
            retener = deriva is not None and deriva > self.monitor.umbral
            vista = normalizar(recorte, self.correccion)
        except PiezaNoEncontrada as error:
            orden = REVISAR if self.monitor else RECHAZAR
            return Decision(orden, f"pieza ilegible: {error}", latencia_ms=(time.perf_counter() - inicio) * 1000)
        puntuacion = self.detector.puntuar(vista)
        if retener:
            orden, motivo = REVISAR, "las condiciones de imagen se salen de la calibración"
        elif puntuacion > self.umbral:
            orden, motivo = RECHAZAR, "la puntuación supera el umbral"
        else:
            orden, motivo = ACEPTAR, "la puntuación no supera el umbral"
        decision = Decision(
            orden,
            motivo,
            float(puntuacion),
            float(self.umbral),
            deriva,
            self.monitor.umbral if self.monitor else None,
            latencia_ms=(time.perf_counter() - inicio) * 1000,
        )
        if explicar:
            decision.vista = vista
            decision.mapa = np.clip(self.detector.mapa(vista) / self.detector.escala_mapa, 0, 1)
        return decision


@dataclass
class Banco:
    """Todo lo ajustado en una sesión, listo para montar inspectores sin repetir trabajo."""

    detectores: dict[str, dict[str, Detector]]  # corrección → nombre → detector
    umbrales: dict[str, dict[str, float]]
    monitor: MonitorDeriva

    def inspector(self, detector: str, correccion: str, con_monitor: bool) -> Inspector:
        """Monta un inspector con la combinación pedida."""
        return Inspector(
            correccion,
            self.detectores[correccion][detector],
            self.umbrales[correccion][detector],
            self.monitor if con_monitor else None,
        )


def preparar_banco(
    escena: Escena,
    config: dict,
    correcciones: tuple[str, ...],
    replica: int = 0,
    al_avanzar: Callable[[str], None] | None = None,
) -> Banco:
    """Ajusta detectores, umbrales y monitor a partir de piezas simuladas nuevas.

    Args:
        escena: escena en la que se fotografían las piezas.
        config: configuración (ver :mod:`inspeccion.config`).
        correcciones: correcciones de iluminación a preparar.
        replica: bloque de semillas que se usa.
        al_avanzar: recibe una descripción de lo que se está haciendo, tras cada
            fotografía y antes de cada ajuste; si lanza una excepción, la preparación
            se abandona.
    """
    tamanos = config["tamanos"]
    alfa = config["calibracion"]["alfa"]
    ajuste = lote(
        semilla_base(config, replica, "ajuste"),
        tamanos["ajuste_buenas"],
        tamanos["ajuste_por_defecto"],
        DEFECTOS_VISTOS,
    )
    # Ajuste, y tres conjuntos del tamaño de la calibración: calibración y monitor (dos).
    total = len(ajuste) + 3 * tamanos["calibracion_buenas"]
    hechas = 0

    def avisar(tarea: str) -> None:
        if al_avanzar is not None:
            al_avanzar(tarea)

    def contar() -> None:
        nonlocal hechas
        hechas += 1
        avisar(f"fotografía {hechas} de {total}")

    etiquetas = np.array([p.defecto is not None for p in ajuste])
    recortes_ajuste = recortar_lote(fotografiar(escena, ajuste, contar))
    calibracion = lote(semilla_base(config, replica, "calibracion"), tamanos["calibracion_buenas"])
    recortes_calibracion = recortar_lote(fotografiar(escena, calibracion, contar))

    detectores, umbrales = {}, {}
    for numero, correccion in enumerate(correcciones, start=1):
        avisar(f"ajustando detectores, corrección {numero} de {len(correcciones)}")
        vistas = vistas_de(recortes_ajuste, correccion)
        legibles = [i for i, v in enumerate(vistas) if v is not None]
        detectores[correccion] = ajustar_detectores([vistas[i] for i in legibles], etiquetas[legibles], replica)
        vistas_cal = vistas_de(recortes_calibracion, correccion)
        umbrales[correccion] = {
            nombre: umbral_conforme(puntuar_vistas(d, vistas_cal), alfa) for nombre, d in detectores[correccion].items()
        }

    def recortes_buenos(conjunto: str) -> list[np.ndarray]:
        piezas = lote(semilla_base(config, replica, conjunto), tamanos["calibracion_buenas"])
        return [r for r in recortar_lote(fotografiar(escena, piezas, contar)) if r is not None]

    referencia = recortes_buenos("deriva_referencia")
    ajenas = recortes_buenos("deriva_calibracion")
    avisar("ajustando el monitor de deriva")
    monitor = MonitorDeriva().ajustar(referencia, ajenas, config["calibracion"]["alfa_deriva"])
    return Banco(detectores, umbrales, monitor)
