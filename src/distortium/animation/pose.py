from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Pose:
    '''Una postura del esqueleto.

    - ``angles``: ángulo de cada hueso en grados (antihorario), sumado a su ``rest_angle``. Un hueso
      que no aparece queda en reposo (0).
    - ``offset``: desplazamiento de la raíz en píxeles de la imagen original de la raíz (no de
      pantalla), así la misma pose vale a cualquier escala. Con ``grounded`` en 1 la parte vertical se
      ignora (manda el suelo).
    - ``grounded``: 0..1. En 1 el esqueleto se sube o baja para que el punto de contacto más bajo
      (suelas) quede justo sobre el piso: los pies no flotan ni se hunden aunque las piernas se
      doblen. En 0 vale ``offset`` tal cual (en el aire). Los valores intermedios mezclan ambas cosas
      (los fundidos entre una animación en el aire y una en el suelo).
    '''

    angles : dict[str, float] = field(default_factory=dict)
    offset : tuple[float, float] = (0.0, 0.0)
    grounded : float = 1.0

    def angle(self, bone : str) -> float:
        return self.angles.get(bone, 0.0)

    def with_angles(self, **angles : float) -> Pose:
        '''Copia con algunos ángulos cambiados: para armar poses a partir de una base.'''
        return Pose({**self.angles, **angles}, self.offset, self.grounded)

    def moved(self, offset : tuple[float, float] | None = None, grounded : float | None = None) -> Pose:
        '''Copia con otro ``offset`` y/o ``grounded``.'''
        return Pose(
            dict(self.angles),
            self.offset if offset is None else offset,
            self.grounded if grounded is None else grounded,
        )

    @staticmethod
    def lerp(a : Pose, b : Pose, t : float) -> Pose:
        '''Mezcla lineal entre dos poses (``t`` = 0 da ``a``, 1 da ``b``). Se usa para los fundidos.'''
        names = a.angles.keys() | b.angles.keys()
        return Pose(
            {name: a.angle(name) + (b.angle(name) - a.angle(name)) * t for name in names},
            (a.offset[0] + (b.offset[0] - a.offset[0]) * t, a.offset[1] + (b.offset[1] - a.offset[1]) * t),
            a.grounded + (b.grounded - a.grounded) * t,
        )
