"""Estadística del estudio: intervalos, comparaciones pareadas y curvas POD."""

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

Z95 = 1.959963984540054  # cuantil 0,975 de la normal estándar
ITERACIONES_MAXIMAS = 100
PENALIZACION = 1e-3  # regularización que mantiene finito el ajuste con separación perfecta


def wilson(aciertos: int, ensayos: int, z: float = Z95) -> tuple[float, float]:
    """Intervalo de Wilson para una proporción.

    A diferencia del intervalo normal, se comporta bien cerca de 0 y de 1, que es donde
    caen casi todas las tasas de este estudio.
    """
    if ensayos <= 0:
        raise ValueError("se necesita al menos un ensayo")
    if not 0 <= aciertos <= ensayos:
        raise ValueError("aciertos fuera de rango")
    p = aciertos / ensayos
    denominador = 1 + z * z / ensayos
    centro = (p + z * z / (2 * ensayos)) / denominador
    radio = z * math.sqrt(p * (1 - p) / ensayos + z * z / (4 * ensayos**2)) / denominador
    return max(0.0, centro - radio), min(1.0, centro + radio)


def proporcion(sucesos: np.ndarray) -> dict:
    """Resumen de un vector booleano: recuento, tasa e intervalo de Wilson."""
    sucesos = np.asarray(sucesos, dtype=bool)
    if sucesos.size == 0:
        return {"n": 0, "casos": 0, "tasa": None, "ic95": None}
    casos = int(sucesos.sum())
    return {
        "n": int(sucesos.size),
        "casos": casos,
        "tasa": casos / sucesos.size,
        "ic95": list(wilson(casos, int(sucesos.size))),
    }


def mcnemar(acierto_a: np.ndarray, acierto_b: np.ndarray) -> dict:
    """Prueba exacta de McNemar para dos métodos evaluados sobre las mismas piezas.

    Solo informan las piezas en las que los métodos discrepan: bajo la hipótesis nula,
    cada discrepancia favorece a uno u otro con probabilidad 1/2.

    Returns:
        ``solo_a``, ``solo_b`` (aciertos exclusivos) y ``p`` bilateral.
    """
    a, b = np.asarray(acierto_a, bool), np.asarray(acierto_b, bool)
    if a.shape != b.shape:
        raise ValueError("los métodos deben evaluarse sobre las mismas piezas")
    solo_a, solo_b = int((a & ~b).sum()), int((~a & b).sum())
    discrepancias = solo_a + solo_b
    p = 1.0 if discrepancias == 0 else float(stats.binomtest(solo_a, discrepancias, 0.5).pvalue)
    return {"solo_a": solo_a, "solo_b": solo_b, "p": p}


def holm(valores_p: list[float]) -> list[float]:
    """Corrección de Holm-Bonferroni: controla el error de familia sin ser tan conservadora."""
    orden = np.argsort(valores_p)
    m = len(valores_p)
    ajustados = [0.0] * m
    maximo = 0.0
    for posicion, indice in enumerate(orden):
        maximo = max(maximo, min(1.0, (m - posicion) * valores_p[indice]))
        ajustados[indice] = maximo
    return ajustados


@dataclass
class CurvaPOD:
    """Probabilidad de detección en función del tamaño: logística sobre ``ln(tamaño)``."""

    ordenada: float
    pendiente: float
    covarianza: np.ndarray  # 2 x 2, de (ordenada, pendiente)
    converge: bool

    def probabilidad(self, tamano: np.ndarray) -> np.ndarray:
        """POD estimada para cada tamaño."""
        eta = self.ordenada + self.pendiente * np.log(tamano)
        return 1 / (1 + np.exp(-eta))

    def banda(self, tamano: np.ndarray, z: float = Z95) -> tuple[np.ndarray, np.ndarray]:
        """Banda de confianza puntual obtenida en la escala del predictor lineal."""
        x = np.stack([np.ones_like(tamano), np.log(tamano)], axis=-1)
        eta = x @ np.array([self.ordenada, self.pendiente])
        error = np.sqrt(np.einsum("...i,ij,...j->...", x, self.covarianza, x))
        return 1 / (1 + np.exp(-(eta - z * error))), 1 / (1 + np.exp(-(eta + z * error)))

    def tamano_para(self, pod: float) -> float:
        """Tamaño con probabilidad de detección ``pod`` (``a50``, ``a90``...)."""
        if self.pendiente <= 0:
            return math.nan  # la detección no crece con el tamaño: no tiene sentido
        return math.exp((math.log(pod / (1 - pod)) - self.ordenada) / self.pendiente)

    def cota_superior(self, pod: float, confianza: float = 0.95) -> float:
        """Tamaño ``a_pod/confianza`` (p. ej. a90/95), por el método delta.

        Es el valor que se usa en ensayos no destructivos: con la confianza indicada,
        los defectos de ese tamaño se detectan al menos con probabilidad ``pod``.
        """
        estimado = self.tamano_para(pod)
        if math.isnan(estimado):
            return math.nan
        logit = math.log(pod / (1 - pod))
        gradiente = np.array([-1 / self.pendiente, -(logit - self.ordenada) / self.pendiente**2])
        error = math.sqrt(float(gradiente @ self.covarianza @ gradiente))
        return math.exp(math.log(estimado) + stats.norm.ppf(confianza) * error)


def ajustar_pod(tamanos: np.ndarray, detectado: np.ndarray) -> CurvaPOD:
    """Ajusta la curva POD por máxima verosimilitud (Newton-Raphson).

    Args:
        tamanos: tamaño de cada defecto, positivo.
        detectado: si cada defecto se detectó.
    """
    x = np.stack([np.ones(len(tamanos)), np.log(np.asarray(tamanos, float))], axis=-1)
    y = np.asarray(detectado, float)
    beta = np.zeros(2)
    regularizacion = PENALIZACION * np.eye(2)
    converge = False
    for _ in range(ITERACIONES_MAXIMAS):
        p = 1 / (1 + np.exp(-np.clip(x @ beta, -35, 35)))
        informacion = (x * (p * (1 - p))[:, None]).T @ x + regularizacion
        paso = np.linalg.solve(informacion, x.T @ (y - p) - regularizacion @ beta)
        beta = beta + paso
        if np.max(np.abs(paso)) < 1e-8:
            converge = True
            break
    p = 1 / (1 + np.exp(-np.clip(x @ beta, -35, 35)))
    informacion = (x * (p * (1 - p))[:, None]).T @ x + regularizacion
    return CurvaPOD(float(beta[0]), float(beta[1]), np.linalg.inv(informacion), converge)
