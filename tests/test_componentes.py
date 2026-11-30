"""Pruebas de contrato para calibración, deriva, análisis, iluminación y API web."""

import json
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.routing import APIRoute

from inspeccion.calibracion import cobertura_empirica, distribucion_teorica, rango_conforme, umbral_conforme
from inspeccion.deriva import MonitorDeriva, rasgos
from inspeccion.estadistica import ajustar_pod, holm, mcnemar, wilson
from inspeccion.iluminacion import SinMaterial, corregir, perturbar, zona_interior
from inspeccion.web.servidor import Cambios, Orden, crear_app


class PruebasCalibracion(unittest.TestCase):
    """Comprueba los límites y la reproducibilidad de la calibración conforme."""

    def test_rango_conforme_valida_entradas_y_calcula_cuantil(self) -> None:
        """El rango es uno-indexado y alfa debe estar entre cero y uno."""
        self.assertEqual(rango_conforme(100, 0.05), 96)
        with self.assertRaises(ValueError):
            rango_conforme(0, 0.05)
        with self.assertRaises(ValueError):
            rango_conforme(100, 1.0)

    def test_umbral_limita_rechazos_y_no_inventa_garantia(self) -> None:
        """El umbral respeta alfa y es infinito con una calibración insuficiente."""
        puntuaciones = np.arange(100, dtype=float)
        umbral = umbral_conforme(puntuaciones, 0.05)
        tasa = float(np.mean(puntuaciones > umbral))
        self.assertLessEqual(tasa, 0.05)
        self.assertTrue(np.isinf(umbral_conforme(puntuaciones[:8], 0.1)))

    def test_distribucion_teorica_corresponde_al_rango(self) -> None:
        """Los parámetros beta reflejan la posición del umbral conforme."""
        distribucion = distribucion_teorica(100, 0.05)
        self.assertEqual((distribucion.args[0], distribucion.args[1]), (5, 96))

    def test_cobertura_empirica_es_reproducible(self) -> None:
        """La semilla fija hace repetible el remuestreo calibración/prueba."""
        puntuaciones = np.arange(500, dtype=float)
        primera = cobertura_empirica(puntuaciones, 49, 0.1, 40, semilla=7)
        segunda = cobertura_empirica(puntuaciones, 49, 0.1, 40, semilla=7)
        np.testing.assert_array_equal(primera, segunda)
        self.assertTrue(np.all((0 <= primera) & (primera <= 1)))


class PruebasDeriva(unittest.TestCase):
    """Comprueba los rasgos de imagen y la decisión del monitor de deriva."""

    def test_rasgos_de_material_uniforme_son_finitos(self) -> None:
        """Un recorte legible produce ocho rasgos numéricos finitos."""
        recorte = np.full((136, 192), 180, dtype=np.uint8)
        vector = rasgos(recorte)
        self.assertEqual(vector.shape, (8,))
        self.assertTrue(np.isfinite(vector).all())

    def test_monitor_separa_referencia_y_calibracion(self) -> None:
        """El umbral se calibra aparte y una condición extrema se marca como deriva."""
        generador = np.random.default_rng(23)
        referencia = generador.normal(size=(80, 8))
        calibracion = generador.normal(size=(80, 8))
        vectores = iter(np.vstack((referencia, calibracion)))
        recortes = [np.zeros((4, 4), dtype=np.uint8) for _ in range(80)]
        monitor = MonitorDeriva()

        with patch("inspeccion.deriva.rasgos", side_effect=lambda _imagen: next(vectores)):
            monitor.ajustar(recortes, recortes, alfa=0.05)

        with patch("inspeccion.deriva.rasgos", return_value=monitor.media.copy()):
            self.assertFalse(monitor.hay_deriva(recortes[0]))

        condicion_extrema = monitor.media + 100
        with patch("inspeccion.deriva.rasgos", return_value=condicion_extrema):
            self.assertTrue(monitor.hay_deriva(recortes[0]))

    def test_negro_no_se_confunde_con_una_condicion_nominal(self) -> None:
        """Sin material, la distancia del monitor es infinita."""
        monitor = MonitorDeriva()
        monitor.media = np.zeros(8)
        monitor.precision = np.eye(8)
        monitor.umbral = 1.0
        recorte = np.zeros((136, 192), dtype=np.uint8)
        self.assertTrue(np.isinf(monitor.puntuar(recorte)))


class PruebasEstadistica(unittest.TestCase):
    """Valida métricas, comparaciones pareadas y ajuste de curvas POD."""

    def test_wilson_cubre_tasas_extremas_y_rechaza_entradas_invalidas(self) -> None:
        """El intervalo permanece acotado incluso con cero o todos los aciertos."""
        inferior, superior = wilson(0, 10)
        self.assertEqual(inferior, 0.0)
        self.assertGreater(superior, 0.0)
        inferior, superior = wilson(10, 10)
        self.assertLess(inferior, 1.0)
        self.assertAlmostEqual(superior, 1.0)
        with self.assertRaises(ValueError):
            wilson(2, 1)

    def test_mcnemar_cuenta_desacuerdos_pareados(self) -> None:
        """La prueba exacta cuenta aciertos exclusivos de ambos métodos."""
        resultado = mcnemar(
            np.array([True, True, False, False, True]),
            np.array([False, True, True, False, False]),
        )
        self.assertEqual((resultado["solo_a"], resultado["solo_b"]), (2, 1))
        self.assertAlmostEqual(resultado["p"], 1.0)
        with self.assertRaises(ValueError):
            mcnemar(np.array([True]), np.array([True, False]))

    def test_holm_conserva_orden_y_monotonia(self) -> None:
        """Los valores ajustados vuelven al orden original y no disminuyen."""
        self.assertEqual(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])

    def test_curva_pod_crece_con_el_tamano_del_defecto(self) -> None:
        """El ajuste recupera una tendencia creciente en datos sintéticos controlados."""
        generador = np.random.default_rng(31)
        tamanos = np.tile(np.array([0.25, 0.5, 1.0, 2.0, 4.0]), 80)
        probabilidad = 1 / (1 + np.exp(-(-0.2 + 1.4 * np.log(tamanos))))
        detectado = generador.binomial(1, probabilidad).astype(bool)
        curva = ajustar_pod(tamanos, detectado)
        prediccion = curva.probabilidad(np.array([0.5, 1.0, 2.0]))
        self.assertTrue(curva.converge)
        self.assertGreater(curva.pendiente, 0)
        self.assertTrue(np.all(np.diff(prediccion) > 0))
        self.assertGreater(curva.cota_superior(0.9), curva.tamano_para(0.9))


class PruebasIluminacion(unittest.TestCase):
    """Asegura límites, determinismo y comportamiento de las correcciones."""

    def test_perturbacion_es_determinista_y_no_modifica_la_fuente(self) -> None:
        """La misma semilla genera el mismo ruido y conserva la imagen de entrada."""
        generador = np.random.default_rng(37)
        imagen = generador.integers(20, 220, size=(40, 64, 3), dtype=np.uint8)
        original = imagen.copy()
        primera = perturbar(imagen, "ruido", 8.0, semilla=11)
        segunda = perturbar(imagen, "ruido", 8.0, semilla=11)
        np.testing.assert_array_equal(primera, segunda)
        np.testing.assert_array_equal(imagen, original)
        self.assertEqual(primera.dtype, np.uint8)

    def test_perturbacion_desconocida_falla_con_mensaje(self) -> None:
        """Una perturbación no declarada no pasa silenciosamente."""
        with self.assertRaisesRegex(ValueError, "desconocida"):
            perturbar(np.zeros((8, 8, 3), dtype=np.uint8), "vibracion", 1.0, 1)

    def test_correccion_plana_normaliza_superficie_y_detecta_falta_de_material(self) -> None:
        """El plano elimina una rampa suave y el recorte negro se rechaza."""
        x = np.linspace(0.8, 1.2, 192, dtype=np.float32)
        recorte = np.broadcast_to(160 * x, (136, 192)).astype(np.uint8)
        zona = zona_interior(recorte.shape, (160, 100))
        normalizado = corregir(recorte, "plano", (160, 100))
        self.assertTrue(np.isfinite(normalizado).all())
        self.assertAlmostEqual(float(np.median(normalizado[zona])), 1.0, delta=0.01)
        with self.assertRaises(SinMaterial):
            corregir(np.zeros_like(recorte), "plano", (160, 100))

    def test_correccion_desconocida_es_error_de_entrada(self) -> None:
        """La API informa si se selecciona una corrección no configurada."""
        recorte = np.full((136, 192), 180, dtype=np.uint8)
        with self.assertRaisesRegex(ValueError, "desconocida"):
            corregir(recorte, "red-neuronal", (160, 100))


class SimuladorFalso:
    """Doble de pruebas de la API web sin crear escena ni contexto OpenGL."""

    def __init__(self) -> None:
        """Inicializa estado local observable por las pruebas del servidor."""
        self.iniciado = False
        self.detenciones = 0
        self.ultima_orden = ""
        self.ajustes: dict[str, object] = {}
        self.imagenes: dict[str, bytes] = {}

    def iniciar(self) -> None:
        """Registra el inicio solicitado por el ciclo de vida FastAPI."""
        self.iniciado = True

    def detener(self) -> None:
        """Registra la parada solicitada al cerrar el cliente de pruebas."""
        self.detenciones += 1

    def estado(self) -> dict[str, object]:
        """Devuelve el estado serializable esperado por la interfaz."""
        return {"fase": "lista", "ajustes": self.ajustes, "historial": []}

    def orden(self, accion: str) -> None:
        """Guarda una orden admitida o rechaza una acción desconocida."""
        if accion not in {"iniciar", "pausar", "paso", "reiniciar"}:
            raise ValueError("acción desconocida")
        self.ultima_orden = accion

    def configurar(self, cambios: dict[str, object]) -> None:
        """Guarda los campos validados por el modelo HTTP."""
        self.ajustes.update(cambios)

    def imagen(self, nombre: str) -> bytes | None:
        """Devuelve la imagen pedida o `None` si aún no hay captura."""
        return self.imagenes.get(nombre)


class PruebasServidorWeb(unittest.TestCase):
    """Comprueba los contratos de las rutas sin abrir red ni inicializar OpenGL."""

    def setUp(self) -> None:
        """Prepara evidencia efímera y un cliente FastAPI con simulador falso."""
        self.temporal = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.evidencia = Path(self.temporal.name)
        (self.evidencia / "figuras").mkdir()
        (self.evidencia / "estudio.json").write_text(json.dumps({"meta": {"reducido": False}}), encoding="utf-8")
        (self.evidencia / "figuras" / "e1-detectores.png").write_bytes(b"png-test")
        self.simulador = SimuladorFalso()
        aplicacion = crear_app(self.simulador, self.evidencia)
        self.rutas: dict[str, Callable[..., Any]] = {
            ruta.path: ruta.endpoint for ruta in aplicacion.routes if isinstance(ruta, APIRoute)
        }

    def test_portada_estado_y_ciclo_de_vida(self) -> None:
        """La portada apunta al HTML entregado y el estado es serializable."""
        portada = self.rutas["/"]()
        self.assertIsInstance(portada, FileResponse)
        html = Path(portada.path).read_text(encoding="utf-8")
        self.assertIn("En directo", html)
        self.assertEqual(self.rutas["/api/estado"]()["fase"], "lista")

    def test_ordenes_y_ajustes_validan_el_contrato(self) -> None:
        """Las rutas trasladan acciones admitidas y convierten errores a HTTP 422."""
        respuesta = self.rutas["/api/orden"](Orden(accion="paso"))
        self.assertEqual(respuesta["fase"], "lista")
        self.assertEqual(self.simulador.ultima_orden, "paso")
        with self.assertRaises(HTTPException) as error:
            self.rutas["/api/orden"](Orden(accion="saltar"))
        self.assertEqual(error.exception.status_code, 422)
        ajustes = self.rutas["/api/ajustes"](Cambios(detector="estadistico"))
        self.assertEqual(ajustes["fase"], "lista")
        self.assertEqual(self.simulador.ajustes["detector"], "estadistico")
        with self.assertRaises(ValueError):
            Cambios.model_validate({"campo-ajeno": True})

    def test_imagenes_distinguen_ausencia_tipo_y_nombre_invalido(self) -> None:
        """Una captura ausente da 204 y una conocida conserva el tipo MIME."""
        sin_imagen = self.rutas["/api/imagen/{nombre}"]("camara")
        self.assertIsInstance(sin_imagen, Response)
        self.assertEqual(sin_imagen.status_code, 204)
        self.simulador.imagenes["camara"] = b"imagen-test"
        imagen = self.rutas["/api/imagen/{nombre}"]("camara")
        self.assertIsInstance(imagen, Response)
        self.assertEqual(imagen.media_type, "image/png")
        self.assertEqual(imagen.body, b"imagen-test")
        with self.assertRaises(HTTPException) as error:
            self.rutas["/api/imagen/{nombre}"]("desconocida")
        self.assertEqual(error.exception.status_code, 404)

    def test_estudio_figuras_y_lista_cerrada(self) -> None:
        """El servidor devuelve evidencia y limita los nombres de figuras permitidos."""
        estudio = self.rutas["/api/estudio"]()
        self.assertIsInstance(estudio, Response)
        self.assertFalse(json.loads(estudio.body)["meta"]["reducido"])
        figura = self.rutas["/api/figura/{nombre}"]("e1-detectores")
        self.assertIsInstance(figura, FileResponse)
        self.assertEqual(Path(figura.path).read_bytes(), b"png-test")
        with self.assertRaises(HTTPException) as error:
            self.rutas["/api/figura/{nombre}"]("no-existe")
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
