"""Tres detectores sobre la vista canónica. Puntuación alta significa pieza sospechosa.

========================  ===========================  ===============================
Detector                  Qué necesita para ajustarse  Idea
========================  ===========================  ===============================
:class:`Diferencia`       piezas buenas                restar una pieza patrón
:class:`Estadistico`      piezas buenas                z por píxel (inspirado en PaDiM)
:class:`Supervisado`      buenas y defectuosas         bosque aleatorio sobre rasgos
========================  ===========================  ===============================

Todos exponen la misma interfaz: ``puntuar``, ``puntuar_lote`` y ``mapa``. Ninguno
decide: el umbral lo fija :mod:`inspeccion.calibracion`.

Referencias: Defard et al., PaDiM, arXiv:2011.08785; Roth et al., PatchCore,
arXiv:2106.08265 (comparación profunda prevista para la GPU de 24 GB).
"""

import cv2
import numpy as np
from sklearn.ensemble import RandomForestClassifier

SIGMA_PIXEL = 1.0  # suavizado previo que atenúa el ruido del sensor
SIGMA_MAPA = 1.5  # suavizado del mapa z: un defecto ocupa varios píxeles
PIXELES_MAXIMOS = 25  # la puntuación estadística promedia los 25 píxeles más anómalos


def _suavizar(imagen: np.ndarray) -> np.ndarray:
    """Suavizado gaussiano ligero."""
    return cv2.GaussianBlur(imagen, (0, 0), SIGMA_PIXEL)


def _regiones(mascara: np.ndarray) -> np.ndarray:
    """Áreas de las regiones conectadas, de mayor a menor."""
    _, _, datos, _ = cv2.connectedComponentsWithStats(mascara.astype(np.uint8), 8)
    return np.sort(datos[1:, cv2.CC_STAT_AREA])[::-1]  # la fila 0 es el fondo


class Detector:
    """Interfaz común de los detectores."""

    nombre: str
    escala_mapa: float  # valor del mapa que se pinta como anomalía máxima

    def puntuar(self, vista: np.ndarray) -> float:
        """Puntuación de una vista canónica."""
        raise NotImplementedError

    def mapa(self, vista: np.ndarray) -> np.ndarray:
        """Anomalía por píxel, para explicar la decisión."""
        raise NotImplementedError

    def puntuar_lote(self, vistas: np.ndarray) -> np.ndarray:
        """Puntuaciones de varias vistas."""
        return np.array([self.puntuar(v) for v in vistas])


class Diferencia(Detector):
    """Referencia clásica: área de la mayor región que se aparta de una pieza patrón."""

    nombre = "diferencia"
    escala_mapa = 0.30
    UMBRAL_PIXEL = 0.12  # fracción del nivel del material
    GRADIENTE_BORDE = 0.5  # módulo de Sobel a partir del cual un píxel se considera borde

    def ajustar(self, buenas: np.ndarray) -> "Diferencia":
        """Construye el patrón como mediana de piezas buenas y la máscara de píxeles válidos."""
        self.patron = _suavizar(np.median(buenas, axis=0).astype(np.float32))
        # Los bordes de la pieza y de los taladros oscilan por el muestreo: se excluyen.
        bordes = np.hypot(cv2.Sobel(self.patron, cv2.CV_32F, 1, 0), cv2.Sobel(self.patron, cv2.CV_32F, 0, 1))
        self.valido = cv2.dilate((bordes > self.GRADIENTE_BORDE).astype(np.uint8), np.ones((5, 5), np.uint8)) == 0
        return self

    def mapa(self, vista: np.ndarray) -> np.ndarray:
        """Diferencia absoluta con el patrón, anulada en los bordes."""
        return np.abs(_suavizar(vista) - self.patron) * self.valido

    def puntuar(self, vista: np.ndarray) -> float:
        """Área en píxeles de la mayor región distinta."""
        mascara = cv2.morphologyEx(
            (self.mapa(vista) > self.UMBRAL_PIXEL).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)
        )
        areas = _regiones(mascara)
        return float(areas[0]) if areas.size else 0.0


class Estadistico(Detector):
    """Modelo gaussiano independiente por píxel, ajustado solo con piezas buenas."""

    nombre = "estadistico"
    escala_mapa = 10.0
    SIGMA_MINIMA = 0.025  # evita que píxeles casi constantes den z enormes por puro ruido

    def ajustar(self, buenas: np.ndarray) -> "Estadistico":
        """Estima media y desviación de cada píxel."""
        suaves = np.stack([_suavizar(v) for v in buenas])
        self.media = suaves.mean(axis=0)
        # La dilatación tolera un píxel de error de alineación en los bordes.
        self.sigma = cv2.dilate(suaves.std(axis=0), np.ones((3, 3), np.uint8)) + self.SIGMA_MINIMA
        return self

    def mapa(self, vista: np.ndarray) -> np.ndarray:
        """Valor absoluto de z en cada píxel."""
        return np.abs(_suavizar(vista) - self.media) / self.sigma

    def puntuar(self, vista: np.ndarray) -> float:
        """Media de los píxeles más anómalos del mapa suavizado."""
        z = cv2.GaussianBlur(self.mapa(vista), (0, 0), SIGMA_MAPA)
        return float(np.partition(z.ravel(), -PIXELES_MAXIMOS)[-PIXELES_MAXIMOS:].mean())


class Supervisado(Detector):
    """Bosque aleatorio sobre rasgos resumidos de los dos mapas anteriores."""

    nombre = "supervisado"
    escala_mapa = Estadistico.escala_mapa
    PERCENTILES = (99.0, 99.8, 99.97)
    UMBRALES_DIFERENCIA = (0.07, 0.12, 0.22)
    UMBRALES_Z = (2.5, 4.0, 7.0)
    ARBOLES = 300

    def __init__(self, diferencia: Diferencia, estadistico: Estadistico, semilla: int = 0) -> None:
        """Recibe los dos detectores base ya ajustados."""
        self.diferencia = diferencia
        self.estadistico = estadistico
        # Un solo hilo: resultados idénticos entre ejecuciones y equipos.
        self.bosque = RandomForestClassifier(
            n_estimators=self.ARBOLES, min_samples_leaf=2, random_state=semilla, n_jobs=1
        )

    def rasgos(self, vista: np.ndarray) -> np.ndarray:
        """Percentiles, máximos y áreas de las regiones anómalas a varios umbrales."""
        d = self.diferencia.mapa(vista)
        z = cv2.GaussianBlur(self.estadistico.mapa(vista), (0, 0), SIGMA_MAPA)
        rasgos: list[float] = []
        for mapa, umbrales in ((d, self.UMBRALES_DIFERENCIA), (z, self.UMBRALES_Z)):
            rasgos.extend(np.percentile(mapa, self.PERCENTILES))
            rasgos.append(float(mapa.max()))
            for umbral in umbrales:
                areas = _regiones(mapa > umbral)
                rasgos.extend((areas[:2].tolist() + [0, 0])[:2])  # las dos mayores, con ceros si faltan
                rasgos.append(float(areas.sum()))
        return np.asarray(rasgos, dtype=np.float32)

    def ajustar(self, vistas: np.ndarray, defectuosa: np.ndarray) -> "Supervisado":
        """Entrena el bosque.

        Args:
            vistas: vistas canónicas de ajuste.
            defectuosa: vector booleano con la etiqueta de cada vista.
        """
        self.bosque.fit(np.stack([self.rasgos(v) for v in vistas]), defectuosa)
        return self

    def mapa(self, vista: np.ndarray) -> np.ndarray:
        """El bosque no localiza: se muestra el mapa z como explicación aproximada."""
        return self.estadistico.mapa(vista)

    def puntuar(self, vista: np.ndarray) -> float:
        """Probabilidad de defecto según el bosque."""
        return float(self.puntuar_lote(vista[None])[0])

    def puntuar_lote(self, vistas: np.ndarray) -> np.ndarray:
        """Probabilidades de varias vistas en una sola llamada al bosque."""
        return self.bosque.predict_proba(np.stack([self.rasgos(v) for v in vistas]))[:, 1]
