from __future__ import annotations

import pygame
import pytest
from pygame import Vector2

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.asset_import.keyers import BackdropKeyer
from distortium.tools.rig_pack.validate import main as validate_main
from distortium.tools.rig_pack.validate import validate_pack

PERSONAJE_DIR = Config.ASSETS_DIR / "sprites/new/Distortium_Personaje"
FUENTE_SHEET = PERSONAJE_DIR / "fuente/Gemini_Generated_Image_ofgdk8ofgdk8ofgd (1).png"

EXPECTED_PARTS = (
    "01_cabeza.png",
    "02_torso_bata.png",
    "03_faldon.png",
    "04_brazo_sup_cercano.png",
    "05_antebrazo_cercano.png",
    "06_mano_cercana.png",
    "07_muslo_cercano.png",
    "08_pierna_cercana.png",
    "09_zapato_cercano.png",
    "10_brazo_sup_lejano.png",
    "11_antebrazo_lejano.png",
    "12_mano_lejana.png",
    "13_muslo_lejano.png",
    "14_pierna_lejano.png",
    "15_zapato_lejano.png",
)

EXPECTED_POSES = (
    "idle",
    "correr_a",
    "correr_b",
    "salto",
    "caida",
    "combo_1",
    "combo_2",
    "combo_3",
    "combo_4",
    "parry",
    "carga_onda",
)


def test_m1_pack_structure_and_validation() -> None:
    assert FUENTE_SHEET.is_file()
    assert not (PERSONAJE_DIR / FUENTE_SHEET.name).exists()

    partes_dir = PERSONAJE_DIR / "partes"
    assert sorted(path.name for path in partes_dir.glob("*.png")) == list(EXPECTED_PARTS)

    assert validate_pack(PERSONAJE_DIR) == []
    assert validate_main(["validate", str(PERSONAJE_DIR)]) == 0

    pack = RigPack.load(PERSONAJE_DIR / "rig_personaje.json")
    assert len(pack.partes) == 15
    assert len(pack.jerarquia_huesos) == 15

    bones = {bone.id: bone for bone in pack.jerarquia_huesos}
    assert bones["torso"].padre is None
    assert bones["torso"].parte == "02_torso_bata.png"

    for far_id in (
        "brazo_sup_lejano",
        "antebrazo_lejano",
        "mano_lejana",
        "muslo_lejano",
        "pierna_lejano",
        "zapato_lejano",
    ):
        assert bones[far_id].z_order < bones["torso"].z_order

    for near_arm_id in ("brazo_sup_cercano", "antebrazo_cercano", "mano_cercana"):
        assert bones[near_arm_id].z_order > bones["torso"].z_order

    assert set(EXPECTED_POSES).issubset(pack.poses_referencia_grados.keys())


def test_m2_keying_fidelity_and_orientation(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        source = pygame.image.load(FUENTE_SHEET).convert_alpha()
        keyed = BackdropKeyer().key(source).base

        src_bytes = pygame.image.tobytes(source, "RGBA")
        key_bytes = pygame.image.tobytes(keyed, "RGBA")
        opaque_count = 0
        diff_total = 0
        visible_count = 0
        halo_count = 0
        for idx in range(0, len(src_bytes), 4):
            ka = key_bytes[idx + 3]
            if ka == 0:
                assert key_bytes[idx] == 0
                assert key_bytes[idx + 1] == 0
                assert key_bytes[idx + 2] == 0
                continue
            visible_count += 1
            r, g, b = key_bytes[idx], key_bytes[idx + 1], key_bytes[idx + 2]
            if ka == 255:
                opaque_count += 1
                diff_total += (
                    abs(src_bytes[idx] - r)
                    + abs(src_bytes[idx + 1] - g)
                    + abs(src_bytes[idx + 2] - b)
                )
            elif r > 220 and g > 220 and b > 220:
                halo_count += 1

        assert opaque_count > 0
        mean_diff = diff_total / (opaque_count * 3)
        assert mean_diff <= 2.0
        assert (halo_count / visible_count) < 0.01

        pack = RigPack.load(PERSONAJE_DIR / "rig_personaje.json")
        for filename in EXPECTED_PARTS:
            surf = pygame.image.load(PERSONAJE_DIR / "partes" / filename).convert_alpha()
            w, h = surf.get_size()
            bounds = surf.get_bounding_rect(min_alpha=1)
            assert bounds.left >= 0 and bounds.top >= 0
            assert bounds.right <= w and bounds.bottom <= h
            part = pack.partes[filename]
            assert (w, h) == (part.ancho_px, part.alto_px)
            px, _py = part.pivote_px or (0, 0)
            if "zapato" in filename or "mano" in filename:
                assert bounds.right - px > px - bounds.left
    finally:
        pygame.quit()


def test_m3_skeleton_joint_attachment_and_poses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        pack = RigPack.load(PERSONAJE_DIR / "rig_personaje.json")
        rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Personaje/partes/")
        skeleton = Skeleton.load(rig, AssetManager(Config.ASSETS_DIR), 520.0)
        lib = PoseLibrary(pack)

        for pose_name in EXPECTED_POSES:
            pose = lib.pose(pose_name, grounded=0.0)
            placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
            for placement in placements.values():
                if placement.bone.parent is None:
                    continue
                parent = placements[placement.bone.parent.spec.name]
                expected_pivot = parent.pivot + Skeleton._rotate(
                    placement.bone.anchor - parent.bone.pivot,
                    parent.angle,
                )
                error = (placement.pivot - expected_pivot).length()
                assert error <= 2.0

        idle = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("idle", grounded=1.0))}
        run_a = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("correr_a", grounded=1.0))}
        run_b = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("correr_b", grounded=1.0))}
        combo_1 = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("combo_1", grounded=1.0))}
        assert run_a["zapato_cercano"].pivot.x > run_a["zapato_lejano"].pivot.x
        assert run_b["zapato_lejano"].pivot.x > run_b["zapato_cercano"].pivot.x
        assert combo_1["mano_cercana"].pivot.x > idle["mano_cercana"].pivot.x
        assert idle["mano_cercana"].pivot.x > idle["torso"].pivot.x
        assert isinstance(idle["torso"].center, Vector2)
    finally:
        pygame.quit()
