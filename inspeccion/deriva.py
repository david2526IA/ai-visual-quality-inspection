"""Monitor de deriva: decide si la imagen se parece a aquellas con las que se calibró.

Los detectores responden «¿es esta pieza distinta de una buena?». Cuando cambia la
iluminación, todas las piezas parecen distintas y la línea las rechaza. El monitor
responde otra pregunta, previa: «¿siguen siendo válidas las condiciones?».

Describe cada **recorte sin corregir** con unos pocos rasgos de iluminación y enfoque,
mide su distancia de Mahalanobis a las piezas buenas de referencia y fija el umbral con
calibración conforme. Si se supera, la pieza no se juzga: se retiene para revisión.

Limitación conocida: es sensible también a cambios inofensivos (por ejemplo, un cambio
global de intensidad que la normalización cancela). Prefiere retener de más.
"""

import cv2
import numpy as np

from .calibracion import umbral_conforme
from .iluminacion import SinMaterial, ajustar_superficie, zona_interior
from .vision import pieza_en_pixeles

NOMBRES_RASGOS = (
    "nivel",
    "pendiente_x",
    "pendiente_y",
    "curvatura_x",
    "curvatura_xy",
    "curvatura_y",
    "residuo",
    "nitidez",
)
DISTANCIA_SIN_MATERIAL = float("inf")  # un recorte ilegible siempre es deriva


def rasgos(recorte: np.ndarray) -> np.ndarray:
    """Rasgos de iluminación y enfoque de un recorte alineado sin corregir.

    Returns:
        Vector con los valores de :data:`NOMBRES_RASGOS`. Pendientes, curvaturas y
        residuo van divididos por el nivel para no depender de la intensidad global.

    Raises:
        SinMaterial: si no hay material liso suficiente.
    """
    zona = zona_interior(recorte.shape, pieza_en_pixeles())
    coeficientes, superficie = ajustar_superficie(recorte, zona, 2)
    nivel = float(np.median(recorte[zona]))
    if nivel <= 0:
        raise SinMaterial("recorte negro")
    diferencia = recorte[zona].astype(np.float32) - superficie[zona]
    # Residuo y nitidez usan medianas para que un defecto aislado apenas influya.
    residuo = float(np.median(np.abs(diferencia))) / nivel
    laplaciano = cv2.Laplacian(recorte.astype(np.float32), cv2.CV_32F)
    # La nitidez se mide en el contorno de la pieza, donde siempre hay un borde marcado.
    nitidez = float(np.percentile(np.abs(laplaciano), 98)) / nivel
    return np.array([nivel / 255, *(coeficientes[1:] / nivel), residuo, nitidez], dtype=np.float64)


class MonitorDeriva:
    """Distancia de Mahalanobis a las condiciones de referencia."""

    def ajustar(
        self, recortes_referencia: list[np.ndarray], recortes_calibracion: list[np.ndarray], alfa: float
    ) -> "MonitorDeriva":
        """Aprende la referencia y fija el umbral.

        Args:
            recortes_referencia: piezas buenas para estimar media y covarianza.
            recortes_calibracion: otras piezas buenas para fijar el umbral.
            alfa: tasa de falsas alarmas tolerada.

        Returns:
            El propio monitor, ya listo.

        Raises:
            ValueError: si hay tan pocas piezas de calibración que el umbral sería
                infinito y el monitor nunca avisaría.
        """
        datos = np.stack([rasgos(r) for r in recortes_referencia])
        self.media = datos.mean(axis=0)
        covarianza = np.cov(datos, rowvar=False)
        # Regularización pequeña: evita invertir una matriz casi singular.
        covarianza += np.diag(1e-3 * np.diag(covarianza) + 1e-12)
        self.precision = np.linalg.inv(covarianza)
        self.umbral = umbral_conforme(self.puntuar_lote(recortes_calibracion), alfa)
        if not np.isfinite(self.umbral):
            raise ValueError(f"{len(recortes_calibracion)} piezas no bastan para garantizar alfa={alfa}")
        return self

    def puntuar(self, recorte: np.ndarray) -> float:
        """Distancia al cuadrado; cuanto mayor, menos se parece a la referencia."""
        try:
            desvio = rasgos(recorte) - self.media
        except SinMaterial:
            return DISTANCIA_SIN_MATERIAL
        return float(desvio @ self.precision @ desvio)

    def puntuar_lote(self, recortes: list[np.ndarray]) -> np.ndarray:
        """Distancias de varios recortes."""
        return np.array([self.puntuar(r) for r in recortes])

    def hay_deriva(self, recorte: np.ndarray) -> bool:
        """``True`` si la pieza debe retenerse en vez de juzgarse."""
        return self.puntuar(recorte) > self.umbral
