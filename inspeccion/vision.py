"""Localiza la pieza en la imagen y la lleva a una vista canónica comparable.

Los detectores no ven la imagen de la cámara, sino una **vista canónica**: la pieza
centrada, alineada con los ejes, en gris y dividida por la iluminación estimada. Así
un mismo píxel corresponde siempre al mismo punto físico de la pieza.

Supuestos, válidos para esta estación:
    * fondo oscuro y pieza clara;
    * una sola pieza en el campo de visión;
    * giro inferior a ±45°, porque el contorno rectangular no distingue más.
"""

import cv2
import numpy as np

from . import cotas as c
from .iluminacion import SinMaterial, corregir

RECORTE = (192, 136)  # ancho, alto: la pieza ocupa unos 166 x 111 px y sobra margen para rebabas
UMBRAL_FONDO = 60  # nivel de gris mínimo para separar la pieza de la cinta oscura
FRACCION_OTSU = 0.8  # el umbral se relaja respecto a Otsu para no perder zonas en sombra
LADO_APERTURA = 21  # píxeles: mayor que una rebaba, mucho menor que la pieza
AREA_ADMISIBLE = (0.6, 1.6)  # fracción del área esperada que se acepta como "la pieza"


class PiezaNoEncontrada(RuntimeError):
    """No hay en la imagen una región con el tamaño de la pieza."""


def pieza_en_pixeles() -> tuple[int, int]:
    """Largo y ancho de la pieza en píxeles de la cámara de inspección."""
    escala = c.metros_por_pixel()
    return int(c.PIEZA[0] / escala), int(c.PIEZA[1] / escala)


def localizar(imagen: np.ndarray) -> tuple[tuple[float, float], float]:
    """Encuentra la pieza.

    Args:
        imagen: imagen RGB de la cámara de inspección.

    Returns:
        ``(centro, angulo)``: centro en píxeles y giro en grados, en coordenadas de
        imagen (eje Y hacia abajo), con el lado largo en (-90, 90].

    Raises:
        PiezaNoEncontrada: si no hay una región compatible con el tamaño de la pieza.
    """
    gris = cv2.cvtColor(imagen, cv2.COLOR_RGB2GRAY)
    otsu, _ = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, mascara = cv2.threshold(gris, max(UMBRAL_FONDO, FRACCION_OTSU * otsu), 255, cv2.THRESH_BINARY)
    contornos, _ = cv2.findContours(mascara, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contornos:
        raise PiezaNoEncontrada("imagen sin regiones claras")
    mayor = max(contornos, key=cv2.contourArea)
    esperado = c.PIEZA[0] * c.PIEZA[1] / c.metros_por_pixel() ** 2
    minimo, maximo = (fraccion * esperado for fraccion in AREA_ADMISIBLE)
    if not minimo < cv2.contourArea(mayor) < maximo:
        raise PiezaNoEncontrada(f"área {cv2.contourArea(mayor):.0f} px, esperada {esperado:.0f} px")
    # Se rellenan los taladros antes de ajustar el rectángulo.
    lleno = np.zeros_like(mascara)
    cv2.drawContours(lleno, [mayor], -1, 255, cv2.FILLED)
    # La apertura recorta salientes estrechos para que una rebaba no desplace el ajuste.
    nucleo = cv2.getStructuringElement(cv2.MORPH_RECT, (LADO_APERTURA, LADO_APERTURA))
    abierto = cv2.morphologyEx(lleno, cv2.MORPH_OPEN, nucleo)
    contornos, _ = cv2.findContours(abierto, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contornos:
        raise PiezaNoEncontrada("región demasiado estrecha")
    centro, (ancho, alto), angulo = cv2.minAreaRect(max(contornos, key=cv2.contourArea))
    if ancho < alto:  # OpenCV no garantiza cuál es el lado largo
        angulo += 90
    angulo = (angulo + 90) % 180 - 90
    return centro, float(angulo)


def recortar(imagen: np.ndarray) -> np.ndarray:
    """Recorte alineado de la pieza en gris, todavía sin corregir la iluminación.

    Raises:
        PiezaNoEncontrada: si no se puede localizar la pieza.
    """
    centro, angulo = localizar(imagen)
    matriz = cv2.getRotationMatrix2D(centro, angulo, 1.0)
    # Traslada el centro de la pieza al centro del recorte.
    matriz[:, 2] += np.array((RECORTE[0] / 2, RECORTE[1] / 2)) - np.array(centro)
    gris = cv2.cvtColor(imagen, cv2.COLOR_RGB2GRAY)
    return cv2.warpAffine(gris, matriz, RECORTE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def normalizar(recorte: np.ndarray, correccion: str = "plano") -> np.ndarray:
    """Convierte un recorte en vista canónica con la corrección de luz indicada.

    Raises:
        PiezaNoEncontrada: si el recorte no contiene material suficiente.
    """
    try:
        return corregir(recorte, correccion, pieza_en_pixeles())
    except SinMaterial as error:
        raise PiezaNoEncontrada(str(error)) from error


def rectificar(imagen: np.ndarray, correccion: str = "plano") -> np.ndarray:
    """Vista canónica de la pieza: localizar, alinear y corregir la iluminación.

    Args:
        imagen: imagen RGB de la cámara de inspección.
        correccion: ``global``, ``plano``, ``cuadratica`` u ``homomorfica``.

    Returns:
        Matriz ``float32`` de :data:`RECORTE` (alto x ancho) con el material cerca de 1.

    Raises:
        PiezaNoEncontrada: si no se puede localizar la pieza.
    """
    return normalizar(recortar(imagen), correccion)
