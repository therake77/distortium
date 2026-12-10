from pathlib import Path

from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack, RigPackAdapter
from distortium.shared.config import Config


class TigerRig:
    '''Esqueleto del tigre de 19 huesos cargado desde el rig pack ``rig_tigre.json``.'''

    JSON_PATH : Path = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1_Tigre/rig_tigre.json"
    ASSET_PREFIX : str = "sprites/new/Distortium_Jefe1_Tigre/partes/"

    HIP : str = "hip"
    CHEST : str = "chest"
    NECK : str = "neck"
    HEAD : str = "head"
    JAW : str = "jaw"
    TAIL_BASE : str = "tail_base"
    TAIL_TIP : str = "tail_tip"
    FRONT_THIGH_FAR : str = "front_thigh_far"
    FRONT_SHIN_FAR : str = "front_shin_far"
    FRONT_PAW_FAR : str = "front_paw_far"
    FRONT_THIGH_NEAR : str = "front_thigh_near"
    FRONT_SHIN_NEAR : str = "front_shin_near"
    FRONT_PAW_NEAR : str = "front_paw_near"
    HIND_THIGH_FAR : str = "hind_thigh_far"
    HIND_SHIN_FAR : str = "hind_shin_far"
    HIND_PAW_FAR : str = "hind_paw_far"
    HIND_THIGH_NEAR : str = "hind_thigh_near"
    HIND_SHIN_NEAR : str = "hind_shin_near"
    HIND_PAW_NEAR : str = "hind_paw_near"

    EYE_LOCAL : tuple[float, float] = (349.0, 170.0)
    FRONT_PAW_CONTACTS : tuple[tuple[float, float], ...] = ((520.0, 785.0), (800.0, 775.0))
    HIND_PAW_CONTACTS : tuple[tuple[float, float], ...] = ((220.0, 444.0), (390.0, 434.0))
    HIP_BELLY_CONTACTS : tuple[tuple[float, float], ...] = ((300.0, 520.0),)
    CHEST_BELLY_CONTACTS : tuple[tuple[float, float], ...] = ((320.0, 625.0),)

    @classmethod
    def pack(cls) -> RigPack:
        return RigPack.load(cls.JSON_PATH)

    @classmethod
    def overlay(cls) -> RigOverlay:
        return RigOverlay(
            contacts={
                cls.FRONT_PAW_NEAR: cls.FRONT_PAW_CONTACTS,
                cls.FRONT_PAW_FAR: cls.FRONT_PAW_CONTACTS,
                cls.HIND_PAW_NEAR: cls.HIND_PAW_CONTACTS,
                cls.HIND_PAW_FAR: cls.HIND_PAW_CONTACTS,
                cls.HIP: cls.HIP_BELLY_CONTACTS,
                cls.CHEST: cls.CHEST_BELLY_CONTACTS,
            }
        )

    @classmethod
    def spec(cls) -> RigSpec:
        return RigPackAdapter.to_rig_spec(cls.pack(), cls.ASSET_PREFIX, cls.overlay())
