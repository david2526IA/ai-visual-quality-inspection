"""Escena MuJoCo y generación de piezas con defectos controlados.

Cada pieza queda determinada por su semilla. Tres generadores independientes reparten
el azar, de modo que cambiar uno no altera los otros:

    [semilla, 1]  posición, giro e intensidad de luz  (:func:`sortear_pieza`)
    [semilla, 2]  color, tolerancias, motas y defecto  (:meth:`Escena.vestir`)
    [semilla, 3]  ruido del sensor                     (:meth:`Escena.capturar`)

Los defectos son geometrías visuales sin colisión sobre la pieza. Se modifican en el
modelo ya compilado, sin recompilarlo entre piezas.
"""

from dataclasses import dataclass

import mujoco
import numpy as np

from . import cotas as c

DEFECTOS = ("aranazo", "mancha", "taladro_ausente", "rebaba")
# Defectos cuyo tamaño puede fijarse para las curvas de probabilidad de detección.
DEFECTOS_CON_TAMANO = ("aranazo", "mancha", "rebaba")
MOTAS = 3  # motas de polvo: variación admisible que no debe provocar rechazo
LUZ_NOMINAL = (0.80, 1.20)  # factor sobre la intensidad de las luces
LUZ_DESPLAZADA = ((0.55, 0.70), (1.30, 1.45))  # fuera del rango de ajuste


@dataclass(frozen=True)
class Pieza:
    """Descripción completa de una muestra. La misma semilla produce la misma pieza."""

    semilla: int
    defecto: str | None  # clave de DEFECTOS, o None si la pieza es buena
    x: float  # posición de captura bajo la cámara, en metros
    y: float
    giro: float  # radianes alrededor de Z
    luz: float  # factor de intensidad de las luces
    tamano: float | None = None  # mm; None = tamaño sorteado en su rango habitual


def sortear_pieza(
    semilla: int, defecto: str | None, luz_desplazada: bool = False, tamano: float | None = None
) -> Pieza:
    """Sortea la posición, el giro y la luz de una pieza.

    Args:
        semilla: identifica la pieza; repetirla reproduce la misma imagen.
        defecto: clave de :data:`DEFECTOS` o ``None``.
        luz_desplazada: usa intensidades fuera del rango nominal.
        tamano: tamaño característico del defecto en mm (anchura del arañazo, eje
            mayor de la mancha o radio de la rebaba).

    Raises:
        ValueError: si el defecto no existe o no admite tamaño.
    """
    if defecto is not None and defecto not in DEFECTOS:
        raise ValueError(f"Defecto desconocido: {defecto}")
    if tamano is not None and (defecto not in DEFECTOS_CON_TAMANO or tamano <= 0):
        raise ValueError(f"El defecto {defecto} no admite el tamaño {tamano}")
    rng = np.random.default_rng([semilla, 1])
    if luz_desplazada:
        rango = LUZ_DESPLAZADA[int(rng.integers(2))]
    else:
        rango = LUZ_NOMINAL
    return Pieza(
        semilla=semilla,
        defecto=defecto,
        x=float(rng.uniform(-0.008, 0.008)),
        y=float(rng.uniform(-0.012, 0.012)),
        giro=float(np.radians(rng.uniform(-20, 20))),
        luz=float(rng.uniform(*rango)),
        tamano=tamano,
    )


def _xml() -> str:
    """Descripción MJCF de la estación, construida a partir de las cotas.

    Grupos de geometrías: 0 visibles para todas las cámaras y 2 decorativas, ocultas
    a la cámara de inspección.
    """
    lx, ly, lz = (v / 2 for v in c.PIEZA)
    cinta_cx = sum(c.CINTA_X) / 2
    cinta_lx = (c.CINTA_X[1] - c.CINTA_X[0]) / 2
    px, py, pz = (v / 2 for v in c.EMPUJADOR_PALA)
    taladros = "\n".join(
        f'<geom name="taladro{i}" class="marca" type="cylinder" size="{c.RADIO_TALADRO} 0.00005" '
        f'pos="{x} {y} {lz + 0.0001}" rgba="0.04 0.04 0.045 1"/>'
        for i, (x, y) in enumerate(c.TALADROS)
    )
    motas = "\n".join(
        f'<geom name="mota{i}" class="marca" type="cylinder" size="0.0004 0.00005" '
        f'pos="0 0 {lz + 0.0002}" rgba="0.3 0.25 0.2 0"/>'
        for i in range(MOTAS)
    )
    return f"""
<mujoco model="estacion_inspeccion">
  <option timestep="0.002" integrator="implicitfast"/>
  <visual>
    <global offwidth="1920" offheight="1080"/>
    <headlight ambient="0 0 0" diffuse="0 0 0" specular="0 0 0"/>
    <quality offsamples="4" shadowsize="2048"/>
    <map znear="0.01"/>
  </visual>
  <statistic center="0 0 0.05" extent="0.4"/>
  <asset>
    <texture type="skybox" builtin="gradient" rgb1="0.82 0.85 0.88" rgb2="0.55 0.58 0.62" width="64" height="384"/>
  </asset>
  <default>
    <default class="marca">
      <geom contype="0" conaffinity="0" mass="0" group="0"/>
    </default>
  </default>
  <worldbody>
    <light name="cenital" pos="0.05 -0.08 0.6" dir="-0.08 0.14 -1" directional="true"
           diffuse="0.55 0.55 0.55" specular="0.05 0.05 0.05" castshadow="false"/>
    <light name="relleno" pos="-0.2 0.2 0.5" dir="0.3 -0.3 -1" directional="true"
           diffuse="0.25 0.25 0.25" specular="0 0 0" castshadow="false"/>
    <light name="lateral" pos="0.3 -0.5 0.2" dir="-0.45 0.88 -0.15" directional="true"
           diffuse="0.45 0.45 0.45" specular="0 0 0" castshadow="false"/>
    <geom name="suelo" type="plane" size="0.6 0.4 0.01" rgba="0.62 0.64 0.66 1"/>
    <geom name="cinta" type="box" size="{cinta_lx} {c.CINTA_SEMIANCHO} 0.004"
          pos="{cinta_cx} 0 {c.CINTA_Z - 0.004}" rgba="0.09 0.10 0.11 1" friction="0.3 0.005 0.0001"/>
    <geom name="bastidor" type="box" size="{cinta_lx} 0.004 0.020" pos="{cinta_cx} {-c.CINTA_SEMIANCHO - 0.004} 0.020"
          rgba="0.35 0.38 0.42 1" contype="0" conaffinity="0"/>
    <geom name="bandeja_rechazo" type="box" size="0.07 0.05 0.002" pos="{c.EMPUJADOR_X + 0.02} 0.125 0.002"
          rgba="0.70 0.18 0.14 1"/>
    <geom name="bandeja_aceptadas" type="box" size="0.05 0.07 0.002" pos="{c.CINTA_X[1] + 0.06} 0 0.002"
          rgba="0.15 0.55 0.28 1"/>
    <geom name="portico_a" type="box" size="0.004 0.004 0.17" pos="0 -0.10 0.17" rgba="0.5 0.53 0.57 1"
          contype="0" conaffinity="0" group="2"/>
    <geom name="portico_b" type="box" size="0.004 0.05 0.004" pos="0 -0.05 0.34" rgba="0.5 0.53 0.57 1"
          contype="0" conaffinity="0" group="2"/>
    <camera name="inspeccion" pos="0 0 {c.CINTA_Z + c.CAMARA_ALTURA}" xyaxes="1 0 0 0 1 0" fovy="{c.CAMARA_FOVY}"/>
    <camera name="general" pos="0.34 -0.40 0.38" xyaxes="0.80 0.60 0 -0.31 0.42 0.85" fovy="42"/>
    <body name="empujador" pos="{c.EMPUJADOR_X} {c.EMPUJADOR_REPOSO_Y} {c.CINTA_Z + pz + 0.001}">
      <joint name="empuje" type="slide" axis="0 1 0" range="0 {c.EMPUJADOR_CARRERA}" damping="4"/>
      <!-- Contacto rígido y poco rozamiento: la pieza resbala en X por la pala mientras sale. -->
      <geom name="pala" type="box" size="{px} {py} {pz}" mass="0.08" rgba="0.95 0.65 0.10 1"
            friction="0.05 0.005 0.0001" priority="1" solref="0.004 1"/>
    </body>
    <body name="pieza" pos="{c.CINTA_X[0] + 0.05} 0 {c.CINTA_Z + lz}">
      <freejoint name="libre"/>
      <geom name="cuerpo" type="box" size="{lx} {ly} {lz}" mass="0.03" rgba="0.72 0.74 0.76 1"
            friction="0.3 0.005 0.0001" solref="0.004 1"/>
      {taladros}
      <geom name="aranazo" class="marca" type="box" size="0.008 0.0005 0.00005" pos="0 0 {lz + 0.0003}"
            rgba="0.25 0.25 0.27 0"/>
      <geom name="mancha" class="marca" type="ellipsoid" size="0.003 0.002 0.00008" pos="0 0 {lz + 0.0004}"
            rgba="0.35 0.22 0.10 0"/>
      <geom name="rebaba" class="marca" type="ellipsoid" size="0.003 0.003 {lz}" pos="{lx} 0 0"
            rgba="0.72 0.74 0.76 0"/>
      {motas}
    </body>
  </worldbody>
  <actuator>
    <position name="empujador" joint="empuje" kp="120" dampratio="1" forcerange="-6 6"
              ctrlrange="0 {c.EMPUJADOR_CARRERA}"/>
  </actuator>
</mujoco>
"""


class Escena:
    """Modelo compilado, estado y cámara de inspección.

    El renderizador de MuJoCo mantiene un contexto OpenGL ligado al hilo que lo crea:
    una instancia debe usarse siempre desde el mismo hilo. Se cierra con ``with``.
    """

    def __init__(self) -> None:
        """Compila la escena y localiza la pieza dentro del estado."""
        self.modelo = mujoco.MjModel.from_xml_string(_xml())
        self.datos = mujoco.MjData(self.modelo)
        self.id_pieza = self.modelo.body("pieza").id
        self.adr_q = self.modelo.joint("libre").qposadr[0]
        self.adr_v = self.modelo.joint("libre").dofadr[0]
        self._difusa = self.modelo.light_diffuse.copy()
        self._renderer = None

    def __enter__(self) -> "Escena":
        """Permite usar la escena con ``with``."""
        return self

    def __exit__(self, *_: object) -> None:
        """Cierra el renderizador al salir del bloque."""
        self.cerrar()

    def cerrar(self) -> None:
        """Libera el contexto de renderizado."""
        if self._renderer is not None:
            self._renderer.close()
            self._renderer = None

    def _geom(self, nombre: str) -> int:
        """Índice de una geometría por su nombre."""
        return self.modelo.geom(nombre).id

    def vestir(self, pieza: Pieza) -> None:
        """Aplica color, defecto, motas e iluminación a la pieza."""
        m = self.modelo
        rng = np.random.default_rng([pieza.semilla, 2])
        lx, ly, lz = (v / 2 for v in c.PIEZA)

        tono = rng.uniform(0.66, 0.78)
        color = np.clip(tono + rng.uniform(-0.015, 0.015, 3), 0, 1)
        m.geom_rgba[self._geom("cuerpo"), :3] = color
        m.light_diffuse[:] = self._difusa * pieza.luz

        for i, (x, y) in enumerate(c.TALADROS):
            g = self._geom(f"taladro{i}")
            m.geom_rgba[g, 3] = 1
            # tolerancia de mecanizado: no es un defecto
            m.geom_pos[g, :2] = np.array((x, y)) + rng.normal(0, 0.00020, 2)
        for nombre in ("aranazo", "mancha", "rebaba"):
            m.geom_rgba[self._geom(nombre), 3] = 0
        for i in range(MOTAS):
            g = self._geom(f"mota{i}")
            m.geom_rgba[g, 3] = 1 if rng.random() < 0.5 else 0
            m.geom_pos[g, :2] = rng.uniform((-lx + 0.002, -ly + 0.002), (lx - 0.002, ly - 0.002))
            m.geom_size[g, 0] = rng.uniform(0.00025, 0.00055)

        if pieza.defecto == "taladro_ausente":
            m.geom_rgba[self._geom(f"taladro{int(rng.integers(len(c.TALADROS)))}"), 3] = 0
        elif pieza.defecto == "aranazo":
            g = self._geom("aranazo")
            m.geom_size[g] = (rng.uniform(0.004, 0.010), rng.uniform(0.00030, 0.00070), 0.00005)
            m.geom_pos[g, :2] = rng.uniform((-0.017, -0.012), (0.017, 0.012))
            angulo = rng.uniform(0, np.pi)
            m.geom_quat[g] = (np.cos(angulo / 2), 0, 0, np.sin(angulo / 2))
            gris = rng.uniform(0.25, 0.48)
            m.geom_rgba[g] = (gris, gris, gris + 0.02, 1)
            if pieza.tamano is not None:
                m.geom_size[g, 1] = pieza.tamano / 2000  # semianchura en metros
        elif pieza.defecto == "mancha":
            g = self._geom("mancha")
            radio = rng.uniform(0.0016, 0.0040)
            m.geom_size[g] = (radio, radio * rng.uniform(0.55, 1.0), 0.00008)
            m.geom_pos[g, :2] = rng.uniform((-0.022, -0.014), (0.022, 0.014))
            angulo = rng.uniform(0, np.pi)
            m.geom_quat[g] = (np.cos(angulo / 2), 0, 0, np.sin(angulo / 2))
            m.geom_rgba[g] = (rng.uniform(0.30, 0.48), rng.uniform(0.20, 0.34), rng.uniform(0.08, 0.20), 1)
            if pieza.tamano is not None:
                m.geom_size[g, :2] *= (pieza.tamano / 2000) / radio  # conserva la excentricidad
        elif pieza.defecto == "rebaba":
            g = self._geom("rebaba")
            radio = rng.uniform(0.0020, 0.0042)
            if pieza.tamano is not None:
                radio = pieza.tamano / 1000
            lado = int(rng.integers(4))  # 0 y 1: cantos en X; 2 y 3: cantos en Y
            if lado < 2:
                posicion = ((-1) ** lado * lx, rng.uniform(-ly + 0.006, ly - 0.006))
            else:
                posicion = (rng.uniform(-lx + 0.006, lx - 0.006), (-1) ** lado * ly)
            m.geom_pos[g, :2] = posicion
            m.geom_size[g] = (radio, radio, lz * 0.98)
            m.geom_rgba[g] = (*color, 1)

    def colocar(self, x: float, y: float, giro: float) -> None:
        """Sitúa la pieza apoyada en la cinta y en reposo."""
        q = self.adr_q
        self.datos.qpos[q : q + 3] = (x, y, c.CINTA_Z + c.PIEZA[2] / 2)
        self.datos.qpos[q + 3 : q + 7] = (np.cos(giro / 2), 0, 0, np.sin(giro / 2))
        self.datos.qvel[self.adr_v : self.adr_v + 6] = 0
        mujoco.mj_forward(self.modelo, self.datos)

    def renderizar(self, camara: str = "inspeccion", alto: int = c.IMAGEN, ancho: int = c.IMAGEN) -> np.ndarray:
        """Imagen RGB de la cámara indicada (``inspeccion`` o ``general``)."""
        if self._renderer is None or (self._renderer.height, self._renderer.width) != (alto, ancho):
            self.cerrar()
            self._renderer = mujoco.Renderer(self.modelo, alto, ancho)
        opcion = mujoco.MjvOption()
        # El pórtico decorativo (grupo 2) se oculta a la cámara de inspección.
        opcion.geomgroup[2] = camara != "inspeccion"
        self._renderer.update_scene(self.datos, camera=camara, scene_option=opcion)
        return self._renderer.render().copy()

    def capturar(self, semilla: int) -> np.ndarray:
        """Imagen de la cámara de inspección con ruido de sensor reproducible."""
        imagen = self.renderizar().astype(np.float32)
        rng = np.random.default_rng([semilla, 3])
        imagen += rng.normal(0, rng.uniform(1.0, 2.5), imagen.shape)
        return np.clip(imagen, 0, 255).astype(np.uint8)

    def fotografiar(self, pieza: Pieza) -> np.ndarray:
        """Coloca una pieza bajo la cámara y devuelve su imagen."""
        self.vestir(pieza)
        self.colocar(pieza.x, pieza.y, pieza.giro)
        return self.capturar(pieza.semilla)
