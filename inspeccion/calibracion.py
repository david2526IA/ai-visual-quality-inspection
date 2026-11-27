"""Umbrales de decisión con garantía estadística (predicción conforme por partición).

Idea: si las puntuaciones de ``n`` piezas buenas de calibración y la de una pieza buena
nueva son **intercambiables**, la posición de la nueva entre todas es uniforme. Tomando
como umbral la estadística de orden ``k = ceil((n + 1)(1 - alfa))``, la probabilidad de
que una pieza buena nueva lo supere es como mucho ``alfa``.

La garantía es *marginal*: promedia sobre las posibles muestras de calibración. Para una
muestra concreta, la tasa de falsos rechazos es aleatoria y, con puntuaciones continuas,
sigue una distribución Beta(n + 1 - k, k). La garantía desaparece si cambian las
condiciones (por ejemplo, la iluminación): eso es lo que vigila :mod:`inspeccion.deriva`.

Referencias: Vovk, Gammerman y Shafer, *Algorithmic Learning in a Random World* (2005);
Angelopoulos y Bates, arXiv:2107.07511.
"""

import math

import numpy as np
from scipy import stats
from scipy.stats.distributions import rv_frozen


def rango_conforme(n: int, alfa: float) -> int:
    """Posición (desde 1) de la estadística de orden que sirve de umbral."""
    if n <= 0:
        raise ValueError("se necesita al menos una pieza de calibración")
    if not 0 < alfa < 1:
        raise ValueError("alfa debe estar entre 0 y 1")
    # El margen evita que un error de redondeo suba un entero exacto al siguiente.
    return math.ceil((n + 1) * (1 - alfa) - 1e-9)


def umbral_conforme(puntuaciones_buenas: np.ndarray, alfa: float) -> float:
    """Umbral que garantiza falsos rechazos ``<= alfa``; se rechaza si se supera.

    Args:
        puntuaciones_buenas: puntuaciones de piezas buenas no usadas para ajustar.
        alfa: tasa de falsos rechazos tolerada.

    Returns:
        El umbral. Es infinito si hay muy pocas piezas para garantizar ``alfa``
        (menos de ``1/alfa - 1``): en ese caso no se puede rechazar nada con garantía.
    """
    ordenadas = np.sort(np.asarray(puntuaciones_buenas, dtype=float))
    k = rango_conforme(len(ordenadas), alfa)
    return math.inf if k > len(ordenadas) else float(ordenadas[k - 1])


def distribucion_teorica(n: int, alfa: float) -> rv_frozen:
    """Distribución de la tasa de falsos rechazos condicionada a la muestra de calibración.

    Exacta para puntuaciones continuas; con empates, la tasa real es menor o igual.
    """
    k = rango_conforme(n, alfa)
    if k > n:
        raise ValueError("calibración demasiado pequeña para ese alfa")
    return stats.beta(n + 1 - k, k)


def cobertura_empirica(
    puntuaciones_buenas: np.ndarray, n: int, alfa: float, repeticiones: int, semilla: int = 0
) -> np.ndarray:
    """Tasa de falsos rechazos observada al repetir la partición calibración/prueba.

    En cada repetición se barajan las puntuaciones, ``n`` fijan el umbral y el resto se
    usa para medir. Comprueba empíricamente la garantía sin volver a renderizar.

    Returns:
        Vector con una tasa por repetición.
    """
    puntuaciones = np.asarray(puntuaciones_buenas, dtype=float)
    if len(puntuaciones) <= n:
        raise ValueError("el conjunto debe ser mayor que la muestra de calibración")
    rng = np.random.default_rng(semilla)
    tasas = np.empty(repeticiones)
    for i in range(repeticiones):
        barajadas = rng.permutation(puntuaciones)
        umbral = umbral_conforme(barajadas[:n], alfa)
        tasas[i] = np.mean(barajadas[n:] > umbral)
    return tasas
