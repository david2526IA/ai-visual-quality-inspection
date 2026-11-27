"""Mini estación de inspección visual con rechazo automático, simulada en MuJoCo.

Mapa del paquete, en el orden en que viaja una pieza:

    cotas        medidas compartidas por la simulación y el CAD
    escena       estación en MuJoCo, piezas, defectos y cámara
    iluminacion  perturbaciones de luz y sus correcciones
    vision       localización y vista canónica
    detectores   tres formas de puntuar una pieza
    calibracion  umbral con garantía estadística (predicción conforme)
    deriva       monitor que retiene piezas cuando cambian las condiciones
    inspector    une todo lo anterior en una decisión
    estacion     bucle cerrado con cinta y empujador

Y alrededor: ``datos`` (semillas), ``estudios`` y ``estadistica`` (experimentos),
``figuras`` y ``memoria`` (informe), ``media`` (vídeo) y ``web`` (interfaz).
"""

__version__ = "0.3.0"
