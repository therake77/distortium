from __future__ import annotations

import pygame
import pytest

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.asset_import.framing import ContentCropper
from distortium.tools.asset_import.keyers import BackdropKeyer
from distortium.tools.asset_import.sheet_splitter import SheetSplitter
from distortium.tools.rig_pack.validate import validate_pack

RANA_DIR = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe3_Rana"
RANA_JSON = RANA_DIR / "rig_rana.json"
RANA_SOURCE = RANA_DIR / "fuente/Gemini_Generated_Image_ofgdk8ofgdk8ofgd.png"

EXPECTED_PARTS = (
    "01_cabeza.png",
    "02_mandibula.png",
    "03_saco_vocal.png",
    "04_lengua.png",
    "05_cuerpo.png",
    "06_brazo_sup.png",
    "07_antebrazo_mano.png",
    "08_muslo.png",
    "09_espinilla.png",
    "10_pie.png",
)

EXPECTED_POSES = (
    "idle",
    "salto_carga",
    "salto_aire",
    "lengua_anticipa",
    "lengua_golpe",
    "croar",
    "tapar_cielo",
    "de_espaldas",
)

FAR_BONES = (
    "brazo_sup_far",
    "antebrazo_mano_far",
    "muslo_far",
    "espinilla_far",
    "pie_far",
)


def test_rana_m1_pack_structure_and_validate(monkeypatch: pytest.MonkeyPatch) -> None:
    '''Verifica M1: estructura completa, validate_pack limpio, jerarquía y poses de referencia.'''
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    assert RANA_SOURCE.is_file()
    assert validate_pack(RANA_DIR) == []

    pack = RigPack.load(RANA_JSON)
    assert tuple(pack.partes.keys()) == EXPECTED_PARTS
    assert pack.orientacion_base == "derecha (+X)"

    by_id = {bone.id: bone for bone in pack.jerarquia_huesos}
    assert by_id["cuerpo"].padre is None
    assert by_id["cuerpo"].parte == "05_cuerpo.png"
    for bone_id in FAR_BONES:
        assert by_id[bone_id].tinte_profundidad is not None
        assert by_id[bone_id].z_order < by_id["cuerpo"].z_order
    for pose_name in EXPECTED_POSES:
        assert pose_name in pack.poses_referencia_grados


def test_rana_m2_keying_fidelity_and_cropped_parts(monkeypatch: pytest.MonkeyPatch) -> None:
    '''Verifica M2: fidelidad RGB en píxeles opacos (<= 2), halo de borde (< 1 %) y recorte margin=2.'''
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        source = pygame.image.load(RANA_SOURCE).convert_alpha()
        keyed = BackdropKeyer().key(source).base
        regions = SheetSplitter().split(keyed)
        assert len(regions) == len(EXPECTED_PARTS)

        src_raw = pygame.image.tobytes(source, "RGBA")
        key_raw = pygame.image.tobytes(keyed, "RGBA")
        bg_r, bg_g, bg_b, _ = source.get_at((0, 0))

        diff_sum = 0.0
        opaque_count = 0
        visible_count = 0
        halo_count = 0
        for idx in range(0, len(key_raw), 4):
            alpha = key_raw[idx + 3]
            if alpha == 0:
                continue
            visible_count += 1
            r, g, b = key_raw[idx], key_raw[idx + 1], key_raw[idx + 2]
            if alpha == 255:
                opaque_count += 1
                diff_sum += (
                    abs(r - src_raw[idx])
                    + abs(g - src_raw[idx + 1])
                    + abs(b - src_raw[idx + 2])
                ) / 3.0
            if abs(r - bg_r) < 20 and abs(g - bg_g) < 20 and abs(b - bg_b) < 20:
                halo_count += 1

        assert opaque_count > 0
        assert diff_sum / opaque_count <= 2.0
        assert halo_count / visible_count < 0.01

        cropper = ContentCropper(margin=2)
        for filename, region in zip(EXPECTED_PARTS, regions):
            isolated = SheetSplitter.isolate(keyed, region)
            rect = cropper.content_rect(isolated)
            padding = cropper.padding(isolated.get_rect(), rect)
            saved = pygame.image.load(RANA_DIR / "partes" / filename).convert_alpha()
            expected_size = (
                rect.width + padding.left + padding.right,
                rect.height + padding.top + padding.bottom,
            )
            assert saved.get_size() == expected_size
    finally:
        pygame.quit()


def test_rana_m3_skeleton_joints_and_poses(monkeypatch: pytest.MonkeyPatch) -> None:
    '''Verifica M3: unión de pivotes (<= 2 px) y cinemática de poses de referencia.'''
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        pack = RigPack.load(RANA_JSON)
        rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe3_Rana/partes/")
        skeleton = Skeleton.load(rig, AssetManager(Config.ASSETS_DIR), 240.0)
        assert skeleton.height == pytest.approx(240.0, abs=4.0)
        assert len(skeleton.bones) == 15

        lib = PoseLibrary(pack)
        for pose_name in EXPECTED_POSES:
            pose = lib.pose(pose_name, grounded=0.0)
            placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
            for bone in skeleton.bones:
                if bone.parent is None:
                    continue
                anchor_world = skeleton.punto(pose, bone.parent.spec.name, bone.spec.anchor)
                child_pivot = placements[bone.spec.name].pivot
                assert anchor_world.distance_to(child_pivot) <= 2.0

        idle = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("idle", grounded=0.0))}
        tapar = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("tapar_cielo", grounded=0.0))}
        assert tapar["antebrazo_mano_near"].pivot.y < idle["antebrazo_mano_near"].pivot.y
        assert tapar["cabeza"].angle > idle["cabeza"].angle

        golpe = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("lengua_golpe", grounded=0.0))}
        assert golpe["mandibula"].angle < idle["mandibula"].angle

        lib_flipped = PoseLibrary(pack, angle_sign=-1.0)
        assert lib_flipped.pose("croar").angles["cabeza"] == -lib.pose("croar").angles["cabeza"]
    finally:
        pygame.quit()
