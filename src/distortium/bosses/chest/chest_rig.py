from __future__ import annotations

from pathlib import Path

from distortium.animation.bone import Point
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack, RigPackAdapter
from distortium.shared.config import Config


class ChestRig:
    '''Esqueleto de El Cofre (jefe 2) cargado desde ``rig_cofre.json`` con contactos y punto débil.'''

    PACK_PATH : Path = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe2_Cofre/rig_cofre.json"
    ASSET_PREFIX : str = "sprites/new/Distortium_Jefe2_Cofre/partes/"

    BOX_ROOT : str = "box_root"
    LID : str = "lid"
    CROWN_F2 : str = "crown_f2"
    TEETH_UPPER : str = "teeth_upper"
    TEETH_LOWER : str = "teeth_lower"
    CUSHION : str = "cushion"
    PEARL_WEAKPOINT : str = "pearl_weakpoint"
    FRONT_THIGH_FAR : str = "front_thigh_far"
    FRONT_SHIN_FAR : str = "front_shin_far"
    FRONT_PAW_FAR : str = "front_paw_far"
    FRONT_THIGH_NEAR : str = "front_thigh_near"
    FRONT_SHIN_NEAR : str = "front_shin_near"
    FRONT_PAW_NEAR : str = "front_paw_near"
    REAR_THIGH_FAR : str = "rear_thigh_far"
    REAR_SHIN_FAR : str = "rear_shin_far"
    REAR_PAW_FAR : str = "rear_paw_far"
    REAR_THIGH_NEAR : str = "rear_thigh_near"
    REAR_SHIN_NEAR : str = "rear_shin_near"
    REAR_PAW_NEAR : str = "rear_paw_near"

    PEARL_LOCAL : Point = (36.0, 36.0)
    PAW_FRONT_CONTACTS : tuple[Point, ...] = ((28.0, 78.0), (92.0, 78.0))
    PAW_REAR_CONTACTS : tuple[Point, ...] = ((28.0, 78.0), (94.0, 78.0))

    @classmethod
    def pack(cls) -> RigPack:
        return RigPack.load(cls.PACK_PATH)

    @classmethod
    def spec(cls) -> RigSpec:
        overlay = RigOverlay(
            contacts={
                cls.FRONT_PAW_NEAR: cls.PAW_FRONT_CONTACTS,
                cls.FRONT_PAW_FAR: cls.PAW_FRONT_CONTACTS,
                cls.REAR_PAW_NEAR: cls.PAW_REAR_CONTACTS,
                cls.REAR_PAW_FAR: cls.PAW_REAR_CONTACTS,
            },
            measured={cls.CROWN_F2: False},
        )
        return RigPackAdapter.to_rig_spec(cls.pack(), cls.ASSET_PREFIX, overlay)
