"""Compone la memoria científica en PDF.

Las tablas, las figuras y los veredictos salen de ``estudio.json``. La interpretación
está en ``docs/discusion.md``, redactada a mano después de ver los resultados: si se
repite el estudio, hay que revisar sus cifras.
"""

import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .figuras import NOMBRE_CORRECCION, NOMBRE_DEFECTO, NOMBRE_DETECTOR

DISCUSION = Path(__file__).resolve().parent.parent / "docs" / "discusion.md"
MARGEN = 22 * mm
ANCHO_UTIL = A4[0] - 2 * MARGEN
TINTA, GRIS, LINEA = colors.HexColor("#111418"), colors.HexColor("#565d66"), colors.HexColor("#c9ccd1")

# Familias candidatas: (normal, negrita, cursiva). Se usa la primera disponible.
FUENTES = (
    ("C:/Windows/Fonts/cambria.ttc", "C:/Windows/Fonts/cambriab.ttf", "C:/Windows/Fonts/cambriai.ttf"),
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
    ),
)

REFERENCIAS = (
    (
        "Defard, Setkov, Loesch y Audigier. PaDiM: a Patch Distribution Modeling Framework for Anomaly Detection "
        "and Localization.",
        "2011.08785",
    ),
    ("Roth et al. Towards Total Recall in Industrial Anomaly Detection (PatchCore).", "2106.08265"),
    (
        "Angelopoulos y Bates. A Gentle Introduction to Conformal Prediction and Distribution-Free Uncertainty "
        "Quantification.",
        "2107.07511",
    ),
    ("Bates, Candès, Lei, Romano y Sesia. Testing for Outliers with Conformal p-values.", "2104.08279"),
    (
        "Rabanser, Günnemann y Lipton. Failing Loudly: An Empirical Study of Methods for Detecting Dataset Shift.",
        "1810.11953",
    ),
    (
        "Lee, Lee, Lee y Shin. A Simple Unified Framework for Detecting Out-of-Distribution Samples and Adversarial "
        "Attacks.",
        "1807.03888",
    ),
    ("Geifman y El-Yaniv. Selective Classification for Deep Neural Networks.", "1705.08500"),
    (
        "U.S. Department of Defense. MIL-HDBK-1823A, Nondestructive Evaluation System Reliability Assessment, 2009.",
        None,
    ),
)


def _registrar_fuentes() -> str:
    """Registra una familia con serifa y devuelve su nombre."""
    for normal, negrita, cursiva in FUENTES:
        if Path(normal).exists():
            pdfmetrics.registerFont(TTFont("Texto", normal))
            pdfmetrics.registerFont(TTFont("Texto-B", negrita))
            pdfmetrics.registerFont(TTFont("Texto-I", cursiva))
            pdfmetrics.registerFontFamily(
                "Texto", normal="Texto", bold="Texto-B", italic="Texto-I", boldItalic="Texto-B"
            )
            return "Texto"
    return "Times-Roman"


def pct(valor: float, cifras: int = 1) -> str:
    """Porcentaje con coma decimal."""
    return f"{100 * valor:.{cifras}f}".replace(".", ",") + " %"


def intervalo(p: dict) -> str:
    """``tasa [inferior; superior]`` en porcentaje."""
    return f"{pct(p['tasa'])} [{100 * p['ic95'][0]:.1f}; {100 * p['ic95'][1]:.1f}]".replace(".", ",")


def puntos(diferencia: float, cifras: int = 1) -> str:
    """Diferencia entre dos proporciones, en puntos porcentuales."""
    return f"{100 * diferencia:.{cifras}f}".replace(".", ",") + " puntos"


def milimetros(valor: float | None) -> str:
    """Tamaño de la curva POD; indica cuando queda fuera del rango ensayado."""
    return "fuera de rango" if valor is None else f"{valor:.2f} mm".replace(".", ",")


class Memoria:
    """Acumula los elementos del documento."""

    def __init__(self, figuras: Path) -> None:
        """Prepara estilos."""
        familia = _registrar_fuentes()
        base = dict(fontName=familia, fontSize=10, leading=14, textColor=TINTA)
        negrita = "Texto-B" if familia == "Texto" else "Times-Bold"
        titular = {**base, "fontName": negrita}
        self.estilos = {
            "texto": ParagraphStyle("texto", **base, alignment=TA_JUSTIFY, spaceAfter=6),
            "titulo": ParagraphStyle("titulo", **{**titular, "fontSize": 17, "leading": 22}, spaceAfter=6),
            "autor": ParagraphStyle("autor", **{**base, "textColor": GRIS}, spaceAfter=14),
            "h1": ParagraphStyle(
                "h1", **{**titular, "fontSize": 13, "leading": 17}, spaceBefore=12, spaceAfter=6, keepWithNext=1
            ),
            "h2": ParagraphStyle(
                "h2", **{**titular, "fontSize": 10.5, "leading": 15}, spaceBefore=8, spaceAfter=4, keepWithNext=1
            ),
            "lista": ParagraphStyle("lista", **base, leftIndent=14, bulletIndent=4, spaceAfter=2),
            "pie": ParagraphStyle("pie", **{**base, "fontSize": 8.4, "leading": 11, "textColor": GRIS}, spaceAfter=10),
            "celda": ParagraphStyle("celda", **{**base, "fontSize": 8.2, "leading": 10.5}),
        }
        self.figuras = figuras
        self.elementos: list = []
        self.n_figura = self.n_tabla = 0

    def texto(self, contenido: str, estilo: str = "texto", vineta: str | None = None) -> None:
        """Párrafo con marcado de ReportLab."""
        self.elementos.append(Paragraph(contenido, self.estilos[estilo], bulletText=vineta))

    def lista(self, puntos: list[str]) -> None:
        """Lista con viñetas."""
        for punto in puntos:
            self.texto(punto, "lista", "•")

    def tabla(self, filas: list[list[str]], pie: str, anchos: list[float] | None = None) -> None:
        """Tabla numerada con pie."""
        self.n_tabla += 1
        celdas = [
            [Paragraph(f"<b>{c}</b>" if i == 0 else c, self.estilos["celda"]) for c in fila]
            for i, fila in enumerate(filas)
        ]
        anchos = anchos or [ANCHO_UTIL / len(filas[0])] * len(filas[0])
        tabla = Table(celdas, colWidths=anchos, repeatRows=1)
        tabla.setStyle(
            TableStyle(
                [
                    ("LINEABOVE", (0, 0), (-1, 0), 0.9, TINTA),
                    ("LINEBELOW", (0, 0), (-1, 0), 0.5, TINTA),
                    ("LINEBELOW", (0, -1), (-1, -1), 0.9, TINTA),
                    ("LINEBELOW", (0, 1), (-1, -2), 0.25, LINEA),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ]
            )
        )
        self.elementos.append(
            KeepTogether([tabla, Spacer(1, 3), Paragraph(f"<b>Tabla {self.n_tabla}.</b> {pie}", self.estilos["pie"])])
        )

    def figura(self, nombre: str, pie: str) -> None:
        """Figura numerada, escalada al ancho de página."""
        ruta = self.figuras / f"{nombre}.png"
        if not ruta.exists():
            raise FileNotFoundError(f"Falta la figura {ruta}; ejecuta antes «python -m inspeccion figuras»")
        ancho, alto = ImageReader(str(ruta)).getSize()
        self.n_figura += 1
        self.elementos.append(
            KeepTogether(
                [
                    Image(str(ruta), ANCHO_UTIL, ANCHO_UTIL * alto / ancho),
                    Paragraph(f"<b>Figura {self.n_figura}.</b> {pie}", self.estilos["pie"]),
                ]
            )
        )

    def veredicto(self, identificador: str, hipotesis: dict, frase: str) -> None:
        """Resultado de una hipótesis, destacado."""
        estado = "APOYADA" if hipotesis["apoyada"] else "NO APOYADA"
        self.texto(f"<b>{identificador}: {estado}.</b> {frase}")


def _markdown(memoria: Memoria, ruta: Path) -> None:
    """Inserta un markdown sencillo: encabezados ``##``/``###``, viñetas, negritas y párrafos."""
    bloques = re.split(r"\n\s*\n", ruta.read_text(encoding="utf-8").strip())
    for bloque in bloques:
        limpio = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escape(bloque.strip()))
        if limpio.startswith("# "):
            continue  # el título lo pone la memoria
        if limpio.startswith("## "):
            memoria.texto(limpio[3:], "h2")
        elif limpio.startswith("- "):
            memoria.lista([" ".join(p.split()) for p in re.split(r"\n- ", limpio[2:])])
        else:
            memoria.texto(" ".join(limpio.split()))


def _metodo(m: Memoria, datos: dict) -> None:
    """Secciones fijas: introducción, antecedentes y método."""
    config = datos["meta"]["configuracion"]
    t = config["tamanos"]
    alfa = config["calibracion"]["alfa"]
    m.texto("1. Introducción", "h1")
    m.texto(
        "Una estación de inspección visual toma una decisión binaria sobre cada pieza. Su fallo más visible no es "
        "dejar pasar un defecto, sino rechazar en masa piezas buenas "
        "cuando cambian las condiciones de imagen. Este "
        "trabajo estudia, en simulación, la pregunta preregistrada: <i>¿puede la estación mantener acotada la tasa "
        "de falsos rechazos y reconocer cuándo debe dejar de decidir cuando cambia la iluminación?</i>"
    )
    m.texto(
        "Las contribuciones son: (i) un banco reproducible con física, defectos parametrizados y semillas "
        "separadas por construcción; (ii) la combinación de un umbral conforme con un monitor de deriva que "
        "retiene piezas; y (iii) un estudio preregistrado con réplicas, comparaciones pareadas y curvas de "
        "probabilidad de detección."
    )
    m.texto("2. Antecedentes", "h1")
    m.texto(
        "La detección de anomalías industriales con solo ejemplos correctos modela la distribución normal de las "
        "características de la imagen, como PaDiM [1] y PatchCore [2]. La predicción conforme fija umbrales con "
        "garantías de muestra finita sin suponer una distribución [3], y se ha aplicado a la detección de "
        "atípicos [4]. Detectar cambios de distribución antes de confiar en un modelo [5], por ejemplo con "
        "distancias de Mahalanobis [6], permite abstenerse en lugar de decidir [7]. La fiabilidad de una "
        "inspección se expresa habitualmente con curvas de probabilidad de detección [8]."
    )
    m.texto("3. Método", "h1")
    m.texto("3.1 Estación y piezas", "h2")
    m.texto(
        "La estación se simula en MuJoCo: una placa de 60 × 40 × 8 mm con tres taladros avanza a 0,10 m/s bajo "
        "una cámara cenital de 320 × 320 píxeles (0,36 mm por píxel en la cara superior). Hay cuatro defectos: "
        "arañazo, mancha, taladro ausente y rebaba. Color, posición, giro, intensidad de luz, tolerancia de "
        "los taladros, motas de polvo admisibles y ruido de sensor varían con la semilla de cada pieza."
    )
    m.texto("3.2 Vista canónica y corrección de iluminación", "h2")
    m.texto(
        "La pieza se localiza, se alinea y se divide por una estimación de la iluminación sobre el material. Se "
        "comparan cuatro: un nivel <i>global</i>; un ajuste robusto <i>plano</i>; uno <i>cuadrático</i>; y uno "
        "<i>homomórfico</i> por convolución normalizada sobre una máscara de material."
    )
    m.texto("3.3 Detectores", "h2")
    m.lista(
        [
            "<b>Diferencia:</b> área de la mayor región que se aparta de la mediana de piezas buenas.",
            "<b>Estadístico:</b> media y desviación por píxel de piezas buenas; la puntuación promedia los 25 "
            "valores z mayores.",
            "<b>Supervisado:</b> bosque aleatorio sobre percentiles y áreas de ambos mapas. Se ajusta sin ver rebabas.",
        ]
    )
    m.texto("3.4 Umbral conforme", "h2")
    m.texto(
        f"Con <i>n</i> puntuaciones de calibración de piezas buenas, el umbral es la estadística de orden "
        f"<i>k</i> = ⌈(<i>n</i> + 1)(1 − α)⌉, con α = {pct(alfa, 0)}. Bajo intercambiabilidad, "
        "P(puntuación de una pieza buena nueva &gt; umbral) ≤ α. Condicionada a la calibración y con "
        "puntuaciones continuas, esa probabilidad sigue una Beta(<i>n</i> + 1 − <i>k</i>, <i>k</i>)."
    )
    m.texto("3.5 Monitor de deriva", "h2")
    m.texto(
        "Del recorte sin corregir se extraen nivel, pendientes y curvaturas de un ajuste cuadrático, residuo y "
        "nitidez. La distancia de Mahalanobis a las piezas de referencia se compara con un segundo umbral "
        f"conforme (α = {pct(config['calibracion']['alfa_deriva'], 0)}). Si lo supera, la pieza se retiene."
    )
    m.texto("3.6 Diseño experimental y estadística", "h2")
    m.texto(
        f"{config['diseno']['replicas']} réplicas independientes. En cada una: {t['ajuste_buenas']} piezas buenas "
        f"y {t['ajuste_por_defecto']} por defecto visible para ajustar, {t['calibracion_buenas']} buenas para "
        f"calibrar y {t['prueba_buenas']} buenas más {t['prueba_por_defecto']} por defecto para probar. "
        f"Las perturbaciones se aplican sobre las mismas imágenes de prueba ({len(datos['meta']['condiciones'])} "
        "condiciones). Se informan intervalos de Wilson al 95 % sobre las piezas agrupadas, McNemar exacto con "
        "corrección de Holm y regresión logística para las curvas POD. Los intervalos agrupados no recogen la "
        "variación entre ajustes; para ella se da el rango entre réplicas."
    )


def _resultados(m: Memoria, datos: dict) -> None:
    """Tablas, figuras y veredictos generados desde los datos."""
    h = datos["hipotesis"]
    m.texto("4. Resultados", "h1")
    m.texto("4.1 Detectores en condiciones nominales", "h2")
    detectores = datos["detectores"]["detectores"]
    filas = [["Detector", "Recall", "Falsos rechazos", "Recall en rebaba", "Rango de recall entre réplicas"]]
    for nombre, d in detectores.items():
        rango = d["recall_por_replica"]
        filas.append(
            [
                NOMBRE_DETECTOR[nombre],
                intervalo(d["recall"]),
                intervalo(d["falsos_rechazos"]),
                intervalo(d["recall_por_defecto"]["rebaba"]),
                f"{pct(min(rango))} a {pct(max(rango))}",
            ]
        )
    m.tabla(filas, "Condición nominal, corrección plana. Entre corchetes, intervalo de Wilson al 95 % (en %).")
    m.figura("e1-detectores", "Recall por tipo de defecto y piezas buenas rechazadas.")
    pruebas = datos["detectores"]["pruebas"]
    m.veredicto(
        "H1",
        h["H1"],
        f"El estadístico supera al de diferencia en {puntos(h['H1']['mejora_recall'])} de recall "
        f"(McNemar, p ajustada = {h['H1']['p_holm']:.1e}). En el defecto no visto, supervisado frente a "
        f"estadístico: {pruebas[1]['solo_a']} aciertos exclusivos frente a {pruebas[1]['solo_b']} "
        f"(p ajustada = {pruebas[1]['p_holm']:.2g}).",
    )

    m.texto("4.2 Corrección de la iluminación", "h2")
    claves = datos["meta"]["condiciones"]
    filas = [["Condición", *NOMBRE_CORRECCION.values()]]
    for clave in claves:
        celdas = []
        for correccion in NOMBRE_CORRECCION:
            d = datos["iluminacion"][clave][correccion]["estadistico"]
            celdas.append(f"{pct(d['falsos_rechazos']['tasa'])} / {pct(d['recall']['tasa'])}")
        filas.append([clave.replace(":", " "), *celdas])
    m.tabla(filas, "Falsos rechazos / recall del detector estadístico en cada condición.")
    m.figura("e2-iluminacion", "Piezas buenas rechazadas al aumentar cada perturbación.")
    if "H2" in h:
        m.veredicto(
            "H2",
            h["H2"],
            f"Con foco 0,8 la corrección cuadrática reduce los falsos rechazos en "
            f"{puntos(h['H2']['reduccion_falsos_rechazos'])} (criterio: 50 o más). Coste nominal: "
            f"{puntos(h['H2']['coste_nominal_falsos_rechazos'], 2)} en falsos rechazos y "
            f"{puntos(h['H2']['coste_nominal_recall'], 2)} en recall (negativo significa mejora).",
        )

    m.texto("4.3 Cobertura del umbral conforme", "h2")
    c = datos["cobertura"]
    m.figura("e3-cobertura", "Falsos rechazos en particiones aleatorias de calibración y prueba.")
    m.veredicto(
        "H3",
        h["H3"],
        f"Falsos rechazos observados por réplica: "
        f"{', '.join(pct(v) for v in c['observada_por_replica'])}; media {pct(h['H3']['media_observada'], 2)}. "
        f"Percentil 95 en remuestreos {pct(c['p95_remuestreos'], 2)} frente a {pct(c['p95_teorica'], 2)} "
        "teórico.",
    )

    m.texto("4.4 Monitor de deriva", "h2")
    filas = [
        [
            "Condición",
            "Rechazadas sin monitor",
            "Rechazadas con monitor",
            "Retenidas",
            "Defectuosas aceptadas con monitor",
        ]
    ]
    for clave in claves:
        d = datos["deriva"][clave]
        filas.append(
            [
                clave.replace(":", " "),
                pct(d["sin_monitor"]["buenas_rechazadas"]["tasa"]),
                pct(d["con_monitor"]["buenas_rechazadas"]["tasa"]),
                pct(d["alarma_buenas"]["tasa"]),
                pct(d["con_monitor"]["defectuosas_aceptadas"]["tasa"]),
            ]
        )
    m.tabla(filas, "Piezas buenas (columnas 2 a 4) y defectuosas aceptadas, detector estadístico con corrección plana.")
    m.figura("e4-deriva", "Destino de las piezas buenas.")
    if "H4" in h:
        m.veredicto(
            "H4",
            h["H4"],
            f"Con foco 0,8 se rechazan {pct(h['H4']['buenas_rechazadas_con_monitor'])} de las "
            f"buenas, pero se retienen {pct(h['H4']['buenas_retenidas'])}. El criterio no penaliza retener; "
            "ambas cifras deben leerse juntas.",
        )

    m.texto("4.5 Eficiencia de datos", "h2")
    m.figura("e5-eficiencia", "Detectores sin etiquetas ajustados con distinto número de piezas buenas.")
    if "H5" in h:
        m.veredicto(
            "H5",
            h["H5"],
            f"La pérdida de recall con 50 piezas frente a {h['H5']['comparado_con']} es de "
            f"{puntos(h['H5']['perdida_recall'], 2)} (criterio: 2 o menos).",
        )

    m.texto("4.6 Probabilidad de detección", "h2")
    filas = [["Defecto (magnitud)", "Detector", "a50", "a90", "a90/95"]]
    magnitud = {"aranazo": "anchura", "mancha": "eje mayor", "rebaba": "radio"}
    for defecto, d in datos["pod"].items():
        for nombre, curva in d["detectores"].items():
            filas.append(
                [
                    f"{NOMBRE_DEFECTO[defecto]} ({magnitud[defecto]})",
                    NOMBRE_DETECTOR[nombre],
                    milimetros(curva["a50_mm"]),
                    milimetros(curva["a90_mm"]),
                    milimetros(curva["a90_95_mm"]),
                ]
            )
    m.tabla(filas, "Tamaños con probabilidad de detección del 50 % y 90 %, y cota superior al 95 % de este último.")
    m.figura("pod", "Curvas POD con banda del 95 %. Los puntos son frecuencias observadas por tramos.")

    m.texto("4.7 Bucle cerrado y tiempo de decisión", "h2")
    filas = [
        [
            "Escenario",
            "Piezas",
            "Destino correcto",
            "Buenas rechazadas",
            "Defectuosas aceptadas",
            "Retenidas",
            "Perdidas",
        ]
    ]
    for nombre, e in datos["estacion"].items():
        filas.append(
            [
                nombre,
                str(e["piezas"]),
                str(e["destino_correcto"]),
                str(e["buenas_rechazadas"]),
                str(e["defectuosas_aceptadas"]),
                str(e["retenidas"]),
                str(e["perdidas"]),
            ]
        )
    m.tabla(
        filas,
        "Estación simulada con física. «+monitor» indica el monitor de deriva activo.",
        [ANCHO_UTIL * 0.22, *[ANCHO_UTIL * 0.13] * 6],
    )
    filas = [["Detector", "Mediana", "Percentil 95"]]
    for nombre, t in datos["latencia"].items():
        filas.append(
            [
                NOMBRE_DETECTOR[nombre],
                f"{t['mediana_ms']:.1f} ms".replace(".", ","),
                f"{t['p95_ms']:.1f} ms".replace(".", ","),
            ]
        )
    m.tabla(
        filas,
        "Decisión completa (localizar, monitor, corregir y puntuar), sin renderizado, en el equipo del "
        "estudio. Depende de la carga del equipo.",
    )


def _cabecera_pie(canvas: Canvas, documento: SimpleDocTemplate) -> None:
    """Numeración y aviso de simulación en cada página."""
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(GRIS)
    canvas.drawString(MARGEN, 12 * mm, "Resultados de simulación. No estiman el rendimiento de un sistema físico.")
    canvas.drawRightString(A4[0] - MARGEN, 12 * mm, str(documento.page))
    canvas.restoreState()


def componer(datos: dict, figuras: Path, salida: Path, discusion: Path = DISCUSION) -> Path:
    """Genera el PDF.

    Args:
        datos: contenido de ``estudio.json``.
        figuras: carpeta con las figuras ya dibujadas.
        salida: ruta del PDF.
        discusion: markdown con la interpretación.
    """
    m = Memoria(figuras)
    meta = datos["meta"]
    m.texto(
        "Detectar, calibrar y saber cuándo dejar de decidir: un estudio preregistrado de inspección visual "
        "bajo cambios de iluminación",
        "titulo",
    )
    m.texto(
        f"Informe técnico · versión {meta['version']} · datos del {meta['fecha'][:10]}"
        + (" · <b>ENSAYO REDUCIDO, NO INFORMABLE</b>" if meta["reducido"] else ""),
        "autor",
    )
    h = datos["hipotesis"]
    apoyadas = [k for k, v in h.items() if v["apoyada"]]
    no_apoyadas = [k for k, v in h.items() if not v["apoyada"]]
    resumen = (
        f"Se evalúa en simulación una estación de inspección con {meta['piezas_prueba']} piezas de prueba en "
        f"{len(meta['condiciones'])} condiciones. Hipótesis apoyadas: {', '.join(apoyadas) or 'ninguna'}. "
        f"No apoyadas: {', '.join(no_apoyadas) or 'ninguna'}."
    )
    m.texto("<b>Resumen.</b> " + resumen)
    m.texto(
        f"<b>Abstract.</b> <i>We study, in simulation, whether a visual inspection station can bound its false "
        f"reject rate and recognise when to stop deciding under illumination change. A preregistered study with "
        f"{meta['piezas_prueba']} test parts and {len(meta['condiciones'])} conditions compares illumination "
        f"corrections, three detectors, a split-conformal threshold and a drift monitor. Supported hypotheses: "
        f"{', '.join(apoyadas) or 'none'}; not supported: {', '.join(no_apoyadas) or 'none'}.</i>"
    )
    _metodo(m, datos)
    _resultados(m, datos)
    m.texto("5. Discusión", "h1")
    if discusion.exists():
        _markdown(m, discusion)
    else:
        m.texto("La discusión todavía no está redactada.")
    m.texto("6. Reproducibilidad", "h1")
    e = meta["entorno"]
    m.texto(
        f"Python {e['python']}, MuJoCo {e['mujoco']}, NumPy {e['numpy']}, scikit-learn {e['scikit_learn']}; "
        f"duración {meta['duracion_s'] / 60:.0f} minutos. Órdenes: <font face='Courier'>python -m inspeccion "
        "estudio</font>, <font face='Courier'>figuras</font> y <font face='Courier'>memoria</font>. Preregistro "
        "en docs/preregistro.md y desviaciones en docs/decisiones.md."
    )
    m.texto("Referencias", "h1")
    for numero, (texto, arxiv) in enumerate(REFERENCIAS, 1):
        enlace = f' <a href="https://arxiv.org/abs/{arxiv}" color="#1457a8">arXiv:{arxiv}</a>' if arxiv else ""
        m.texto(escape(texto) + enlace, "lista", f"[{numero}]")
    salida.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(salida),
        pagesize=A4,
        leftMargin=MARGEN,
        rightMargin=MARGEN,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="Inspección visual bajo cambios de iluminación",
        author="ai-visual-quality-inspection",
    ).build(m.elementos, onFirstPage=_cabecera_pie, onLaterPages=_cabecera_pie)
    return salida
