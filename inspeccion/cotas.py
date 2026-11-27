"""Cotas de la pieza y de la estación, en metros.

Fuente única de medidas: las usan la simulación (:mod:`inspeccion.escena`) y el CAD
(``cad/estacion_freecad.py``). Convenio de ejes: X avanza con la cinta, Y es
transversal (hacia la bandeja de rechazo) y Z apunta hacia arriba.
"""

from math import radians, tan

# ── Pieza inspeccionada ─────────────────────────────────────────────────────
PIEZA = (0.060, 0.040, 0.008)  # largo (X), ancho (Y), alto (Z)
TALADROS = ((-0.018, 0.010), (0.018, 0.010), (0.018, -0.010))  # centros respecto al centro de la pieza
RADIO_TALADRO = 0.004

# ── Cinta transportadora ────────────────────────────────────────────────────
CINTA_X = (-0.25, 0.23)  # inicio y fin de la banda
CINTA_SEMIANCHO = 0.060
CINTA_Z = 0.050  # altura de la cara superior
VELOCIDAD_CINTA = 0.10  # m/s

# ── Cámara cenital ──────────────────────────────────────────────────────────
CAMARA_ALTURA = 0.25  # distancia a la cinta
CAMARA_FOVY = 26.0  # campo de visión vertical, en grados
IMAGEN = 320  # lado de la imagen cuadrada, en píxeles

# ── Empujador de rechazo ────────────────────────────────────────────────────
EMPUJADOR_X = 0.12  # posición aguas abajo de la cámara
EMPUJADOR_REPOSO_Y = -0.085  # fuera de la banda
EMPUJADOR_CARRERA = 0.140  # recorrido total
EMPUJADOR_PALA = (0.090, 0.006, 0.020)  # ancho (X), grosor (Y), alto (Z)


def metros_por_pixel() -> float:
    """Escala de la imagen en el plano superior de la pieza (proyección cenital).

    Se calcula en la cara superior porque es donde están los defectos.
    """
    distancia = CAMARA_ALTURA - PIEZA[2]
    return 2 * distancia * tan(radians(CAMARA_FOVY) / 2) / IMAGEN
