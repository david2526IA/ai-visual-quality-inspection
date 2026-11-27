import unittest

import numpy as np

from inspeccion import cotas as c
from inspeccion.calibracion import umbral_conforme
from inspeccion.config import cargar, reducida
from inspeccion.datos import TRAMOS, lote, recortar_lote, semilla_base
from inspeccion.estadistica import proporcion
from inspeccion.inspector import Inspector, ajustar_detectores, vistas_de
from inspeccion.escena import DEFECTOS, Escena, sortear_pieza
from inspeccion.estacion import procesar
from inspeccion.vision import PiezaNoEncontrada, localizar, rectificar


class Fijo:
    """Detector de decisión constante para probar la mecánica por separado."""

    nombre = "fijo"

    def __init__(self, puntuacion: float) -> None:
        self.puntuacion = puntuacion

    def puntuar(self, _vista) -> float:
        return self.puntuacion


class PruebasSinRender(unittest.TestCase):
    def test_misma_semilla_misma_pieza(self):
        self.assertEqual(sortear_pieza(7, "mancha"), sortear_pieza(7, "mancha"))

    def test_defecto_desconocido(self):
        with self.assertRaises(ValueError):
            sortear_pieza(1, "grieta")

    def test_bloques_de_semillas_disjuntos(self):
        config = reducida(cargar())
        usadas: set[int] = set()
        for conjunto in TRAMOS:
            base = semilla_base(config, 0, conjunto)
            semillas = {p.semilla for p in lote(base, 20)}
            self.assertFalse(usadas & semillas, conjunto)
            usadas |= semillas

    def test_umbral_respeta_falsos_rechazos(self):
        buenas = np.arange(1000, dtype=float)
        self.assertLessEqual(float((buenas > umbral_conforme(buenas, 0.02)).mean()), 0.02)

    def test_metricas(self):
        resumen = proporcion(np.array([False, True, True, False]))
        self.assertEqual((resumen["n"], resumen["casos"], resumen["tasa"]), (4, 2, 0.5))
        self.assertEqual(len(resumen["ic95"]), 2)


class PruebasEscena(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.escena = Escena()

    @classmethod
    def tearDownClass(cls):
        cls.escena.cerrar()

    def test_captura_repetible(self):
        pieza = sortear_pieza(11, "aranazo")
        primera = self.escena.fotografiar(pieza)
        self.escena.fotografiar(sortear_pieza(12, "rebaba"))  # no debe dejar rastro
        np.testing.assert_array_equal(primera, self.escena.fotografiar(pieza))

    def test_localizacion(self):
        for semilla, defecto in enumerate((None, *DEFECTOS) * 4):
            pieza = sortear_pieza(semilla, defecto)
            centro, angulo = localizar(self.escena.fotografiar(pieza))
            # En la imagen el eje Y apunta hacia abajo y el giro cambia de signo.
            self.assertAlmostEqual(angulo, -np.degrees(pieza.giro), delta=1.5)
            escala = c.metros_por_pixel()
            esperado = (c.IMAGEN / 2 + pieza.x / escala, c.IMAGEN / 2 - pieza.y / escala)
            self.assertLess(np.hypot(*np.subtract(centro, esperado)), 4.0, (semilla, defecto))

    def test_imagen_vacia(self):
        with self.assertRaises(PiezaNoEncontrada):
            rectificar(np.zeros((c.IMAGEN, c.IMAGEN, 3), np.uint8))

    def test_correccion_de_luz_aplana_un_gradiente(self):
        imagen = self.escena.fotografiar(sortear_pieza(21, None))
        rampa = np.linspace(0.8, 1.2, c.IMAGEN, dtype=np.float32)[None, :, None]
        inclinada = np.clip(imagen * rampa, 0, 255).astype(np.uint8)
        interior = (slice(50, 86), slice(70, 122))  # material sin taladros en el centro
        for correccion, plana in (("plano", True), ("global", False)):
            franja = rectificar(inclinada, correccion)[interior]
            desnivel = abs(float(np.median(franja[:, :8])) - float(np.median(franja[:, -8:])))
            self.assertEqual(desnivel < 0.02, plana, (correccion, desnivel))

    def test_todas_las_correcciones_producen_vistas_finitas(self):
        imagen = self.escena.fotografiar(sortear_pieza(31, None))
        for correccion in ("global", "plano", "cuadratica", "homomorfica"):
            with self.subTest(correccion=correccion):
                vista = rectificar(imagen, correccion)
                self.assertTrue(np.isfinite(vista).all())
                self.assertEqual(vista.shape, (136, 192))

    def test_empujador_enruta_cada_orden(self):
        for semilla in range(6):
            pieza = sortear_pieza(900 + semilla, None)
            aceptar = Inspector("plano", Fijo(0.0), 0.5)
            rechazar = Inspector("plano", Fijo(1.0), 0.5)
            self.assertEqual(procesar(self.escena, pieza, aceptar).destino, "aceptadas")
            self.assertEqual(procesar(self.escena, pieza, rechazar).destino, "rechazadas")

    def test_detectores_se_ajustan_y_puntuan_vistas(self):
        piezas = lote(800_000, 30, 10, tuple(d for d in DEFECTOS if d != "rebaba"))
        defectuosa = np.array([p.defecto is not None for p in piezas])
        recortes = recortar_lote([self.escena.fotografiar(p) for p in piezas])
        vistas = vistas_de(recortes, "plano")
        legibles = [i for i, vista in enumerate(vistas) if vista is not None]
        detectores = ajustar_detectores([vistas[i] for i in legibles], defectuosa[legibles])
        self.assertEqual(set(detectores), {"diferencia", "estadistico", "supervisado"})
        for detector in detectores.values():
            puntuacion = detector.puntuar(vistas[legibles[0]])
            self.assertTrue(np.isfinite(puntuacion), detector.nombre)


if __name__ == "__main__":
    unittest.main()
