"""Hilo que mantiene viva la estación para la interfaz.

El contexto OpenGL de MuJoCo pertenece al hilo que lo crea, así que **toda** la
simulación y el renderizado ocurren en :meth:`Simulador._bucle`. El servidor web solo
lee copias del estado y deja órdenes, protegidas por un cerrojo.
"""

import sys
import threading
import time
from collections import deque
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import cv2
import mujoco
import numpy as np

from ..datos import semilla_base
from ..escena import DEFECTOS, Escena, Pieza, sortear_pieza
from ..estacion import Ciclo, procesar, resumen
from ..historial import Ejecucion
from ..iluminacion import PERTURBACIONES, perturbar
from ..inspector import NOMBRES_DETECTORES, Banco, Decision, preparar_banco
from ..media import pintar_mapa, pintar_vista

REPLICA_DEMOSTRACION = 9  # bloque de semillas propio: no coincide con ninguna réplica del estudio
VIDEO_ANCHO, VIDEO_ALTO = 960, 540
FOTOGRAMAS_POR_SEGUNDO = 15  # de tiempo simulado
HISTORIAL_MAXIMO = 200
PAUSA_ENTRE_PIEZAS = 0.6  # s, para que dé tiempo a leer el resultado


@dataclass(frozen=True)
class Ajustes:
    """Lo que la persona puede cambiar. Se aplica a partir de la pieza siguiente."""

    detector: str = "estadistico"
    correccion: str = "plano"
    monitor: bool = True
    perturbacion: str = "ninguna"  # "ninguna" o una de PERTURBACIONES
    nivel: float = 0.0
    proporcion_defectuosa: float = 0.4
    defecto_forzado: str = "aleatorio"  # "aleatorio", "ninguno" o un defecto
    velocidad: float = 1.0  # múltiplo del tiempo real


class _Interrupcion(Exception):
    """Aborta la preparación o la pieza en curso (reinicio o cierre)."""


class Simulador:
    """Estación en marcha, controlable desde otro hilo."""

    def __init__(self, config: dict, carpeta_historial: Path | None = None) -> None:
        """Guarda la configuración; no hace nada pesado hasta :meth:`iniciar`.

        Args:
            config: configuración del proyecto.
            carpeta_historial: dónde registrar las ejecuciones; ``None`` no guarda nada.
        """
        self.config = config
        self._carpeta_historial = carpeta_historial
        self._ejecucion: Ejecucion | None = None
        self._cerrojo = threading.Lock()
        self._despertar = threading.Event()
        self._cerrar = threading.Event()
        self._hilo: threading.Thread | None = None
        self.ajustes = Ajustes()
        self._fase = "preparando"  # preparando | lista | error
        self._mensaje = "Preparando la estación"
        self._marcha = False
        self._pasos = 0  # piezas sueltas pendientes estando en pausa
        self._reinicios = 0
        self._siguiente = 0
        self._historial: deque[dict] = deque(maxlen=HISTORIAL_MAXIMO)
        self._ciclos: list[Ciclo] = []
        self._ultima: dict | None = None
        self._imagenes: dict[str, bytes] = {}

    # ── API para el servidor (cualquier hilo) ──────────────────────────────

    def iniciar(self) -> None:
        """Arranca el hilo de simulación."""
        self._hilo = threading.Thread(target=self._bucle, name="simulador", daemon=True)
        self._hilo.start()

    def detener(self) -> None:
        """Pide al hilo que termine y espera a que libere el renderizador.

        La preparación se abandona en el siguiente aviso de avance (entre fotografías o
        entre ajustes), así que no hay que esperar a que acabe. Si el hilo está bloqueado
        dentro del controlador gráfico, se deja de esperar a los 10 s.
        """
        self._cerrar.set()
        self._despertar.set()
        if self._hilo is not None:
            self._hilo.join(timeout=10)

    def orden(self, accion: str) -> None:
        """``iniciar``, ``pausar``, ``paso`` o ``reiniciar``.

        Raises:
            ValueError: si la acción no existe.
        """
        with self._cerrojo:
            if accion == "iniciar":
                self._marcha = True
            elif accion == "pausar":
                self._marcha = False
            elif accion == "paso":
                self._marcha = False
                self._pasos += 1
            elif accion == "reiniciar":
                self._marcha = False
                self._pasos = 0
                self._reinicios += 1
                self._siguiente = 0
                self._historial.clear()
                self._ciclos.clear()
                self._ejecucion = None  # la siguiente pieza abre un registro nuevo
                self._ultima = None
                for clave in ("camara", "vista", "mapa"):
                    self._imagenes.pop(clave, None)
            else:
                raise ValueError(f"Acción desconocida: {accion}")
        self._despertar.set()

    def configurar(self, cambios: dict) -> Ajustes:
        """Valida y aplica ajustes parciales.

        Raises:
            ValueError: si algún valor no es admisible.
        """
        with self._cerrojo:
            nuevos = replace(self.ajustes, **cambios)
            if nuevos.detector not in NOMBRES_DETECTORES:
                raise ValueError("detector desconocido")
            if nuevos.correccion not in self.config["detectores"]["correcciones"]:
                raise ValueError("corrección desconocida")
            if nuevos.perturbacion not in ("ninguna", *PERTURBACIONES):
                raise ValueError("perturbación desconocida")
            if nuevos.defecto_forzado not in ("aleatorio", "ninguno", *DEFECTOS):
                raise ValueError("defecto desconocido")
            if not 0 <= nuevos.proporcion_defectuosa <= 1 or not 0 <= nuevos.nivel <= 20:
                raise ValueError("valor fuera de rango")
            if not 0.25 <= nuevos.velocidad <= 8:
                raise ValueError("velocidad fuera de rango")
            self.ajustes = nuevos
            return nuevos

    def estado(self) -> dict:
        """Copia serializable de todo lo que muestra la interfaz."""
        with self._cerrojo:
            return {
                "fase": self._fase,
                "mensaje": self._mensaje,
                "en_marcha": self._marcha,
                "ajustes": asdict(self.ajustes),
                "resumen": resumen(self._ciclos),
                "ultima": self._ultima,
                "historial": list(self._historial),
                "reinicios": self._reinicios,
            }

    def imagen(self, nombre: str) -> bytes | None:
        """Última imagen codificada: ``escena``, ``camara``, ``vista`` o ``mapa``."""
        with self._cerrojo:
            return self._imagenes.get(nombre)

    # ── Hilo de simulación ─────────────────────────────────────────────────

    def _publicar(self, nombre: str, rgb: np.ndarray, formato: str = ".png") -> None:
        """Codifica una imagen y la deja disponible para el servidor."""
        parametros = [cv2.IMWRITE_JPEG_QUALITY, 85] if formato == ".jpg" else []
        correcto, datos = cv2.imencode(formato, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), parametros)
        if correcto:
            with self._cerrojo:
                self._imagenes[nombre] = datos.tobytes()

    def _avance_preparacion(self, tarea: str) -> None:
        """Publica qué se está haciendo y abandona la preparación si se pidió cerrar.

        Raises:
            _Interrupcion: si hay que cerrar.
        """
        if self._cerrar.is_set():
            raise _Interrupcion
        with self._cerrojo:
            self._mensaje = f"Preparando la estación: {tarea}"

    def _bucle(self) -> None:
        """Prepara la estación y procesa piezas mientras se pida."""
        try:
            with Escena() as escena:
                correcciones = tuple(self.config["detectores"]["correcciones"])
                with self._cerrojo:
                    self._mensaje = "Preparando la estación: abriendo el renderizador"
                banco = preparar_banco(
                    escena, self.config, correcciones, REPLICA_DEMOSTRACION, self._avance_preparacion
                )
                video = mujoco.Renderer(escena.modelo, VIDEO_ALTO, VIDEO_ANCHO)
                try:
                    escena.vestir(sortear_pieza(0, None))
                    escena.colocar(-0.1, 0.0, 0.0)
                    video.update_scene(escena.datos, camera="general")
                    self._publicar("escena", video.render(), ".jpg")
                    with self._cerrojo:
                        self._fase, self._mensaje = "lista", "Estación lista"
                    while not self._cerrar.is_set():
                        if not self._toca_pieza():
                            self._despertar.wait(0.2)
                            self._despertar.clear()
                            continue
                        self._una_pieza(escena, banco, video)
                finally:
                    video.close()
        except _Interrupcion:
            return  # cierre pedido durante la preparación: no es un fallo
        except Exception as error:  # noqa: BLE001 - cualquier fallo debe verse en la interfaz
            with self._cerrojo:
                self._fase, self._mensaje = "error", f"{type(error).__name__}: {error}"

    def _toca_pieza(self) -> bool:
        """Consume un paso pendiente o confirma que la línea está en marcha."""
        with self._cerrojo:
            if self._pasos > 0:
                self._pasos -= 1
                return True
            return self._marcha

    def _sortear(self, indice: int, ajustes: Ajustes) -> Pieza:
        """Pieza siguiente según los ajustes."""
        semilla = semilla_base(self.config, REPLICA_DEMOSTRACION, "demostracion") + indice
        rng = np.random.default_rng([semilla, 6])
        if ajustes.defecto_forzado == "ninguno":
            defecto = None
        elif ajustes.defecto_forzado != "aleatorio":
            defecto = ajustes.defecto_forzado
        else:
            defecto = str(rng.choice(DEFECTOS)) if rng.random() < ajustes.proporcion_defectuosa else None
        return sortear_pieza(semilla, defecto)

    def _una_pieza(self, escena: Escena, banco: Banco, video: mujoco.Renderer) -> None:
        """Procesa una pieza publicando fotogramas y la decisión."""
        with self._cerrojo:
            ajustes, indice, epoca = self.ajustes, self._siguiente, self._reinicios
            self._siguiente += 1
        inspector = banco.inspector(ajustes.detector, ajustes.correccion, ajustes.monitor)
        pieza = self._sortear(indice, ajustes)
        perturbacion = None if ajustes.perturbacion == "ninguna" else (ajustes.perturbacion, ajustes.nivel)
        reloj = {"siguiente": 0.0, "real": time.perf_counter(), "publicada": False}

        def avanzar(esc: Escena, decision: Decision | None) -> None:
            if self._cerrar.is_set() or self._reinicios != epoca:
                raise _Interrupcion
            if decision is not None and not reloj["publicada"]:
                reloj["publicada"] = True
                self._publicar_decision(esc, pieza, decision, perturbacion, indice)
            if esc.datos.time < reloj["siguiente"] and not (decision and decision.orden == "revisar"):
                return
            reloj["siguiente"] += 1 / FOTOGRAMAS_POR_SEGUNDO
            video.update_scene(esc.datos, camera="general")
            self._publicar("escena", video.render(), ".jpg")
            # Se frena la simulación para que avance a la velocidad elegida.
            reloj["real"] += 1 / FOTOGRAMAS_POR_SEGUNDO / self.ajustes.velocidad
            time.sleep(max(0.0, reloj["real"] - time.perf_counter()))

        try:
            ciclo = procesar(escena, pieza, inspector, avanzar, perturbacion, explicar=True)
        except _Interrupcion:
            return
        with self._cerrojo:
            if self._reinicios != epoca:
                return
            self._ciclos.append(ciclo)
            self._historial.append(
                {
                    **asdict(ciclo),
                    "numero": indice + 1,
                    "inspector": inspector.nombre,
                    "perturbacion": ajustes.perturbacion,
                    "nivel": ajustes.nivel,
                    "umbral": inspector.umbral,
                }
            )
            if self._ultima is not None:
                self._ultima["destino"] = ciclo.destino
            self._registrar(ciclo, inspector.nombre, ajustes)
        self._cerrar.wait(PAUSA_ENTRE_PIEZAS / ajustes.velocidad)

    def _registrar(self, ciclo: Ciclo, inspector: str, ajustes: Ajustes) -> None:
        """Guarda la pieza en el historial. Se llama con el cerrojo tomado.

        Un disco lleno o sin permisos no detiene la estación: solo se avisa.
        """
        if self._carpeta_historial is None:
            return
        if self._ejecucion is None:
            self._ejecucion = Ejecucion("web", self._carpeta_historial)
        perturbacion = ajustes.perturbacion
        if perturbacion != "ninguna":
            perturbacion = f"{perturbacion} {ajustes.nivel:g}"
        try:
            self._ejecucion.anotar(ciclo, inspector, perturbacion)
        except OSError as error:
            print(f"No se pudo guardar el historial: {error}", file=sys.stderr, flush=True)

    def _publicar_decision(
        self, escena: Escena, pieza: Pieza, decision: Decision, perturbacion: tuple[str, float] | None, indice: int
    ) -> None:
        """Publica lo que vio la cámara, la vista corregida y el mapa de anomalía."""
        imagen = escena.capturar(pieza.semilla)
        if perturbacion is not None:
            imagen = perturbar(imagen, *perturbacion, pieza.semilla)
        self._publicar("camara", imagen)
        if decision.vista is not None:
            self._publicar("vista", pintar_vista(decision.vista))
            self._publicar("mapa", pintar_mapa(decision.mapa))

        def finito(valor: float | None) -> float | None:
            """JSON no admite infinitos."""
            return None if valor is None or not np.isfinite(valor) else float(valor)

        with self._cerrojo:
            self._ultima = {
                "numero": indice + 1,
                "defecto": pieza.defecto,
                "orden": decision.orden,
                "motivo": decision.motivo,
                "puntuacion": finito(decision.puntuacion),
                "umbral": finito(decision.umbral),
                "deriva": finito(decision.deriva),
                "umbral_deriva": finito(decision.umbral_deriva),
                "latencia_ms": decision.latencia_ms,
                "tiene_vista": decision.vista is not None,
                "destino": None,
            }
