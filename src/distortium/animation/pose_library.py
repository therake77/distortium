from __future__ import annotations

from distortium.animation.pose import Pose
from distortium.animation.rig_pack import RigPack


class PoseLibrary:
    '''Las poses de referencia de un pack (``RigPack.poses``) como ``Pose`` listas para los clips.

    Los clips de un jefe se arman a partir de estas poses (``pose("idle")``, ``with_angles`` para
    variantes) en lugar de escribir todos los ángulos a mano. ``angle_sign`` invierte el sentido de los
    ángulos para los packs exportados con la convención contraria a la de ``BoneSpec`` (antihorario en
    pantalla); por defecto se usan tal cual.
    '''

    DEFAULT_SIGN : float = 1.0

    angle_sign : float
    poses : dict[str, Pose]

    def __init__(self, pack : RigPack, angle_sign : float = DEFAULT_SIGN) -> None:
        self.angle_sign = angle_sign
        self.poses = {
            name: Pose({bone: 0.0 if angle == 0 else angle * angle_sign for bone, angle in angles.items()})
            for name, angles in pack.poses.items()
        }

    @property
    def names(self) -> list[str]:
        return list(self.poses)

    def pose(self, name : str, grounded : float = 1.0, offset : tuple[float, float] = (0.0, 0.0)) -> Pose:
        '''Copia de la pose ``name`` con ``grounded`` y ``offset`` (``KeyError`` si no existe).'''
        return self.poses[name].moved(offset=offset, grounded=grounded)
