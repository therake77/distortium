from __future__ import annotations

from pathlib import Path

from distortium.animation.bone import Point
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack, RigPackAdapter
from distortium.shared.config import Config


class FrogRig:
    '''Esqueleto de la rana del pozo adaptado desde ``Distortium_Jefe3_Rana/rig_rana.json``.'''

    PACK_PATH : Path = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe3_Rana/rig_rana.json"
    ASSET_PREFIX : str = "sprites/new/Distortium_Jefe3_Rana/partes/"

    BODY : str = "cuerpo"
    HEAD : str = "cabeza"
    JAW : str = "mandibula"
    VOCAL_SAC : str = "saco_vocal"
    TONGUE : str = "lengua"
    ARM_UPPER_NEAR : str = "brazo_sup_near"
    FOREARM_NEAR : str = "antebrazo_mano_near"
    ARM_UPPER_FAR : str = "brazo_sup_far"
    FOREARM_FAR : str = "antebrazo_mano_far"
    THIGH_NEAR : str = "muslo_near"
    SHIN_NEAR : str = "espinilla_near"
    FOOT_NEAR : str = "pie_near"
    THIGH_FAR : str = "muslo_far"
    SHIN_FAR : str = "espinilla_far"
    FOOT_FAR : str = "pie_far"

    MOUTH_BONE : str = HEAD
    MOUTH_LOCAL : Point = (367.0, 257.0)
    FOOT_CONTACTS : tuple[Point, ...] = ((200.0, 303.0), (450.0, 437.0), (660.0, 349.0))

    @classmethod
    def pack(cls) -> RigPack:
        return RigPack.load(cls.PACK_PATH)

    @classmethod
    def poses(cls) -> PoseLibrary:
        return PoseLibrary(cls.pack())

    @classmethod
    def spec(cls) -> RigSpec:
        overlay = RigOverlay(
            contacts={
                cls.FOOT_NEAR: cls.FOOT_CONTACTS,
                cls.FOOT_FAR: cls.FOOT_CONTACTS,
            },
        )
        return RigPackAdapter.to_rig_spec(cls.pack(), cls.ASSET_PREFIX, overlay)
