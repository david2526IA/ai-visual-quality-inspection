"""Pruebas del historial en disco y de la exportación para diseño."""

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import numpy as np

from inspeccion import cotas as c
from inspeccion.config import cargar
from inspeccion.escena import Escena, sortear_pieza
from inspeccion.estacion import Ciclo
from inspeccion.exportar import FPS, exportar, geometrias, secuencia
from inspeccion.historial import Ejecucion, es_fallo, listar
from inspeccion.inspector import ACEPTAR, RECHAZAR, REVISAR, Decision
from inspeccion.rendimiento import memoria_maxima_mb, nombre_del_sistema
from inspeccion.web.servidor import crear_app
from inspeccion.web.simulador import Ajustes, Simulador


def ciclo(defecto: str | None, destino: str, orden: str = ACEPTAR) -> Ciclo:
    """Ciclo mínimo para las pruebas."""
    return Ciclo(semilla=7, defecto=defecto, puntuacion=1.0, orden=orden, destino=destino, duracion_s=1.0)


class InspectorFijo:
    """Devuelve siempre la misma orden, sin mirar la imagen."""

    nombre = "fijo"
    monitor = None

    def __init__(self, orden: str) -> None:
        """Guarda la orden que se devolverá."""
        self.orden = orden

    def decidir(self, _imagen: np.ndarray, explicar: bool = False) -> Decision:
        """Decide sin calcular nada."""
        return Decision(self.orden, "prueba", 1.0, 1.0)


class PruebasHistorial(unittest.TestCase):
    """Registro de ejecuciones y de sus fallos."""

    def setUp(self) -> None:
        """Carpeta temporal propia de cada prueba."""
        temporal = tempfile.TemporaryDirectory()
        self.addCleanup(temporal.cleanup)
        self.carpeta = Path(temporal.name)

    def test_que_cuenta_como_fallo(self) -> None:
        """Solo es correcto aceptar una buena o rechazar una defectuosa."""
        self.assertFalse(es_fallo(ciclo(None, "aceptadas")))
        self.assertFalse(es_fallo(ciclo("mancha", "rechazadas")))
        for defecto, destino in ((None, "rechazadas"), ("mancha", "aceptadas"), (None, "retenida"), (None, "perdida")):
            self.assertTrue(es_fallo(ciclo(defecto, destino)), (defecto, destino))

    def test_no_escribe_hasta_la_primera_pieza_y_conserva_los_fallos(self) -> None:
        """Cada pieza reescribe el fichero; los fallos guardan la semilla para reproducirlos."""
        ejecucion = Ejecucion("web", self.carpeta)
        self.assertEqual(list(self.carpeta.iterdir()), [])
        ejecucion.anotar(ciclo(None, "aceptadas"), "estadistico+plano")
        ejecucion.anotar(ciclo("mancha", "aceptadas"), "estadistico+plano", "foco 0.8")
        (guardada,) = listar(self.carpeta)
        self.assertEqual(guardada["resumen"]["piezas"], 2)
        self.assertEqual([f["numero"] for f in guardada["fallos"]], [2])
        self.assertEqual(guardada["fallos"][0]["semilla"], 7)
        self.assertEqual(guardada["perturbaciones"], ["ninguna", "foco 0.8"])
        self.assertEqual(list(self.carpeta.glob("*.tmp")), [])

    def test_dos_ejecuciones_en_el_mismo_instante_no_se_pisan(self) -> None:
        """Con el reloj parado se guardan las dos y la más reciente sigue yendo primero."""
        with patch("inspeccion.historial.datetime") as reloj:
            reloj.now.return_value = datetime(2026, 1, 1, 12, 0, 0)
            for nombre in ("primera", "segunda"):
                Ejecucion("web", self.carpeta).anotar(ciclo(None, "aceptadas"), nombre)
        self.assertEqual([e["inspectores"] for e in listar(self.carpeta)], [["segunda"], ["primera"]])

    def test_listar_ordena_limita_y_omite_ficheros_danados(self) -> None:
        """Lo más reciente va primero y un fichero roto no impide leer el resto."""
        valido = {"inicio": "", "resumen": {}, "fallos": []}
        for nombre in ("20260101-000000-a-web", "20260103-000000-a-web", "20260102-000000-a-web"):
            (self.carpeta / f"{nombre}.json").write_text(json.dumps({**valido, "inicio": nombre}), encoding="utf-8")
        (self.carpeta / "20260104-000000-a-web.json").write_text("{a medias", encoding="utf-8")
        (self.carpeta / "20260105-000000-a-web.json").write_text("[]", encoding="utf-8")
        self.assertEqual([e["inicio"][:8] for e in listar(self.carpeta)], ["20260103", "20260102", "20260101"])
        self.assertEqual(len(listar(self.carpeta, 2)), 2)
        self.assertEqual(list(listar(self.carpeta / "no_existe")), [])

    def test_el_simulador_solo_guarda_si_se_le_da_carpeta(self) -> None:
        """Sin carpeta no hay disco; reiniciar abre un registro distinto."""
        Simulador(cargar())._registrar(ciclo(None, "aceptadas"), "x", Ajustes())
        self.assertEqual(list(self.carpeta.iterdir()), [])
        simulador = Simulador(cargar(), self.carpeta)
        simulador._registrar(ciclo(None, "aceptadas"), "x", Ajustes(perturbacion="foco", nivel=0.8))
        simulador.orden("reiniciar")
        simulador._registrar(ciclo(None, "aceptadas"), "x", Ajustes())
        guardadas = listar(self.carpeta)
        self.assertEqual(len(guardadas), 2)
        self.assertEqual(guardadas[1]["perturbaciones"], ["foco 0.8"])

    def test_la_ruta_web_devuelve_las_ejecuciones(self) -> None:
        """``/api/ejecuciones`` lee la carpeta indicada."""
        Ejecucion("estacion", self.carpeta).anotar(ciclo(None, "aceptadas"), "x")
        aplicacion = crear_app(Simulador(cargar()), self.carpeta, self.carpeta)
        ruta = next(r for r in aplicacion.routes if getattr(r, "path", "") == "/api/ejecuciones")
        self.assertEqual([e["origen"] for e in ruta.endpoint()], ["estacion"])


class PruebasExportacion(unittest.TestCase):
    """Datos que recibe quien haga el diseño."""

    def test_las_geometrias_salen_en_milimetros_y_sin_defectos_ocultos(self) -> None:
        """La pieza mide lo que dicen las cotas y no aparecen defectos que no tiene."""
        with Escena() as escena:
            escena.vestir(sortear_pieza(1, None))
            por_nombre = {g["nombre"]: g for g in geometrias(escena)}
        cuerpo = por_nombre["cuerpo"]["medidas_mm"]
        self.assertEqual([2 * v for v in cuerpo.values()], [round(v * 1000, 4) for v in c.PIEZA])
        for ausente in ("aranazo", "mancha", "rebaba"):
            self.assertNotIn(ausente, por_nombre)
        self.assertTrue(por_nombre["portico_a"]["oculta_a_la_camara_de_inspeccion"])

    def test_las_trayectorias_siguen_la_orden(self) -> None:
        """La aceptada llega al final, la rechazada sale empujada y la retenida se detiene."""
        pieza = sortear_pieza(1, None)
        with Escena() as escena:
            aceptada = secuencia(escena, pieza, InspectorFijo(ACEPTAR))
            rechazada = secuencia(escena, pieza, InspectorFijo(RECHAZAR))
            retenida = secuencia(escena, pieza, InspectorFijo(REVISAR))
        self.assertEqual(
            [s["destino"] for s in (aceptada, rechazada, retenida)], ["aceptadas", "rechazadas", "retenida"]
        )
        self.assertEqual(max(f["empujador_desplazamiento_mm"] for f in aceptada["fotogramas"]), 0)
        self.assertGreater(max(f["empujador_desplazamiento_mm"] for f in rechazada["fotogramas"]), 100)
        self.assertEqual(retenida["fotogramas"][-1]["orden"], REVISAR)
        tiempos = [f["t_s"] for f in aceptada["fotogramas"]]
        self.assertAlmostEqual(float(np.median(np.diff(tiempos))), 1 / FPS, delta=0.002)

    def test_exportar_exige_monitor(self) -> None:
        """Sin monitor no puede ilustrarse la pieza retenida."""
        with self.assertRaises(ValueError):
            exportar(None, InspectorFijo(ACEPTAR))


class PruebasRendimiento(unittest.TestCase):
    """Lo que declara la ficha del modelo sobre el equipo."""

    def test_memoria_y_sistema_se_pueden_leer(self) -> None:
        """La memoria máxima es plausible en cualquier sistema de la integración continua."""
        self.assertTrue(10 < memoria_maxima_mb() < 100_000)
        self.assertTrue(nombre_del_sistema().strip())


if __name__ == "__main__":
    unittest.main()
