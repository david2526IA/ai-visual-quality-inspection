"""Pruebas de reproducibilidad, visión y bucle mecánico de G13."""

import unittest

import numpy as np

from inspeccion import cotas as c
from inspeccion.calibracion import umbral_conforme
from inspeccion.config import cargar, reducida
from inspeccion.datos import TRAMOS, lote, recortar_lote, semilla_base
from inspeccion.escena import DEFECTOS, Escena, sortear_pieza
from inspeccion.estacion import procesar
from inspeccion.estadistica import proporcion
from inspeccion.inspector import Inspector, ajustar_detectores, vistas_de
from inspeccion.vision import PiezaNoEncontrada, localizar, rectificar


class Fijo:
    """Detector de decisión constante para probar la mecánica por separado."""

    nombre = "fijo"

    def __init__(self, puntuacion: float) -> None:
        """Guarda la puntuación constante que devolverá el detector."""
        self.puntuacion = puntuacion

    def puntuar(self, _vista: np.ndarray) -> float:
        """Devuelve la puntuación fijada, sin leer la imagen."""
        return self.puntuacion


class PruebasSinRender(unittest.TestCase):
    """Comprobaciones deterministas que no necesitan el renderizador."""

    def test_misma_semilla_misma_pieza(self) -> None:
        """La misma semilla conserva todos los parámetros de la pieza."""
        self.assertEqual(sortear_pieza(7, "mancha"), sortear_pieza(7, "mancha"))

    def test_defecto_desconocido(self) -> None:
        """Un identificador fuera del catálogo se rechaza explícitamente."""
        with self.assertRaises(ValueError):
            sortear_pieza(1, "grieta")

    def test_bloques_de_semillas_disjuntos(self) -> None:
        """Los tramos de cada conjunto no reutilizan semillas."""
        config = reducida(cargar())
        usadas: set[int] = set()
        for conjunto in TRAMOS:
            base = semilla_base(config, 0, conjunto)
            semillas = {p.semilla for p in lote(base, 20)}
            self.assertFalse(usadas & semillas, conjunto)
            usadas |= semillas

    def test_umbral_respeta_falsos_rechazos(self) -> None:
        """El umbral de calibración limita las falsas alarmas en el lote ordenado."""
        buenas = np.arange(1000, dtype=float)
        self.assertLessEqual(float((buenas > umbral_conforme(buenas, 0.02)).mean()), 0.02)

    def test_metricas(self) -> None:
        """El resumen informa recuento, tasa e intervalo de confianza."""
        resumen = proporcion(np.array([False, True, True, False]))
        self.assertEqual((resumen["n"], resumen["casos"], resumen["tasa"]), (4, 2, 0.5))
        self.assertEqual(len(resumen["ic95"]), 2)


class PruebasEscena(unittest.TestCase):
    """Pruebas de la escena MuJoCo, visión y transporte de piezas."""

    @classmethod
    def setUpClass(cls) -> None:
        """Crea un renderizador compartido por las pruebas de escena."""
        cls.escena = Escena()

    @classmethod
    def tearDownClass(cls) -> None:
        """Libera el contexto gráfico de la escena compartida."""
        cls.escena.cerrar()

    def test_captura_repetible(self) -> None:
        """Una captura no depende de la pieza renderizada justo antes."""
        pieza = sortear_pieza(11, "aranazo")
        primera = self.escena.fotografiar(pieza)
        self.escena.fotografiar(sortear_pieza(12, "rebaba"))  # no debe dejar rastro
        np.testing.assert_array_equal(primera, self.escena.fotografiar(pieza))

    def test_localizacion(self) -> None:
        """La localización recupera el centro y la orientación conocidos."""
        for semilla, defecto in enumerate((None, *DEFECTOS) * 4):
            pieza = sortear_pieza(semilla, defecto)
            centro, angulo = localizar(self.escena.fotografiar(pieza))
            # En la imagen el eje Y apunta hacia abajo y el giro cambia de signo.
            self.assertAlmostEqual(angulo, -np.degrees(pieza.giro), delta=1.5)
            escala = c.metros_por_pixel()
            esperado = (c.IMAGEN / 2 + pieza.x / escala, c.IMAGEN / 2 - pieza.y / escala)
            self.assertLess(np.hypot(*np.subtract(centro, esperado)), 4.0, (semilla, defecto))

    def test_imagen_vacia(self) -> None:
        """Un fondo sin pieza produce un error de localización explícito."""
        with self.assertRaises(PiezaNoEncontrada):
            rectificar(np.zeros((c.IMAGEN, c.IMAGEN, 3), np.uint8))

    def test_correccion_de_luz_aplana_un_gradiente(self) -> None:
        """La corrección plana elimina una rampa que la global conserva."""
        imagen = self.escena.fotografiar(sortear_pieza(21, None))
        rampa = np.linspace(0.8, 1.2, c.IMAGEN, dtype=np.float32)[None, :, None]
        inclinada = np.clip(imagen * rampa, 0, 255).astype(np.uint8)
        interior = (slice(50, 86), slice(70, 122))  # material sin taladros en el centro
        for correccion, plana in (("plano", True), ("global", False)):
            franja = rectificar(inclinada, correccion)[interior]
            desnivel = abs(float(np.median(franja[:, :8])) - float(np.median(franja[:, -8:])))
            self.assertEqual(desnivel < 0.02, plana, (correccion, desnivel))

    def test_todas_las_correcciones_producen_vistas_finitas(self) -> None:
        """Cada método de iluminación devuelve valores finitos y tamaño estable."""
        imagen = self.escena.fotografiar(sortear_pieza(31, None))
        for correccion in ("global", "plano", "cuadratica", "homomorfica"):
            with self.subTest(correccion=correccion):
                vista = rectificar(imagen, correccion)
                self.assertTrue(np.isfinite(vista).all())
                self.assertEqual(vista.shape, (136, 192))

    def test_empujador_enruta_cada_orden(self) -> None:
        """La orden del inspector determina la salida mecánica correcta."""
        for semilla in range(6):
            pieza = sortear_pieza(900 + semilla, None)
            aceptar = Inspector("plano", Fijo(0.0), 0.5)
            rechazar = Inspector("plano", Fijo(1.0), 0.5)
            self.assertEqual(procesar(self.escena, pieza, aceptar).destino, "aceptadas")
            self.assertEqual(procesar(self.escena, pieza, rechazar).destino, "rechazadas")

    def test_detectores_se_ajustan_y_puntuan_vistas(self) -> None:
        """Los detectores se ajustan y puntúan un lote con vista normalizada."""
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
