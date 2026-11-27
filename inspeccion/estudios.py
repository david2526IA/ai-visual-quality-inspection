"""El estudio confirmatorio descrito en ``docs/preregistro.md``.

Se renderiza cada pieza una sola vez y las perturbaciones se aplican sobre la imagen,
así todos los métodos y condiciones se comparan sobre **las mismas piezas** (diseño
pareado). Cada función ``analizar_*`` recibe datos ya recogidos y no vuelve a simular,
lo que permite probarlas con datos sintéticos.

Resultado: un diccionario serializable que alimentan las figuras, la memoria y la web.
"""

import platform
import time
from collections.abc import Callable
from datetime import datetime

import mujoco
import numpy as np
import sklearn
from scipy import stats

from . import __version__
from .calibracion import cobertura_empirica, rango_conforme, umbral_conforme
from .datos import NO_VISTO, fotografiar, lote, lote_por_tamano, recortar_lote, semilla_base
from .detectores import Diferencia, Estadistico
from .escena import DEFECTOS, DEFECTOS_CON_TAMANO, Escena, Pieza
from .estacion import secuencia, turno
from .estadistica import ajustar_pod, holm, mcnemar, proporcion
from .iluminacion import perturbar
from .inspector import NOMBRES_DETECTORES, Banco, preparar_banco, puntuar_vistas, vistas_de

NOMINAL = "nominal"
DETECTORES_RAPIDOS = ("diferencia", "estadistico")  # se evalúan en todas las condiciones
NIVEL_SIGNIFICACION = 0.05

# Márgenes de los criterios preregistrados (en proporción, no en puntos).
H1_MEJORA = 0.05
H2_REDUCCION, H2_COSTE = 0.50, 0.01
H2_CONDICION = H4_CONDICION = "foco:0.8"
H3_EXCESO = 0.002
H3_MARGEN_P95 = 0.005
H4_LIMITE = 0.05
H5_PERDIDA = 0.02

Progreso = Callable[[str], None]


def condiciones(config: dict) -> list[tuple[str, tuple[str, float] | None]]:
    """``[(clave, perturbación)]``: la nominal y cada nivel de cada perturbación."""
    resultado: list[tuple[str, tuple[str, float] | None]] = [(NOMINAL, None)]
    for tipo, niveles in config["perturbaciones"].items():
        resultado += [(f"{tipo}:{nivel:g}", (tipo, float(nivel))) for nivel in niveles]
    return resultado


# ── Recogida de datos ───────────────────────────────────────────────────────


def recoger_replica(escena: Escena, config: dict, replica: int, progreso: Progreso) -> dict:
    """Ajusta todo en una réplica y puntúa sus piezas de prueba en cada condición."""
    detectores_cfg = config["detectores"]
    correcciones = tuple(detectores_cfg["correcciones"])
    referencia = detectores_cfg["correccion_referencia"]
    tamanos = config["tamanos"]

    progreso(f"réplica {replica + 1}: ajuste y calibración")
    banco = preparar_banco(escena, config, correcciones, replica)

    piezas = lote(semilla_base(config, replica, "prueba"), tamanos["prueba_buenas"], tamanos["prueba_por_defecto"])
    imagenes = fotografiar(escena, piezas)

    puntuaciones: dict = {}
    deriva: dict = {}
    for clave, perturbacion in condiciones(config):
        progreso(f"réplica {replica + 1}: condición {clave}")
        actuales = (
            imagenes
            if perturbacion is None
            else [perturbar(im, *perturbacion, p.semilla) for im, p in zip(imagenes, piezas, strict=True)]
        )
        recortes = recortar_lote(actuales)
        deriva[clave] = np.array([np.inf if r is None else banco.monitor.puntuar(r) for r in recortes])
        puntuaciones[clave] = {}
        for correccion in correcciones:
            vistas = vistas_de(recortes, correccion)
            # El supervisado es lento y solo interviene en H1: se evalúa en nominal con la referencia.
            nombres = NOMBRES_DETECTORES if (clave == NOMINAL and correccion == referencia) else DETECTORES_RAPIDOS
            puntuaciones[clave][correccion] = {
                n: puntuar_vistas(banco.detectores[correccion][n], vistas) for n in nombres
            }

    return {"banco": banco, "piezas": piezas, "imagenes": imagenes, "puntuaciones": puntuaciones, "deriva": deriva}


def datos_eficiencia(escena: Escena, config: dict, replica: int, datos: dict) -> dict:
    """Reajusta los detectores sin etiquetas con menos piezas buenas (H5)."""
    referencia = config["detectores"]["correccion_referencia"]
    alfa = config["calibracion"]["alfa"]
    tamanos = config["tamanos"]
    ajuste = lote(semilla_base(config, replica, "ajuste"), max(config["eficiencia"]["piezas_buenas"]))
    calibracion = lote(semilla_base(config, replica, "calibracion"), tamanos["calibracion_buenas"])
    vistas_ajuste = [v for v in vistas_de(recortar_lote(fotografiar(escena, ajuste)), referencia) if v is not None]
    vistas_cal = vistas_de(recortar_lote(fotografiar(escena, calibracion)), referencia)
    vistas_prueba = vistas_de(recortar_lote(datos["imagenes"]), referencia)
    resultado: dict = {}
    for n in config["eficiencia"]["piezas_buenas"]:
        buenas = np.stack(vistas_ajuste[:n])
        for detector in (Diferencia().ajustar(buenas), Estadistico().ajustar(buenas)):
            umbral = umbral_conforme(puntuar_vistas(detector, vistas_cal), alfa)
            resultado[(n, detector.nombre)] = puntuar_vistas(detector, vistas_prueba) > umbral
    return resultado


def datos_pod(escena: Escena, config: dict, replica: int, banco: Banco) -> dict:
    """Detecciones frente al tamaño del defecto, en condiciones nominales."""
    referencia = config["detectores"]["correccion_referencia"]
    resultado: dict = {}
    for indice, defecto in enumerate(DEFECTOS_CON_TAMANO):
        base = semilla_base(config, replica, "pod") + indice * 10_000
        piezas = lote_por_tamano(base, defecto, tuple(config["pod"][defecto]), config["pod"]["piezas_por_defecto"])
        vistas = vistas_de(recortar_lote(fotografiar(escena, piezas)), referencia)
        resultado[defecto] = {
            "tamano": np.array([p.tamano for p in piezas]),
            "detectado": {
                n: puntuar_vistas(banco.detectores[referencia][n], vistas) > banco.umbrales[referencia][n]
                for n in NOMBRES_DETECTORES
            },
        }
    return resultado


# ── Análisis ────────────────────────────────────────────────────────────────


def etiquetas(piezas: list[Pieza]) -> tuple[np.ndarray, np.ndarray]:
    """``(es_defectuosa, tipo)`` de cada pieza."""
    tipos = np.array([p.defecto or "" for p in piezas])
    return tipos != "", tipos


def _juntar(replicas: list[dict], condicion: str, correccion: str, detector: str) -> np.ndarray:
    """Decisiones de rechazo de todas las réplicas, cada una con su propio umbral."""
    return np.concatenate(
        [
            r["puntuaciones"][condicion][correccion][detector] > r["banco"].umbrales[correccion][detector]
            for r in replicas
        ]
    )


def analizar_detectores(replicas: list[dict], referencia: str) -> dict:
    """E1: comparación de los tres detectores en condiciones nominales."""
    defectuosa = np.concatenate([etiquetas(r["piezas"])[0] for r in replicas])
    tipos = np.concatenate([etiquetas(r["piezas"])[1] for r in replicas])
    rechazos = {n: _juntar(replicas, NOMINAL, referencia, n) for n in NOMBRES_DETECTORES}
    por_detector = {}
    for nombre, rechazo in rechazos.items():
        por_replica = [
            float(
                np.mean(
                    (r["puntuaciones"][NOMINAL][referencia][nombre] > r["banco"].umbrales[referencia][nombre])[
                        etiquetas(r["piezas"])[0]
                    ]
                )
            )
            for r in replicas
        ]
        por_detector[nombre] = {
            "recall": proporcion(rechazo[defectuosa]),
            "falsos_rechazos": proporcion(rechazo[~defectuosa]),
            "precision": proporcion(defectuosa[rechazo]),
            "recall_por_defecto": {d: proporcion(rechazo[tipos == d]) for d in DEFECTOS},
            "recall_por_replica": por_replica,
        }
    pares = [("estadistico", "diferencia", defectuosa), ("supervisado", "estadistico", tipos == NO_VISTO)]
    pruebas = [
        {
            "a": a,
            "b": b,
            "sobre": "defectuosas" if b == "diferencia" else f"defecto no visto ({NO_VISTO})",
            **mcnemar(rechazos[a][mascara], rechazos[b][mascara]),
        }
        for a, b, mascara in pares
    ]
    for prueba, ajustado in zip(pruebas, holm([p["p"] for p in pruebas]), strict=True):
        prueba["p_holm"] = ajustado
    return {"detectores": por_detector, "pruebas": pruebas}


def analizar_iluminacion(replicas: list[dict], claves: list[str], correcciones: list[str]) -> dict:
    """E2: cada corrección en cada condición."""
    defectuosa = np.concatenate([etiquetas(r["piezas"])[0] for r in replicas])
    tabla: dict = {}
    for clave in claves:
        tabla[clave] = {}
        for correccion in correcciones:
            tabla[clave][correccion] = {}
            for detector in DETECTORES_RAPIDOS:
                rechazo = _juntar(replicas, clave, correccion, detector)
                tabla[clave][correccion][detector] = {
                    "falsos_rechazos": proporcion(rechazo[~defectuosa]),
                    "recall": proporcion(rechazo[defectuosa]),
                }
    return tabla


def analizar_cobertura(replicas: list[dict], config: dict) -> dict:
    """E3: ¿se cumple la garantía conforme?"""
    referencia = config["detectores"]["correccion_referencia"]
    principal = config["detectores"]["principal"]
    alfa = config["calibracion"]["alfa"]
    repeticiones = config["calibracion"]["remuestreos"]
    tasas, observadas, n, m = [], [], 0, 0
    for indice, r in enumerate(replicas):
        defectuosa = etiquetas(r["piezas"])[0]
        prueba = r["puntuaciones"][NOMINAL][referencia][principal][~defectuosa]
        calibracion = r["puntuaciones_calibracion"]
        n, m = len(calibracion), len(prueba)
        union = np.concatenate([calibracion, prueba])
        tasas.append(cobertura_empirica(union, n, alfa, repeticiones, semilla=indice))
        observadas.append(float(np.mean(prueba > r["banco"].umbrales[referencia][principal])))
    tasas_todas = np.concatenate(tasas)
    # Con un conjunto de prueba finito de m piezas, el recuento de rechazos es Beta-Binomial.
    k = rango_conforme(n, alfa)
    teorica = stats.betabinom(m, n + 1 - k, k)
    return {
        "alfa": alfa,
        "n_calibracion": n,
        "n_prueba": m,
        "observada_por_replica": observadas,
        "media_remuestreos": float(tasas_todas.mean()),
        "p95_remuestreos": float(np.quantile(tasas_todas, 0.95)),
        "media_teorica": float(teorica.mean() / m),
        "p95_teorica": float(teorica.ppf(0.95) / m),
        "histograma": np.bincount(np.round(tasas_todas * m).astype(int), minlength=int(0.08 * m) + 1).tolist(),
        "pmf_teorica": teorica.pmf(np.arange(int(0.08 * m) + 1)).tolist(),
    }


def analizar_deriva(replicas: list[dict], claves: list[str], config: dict) -> dict:
    """E4: qué cambia al dejar que el monitor retenga piezas."""
    referencia = config["detectores"]["correccion_referencia"]
    principal = config["detectores"]["principal"]
    defectuosa = np.concatenate([etiquetas(r["piezas"])[0] for r in replicas])
    tabla = {}
    for clave in claves:
        retenida = np.concatenate([r["deriva"][clave] > r["banco"].monitor.umbral for r in replicas])
        rechazo = _juntar(replicas, clave, referencia, principal)
        tabla[clave] = {
            "alarma_buenas": proporcion(retenida[~defectuosa]),
            "alarma_defectuosas": proporcion(retenida[defectuosa]),
            "sin_monitor": {
                "buenas_rechazadas": proporcion(rechazo[~defectuosa]),
                "defectuosas_aceptadas": proporcion(~rechazo[defectuosa]),
            },
            "con_monitor": {
                "buenas_rechazadas": proporcion((rechazo & ~retenida)[~defectuosa]),
                "defectuosas_aceptadas": proporcion((~rechazo & ~retenida)[defectuosa]),
            },
        }
    return tabla


def analizar_eficiencia(replicas: list[dict], config: dict) -> dict:
    """E5: rendimiento frente al número de piezas buenas de ajuste."""
    defectuosa = np.concatenate([etiquetas(r["piezas"])[0] for r in replicas])
    resultado: dict = {}
    for detector in DETECTORES_RAPIDOS:
        resultado[detector] = {}
        for n in config["eficiencia"]["piezas_buenas"]:
            rechazo = np.concatenate([r["eficiencia"][(n, detector)] for r in replicas])
            resultado[detector][str(n)] = {
                "recall": proporcion(rechazo[defectuosa]),
                "falsos_rechazos": proporcion(rechazo[~defectuosa]),
            }
    return resultado


def analizar_pod(replicas: list[dict], config: dict) -> dict:
    """Curvas de probabilidad de detección con los datos de todas las réplicas."""
    resultado: dict = {}
    for defecto in DEFECTOS_CON_TAMANO:
        tamano = np.concatenate([r["pod"][defecto]["tamano"] for r in replicas])
        rango = config["pod"][defecto]
        rejilla = np.exp(np.linspace(np.log(rango[0]), np.log(rango[1]), 80))
        resultado[defecto] = {"rejilla_mm": rejilla.tolist(), "detectores": {}}
        for nombre in NOMBRES_DETECTORES:
            detectado = np.concatenate([r["pod"][defecto]["detectado"][nombre] for r in replicas])
            curva = ajustar_pod(tamano, detectado)
            inferior, superior = curva.banda(rejilla)
            # Frecuencias por tramos, para ver si la logística describe bien los datos.
            bordes = np.exp(np.linspace(np.log(rango[0]), np.log(rango[1]), 11))
            tramos = []
            for a, b in zip(bordes[:-1], bordes[1:], strict=True):
                dentro = (tamano >= a) & (tamano <= b)
                if dentro.any():
                    tramos.append({"centro_mm": float(np.sqrt(a * b)), **proporcion(detectado[dentro])})

            def finito(valor: float, limite: float = rango[1]) -> float | None:
                """Descarta tamaños fuera del rango ensayado: serían extrapolaciones."""
                return float(valor) if np.isfinite(valor) and valor <= limite else None

            resultado[defecto]["detectores"][nombre] = {
                "pod": curva.probabilidad(rejilla).tolist(),
                "inferior": inferior.tolist(),
                "superior": superior.tolist(),
                "a50_mm": finito(curva.tamano_para(0.5)),
                "a90_mm": finito(curva.tamano_para(0.9)),
                "a90_95_mm": finito(curva.cota_superior(0.9)),
                "converge": curva.converge,
                "tramos": tramos,
                "n": int(len(tamano)),
            }
    return resultado


def contrastar(resultados: dict) -> dict:
    """Aplica los criterios preregistrados. No contiene ningún criterio posterior."""
    veredictos: dict = {}
    e1 = resultados["detectores"]
    d = e1["detectores"]
    mejora = d["estadistico"]["recall"]["tasa"] - d["diferencia"]["recall"]["tasa"]
    p = e1["pruebas"][0]["p_holm"]
    veredictos["H1"] = {
        "apoyada": bool(mejora >= H1_MEJORA and p < NIVEL_SIGNIFICACION),
        "mejora_recall": mejora,
        "p_holm": p,
    }

    e2 = resultados["iluminacion"]
    if H2_CONDICION in e2:

        def tasa(condicion: str, correccion: str, medida: str) -> float:
            return e2[condicion][correccion]["estadistico"][medida]["tasa"]

        reduccion = tasa(H2_CONDICION, "plano", "falsos_rechazos") - tasa(H2_CONDICION, "cuadratica", "falsos_rechazos")
        coste_fr = tasa(NOMINAL, "cuadratica", "falsos_rechazos") - tasa(NOMINAL, "plano", "falsos_rechazos")
        coste_recall = tasa(NOMINAL, "plano", "recall") - tasa(NOMINAL, "cuadratica", "recall")
        veredictos["H2"] = {
            "apoyada": bool(reduccion >= H2_REDUCCION and coste_fr <= H2_COSTE and coste_recall <= H2_COSTE),
            "reduccion_falsos_rechazos": reduccion,
            "coste_nominal_falsos_rechazos": coste_fr,
            "coste_nominal_recall": coste_recall,
        }

    e3 = resultados["cobertura"]
    media = float(np.mean(e3["observada_por_replica"]))
    veredictos["H3"] = {
        "apoyada": bool(
            media <= e3["alfa"] + H3_EXCESO and abs(e3["p95_remuestreos"] - e3["p95_teorica"]) <= H3_MARGEN_P95
        ),
        "media_observada": media,
        "p95_remuestreos": e3["p95_remuestreos"],
        "p95_teorica": e3["p95_teorica"],
    }

    e4 = resultados["deriva"]
    if H4_CONDICION in e4:
        tasa_h4 = e4[H4_CONDICION]["con_monitor"]["buenas_rechazadas"]["tasa"]
        veredictos["H4"] = {
            "apoyada": bool(tasa_h4 < H4_LIMITE),
            "buenas_rechazadas_con_monitor": tasa_h4,
            "buenas_retenidas": e4[H4_CONDICION]["alarma_buenas"]["tasa"],
        }

    e5 = resultados["eficiencia"]["estadistico"]
    if "50" in e5:
        mayor = str(max(int(n) for n in e5))
        perdida = e5[mayor]["recall"]["tasa"] - e5["50"]["recall"]["tasa"]
        veredictos["H5"] = {
            "apoyada": bool(perdida <= H5_PERDIDA),
            "perdida_recall": perdida,
            "comparado_con": int(mayor),
        }
    return veredictos


def medir_latencia(banco: Banco, imagenes: list[np.ndarray], correccion: str) -> dict:
    """Tiempo de una decisión completa por detector, sin contar el renderizado."""
    resultado = {}
    for nombre in NOMBRES_DETECTORES:
        inspector = banco.inspector(nombre, correccion, con_monitor=True)
        tiempos = [inspector.decidir(im).latencia_ms for im in imagenes]
        resultado[nombre] = {"mediana_ms": float(np.median(tiempos)), "p95_ms": float(np.percentile(tiempos, 95))}
    return resultado


# ── Orquestación ────────────────────────────────────────────────────────────


def ejecutar(config: dict, progreso: Progreso = print, reducido: bool = False) -> dict:
    """Ejecuta el estudio completo.

    Args:
        config: configuración cargada.
        progreso: función que recibe mensajes de avance.
        reducido: marca el resultado como ensayo de desarrollo (cifras no informables).
    """
    inicio = time.perf_counter()
    referencia = config["detectores"]["correccion_referencia"]
    principal = config["detectores"]["principal"]
    claves = [clave for clave, _ in condiciones(config)]
    replicas = []
    with Escena() as escena:
        for indice in range(config["diseno"]["replicas"]):
            datos = recoger_replica(escena, config, indice, progreso)
            progreso(f"réplica {indice + 1}: calibración, eficiencia y POD")
            piezas_cal = lote(semilla_base(config, indice, "calibracion"), config["tamanos"]["calibracion_buenas"])
            vistas_cal = vistas_de(recortar_lote(fotografiar(escena, piezas_cal)), referencia)
            datos["puntuaciones_calibracion"] = puntuar_vistas(
                datos["banco"].detectores[referencia][principal], vistas_cal
            )
            datos["eficiencia"] = datos_eficiencia(escena, config, indice, datos)
            datos["pod"] = datos_pod(escena, config, indice, datos["banco"])
            if indice == 0:
                latencia = medir_latencia(datos["banco"], datos["imagenes"][:100], referencia)
                banco_estacion = datos["banco"]
            datos.pop("imagenes")  # libera memoria antes de la siguiente réplica
            replicas.append(datos)

        progreso("estación en bucle cerrado")
        piezas = secuencia(config["estacion"]["piezas"], semilla_base(config, 0, "estacion"))
        estacion = {}
        for etiqueta, perturbacion in (("nominal", None), ("foco", ("foco", config["estacion"]["foco_prueba"]))):
            for con_monitor in (False, True):
                inspector = banco_estacion.inspector(principal, referencia, con_monitor)
                informe = turno(escena, inspector, piezas, perturbacion)
                informe.pop("ciclos")
                estacion[f"{etiqueta}{'+monitor' if con_monitor else ''}"] = informe

    resultados = {
        "detectores": analizar_detectores(replicas, referencia),
        "iluminacion": analizar_iluminacion(replicas, claves, config["detectores"]["correcciones"]),
        "cobertura": analizar_cobertura(replicas, config),
        "deriva": analizar_deriva(replicas, claves, config),
        "eficiencia": analizar_eficiencia(replicas, config),
        "pod": analizar_pod(replicas, config),
        "estacion": estacion,
        "latencia": latencia,
    }
    resultados["hipotesis"] = contrastar(resultados)
    resultados["meta"] = {
        "reducido": reducido,
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "version": __version__,
        "duracion_s": round(time.perf_counter() - inicio, 1),
        "configuracion": config,
        "condiciones": claves,
        "piezas_prueba": sum(len(r["piezas"]) for r in replicas),
        "entorno": {
            "python": platform.python_version(),
            "mujoco": mujoco.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
            "procesador": platform.processor(),
        },
    }
    return resultados
