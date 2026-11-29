"""Regenera una demostración MuJoCo en la carpeta de guías, sin tocar evidencia."""

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SALIDA = RAIZ / "docs" / "uso" / "videos"
# Al ejecutar el fichero, Python busca módulos en docs/uso/ y no en la raíz del repositorio.
sys.path.insert(0, str(RAIZ))

from inspeccion.config import cargar  # noqa: E402 - necesita la raíz en sys.path
from inspeccion.escena import Escena  # noqa: E402
from inspeccion.inspector import preparar_banco  # noqa: E402
from inspeccion.media import grabar  # noqa: E402


def informar_progreso(mensaje: str) -> None:
    """Imprime hitos espaciados para que el terminal siga legible."""
    if mensaje.startswith("fotografía "):
        partes = mensaje.split()
        hechas, total = int(partes[1]), int(partes[-1])
        if hechas not in (1, total) and hechas % 250:
            return
    print(mensaje, flush=True)


def main() -> Path:
    """Ajusta el detector de demostración y guarda el vídeo con el código actual."""
    SALIDA.mkdir(parents=True, exist_ok=True)
    configuracion = cargar()
    with Escena() as escena:
        banco = preparar_banco(
            escena,
            configuracion,
            ("plano",),
            al_avanzar=informar_progreso,
        )
        inspector = banco.inspector("estadistico", "plano", con_monitor=True)
        return grabar(escena, inspector, SALIDA)


if __name__ == "__main__":
    print(main())
