from __future__ import annotations

from dataclasses import dataclass

from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color

Point = tuple[float, float]


@dataclass(frozen=True)
class BoneSpec:
    '''Datos de un hueso del esqueleto 2D (y de la pieza de arte que lo dibuja).

    Todas las coordenadas están en píxeles de la imagen ORIGINAL de la pieza (la del PNG, antes de
    cualquier escala): así se miden directamente sobre el arte y no cambian si cambia el tamaño en
    pantalla del personaje.

    - ``pivot``: punto de la pieza alrededor del cual gira (el centro del extremo redondeado de la
      unión: hombro, codo, rodilla...).
    - ``anchor``: punto del PADRE donde se clava ``pivot`` (en píxeles de la imagen original del padre).
      En la raíz se ignora: el esqueleto la coloca solo (ver ``Skeleton``).
    - ``scale``: escala propia de la pieza, encima de la escala general del personaje. Sirve para
      corregir proporciones del arte sin editar los PNG (p. ej. una cabeza dibujada demasiado grande).
    - ``z``: orden de dibujo; más alto, más adelante. Es independiente de la jerarquía.
    - ``tint``: color que multiplica la pieza (``None``: sin tinte). Sirve para oscurecer la
      extremidad del fondo cuando se reutiliza la misma imagen que la de adelante.
    - ``rest_angle``: ángulo (grados, antihorario) de la postura de reposo; las poses se suman a él.
    - ``inherit_rotation``: si es False, la pieza sigue la POSICIÓN del padre pero no su giro. Sirve
      para que las piernas no se muevan cuando el torso (la raíz) se inclina.
    - ``contacts``: puntos de la pieza que pueden tocar el suelo (suela: talón y punta). Con ellos el
      esqueleto apoya los pies en el piso (ver ``Pose.grounded``).
    - ``measured``: si es False la pieza no cuenta para la silueta de reposo (el alto y el centrado del
      personaje). Sirve para lo que se lleva en la mano, como un arma larga.

    Ángulos: grados, antihorario en pantalla (como ``Renderer.draw``), relativos al padre. Con el
    personaje mirando a la derecha, en una pieza que cuelga (brazo, pierna, faldón) un ángulo
    positivo la lleva hacia adelante; en una que sube desde su pivote (torso, cabeza), hacia atrás.
    '''

    name : str
    image : str                         # ruta relativa a ``assets/``
    pivot : Point
    parent : str | None = None
    anchor : Point = (0.0, 0.0)
    scale : float = 1.0
    z : int = 0
    tint : Color | None = None
    rest_angle : float = 0.0
    inherit_rotation : bool = True
    contacts : tuple[Point, ...] = ()
    measured : bool = True
    blend : BlendMode = BlendMode.NORMAL
