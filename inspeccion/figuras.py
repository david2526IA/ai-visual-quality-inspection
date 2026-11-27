"""Figuras del estudio, dibujadas solo a partir de ``estudio.json``.

Reglas de dibujo comunes:
    * el color identifica a la entidad (detector o corrección) y no cambia entre figuras;
    * un solo eje vertical por panel;
    * toda proporción lleva su intervalo de Wilson al 95 %;
    * las cifras exactas están además en las tablas de la memoria y del README.
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # sin ventana: se ejecuta igual en un servidor

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import PercentFormatter

# Cada tema define superficie, tintas, rejilla y los cuatro tonos categóricos. Los tonos
# oscuros no son una inversión: son pasos propios validados sobre la superficie oscura.
# El orden de los tonos es el mecanismo de seguridad para daltonismo: no reordenar.
TEMAS = {
    "claro": ("#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df", ("#2a78d6", "#eb6834", "#1baf7a", "#eda100")),
    "oscuro": ("#1a1a19", "#f0efec", "#c3c2b7", "#383835", ("#3987e5", "#d95926", "#199e70", "#c98500")),
}
SUPERFICIE, TINTA, TINTA_SUAVE, REJILLA, TONOS = TEMAS["claro"]
COLOR_DETECTOR = dict(zip(("diferencia", "estadistico", "supervisado"), TONOS, strict=False))
NOMBRE_DETECTOR = {"diferencia": "Diferencia", "estadistico": "Estadístico", "supervisado": "Supervisado"}
COLOR_CORRECCION = dict(zip(("global", "plano", "cuadratica", "homomorfica"), TONOS, strict=True))
NOMBRE_CORRECCION = {"global": "Global", "plano": "Plana", "cuadratica": "Cuadrática", "homomorfica": "Homomórfica"}
MARCADOR_CORRECCION = {"global": "o", "plano": "s", "cuadratica": "^", "homomorfica": "D"}
NOMBRE_DEFECTO = {"aranazo": "Arañazo", "mancha": "Mancha", "taladro_ausente": "Taladro ausente", "rebaba": "Rebaba"}
NOMBRE_TAMANO = {"aranazo": "Anchura (mm)", "mancha": "Eje mayor (mm)", "rebaba": "Radio del saliente (mm)"}
NOMBRE_PERTURBACION = {
    "gradiente": "Gradiente (amplitud)",
    "foco": "Foco (caída)",
    "desenfoque": "Desenfoque (σ, px)",
    "ruido": "Ruido (σ, niveles)",
}
PUNTOS_POR_PULGADA = 200


def aplicar_tema(nombre: str) -> None:
    """Cambia los colores de todas las figuras siguientes (``claro`` u ``oscuro``)."""
    global SUPERFICIE, TINTA, TINTA_SUAVE, REJILLA, TONOS
    SUPERFICIE, TINTA, TINTA_SUAVE, REJILLA, TONOS = TEMAS[nombre]
    # Se actualizan en el sitio para que el color siga identificando a la misma entidad.
    COLOR_DETECTOR.update(zip(list(COLOR_DETECTOR), TONOS, strict=False))
    COLOR_CORRECCION.update(zip(list(COLOR_CORRECCION), TONOS, strict=True))
    plt.rcParams.update(
        {
            "figure.facecolor": SUPERFICIE,
            "axes.facecolor": SUPERFICIE,
            "savefig.facecolor": SUPERFICIE,
            "axes.edgecolor": REJILLA,
            "axes.labelcolor": TINTA_SUAVE,
            "xtick.color": TINTA_SUAVE,
            "ytick.color": TINTA_SUAVE,
            "text.color": TINTA,
            "legend.labelcolor": TINTA,
            "axes.grid": True,
            "grid.color": REJILLA,
            "grid.linewidth": 0.8,
            "axes.axisbelow": True,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.family": "sans-serif",
            "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
            "font.size": 9,
            "axes.titlesize": 10,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "legend.frameon": False,
            "lines.linewidth": 2,
            "lines.markersize": 5,
        }
    )


aplicar_tema("claro")


def _guardar(figura: plt.Figure, ruta: Path) -> Path:
    """Guarda y cierra una figura."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    figura.savefig(ruta, dpi=PUNTOS_POR_PULGADA, bbox_inches="tight")
    plt.close(figura)
    return ruta


def _errores(proporciones: list[dict]) -> np.ndarray:
    """Barras de error asimétricas (abajo, arriba) a partir de intervalos de Wilson."""
    return np.array(
        [
            [max(0.0, p["tasa"] - p["ic95"][0]) for p in proporciones],
            [max(0.0, p["ic95"][1] - p["tasa"]) for p in proporciones],
        ]
    )


def _porcentaje(eje: plt.Axes) -> None:
    """Eje vertical en porcentaje."""
    eje.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))


def detectores(datos: dict, carpeta: Path) -> Path:
    """E1: recall por tipo de defecto y falsos rechazos de cada detector."""
    resultado = datos["detectores"]["detectores"]
    defectos = list(NOMBRE_DEFECTO)
    figura, (izquierda, derecha) = plt.subplots(1, 2, figsize=(7.4, 3.0), gridspec_kw={"width_ratios": [3.4, 1]})
    ancho = 0.26
    for i, (nombre, color) in enumerate(COLOR_DETECTOR.items()):
        valores = [resultado[nombre]["recall_por_defecto"][d] for d in defectos]
        x = np.arange(len(defectos)) + (i - 1) * ancho
        izquierda.bar(x, [v["tasa"] for v in valores], ancho - 0.03, color=color, label=NOMBRE_DETECTOR[nombre])
        izquierda.errorbar(
            x, [v["tasa"] for v in valores], yerr=_errores(valores), fmt="none", ecolor=TINTA, elinewidth=0.8, capsize=2
        )
        falsos = resultado[nombre]["falsos_rechazos"]
        derecha.bar(i, falsos["tasa"], 0.6, color=color)
        derecha.errorbar(
            i, falsos["tasa"], yerr=_errores([falsos]), fmt="none", ecolor=TINTA, elinewidth=0.8, capsize=2
        )
    alfa = datos["meta"]["configuracion"]["calibracion"]["alfa"]
    derecha.axhline(alfa, color=TINTA_SUAVE, linewidth=1, linestyle=":")
    izquierda.set_xticks(range(len(defectos)), [NOMBRE_DEFECTO[d] for d in defectos])
    izquierda.set_title("Defectos detectados")
    izquierda.set_ylim(0, 1.05)
    derecha.set_xticks([])
    derecha.set_title("Buenas rechazadas")
    derecha.set_xlabel(f"línea de puntos: objetivo {alfa:.0%}", fontsize=8)
    derecha.set_ylim(0, max(0.05, derecha.get_ylim()[1] * 1.15))
    for eje in (izquierda, derecha):
        _porcentaje(eje)
        eje.grid(axis="x", visible=False)
    figura.legend(*izquierda.get_legend_handles_labels(), loc="lower center", ncols=3, bbox_to_anchor=(0.5, -0.07))
    figura.tight_layout()
    return _guardar(figura, carpeta / "e1-detectores.png")


def iluminacion(datos: dict, carpeta: Path) -> Path:
    """E2: falsos rechazos según la intensidad de cada perturbación y la corrección."""
    tabla = datos["iluminacion"]
    perturbaciones = datos["meta"]["configuracion"]["perturbaciones"]
    figura, ejes = plt.subplots(2, 2, figsize=(7.4, 5.0), sharey=True)
    for eje, (tipo, niveles) in zip(ejes.flat, perturbaciones.items(), strict=False):
        for correccion, color in COLOR_CORRECCION.items():
            claves = ["nominal", *[f"{tipo}:{n:g}" for n in niveles]]
            valores = [tabla[c][correccion]["estadistico"]["falsos_rechazos"] for c in claves]
            eje.errorbar(
                [0, *niveles],
                [v["tasa"] for v in valores],
                yerr=_errores(valores),
                color=color,
                marker=MARCADOR_CORRECCION[correccion],
                label=NOMBRE_CORRECCION[correccion],
                elinewidth=0.8,
                capsize=2,
            )
        eje.set_title(NOMBRE_PERTURBACION[tipo])
        eje.set_ylim(-0.03, 1.05)
        _porcentaje(eje)
    for eje in ejes[:, 0]:
        eje.set_ylabel("Buenas rechazadas")
    figura.legend(
        *ejes[0, 0].get_legend_handles_labels(),
        loc="lower center",
        ncols=4,
        bbox_to_anchor=(0.5, -0.11),
        title="Corrección de iluminación (detector estadístico; 0 = nominal)",
    )
    figura.tight_layout()
    return _guardar(figura, carpeta / "e2-iluminacion.png")


def cobertura(datos: dict, carpeta: Path) -> Path:
    """E3: distribución observada de los falsos rechazos frente a la teórica."""
    c = datos["cobertura"]
    m = c["n_prueba"]
    cuentas = np.array(c["histograma"], float)
    pmf = np.array(c["pmf_teorica"])
    x = np.arange(len(pmf)) / m
    figura, eje = plt.subplots(figsize=(7.4, 2.8))
    eje.bar(x, cuentas[: len(pmf)] / cuentas.sum(), width=0.8 / m, color=TONOS[0], label="Remuestreos")
    eje.plot(x, pmf, color=TONOS[1], marker="o", markersize=3, label="Beta-Binomial teórica")
    eje.axvline(c["alfa"], color=TINTA_SUAVE, linestyle=":", linewidth=1)
    eje.text(c["alfa"], eje.get_ylim()[1] * 0.95, f" objetivo {c['alfa']:.0%}", color=TINTA_SUAVE, fontsize=8)
    eje.set_xlim(-0.002, 0.06)
    eje.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    eje.set_xlabel("Falsos rechazos en una partición")
    eje.set_ylabel("Frecuencia relativa")
    eje.set_title("Cobertura del umbral conforme")
    eje.legend()
    return _guardar(figura, carpeta / "e3-cobertura.png")


def deriva(datos: dict, carpeta: Path) -> Path:
    """E4: piezas buenas rechazadas sin y con monitor, y piezas retenidas."""
    tabla = datos["deriva"]
    claves = datos["meta"]["condiciones"]
    series = (
        ("Rechazadas sin monitor", TONOS[0], [tabla[c]["sin_monitor"]["buenas_rechazadas"] for c in claves]),
        ("Rechazadas con monitor", TONOS[1], [tabla[c]["con_monitor"]["buenas_rechazadas"] for c in claves]),
        ("Retenidas para revisión", TONOS[2], [tabla[c]["alarma_buenas"] for c in claves]),
    )
    figura, eje = plt.subplots(figsize=(7.4, 0.36 * len(claves) + 1.2))
    alto = 0.27
    for i, (etiqueta, color, valores) in enumerate(series):
        eje.barh(
            np.arange(len(claves)) + (i - 1) * alto,
            [v["tasa"] for v in valores],
            alto - 0.03,
            color=color,
            label=etiqueta,
        )
    eje.set_yticks(range(len(claves)), [c.replace(":", " ").replace(".", ",") for c in claves])
    eje.invert_yaxis()
    eje.set_xlim(0, 1.02)
    eje.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    eje.grid(axis="y", visible=False)
    eje.set_title("Qué ocurre con las piezas buenas")
    eje.legend(loc="lower center", bbox_to_anchor=(0.45, -0.17), ncols=3)
    return _guardar(figura, carpeta / "e4-deriva.png")


def eficiencia(datos: dict, carpeta: Path) -> Path:
    """E5: rendimiento frente al número de piezas buenas de ajuste."""
    figura, ejes = plt.subplots(1, 2, figsize=(7.4, 2.8))
    for eje, medida, titulo in zip(
        ejes, ("recall", "falsos_rechazos"), ("Defectos detectados", "Buenas rechazadas"), strict=True
    ):
        for nombre, serie in datos["eficiencia"].items():
            n = [int(k) for k in serie]
            valores = [serie[str(k)][medida] for k in n]
            eje.errorbar(
                n,
                [v["tasa"] for v in valores],
                yerr=_errores(valores),
                marker="o",
                color=COLOR_DETECTOR[nombre],
                label=NOMBRE_DETECTOR[nombre],
                elinewidth=0.8,
                capsize=2,
            )
        eje.set_xscale("log")
        eje.set_xticks(n, [str(k) for k in n])
        eje.minorticks_off()
        eje.set_xlabel("Piezas buenas de ajuste")
        eje.set_title(titulo)
        eje.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    figura.legend(*ejes[0].get_legend_handles_labels(), loc="lower center", ncols=2, bbox_to_anchor=(0.5, -0.07))
    figura.tight_layout()
    return _guardar(figura, carpeta / "e5-eficiencia.png")


def pod(datos: dict, carpeta: Path) -> Path:
    """Curvas de probabilidad de detección, con banda del 95 % y frecuencias por tramos."""
    figura, ejes = plt.subplots(1, 3, figsize=(7.4, 2.9), sharey=True)
    for eje, (defecto, d) in zip(ejes, datos["pod"].items(), strict=True):
        x = np.array(d["rejilla_mm"])
        for nombre, curva in d["detectores"].items():
            color = COLOR_DETECTOR[nombre]
            eje.plot(x, curva["pod"], color=color, label=NOMBRE_DETECTOR[nombre])
            eje.fill_between(x, curva["inferior"], curva["superior"], color=color, alpha=0.12, linewidth=0)
            eje.scatter(
                [t["centro_mm"] for t in curva["tramos"]],
                [t["tasa"] for t in curva["tramos"]],
                s=14,
                color=color,
                edgecolors=SUPERFICIE,
                linewidths=0.8,
                zorder=3,
            )
        eje.axhline(0.9, color=TINTA_SUAVE, linestyle=":", linewidth=1)
        eje.set_xscale("log")
        marcas = [v for v in (0.1, 0.2, 0.4, 0.8, 1.6, 3.2, 6.4) if x[0] <= v <= x[-1]]
        eje.set_xticks(marcas, [f"{v:g}".replace(".", ",") for v in marcas])
        eje.minorticks_off()
        eje.set_title(NOMBRE_DEFECTO[defecto])
        eje.set_xlabel(NOMBRE_TAMANO[defecto])
        _porcentaje(eje)
    ejes[0].set_ylabel("Probabilidad de detección")
    figura.legend(*ejes[0].get_legend_handles_labels(), loc="lower center", ncols=3, bbox_to_anchor=(0.5, -0.07))
    figura.tight_layout()
    return _guardar(figura, carpeta / "pod.png")


def dibujar_todas(datos: dict, carpeta: Path) -> list[Path]:
    """Genera todas las figuras: en claro para documentos y en oscuro para la interfaz."""
    figuras = (detectores, iluminacion, cobertura, deriva, eficiencia, pod)
    rutas = []
    for tema, destino in (("oscuro", carpeta / "oscuro"), ("claro", carpeta)):
        aplicar_tema(tema)  # el claro va el último y queda como tema activo
        rutas += [dibujar(datos, destino) for dibujar in figuras]
    return rutas
