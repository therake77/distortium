from pathlib import Path

from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack, RigPackAdapter
from distortium.shared.config import Config


class WhispererRig:
    '''Esqueleto de la figura que susurra de 17 huesos cargado desde ``rig_susurrante.json``.'''

    JSON_PATH : Path = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1b_Susurrante/rig_susurrante.json"
    ASSET_PREFIX : str = "sprites/new/Distortium_Jefe1b_Susurrante/partes/"

    PELVIS : str = "pelvis"
    CHEST : str = "chest"
    NECK : str = "neck"
    HEAD : str = "head"
    JAW : str = "jaw"
    ARM_UPPER_FAR : str = "arm_upper_far"
    ARM_LOWER_FAR : str = "arm_lower_far"
    HAND_FAR : str = "hand_far"
    LEG_UPPER_FAR : str = "leg_upper_far"
    LEG_LOWER_FAR : str = "leg_lower_far"
    FOOT_FAR : str = "foot_far"
    LEG_UPPER_NEAR : str = "leg_upper_near"
    LEG_LOWER_NEAR : str = "leg_lower_near"
    FOOT_NEAR : str = "foot_near"
    ARM_UPPER_NEAR : str = "arm_upper_near"
    ARM_LOWER_NEAR : str = "arm_lower_near"
    HAND_NEAR : str = "hand_near"

    FOOT_CONTACTS : tuple[tuple[float, float], ...] = ((120.0, 286.0), (350.0, 298.0))

    HAND_SCALE : float = 0.67

    @classmethod
    def pack(cls) -> RigPack:
        return RigPack.load(cls.JSON_PATH)

    @classmethod
    def overlay(cls) -> RigOverlay:
        return RigOverlay(
            contacts={
                cls.FOOT_NEAR: cls.FOOT_CONTACTS,
                cls.FOOT_FAR: cls.FOOT_CONTACTS,
            },
            scale={
                cls.HAND_NEAR: cls.HAND_SCALE,
                cls.HAND_FAR: cls.HAND_SCALE,
            },
            inherit_rotation={
                cls.LEG_UPPER_NEAR: False,
                cls.LEG_UPPER_FAR: False,
            },
        )

    @classmethod
    def spec(cls) -> RigSpec:
        return RigPackAdapter.to_rig_spec(cls.pack(), cls.ASSET_PREFIX, cls.overlay())
