"""Iluminación: perturbaciones que la estropean y correcciones que intentan deshacerlo.

Las dos mitades viven juntas porque son el objeto central del estudio, pero son
independientes entre sí: las perturbaciones actúan sobre la **imagen cruda** de la
cámara y las correcciones sobre el **recorte alineado** de la pieza.

Convenio de coordenadas: ``x`` crece hacia la derecha, ``y`` hacia abajo, y ambas se
normalizan a [-1, 1] sobre la imagen o el recorte.
"""

from collections.abc import Callable

import cv2
import numpy as np

# ── Perturbaciones ──────────────────────────────────────────────────────────

PERTURBACIONES = ("gradiente", "foco", "desenfoque", "ruido")

FOCO_PICO = 1.2  # ganancia en el centro del foco
FOCO_SUELO = 0.7  # ganancia mínima lejos del foco (luz ambiente)
FOCO_DESCENTRADO = 0.5  # el centro del foco cae en [-0,5; 0,5] en cada eje


def _rejilla(alto: int, ancho: int) -> tuple[np.ndarray, np.ndarray]:
    """Coordenadas normalizadas ``(x, y)`` de cada píxel."""
    y, x = np.mgrid[-1 : 1 : alto * 1j, -1 : 1 : ancho * 1j]
    return x.astype(np.float32), y.astype(np.float32)


def perturbar(imagen: np.ndarray, tipo: str, nivel: float, semilla: int) -> np.ndarray:
    """Aplica una perturbación de intensidad ``nivel`` a una imagen RGB de 8 bits.

    La dirección del gradiente, el centro del foco y el ruido dependen de ``semilla``,
    de modo que cada pieza recibe una perturbación distinta pero repetible.

    Args:
        imagen: imagen ``alto x ancho x 3`` de tipo ``uint8``.
        tipo: uno de :data:`PERTURBACIONES`.
        nivel: intensidad, con el significado descrito en ``config/estudio.toml``.
        semilla: semilla de la pieza.

    Returns:
        Una imagen nueva del mismo tamaño y tipo; la original no se modifica.

    Raises:
        ValueError: si ``tipo`` no existe.
    """
    if tipo not in PERTURBACIONES:
        raise ValueError(f"Perturbación desconocida: {tipo}")
    # El tercer elemento de la semilla separa este generador del de la escena y la cámara.
    rng = np.random.default_rng([semilla, 4, PERTURBACIONES.index(tipo)])
    datos = imagen.astype(np.float32)
    alto, ancho = imagen.shape[:2]

    if tipo == "desenfoque":
        datos = cv2.GaussianBlur(datos, (0, 0), nivel)
    elif tipo == "ruido":
        datos = datos + rng.normal(0, nivel, datos.shape).astype(np.float32)
    elif tipo == "gradiente":
        x, y = _rejilla(alto, ancho)
        angulo = rng.uniform(0, 2 * np.pi)
        # La rampa alcanza su amplitud a media imagen y satura más allá.
        rampa = (np.cos(angulo) * x + np.sin(angulo) * y) / 0.5
        datos = datos * np.clip(1 + nivel * rampa, 1 - nivel, 1 + nivel)[..., None]
    else:  # foco: caída cuadrática desde un centro aleatorio, con saturación
        x, y = _rejilla(alto, ancho)
        cx, cy = rng.uniform(-FOCO_DESCENTRADO, FOCO_DESCENTRADO, 2)
        caida = FOCO_PICO - nivel * ((x - cx) ** 2 + (y - cy) ** 2)
        datos = datos * np.clip(caida, FOCO_SUELO, FOCO_PICO)[..., None]
    return np.clip(datos, 0, 255).astype(np.uint8)


# ── Correcciones ────────────────────────────────────────────────────────────

# Los píxeles que se apartan más de esta fracción de la mediana no son material liso
# (taladros, fondo, defectos oscuros) y se excluyen del primer ajuste.
CORTE_INICIAL = 0.30
# Tolerancias relativas de las iteraciones robustas: cada una descarta más atípicos.
TOLERANCIAS = (0.10, 0.05, 0.03)
MINIMO_PIXELES = 100  # por debajo, el ajuste no es fiable
NIVEL_MINIMO = 0.25  # suelo del divisor, como fracción de la mediana
SIGMA_HOMOMORFICA = 15.0  # píxeles: mucho mayor que un defecto, menor que la pieza
MARGEN_BORDE = 6  # píxeles que se ignoran junto al contorno de la pieza


class SinMaterial(RuntimeError):
    """El recorte no contiene suficiente material liso para estimar la iluminación."""


def zona_interior(forma: tuple[int, int], pieza_px: tuple[int, int]) -> tuple[slice, slice]:
    """Región central del recorte que cae dentro de la pieza, lejos de sus bordes.

    Args:
        forma: ``(alto, ancho)`` del recorte.
        pieza_px: ``(ancho, alto)`` de la pieza en píxeles.
    """
    alto, ancho = forma
    ancho_util = pieza_px[0] - 2 * MARGEN_BORDE
    alto_util = pieza_px[1] - 2 * MARGEN_BORDE
    x0, y0 = (ancho - ancho_util) // 2, (alto - alto_util) // 2
    return slice(y0, y0 + alto_util), slice(x0, x0 + ancho_util)


def _base_polinomica(x: np.ndarray, y: np.ndarray, grado: int) -> np.ndarray:
    """Columnas del polinomio bidimensional de grado 1 (plano) o 2 (cuadrático)."""
    columnas = [np.ones_like(x), x, y]
    if grado == 2:
        columnas += [x * x, x * y, y * y]
    return np.stack(columnas, axis=-1)


def ajustar_superficie(recorte: np.ndarray, zona: tuple[slice, slice], grado: int) -> tuple[np.ndarray, np.ndarray]:
    """Ajuste robusto de una superficie polinómica al nivel de gris del material.

    Se alternan mínimos cuadrados y descarte de píxeles que no siguen la superficie.
    Así un taladro o una mancha no arrastran la estimación.

    Returns:
        ``(coeficientes, superficie)``, con la superficie evaluada en todo el recorte
        (incluido el exterior de la pieza, donde pueden asomar rebabas).

    Raises:
        SinMaterial: si quedan menos de :data:`MINIMO_PIXELES` píxeles válidos.
    """
    x, y = _rejilla(*recorte.shape)
    base = _base_polinomica(x[zona], y[zona], grado)
    base = base.reshape(-1, base.shape[-1])
    valores = recorte[zona].astype(np.float32).ravel()
    mediana = np.median(valores)
    validos = np.abs(valores - mediana) < CORTE_INICIAL * mediana
    coeficientes = np.zeros(base.shape[1])
    for tolerancia in TOLERANCIAS:
        if validos.sum() < MINIMO_PIXELES:
            raise SinMaterial("recorte sin material suficiente")
        coeficientes = np.linalg.lstsq(base[validos], valores[validos], rcond=None)[0]
        ajuste = base @ coeficientes
        validos = np.abs(valores - ajuste) < tolerancia * np.abs(ajuste)
    return coeficientes, _base_polinomica(x, y, grado) @ coeficientes


def _nivel_global(recorte: np.ndarray, zona: tuple[slice, slice]) -> np.ndarray:
    """Un único nivel para toda la pieza (primera etapa del proyecto)."""
    return np.full(recorte.shape, np.median(recorte[zona]), np.float32)


def _nivel_plano(recorte: np.ndarray, zona: tuple[slice, slice]) -> np.ndarray:
    """Iluminación que varía linealmente: corrige rampas."""
    return ajustar_superficie(recorte, zona, 1)[1]


def _nivel_cuadratico(recorte: np.ndarray, zona: tuple[slice, slice]) -> np.ndarray:
    """Iluminación con curvatura: pretende corregir focos."""
    return ajustar_superficie(recorte, zona, 2)[1]


def _nivel_homomorfico(recorte: np.ndarray, zona: tuple[slice, slice]) -> np.ndarray:
    """Iluminación como componente de baja frecuencia, sin forma impuesta.

    Usa convolución normalizada: se suaviza ``imagen · máscara`` y se divide por la
    máscara suavizada, de modo que los huecos (taladros, defectos) no oscurecen la
    estimación. La máscara parte del ajuste cuadrático y se refina una vez.
    """
    datos = recorte.astype(np.float32)
    referencia = _nivel_cuadratico(recorte, zona)
    mascara = np.zeros_like(datos)
    for tolerancia in (0.15, 0.06):
        mascara[:] = 0
        mascara[zona] = (np.abs(datos[zona] - referencia[zona]) < tolerancia * referencia[zona]).astype(np.float32)
        if mascara.sum() < MINIMO_PIXELES:
            raise SinMaterial("recorte sin material suficiente")
        peso = cv2.GaussianBlur(mascara, (0, 0), SIGMA_HOMOMORFICA)
        suma = cv2.GaussianBlur(datos * mascara, (0, 0), SIGMA_HOMOMORFICA)
        # Donde casi no hay peso (lejos de la pieza) se conserva el ajuste cuadrático.
        referencia = np.where(peso > 1e-3, suma / np.maximum(peso, 1e-3), referencia).astype(np.float32)
    return referencia


CORRECCIONES: dict[str, Callable[[np.ndarray, tuple[slice, slice]], np.ndarray]] = {
    "global": _nivel_global,
    "plano": _nivel_plano,
    "cuadratica": _nivel_cuadratico,
    "homomorfica": _nivel_homomorfico,
}


def corregir(recorte: np.ndarray, correccion: str, pieza_px: tuple[int, int]) -> np.ndarray:
    """Divide el recorte por la iluminación estimada; el material liso queda cerca de 1.

    Args:
        recorte: pieza alineada en escala de grises.
        correccion: clave de :data:`CORRECCIONES`.
        pieza_px: ``(ancho, alto)`` de la pieza en píxeles.

    Raises:
        ValueError: si la corrección no existe.
        SinMaterial: si no se puede estimar la iluminación.
    """
    if correccion not in CORRECCIONES:
        raise ValueError(f"Corrección desconocida: {correccion}")
    zona = zona_interior(recorte.shape, pieza_px)
    mediana = float(np.median(recorte[zona]))
    if mediana <= 0:
        raise SinMaterial("recorte negro")
    nivel = np.maximum(CORRECCIONES[correccion](recorte, zona), NIVEL_MINIMO * mediana)
    return recorte.astype(np.float32) / nivel.astype(np.float32)
