"""Exporta la geometría y las trayectorias de la simulación para el trabajo de diseño.

Quien haga el CAD o los renders (Fusion, FreeCAD, Blender) no necesita ejecutar el
proyecto: recibe un JSON con las cotas, las cámaras, las luces, las geometrías de la
escena y, para tres piezas representativas, la pose de cada elemento en cada fotograma.

Unidades del fichero: milímetros y segundos. Cuaterniones en orden ``(w, x, y, z)``,
el mismo de MuJoCo y de Blender. Ejes: X avanza con la cinta, Y va hacia la bandeja de
rechazo y Z hacia arriba.
"""

import json
from pathlib import Path

import mujoco
import numpy as np

from . import cotas as c
from .escena import Escena, Pieza, sortear_pieza
from .estacion import procesar
from .inspector import ACEPTAR, RECHAZAR, REVISAR, Decision, Inspector
from .media import SEMILLA_VIDEO

CARPETA = Path(__file__).resolve().parent.parent / "diseno" / "datos"
FICHERO = "escena_y_trayectorias.json"
FPS = 30
DECIMALES = 4  # en milímetros: diezmilésimas, muy por debajo de cualquier tolerancia

# Nombre, defecto, fallo provocado y orden que debe resultar en cada secuencia.
SECUENCIAS = (
    ("buena_aceptada", None, None, ACEPTAR),
    ("defectuosa_expulsada", "taladro_ausente", None, RECHAZAR),
    ("retenida_por_el_monitor", None, ("foco", 0.8), REVISAR),
)

# Qué significa ``size`` en MuJoCo según la forma.
MEDIDAS = {
    "plane": ("semiancho_x", "semiancho_y", "separacion_rejilla"),
    "box": ("semilado_x", "semilado_y", "semilado_z"),
    "cylinder": ("radio", "semialtura"),
    "ellipsoid": ("semieje_x", "semieje_y", "semieje_z"),
}


def _mm(valores: object) -> list[float]:
    """Pasa de metros a milímetros con redondeo estable."""
    return [round(float(v) * 1000, DECIMALES) for v in np.atleast_1d(valores)]


def _lista(valores: object) -> list[float]:
    """Magnitudes sin unidades de longitud (colores, cuaterniones, direcciones)."""
    return [round(float(v), 6) for v in np.atleast_1d(valores)]


def geometrias(escena: Escena) -> list[dict]:
    """Geometrías visibles con su estado actual (color, tamaño y posición)."""
    m = escena.modelo
    resultado = []
    for i in range(m.ngeom):
        if m.geom_rgba[i, 3] == 0:  # defectos y motas que esta pieza no tiene
            continue
        forma = mujoco.mjtGeom(m.geom_type[i]).name.removeprefix("mjGEOM_").lower()
        nombres = MEDIDAS[forma]
        resultado.append(
            {
                "nombre": m.geom(i).name,
                "cuerpo": m.body(m.geom_bodyid[i]).name,  # "world" es lo fijo
                "forma": forma,
                "medidas_mm": dict(zip(nombres, _mm(m.geom_size[i][: len(nombres)]), strict=True)),
                "posicion_en_su_cuerpo_mm": _mm(m.geom_pos[i]),
                "cuaternion": _lista(m.geom_quat[i]),
                "rgba": _lista(m.geom_rgba[i]),
                "oculta_a_la_camara_de_inspeccion": bool(m.geom_group[i] == 2),
            }
        )
    return resultado


def camaras_y_luces(escena: Escena) -> dict:
    """Puntos de vista e iluminación de la simulación."""
    m = escena.modelo
    camaras = [
        {
            "nombre": m.camera(i).name,
            "posicion_mm": _mm(m.cam_pos[i]),
            "cuaternion": _lista(m.cam_quat[i]),  # la cámara mira hacia su -Z, como en Blender
            "campo_vertical_grados": round(float(m.cam_fovy[i]), 4),
        }
        for i in range(m.ncam)
    ]
    luces = [
        {
            "nombre": m.light(i).name,
            "posicion_mm": _mm(m.light_pos[i]),
            "direccion": _lista(m.light_dir[i]),
            "difusa": _lista(m.light_diffuse[i]),
        }
        for i in range(m.nlight)
    ]
    return {"camaras": camaras, "luces": luces}


def secuencia(
    escena: Escena, pieza: Pieza, inspector: Inspector, perturbacion: tuple[str, float] | None = None
) -> dict:
    """Recorre una pieza y muestrea las poses a :data:`FPS` fotogramas por segundo."""
    fotogramas: list[dict] = []
    paso = escena.modelo.opt.timestep

    def anotar(esc: Escena, decision: Decision | None) -> None:
        if decision is None or decision.orden != REVISAR:
            if esc.datos.time + paso / 2 < len(fotogramas) / FPS:
                return
        cuerpo = esc.id_pieza
        fotogramas.append(
            {
                "t_s": round(float(esc.datos.time), 4),
                "pieza_posicion_mm": _mm(esc.datos.xpos[cuerpo]),
                "pieza_cuaternion": _lista(esc.datos.xquat[cuerpo]),
                "empujador_desplazamiento_mm": _mm(esc.datos.joint("empuje").qpos[0])[0],  # hacia +Y
                "orden": decision.orden if decision else None,
            }
        )

    ciclo = procesar(escena, pieza, inspector, anotar, perturbacion)
    return {
        "semilla": pieza.semilla,
        "defecto": pieza.defecto,
        "perturbacion": None if perturbacion is None else {"tipo": perturbacion[0], "nivel": perturbacion[1]},
        "intensidad_de_luz": round(pieza.luz, 4),
        "orden": ciclo.orden,
        "destino": ciclo.destino,
        "duracion_s": ciclo.duracion_s,
        "geometrias_de_la_pieza": [g for g in geometrias(escena) if g["cuerpo"] == "pieza"],
        "fotogramas": fotogramas,
    }


def exportar(escena: Escena, inspector: Inspector, carpeta: Path = CARPETA) -> Path:
    """Escribe el fichero de intercambio para diseño.

    Args:
        escena: estación simulada.
        inspector: inspector ajustado y con monitor de deriva.
        carpeta: destino.

    Raises:
        ValueError: si el inspector no lleva monitor.
        RuntimeError: si una secuencia no produce la orden que debe ilustrar.
    """
    if inspector.monitor is None:
        raise ValueError("La exportación necesita el monitor de deriva para la pieza retenida")
    secuencias = {}
    for i, (nombre, defecto, perturbacion, esperada) in enumerate(SECUENCIAS):
        resultado = secuencia(escena, sortear_pieza(SEMILLA_VIDEO + i, defecto), inspector, perturbacion)
        if resultado["orden"] != esperada:
            raise RuntimeError(f"{nombre}: se esperaba «{esperada}» y salió «{resultado['orden']}»")
        secuencias[nombre] = resultado
    mujoco.mj_resetData(escena.modelo, escena.datos)
    datos = {
        "unidades": {"longitud": "mm", "tiempo": "s", "cuaternion": "w x y z"},
        "fotogramas_por_segundo": FPS,
        "inspector": inspector.nombre,
        "cotas_mm": {
            "pieza": _mm(c.PIEZA),
            "taladros_centro": [_mm(t) for t in c.TALADROS],
            "taladro_radio": _mm(c.RADIO_TALADRO)[0],
            "cinta_x": _mm(c.CINTA_X),
            "cinta_semiancho": _mm(c.CINTA_SEMIANCHO)[0],
            "cinta_cara_superior_z": _mm(c.CINTA_Z)[0],
            "cinta_velocidad_mm_s": _mm(c.VELOCIDAD_CINTA)[0],
            "camara_altura_sobre_cinta": _mm(c.CAMARA_ALTURA)[0],
            "camara_campo_vertical_grados": c.CAMARA_FOVY,
            "empujador_x": _mm(c.EMPUJADOR_X)[0],
            "empujador_reposo_y": _mm(c.EMPUJADOR_REPOSO_Y)[0],
            "empujador_carrera": _mm(c.EMPUJADOR_CARRERA)[0],
            "empujador_pala": _mm(c.EMPUJADOR_PALA),
        },
        **camaras_y_luces(escena),
        "geometrias_fijas": [g for g in geometrias(escena) if g["cuerpo"] != "pieza"],
        "secuencias": secuencias,
    }
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / FICHERO
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return ruta
