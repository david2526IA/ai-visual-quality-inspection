"""Interfaz de órdenes: ``python -m inspeccion <orden>``.

Órdenes:
    estudio   ejecuta el estudio preregistrado y guarda sus datos
    figuras   dibuja las figuras a partir de los datos
    memoria   compone la memoria científica en PDF
    web       arranca la interfaz web local
    estacion  procesa un turno en bucle cerrado
    grabar    genera el vídeo y las capturas
    visor     abre el visor interactivo de MuJoCo
    exportar  escribe geometría y trayectorias para el diseño (Fusion, FreeCAD, Blender)
    rendimiento  mide tiempos de ajuste, latencia y memoria en este equipo
    datos-entrenamiento  exporta recortes etiquetados (semillas de desarrollo)
"""

import argparse
import json
import sys
import time
from pathlib import Path

from .config import cargar, reducida

RAIZ = Path(__file__).resolve().parent.parent
EVIDENCIA = RAIZ / "docs" / "evidencia"
RESULTADOS = EVIDENCIA / "estudio.json"


def guardar(ruta: Path, datos: dict) -> None:
    """Escribe un JSON legible, creando la carpeta si hace falta."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def _argumentos(argv: list[str] | None) -> argparse.Namespace:
    """Define y lee las opciones."""
    parser = argparse.ArgumentParser(
        prog="inspeccion", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ordenes = parser.add_subparsers(dest="orden", required=True)

    estudio = ordenes.add_parser("estudio", help="estudio preregistrado")
    estudio.add_argument("--rapido", action="store_true", help="versión reducida con semillas de desarrollo")
    estudio.add_argument("--salida", type=Path, help="fichero de resultados")

    for nombre in ("figuras", "memoria"):
        orden = ordenes.add_parser(nombre)
        orden.add_argument("--datos", type=Path, default=RESULTADOS)

    web = ordenes.add_parser("web", help="interfaz web local")
    web.add_argument("--puerto", type=int, default=8013)

    ordenes.add_parser("rendimiento", help="tiempos de ajuste, latencia y memoria")
    exportacion = ordenes.add_parser("exportar", help="datos para el diseño CAD y los renders")
    exportacion.add_argument("--salida", type=Path, help="carpeta de destino")
    entrenar = ordenes.add_parser("datos-entrenamiento", help="recortes etiquetados para otro equipo")
    entrenar.add_argument("--reducido", action="store_true", help="pocas piezas, para probar")
    entrenar.add_argument("--salida", type=Path, help="carpeta de destino")
    for nombre in ("estacion", "grabar", "visor"):
        orden = ordenes.add_parser(nombre)
        orden.add_argument("--detector", choices=("diferencia", "estadistico", "supervisado"), default="estadistico")
        orden.add_argument("--correccion", choices=("global", "plano", "cuadratica", "homomorfica"), default="plano")
        orden.add_argument("--sin-monitor", action="store_true")
        orden.add_argument("--piezas", type=int, default=50)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada. Cada orden importa solo lo que necesita."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # consola de Windows
    args = _argumentos(argv)
    config = cargar()

    if args.orden == "estudio":
        from .estudios import ejecutar

        if args.rapido:
            config = reducida(config)
        salida = args.salida or (RAIZ / "salidas" / "estudio-rapido.json" if args.rapido else RESULTADOS)
        inicio = time.perf_counter()

        def progreso(mensaje: str) -> None:
            print(f"[{time.perf_counter() - inicio:7.1f} s] {mensaje}", flush=True)

        resultados = ejecutar(config, progreso, reducido=args.rapido)
        guardar(salida, resultados)
        for nombre, v in resultados["hipotesis"].items():
            print(f"{nombre}: {'apoyada' if v['apoyada'] else 'NO apoyada'}")
        print(f"Datos en {salida}")
    elif args.orden in ("figuras", "memoria"):
        datos = json.loads(args.datos.read_text(encoding="utf-8"))
        if args.orden == "figuras":
            from .figuras import dibujar_todas

            for ruta in dibujar_todas(datos, EVIDENCIA / "figuras"):
                print(ruta)
        else:
            from .memoria import componer

            print(componer(datos, EVIDENCIA / "figuras", RAIZ / "docs" / "memoria.pdf"))
    elif args.orden == "web":
        from .web.servidor import servir

        servir(config, args.puerto)
    elif args.orden == "rendimiento":
        from .rendimiento import medir

        ruta = EVIDENCIA / "rendimiento.json"
        guardar(ruta, medir(config))
        print(f"Datos en {ruta}")
    elif args.orden == "exportar":
        _exportar(args, config)
    elif args.orden == "datos-entrenamiento":
        from .entrenamiento import CARPETA, exportar_datos
        from .escena import Escena

        if args.reducido:
            config = reducida(config)
        with Escena() as escena:
            print(exportar_datos(escena, config, args.salida or CARPETA, lambda m: print(m, flush=True)))
    else:
        _en_estacion(args, config)
    return 0


def _exportar(args: argparse.Namespace, config: dict) -> None:
    """Ajusta el inspector de referencia y escribe los datos de diseño."""
    from .escena import Escena
    from .exportar import CARPETA, exportar
    from .inspector import preparar_banco

    with Escena() as escena:
        print("Ajustando detectores y umbrales…", flush=True)
        banco = preparar_banco(escena, config, ("plano",))
        inspector = banco.inspector("estadistico", "plano", con_monitor=True)
        print(exportar(escena, inspector, args.salida or CARPETA))


def _en_estacion(args: argparse.Namespace, config: dict) -> None:
    """Órdenes que necesitan una estación ajustada."""
    from .datos import semilla_base
    from .escena import Escena
    from .estacion import Ciclo, secuencia, turno
    from .historial import Ejecucion
    from .inspector import preparar_banco

    with Escena() as escena:
        print("Ajustando detectores y umbrales…", flush=True)
        banco = preparar_banco(escena, config, (args.correccion,))
        inspector = banco.inspector(args.detector, args.correccion, not args.sin_monitor)
        piezas = secuencia(args.piezas, semilla_base(config, 0, "demostracion"))
        if args.orden == "estacion":
            informe = turno(escena, inspector, piezas)
            registro = Ejecucion("estacion")
            for ciclo in informe["ciclos"]:
                registro.anotar(Ciclo(**ciclo), inspector.nombre)
            guardar(RAIZ / "salidas" / f"turno-{args.detector}.json", informe)
            print(json.dumps({k: v for k, v in informe.items() if k != "ciclos"}, indent=2, ensure_ascii=False))
        elif args.orden == "grabar":
            from .media import grabar, mosaico

            EVIDENCIA.mkdir(parents=True, exist_ok=True)
            print(grabar(escena, inspector, EVIDENCIA))
            print(mosaico(escena, inspector, EVIDENCIA))
        else:
            from .media import visor

            visor(escena, inspector, piezas)


if __name__ == "__main__":
    raise SystemExit(main())
