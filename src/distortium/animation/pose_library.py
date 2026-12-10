from __future__ import annotations

from distortium.animation.pose import Pose
from distortium.animation.rig_pack import RigPack


class PoseLibrary:
    '''Biblioteca de poses de referencia construidas desde ``RigPack.poses_referencia_grados``.'''

    DEFAULT_SIGN : float = 1.0

    angle_sign : float
    poses : dict[str, Pose]

    def __init__(self, pack : RigPack, angle_sign : float = DEFAULT_SIGN) -> None:
        self.angle_sign = angle_sign
        self.poses = {
            name: Pose(
                angles={
                    bone: 0.0 if angle == 0 else float(angle) * angle_sign
                    for bone, angle in raw_angles.items()
                }
            )
            for name, raw_angles in pack.poses_referencia_grados.items()
        }

    def pose(
            self,
            name : str,
            grounded : float = 1.0,
            offset : tuple[float, float] = (0.0, 0.0),
        ) -> Pose:
        '''Devuelve una copia de la pose ``name`` con el ``grounded`` y ``offset`` pedidos.'''
        return self.poses[name].moved(offset=offset, grounded=grounded)
