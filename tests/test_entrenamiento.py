"""Pruebas de los datos que se llevan a la máquina de entrenamiento."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from inspeccion.config import cargar
from inspeccion.datos import semilla_base
from inspeccion.entrenamiento import SIN_DEFECTO, exportar_datos, particiones
from inspeccion.escena import DEFECTOS, Escena


def configuracion_minima() -> dict:
    """Pocas piezas: suficiente para comprobar reparto y formato."""
    config = cargar()
    config["tamanos"] = dict(
        ajuste_buenas=3, ajuste_por_defecto=1, calibracion_buenas=2, prueba_buenas=2, prueba_por_defecto=1
    )
    return config


class PruebasParticiones(unittest.TestCase):
    """Separación de semillas y reparto de clases."""

    def test_no_se_usan_semillas_confirmatorias(self) -> None:
        """Todas quedan en el bloque de desarrollo, lejos de las réplicas del estudio."""
        config = cargar()
        diseno = config["diseno"]
        fin_confirmatorio = semilla_base(config, diseno["replicas"], "ajuste")
        for piezas in particiones(config).values():
            for pieza in piezas:
                self.assertGreaterEqual(pieza.semilla, diseno["semilla_desarrollo"])
                self.assertGreater(pieza.semilla, fin_confirmatorio)
        self.assertEqual(config["diseno"]["semilla_confirmatoria"], diseno["semilla_confirmatoria"])

    def test_particiones_disjuntas_y_con_las_clases_del_estudio(self) -> None:
        """La rebaba no aparece en el ajuste y la calibración es solo de piezas buenas."""
        partes = particiones(configuracion_minima())
        semillas = [{p.semilla for p in piezas} for piezas in partes.values()]
        self.assertEqual(sum(map(len, semillas)), len(set().union(*semillas)))
        self.assertNotIn("rebaba", {p.defecto for p in partes["ajuste"]})
        self.assertEqual({p.defecto for p in partes["calibracion"]}, {None})
        self.assertEqual({p.defecto for p in partes["prueba"]}, {None, *DEFECTOS})


class PruebasExportacionDeDatos(unittest.TestCase):
    """Formato en disco."""

    def test_los_ficheros_coinciden_con_el_manifiesto_y_son_reproducibles(self) -> None:
        """Se leen sin ``pickle``, con las huellas anotadas, y repetir da lo mismo."""
        config = configuracion_minima()
        with tempfile.TemporaryDirectory() as temporal, Escena() as escena:
            primera, segunda = Path(temporal) / "a", Path(temporal) / "b"
            manifiesto = json.loads(exportar_datos(escena, config, primera).read_text(encoding="utf-8"))
            exportar_datos(escena, config, segunda)
            self.assertEqual(manifiesto["semillas"], "desarrollo")
            for nombre, parte in manifiesto["particiones"].items():
                ruta = primera / parte["fichero"]
                self.assertEqual(hashlib.sha256(ruta.read_bytes()).hexdigest(), parte["sha256"])
                with np.load(ruta, allow_pickle=False) as datos, np.load(segunda / parte["fichero"]) as otra:
                    self.assertEqual(datos["recorte"].shape, (parte["piezas"], *manifiesto["recorte_alto_ancho"]))
                    self.assertEqual(datos["recorte"].dtype, np.uint8)
                    self.assertTrue(datos["legible"].all(), nombre)
                    self.assertEqual(int((datos["clase"] == SIN_DEFECTO).sum()), parte["por_clase"][SIN_DEFECTO])
                    for clave in ("recorte", "clase", "semilla", "legible"):
                        np.testing.assert_array_equal(datos[clave], otra[clave])


if __name__ == "__main__":
    unittest.main()
