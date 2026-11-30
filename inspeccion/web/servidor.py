"""Servidor HTTP de la interfaz (FastAPI). Escucha solo en el propio equipo."""

import json
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from ..historial import CARPETA as HISTORIAL
from ..historial import listar
from .simulador import Simulador

ESTATICOS = Path(__file__).resolve().parent / "static"
EVIDENCIA = Path(__file__).resolve().parents[2] / "docs" / "evidencia"
DIRECCION = "127.0.0.1"  # no se expone a la red
IMAGENES = {"escena": "image/jpeg", "camara": "image/png", "vista": "image/png", "mapa": "image/png"}
FIGURAS = ("e1-detectores", "e2-iluminacion", "e3-cobertura", "e4-deriva", "e5-eficiencia", "pod")


class Orden(BaseModel):
    """Cuerpo de ``POST /api/orden``."""

    accion: str


class Cambios(BaseModel):
    """Cuerpo de ``POST /api/ajustes``: solo se envían los campos que cambian."""

    model_config = ConfigDict(extra="forbid")

    detector: str | None = None
    correccion: str | None = None
    monitor: bool | None = None
    perturbacion: str | None = None
    nivel: float | None = None
    proporcion_defectuosa: float | None = None
    defecto_forzado: str | None = None
    velocidad: float | None = None


def crear_app(simulador: Simulador, evidencia: Path = EVIDENCIA, historial: Path = HISTORIAL) -> FastAPI:
    """Construye la aplicación alrededor de un simulador.

    Args:
        simulador: estación que se controla; se arranca y detiene con la aplicación.
        evidencia: carpeta con ``estudio.json`` y las figuras.
        historial: carpeta con las ejecuciones registradas.
    """

    @asynccontextmanager
    async def vida(_app: FastAPI) -> AsyncIterator[None]:
        simulador.iniciar()
        try:
            yield
        finally:
            simulador.detener()

    app = FastAPI(title="Estación de inspección visual", lifespan=vida)

    @app.middleware("http")
    async def revalidar(peticion: Request, siguiente: Callable[[Request], Awaitable[Response]]) -> Response:
        """El navegador comprueba siempre si la interfaz cambió: evita mezclar versiones."""
        respuesta = await siguiente(peticion)
        respuesta.headers.setdefault("Cache-Control", "no-cache")
        return respuesta

    @app.get("/")
    def portada() -> FileResponse:
        return FileResponse(ESTATICOS / "index.html")

    @app.get("/api/estado")
    def estado() -> dict:
        return simulador.estado()

    @app.post("/api/orden")
    def orden(cuerpo: Orden) -> dict:
        try:
            simulador.orden(cuerpo.accion)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return simulador.estado()

    @app.post("/api/ajustes")
    def ajustes(cuerpo: Cambios) -> dict:
        try:
            simulador.configurar(cuerpo.model_dump(exclude_none=True))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        return simulador.estado()

    @app.get("/api/imagen/{nombre}")
    def imagen(nombre: str) -> Response:
        if nombre not in IMAGENES:
            raise HTTPException(404, "imagen desconocida")
        datos = simulador.imagen(nombre)
        if datos is None:
            return Response(status_code=204)  # todavía no hay imagen
        return Response(datos, media_type=IMAGENES[nombre], headers={"Cache-Control": "no-store"})

    @app.get("/api/ejecuciones")
    def ejecuciones() -> list:
        return list(listar(historial))

    @app.get("/api/estudio")
    def estudio() -> Response:
        ruta = evidencia / "estudio.json"
        if not ruta.exists():
            return Response(status_code=204)
        datos = json.loads(ruta.read_text(encoding="utf-8"))
        return Response(json.dumps(datos), media_type="application/json")

    @app.get("/api/figura/{nombre}")
    def figura(nombre: str, oscuro: bool = False) -> FileResponse:
        if nombre not in FIGURAS:  # lista cerrada: nunca se construyen rutas con texto libre
            raise HTTPException(404, "figura desconocida")
        carpeta = evidencia / "figuras" / ("oscuro" if oscuro else "")
        ruta = carpeta / f"{nombre}.png"
        if not ruta.exists():
            raise HTTPException(404, "figura no generada todavía")
        return FileResponse(ruta)

    app.mount("/static", StaticFiles(directory=ESTATICOS), name="static")
    return app


def servir(config: dict, puerto: int) -> None:
    """Arranca el servidor hasta que se interrumpa con Ctrl+C."""
    import uvicorn

    print(f"Interfaz en http://{DIRECCION}:{puerto}  (Ctrl+C para salir)", flush=True)
    app = crear_app(Simulador(config, HISTORIAL))
    uvicorn.run(app, host=DIRECCION, port=puerto, log_level="warning")
