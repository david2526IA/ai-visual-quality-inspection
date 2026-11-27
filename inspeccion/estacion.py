"""Bucle cerrado: la cinta transporta la pieza, la cámara decide y el empujador actúa.

La pieza es un cuerpo libre con física. La banda se modela como una fuerza que tira de
ella mientras se apoya (no como una superficie móvil). El empujador se programa con el
instante de captura y la velocidad nominal de la cinta, como un autómata con
fotocélula: después de decidir no vuelve a consultar la posición real.
"""

from collections.abc import Callable
from dataclasses import asdict, dataclass

import mujoco
import numpy as np

from . import cotas as c
from .datos import lote
from .escena import DEFECTOS, Escena, Pieza, sortear_pieza
from .iluminacion import perturbar
from .inspector import ACEPTAR, RECHAZAR, REVISAR, Decision, Inspector

SALIDA_X = c.CINTA_X[0] + 0.05  # donde aparece cada pieza
GANANCIA_CINTA = 300.0  # 1/s: rigidez con la que la banda impone su velocidad
GRAVEDAD = 9.81
EMPUJE_DURACION = 0.55  # s desde la orden hasta que el empujador inicia el retroceso
EMPUJE_SUBIDA = 0.30  # s de rampa hasta la carrera completa, para empujar sin golpear
ANTICIPO = 0.22  # s entre la orden de empuje y el paso de la pieza por el centro de la pala
TIEMPO_MAXIMO = 8.0  # s por pieza; si se agota, la pieza se da por perdida
CAIDA = 0.01  # m por debajo de la banda para considerar que la pieza la ha abandonado

# Destino que corresponde a cada orden cuando la mecánica funciona.
DESTINO_ESPERADO = {ACEPTAR: "aceptadas", RECHAZAR: "rechazadas", REVISAR: "retenida"}

AlAvanzar = Callable[[Escena, Decision | None], None]


@dataclass
class Ciclo:
    """Registro de una pieza desde que entra hasta que sale."""

    semilla: int
    defecto: str | None
    puntuacion: float | None
    orden: str
    destino: str  # "aceptadas", "rechazadas", "retenida" o "perdida"
    duracion_s: float


def _arrastrar(escena: Escena) -> None:
    """Aplica a la pieza la fuerza de la banda mientras se apoya en ella."""
    d, m, i = escena.datos, escena.modelo, escena.id_pieza
    d.xfrc_applied[i] = 0
    x, y, z = d.xpos[i]
    apoyada = c.CINTA_X[0] <= x <= c.CINTA_X[1] and abs(y) <= c.CINTA_SEMIANCHO and z < c.CINTA_Z + c.PIEZA[2]
    if apoyada:
        masa = m.body_mass[i]
        error = c.VELOCIDAD_CINTA - d.qvel[escena.adr_v]
        # El término de rozamiento compensa la fricción contra la caja fija de la banda.
        rozamiento = m.geom_friction[m.geom("cinta").id, 0] * masa * GRAVEDAD
        d.xfrc_applied[i, 0] = masa * GANANCIA_CINTA * error + rozamiento


def procesar(
    escena: Escena,
    pieza: Pieza,
    inspector: Inspector,
    al_avanzar: AlAvanzar | None = None,
    perturbacion: tuple[str, float] | None = None,
    explicar: bool = False,
) -> Ciclo:
    """Recorre una pieza desde la entrada hasta su destino.

    Args:
        escena: estación simulada; se reinicia.
        pieza: pieza que entra.
        inspector: quien decide al pasar bajo la cámara.
        al_avanzar: se llama tras cada paso de física con la decisión (o ``None``).
        perturbacion: ``(tipo, nivel)`` aplicada a la imagen, para ensayar fallos.
        explicar: pide al inspector la vista y el mapa de anomalía.

    Returns:
        El registro del ciclo.
    """
    m, d = escena.modelo, escena.datos
    mujoco.mj_resetData(m, d)
    escena.vestir(pieza)
    escena.colocar(SALIDA_X, pieza.y, pieza.giro)

    decision: Decision | None = None
    instante_empuje = None
    destino = "perdida"
    while d.time < TIEMPO_MAXIMO:
        if decision is None and d.xpos[escena.id_pieza][0] >= pieza.x:  # disparo de la fotocélula
            imagen = escena.capturar(pieza.semilla)
            if perturbacion is not None:
                imagen = perturbar(imagen, *perturbacion, pieza.semilla)
            decision = inspector.decidir(imagen, explicar=explicar)
            if decision.orden == RECHAZAR:
                instante_empuje = d.time + (c.EMPUJADOR_X - pieza.x) / c.VELOCIDAD_CINTA - ANTICIPO
            if decision.orden == REVISAR:
                destino = "retenida"  # la línea se detiene y avisa
                if al_avanzar is not None:
                    al_avanzar(escena, decision)
                break
        empujando = instante_empuje is not None and instante_empuje <= d.time < instante_empuje + EMPUJE_DURACION
        avance = min(1.0, (d.time - instante_empuje) / EMPUJE_SUBIDA) if empujando else 0.0
        d.ctrl[0] = c.EMPUJADOR_CARRERA * avance
        _arrastrar(escena)
        mujoco.mj_step(m, d)
        if al_avanzar is not None:
            al_avanzar(escena, decision)
        x, y, z = d.xpos[escena.id_pieza]
        if z < c.CINTA_Z - CAIDA:  # ha abandonado la banda; puede quedar apoyada de canto
            if y > c.CINTA_SEMIANCHO:
                destino = "rechazadas"
            elif x > c.CINTA_X[1] and abs(y) <= c.CINTA_SEMIANCHO:
                destino = "aceptadas"
            break
    orden = decision.orden if decision else ACEPTAR
    puntuacion = decision.puntuacion if decision else None
    return Ciclo(pieza.semilla, pieza.defecto, puntuacion, orden, destino, round(float(d.time), 3))


def secuencia(piezas: int, semilla: int, proporcion_defectuosa: float = 0.4) -> list[Pieza]:
    """Turno con buenas y defectuosas mezcladas al azar."""
    if proporcion_defectuosa <= 0:
        return lote(semilla, piezas)
    rng = np.random.default_rng(semilla)
    resultado = []
    for i in range(piezas):
        defecto = str(rng.choice(DEFECTOS)) if rng.random() < proporcion_defectuosa else None
        resultado.append(sortear_pieza(semilla + i, defecto))
    return resultado


def resumen(ciclos: list[Ciclo]) -> dict:
    """Indicadores de un turno.

    ``destino_correcto`` exige buena aceptada o defectuosa rechazada; una pieza
    retenida no es correcta ni errónea y se cuenta aparte.
    """
    buenas = [ci for ci in ciclos if ci.defecto is None]
    malas = [ci for ci in ciclos if ci.defecto is not None]
    return {
        "piezas": len(ciclos),
        "defectuosas": len(malas),
        "enrutado_segun_orden": sum(ci.destino == DESTINO_ESPERADO[ci.orden] for ci in ciclos),
        "destino_correcto": sum(ci.destino == ("aceptadas" if ci.defecto is None else "rechazadas") for ci in ciclos),
        "buenas_rechazadas": sum(ci.destino == "rechazadas" for ci in buenas),
        "defectuosas_aceptadas": sum(ci.destino == "aceptadas" for ci in malas),
        "retenidas": sum(ci.destino == "retenida" for ci in ciclos),
        "perdidas": sum(ci.destino == "perdida" for ci in ciclos),
        "ciclo_medio_s": float(np.mean([ci.duracion_s for ci in ciclos])) if ciclos else 0.0,
    }


def turno(
    escena: Escena, inspector: Inspector, piezas: list[Pieza], perturbacion: tuple[str, float] | None = None
) -> dict:
    """Procesa un turno completo y devuelve el resumen con el detalle por pieza."""
    ciclos = [procesar(escena, p, inspector, perturbacion=perturbacion) for p in piezas]
    return {"inspector": inspector.nombre, **resumen(ciclos), "ciclos": [asdict(ci) for ci in ciclos]}
