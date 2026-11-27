"""Sólidos de la pieza, la pala de rechazo y el soporte de cámara a partir de las cotas.

Se ejecuta con el Python incluido en FreeCAD. Las piezas son un diseño preliminar:
los alojamientos del actuador y de la cámara dependen del hardware que se elija.
"""

import importlib.util
from pathlib import Path

import FreeCAD as App
import Mesh
import Part

RAIZ = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("cotas", RAIZ.parent / "inspeccion" / "cotas.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


def mm(valor: float) -> float:
    return valor * 1000


def caja(x, y, z, centro=(0, 0, 0)):
    return Part.makeBox(x, y, z, App.Vector(centro[0] - x / 2, centro[1] - y / 2, centro[2]))


def cilindro(radio, alto, x, y, z=0, eje=(0, 0, 1)):
    return Part.makeCylinder(radio, alto, App.Vector(x, y, z), App.Vector(*eje))


def pieza():
    largo, ancho, alto = map(mm, c.PIEZA)
    solido = caja(largo, ancho, alto)
    for x, y in c.TALADROS:
        solido = solido.cut(cilindro(mm(c.RADIO_TALADRO), alto + 2, mm(x), mm(y), -1))
    return solido


def pala():
    ancho, grosor, alto = map(mm, c.EMPUJADOR_PALA)
    solido = caja(ancho, grosor, alto)
    brida = caja(30, 12, 4, (0, -(grosor + 12) / 2, 0))
    solido = solido.fuse(brida)
    for x in (-9, 9):  # taladros M3 de fijación al vástago
        solido = solido.cut(cilindro(1.6, 6, x, -(grosor / 2 + 6), -1))
    return solido.removeSplitter()


def soporte_camara():
    """Mástil lateral con brazo en voladizo sobre el eje óptico."""
    altura = mm(c.CAMARA_ALTURA) + 20
    voladizo = mm(c.CINTA_SEMIANCHO) + 40
    base = caja(50, 40, 6, (0, -voladizo, 0))
    mastil = caja(12, 12, altura, (0, -voladizo, 0))
    brazo = caja(12, voladizo + 15, 8, (0, -(voladizo - 15) / 2, altura - 8))
    solido = base.fuse([mastil, brazo])
    for x in (-18, 18):
        solido = solido.cut(cilindro(2.2, 8, x, -voladizo, -1))
    solido = solido.cut(cilindro(5, 10, 0, 0, altura - 9))  # paso del objetivo
    return solido.removeSplitter()


def main() -> None:
    documento = App.newDocument("Estacion")
    piezas = {"pieza": pieza(), "pala_rechazo": pala(), "soporte_camara": soporte_camara()}
    desplazamiento = {"pieza": 0, "pala_rechazo": 110, "soporte_camara": 220}
    objetos = []
    (RAIZ / "stl").mkdir(exist_ok=True)
    for nombre, solido in piezas.items():
        if not solido.isValid() or len(solido.Solids) != 1:
            raise RuntimeError(f"Sólido no válido: {nombre}")
        malla = Mesh.Mesh(solido.tessellate(0.05))
        if not malla.isSolid():
            raise RuntimeError(f"Malla abierta: {nombre}")
        malla.write(str(RAIZ / "stl" / f"{nombre}.stl"))
        objeto = documento.addObject("Part::Feature", nombre)
        objeto.Shape = solido
        objeto.Placement.Base = App.Vector(desplazamiento[nombre], 0, 0)
        objetos.append(objeto)
        caja_ = solido.BoundBox
        print(f"{nombre}: {caja_.XLength:.1f} x {caja_.YLength:.1f} x {caja_.ZLength:.1f} mm, "
              f"{solido.Volume / 1000:.2f} cm3")
    documento.recompute()
    documento.saveAs(str(RAIZ / "estacion.FCStd"))
    Part.export(objetos, str(RAIZ / "estacion.step"))


main()
