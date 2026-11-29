"""Coste de cómputo de cada detector en el equipo donde se ejecuta.

Responde a lo que una ficha de modelo debe declarar: en qué máquina se midió, cuánto
tarda el ajuste, cuánto tarda una decisión y cuánta memoria pide el proceso. Los tiempos
dependen de la carga del equipo: no sustituyen a las comparaciones del estudio.
"""

import os
import platform
import sys
import time
from collections.abc import Callable
from datetime import datetime

import numpy as np

from .datos import DEFECTOS_VISTOS, fotografiar, lote, recortar_lote, semilla_base
from .detectores import Diferencia, Estadistico, Supervisado
from .escena import Escena
from .inspector import NOMBRES_DETECTORES, preparar_banco, vistas_de

CORRECCION = "plano"
PIEZAS_LATENCIA = 200
REPETICIONES_AJUSTE = 3  # se informa la mediana


def memoria_maxima_mb() -> float:
    """Máximo de memoria residente que ha usado el proceso, en MiB."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Contadores(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
                (nombre, ctypes.c_size_t)
                for nombre in (
                    "PeakWorkingSetSize",
                    "WorkingSetSize",
                    "QuotaPeakPagedPoolUsage",
                    "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage",
                    "QuotaNonPagedPoolUsage",
                    "PagefileUsage",
                    "PeakPagefileUsage",
                )
            ]

        datos = Contadores(cb=ctypes.sizeof(Contadores))
        nucleo = ctypes.WinDLL("kernel32", use_last_error=True)
        nucleo.GetCurrentProcess.restype = wintypes.HANDLE
        nucleo.K32GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD)
        if not nucleo.K32GetProcessMemoryInfo(nucleo.GetCurrentProcess(), ctypes.byref(datos), datos.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return datos.PeakWorkingSetSize / 2**20
    import resource

    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return pico / (2**20 if sys.platform == "darwin" else 2**10)  # macOS da bytes; Linux, KiB


def nombre_del_sistema() -> str:
    """Sistema operativo y versión.

    ``platform.release()`` responde "10" en Windows 11: se distingue por la compilación.
    """
    if sys.platform == "win32":
        compilacion = sys.getwindowsversion().build
        version = 11 if compilacion >= 22000 else platform.release()
        return f"Windows {version} (compilación {compilacion})"
    return f"{platform.system()} {platform.release()}"


def medir(config: dict) -> dict:
    """Ajusta con los tamaños completos y cronometra cada detector.

    Usa las semillas de desarrollo: no toca las del estudio confirmatorio.

    Returns:
        Equipo, tiempos de captura y de ajuste, latencias y memoria máxima.
    """
    propia = {seccion: dict(valores) for seccion, valores in config.items()}
    propia["diseno"]["semilla_confirmatoria"] = propia["diseno"]["semilla_desarrollo"]
    with Escena() as escena:
        inicio = time.perf_counter()
        banco = preparar_banco(escena, propia, (CORRECCION,))
        preparacion = time.perf_counter() - inicio
        piezas = lote(semilla_base(propia, 0, "demostracion"), PIEZAS_LATENCIA)
        imagenes = fotografiar(escena, piezas)

        tamanos = propia["tamanos"]
        ajuste = lote(
            semilla_base(propia, 0, "ajuste"),
            tamanos["ajuste_buenas"],
            tamanos["ajuste_por_defecto"],
            DEFECTOS_VISTOS,
        )
        vistas = vistas_de(recortar_lote(fotografiar(escena, ajuste)), CORRECCION)

    # El ajuste se cronometra aparte, sin contar las capturas ni la alineación.
    legibles = [i for i, v in enumerate(vistas) if v is not None]
    datos = np.stack([vistas[i] for i in legibles])
    defectuosa = np.array([ajuste[i].defecto is not None for i in legibles])
    ajustes_s: dict[str, list[float]] = {nombre: [] for nombre in NOMBRES_DETECTORES}

    def cronometrar(nombre: str, ajustar: Callable[[], object]) -> object:
        inicio = time.perf_counter()
        resultado = ajustar()
        ajustes_s[nombre].append(time.perf_counter() - inicio)
        return resultado

    for _ in range(REPETICIONES_AJUSTE):
        diferencia = cronometrar("diferencia", lambda: Diferencia().ajustar(datos[~defectuosa]))
        estadistico = cronometrar("estadistico", lambda: Estadistico().ajustar(datos[~defectuosa]))
        # El supervisado reutiliza los mapas de los otros dos: su tiempo es solo el suyo.
        cronometrar(
            "supervisado",
            lambda a=diferencia, b=estadistico: Supervisado(a, b, 0).ajustar(datos, defectuosa),
        )

    detectores = {}
    for nombre in NOMBRES_DETECTORES:
        inspector = banco.inspector(nombre, CORRECCION, con_monitor=True)
        tiempos = [inspector.decidir(imagen).latencia_ms for imagen in imagenes]
        detectores[nombre] = {
            "ajuste_s_mediana": round(float(np.median(ajustes_s[nombre])), 3),
            "decision_ms_mediana": round(float(np.median(tiempos)), 3),
            "decision_ms_p95": round(float(np.percentile(tiempos, 95)), 3),
        }
    return {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "equipo": {
            "sistema": nombre_del_sistema(),
            "procesador": platform.processor() or platform.machine(),
            "nucleos_logicos": os.cpu_count(),
            "python": platform.python_version(),
            "computo": "CPU; la GPU solo se usa para renderizar",
        },
        "correccion": CORRECCION,
        "piezas_de_ajuste": len(legibles),
        "piezas_medidas": PIEZAS_LATENCIA,
        "repeticiones_de_ajuste": REPETICIONES_AJUSTE,
        "preparacion_completa_s": round(preparacion, 1),
        "memoria_maxima_mib": round(memoria_maxima_mb()),
        "detectores": detectores,
    }
