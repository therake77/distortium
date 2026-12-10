from __future__ import annotations

from pathlib import Path

from distortium.animation.bone import BoneSpec, Point
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack, RigPackAdapter
from distortium.render.blend_mode import BlendMode
from distortium.shared.config import Config


class ProfessorRig:
    '''Esqueleto del profesor adaptado desde el paquete ``Distortium_Personaje`` y el diapasón ``arma/``.'''

    PACK_PATH : Path = Config.ASSETS_DIR / "sprites/new/Distortium_Personaje/rig_personaje.json"
    ASSET_PREFIX : str = "sprites/new/Distortium_Personaje/partes/"
    WEAPON_PACK_PATH : Path = Config.ASSETS_DIR / "sprites/new/arma/rig_diapason.json"
    WEAPON_IMAGE : str = "sprites/new/arma/partes/01_diapason.png"
    WEAPON_GLOW_IMAGE : str = "sprites/new/arma/partes/02_brillo_puntas.png"

    TORSO : str = "torso"
    HEAD : str = "cabeza"
    SKIRT : str = "faldon"
    ARM_NEAR : str = "brazo_sup_cercano"
    FOREARM_NEAR : str = "antebrazo_cercano"
    HAND_NEAR : str = "mano_cercana"
    THIGH_NEAR : str = "muslo_cercano"
    SHIN_NEAR : str = "pierna_cercano"
    SHOE_NEAR : str = "zapato_cercano"
    ARM_FAR : str = "brazo_sup_lejano"
    FOREARM_FAR : str = "antebrazo_lejano"
    HAND_FAR : str = "mano_lejana"
    THIGH_FAR : str = "muslo_lejano"
    SHIN_FAR : str = "pierna_lejano"
    SHOE_FAR : str = "zapato_lejano"

    WEAPON : str = "weapon_back"
    WEAPON_BACK : str = "weapon_back"
    WEAPON_HAND : str = "weapon_hand"
    WEAPON_GLOW : str = "weapon_glow"

    WEAPON_SCALE : float = 0.30
    WEAPON_BACK_REST_ANGLE : float = 110.0
    TORSO_BACK : Point = (95.0, 340.0)
    HAND_PALM : Point = (145.0, 75.0)
    SHOE_NEAR_CONTACTS : tuple[Point, ...] = ((60.0, 156.0), (210.0, 158.0))
    SHOE_FAR_CONTACTS : tuple[Point, ...] = ((55.0, 150.0), (200.0, 151.0))

    @classmethod
    def pack(cls) -> RigPack:
        return RigPack.load(cls.PACK_PATH)

    @classmethod
    def weapon_pivot(cls) -> Point:
        weapon_pack = RigPack.load(cls.WEAPON_PACK_PATH)
        part = weapon_pack.partes["01_diapason.png"]
        if part.pivote_px is not None:
            return (float(part.pivote_px[0]), float(part.pivote_px[1]))
        return (part.pivote_norm[0] * part.ancho_px, part.pivote_norm[1] * part.alto_px)

    @classmethod
    def spec(cls) -> RigSpec:
        pivot = cls.weapon_pivot()
        overlay = RigOverlay(
            contacts={
                cls.SHOE_NEAR: cls.SHOE_NEAR_CONTACTS,
                cls.SHOE_FAR: cls.SHOE_FAR_CONTACTS,
            },
            inherit_rotation={
                cls.THIGH_NEAR: False,
                cls.THIGH_FAR: False,
            },
            extra_bones=(
                BoneSpec(
                    cls.WEAPON_BACK,
                    cls.WEAPON_IMAGE,
                    pivot,
                    cls.TORSO,
                    cls.TORSO_BACK,
                    scale=cls.WEAPON_SCALE,
                    z=-1,
                    rest_angle=cls.WEAPON_BACK_REST_ANGLE,
                    measured=False,
                ),
                BoneSpec(
                    cls.WEAPON_HAND,
                    cls.WEAPON_IMAGE,
                    pivot,
                    cls.HAND_NEAR,
                    cls.HAND_PALM,
                    scale=cls.WEAPON_SCALE,
                    z=12,
                    rest_angle=0.0,
                    measured=False,
                ),
                BoneSpec(
                    cls.WEAPON_GLOW,
                    cls.WEAPON_GLOW_IMAGE,
                    pivot,
                    cls.WEAPON_HAND,
                    pivot,
                    scale=cls.WEAPON_SCALE,
                    z=13,
                    rest_angle=0.0,
                    measured=False,
                    blend=BlendMode.ADD,
                ),
            ),
        )
        return RigPackAdapter.to_rig_spec(cls.pack(), cls.ASSET_PREFIX, overlay)
