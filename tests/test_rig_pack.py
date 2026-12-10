from __future__ import annotations

import json
from pathlib import Path

import pygame
import pytest

from distortium.animation.bone import BoneSpec
from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import (
    RigBoneEntry,
    RigOverlay,
    RigPack,
    RigPackAdapter,
    RigPartSpec,
)
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config

TIGRE_JSON = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1_Tigre/rig_tigre.json"
SUSURRANTE_JSON = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1b_Susurrante/rig_susurrante.json"


def _minimal_pack_data() -> dict:
    return {
        "personaje": "Test Rig",
        "partes": {
            "root.png": {"ancho_px": 100, "alto_px": 200, "pivote_norm": [0.5, 0.5]},
            "child.png": {"ancho_px": 80, "alto_px": 40, "pivote_norm": [0.25, 0.5]},
        },
        "jerarquia_huesos": [
            {
                "id": "root",
                "parte": "root.png",
                "padre": None,
                "z_order": 2,
                "anclaje_padre_norm": None,
            },
            {
                "id": "child",
                "parte": "child.png",
                "padre": "root",
                "z_order": 5,
                "anclaje_padre_norm": [0.5, 0.25],
            },
        ],
        "poses_referencia_grados": {
            "idle": {"root": 0, "child": 15},
            "attack": {"root": -10, "child": 45},
        },
    }


def _load_from_dict(tmp_path: Path, data: dict) -> RigPack:
    path = tmp_path / "rig.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return RigPack.load(path)


def test_load_tigre_pack() -> None:
    pack = RigPack.load(TIGRE_JSON)
    assert pack.personaje == "Jefe 1 - El Tigre de Niebla (三人成虎)"
    assert pack.orientacion_base == "derecha (+X)"
    assert pack.notas_motor is not None and len(pack.notas_motor) > 0
    assert len(pack.partes) == 15
    assert len(pack.jerarquia_huesos) == 19
    assert isinstance(pack.partes["01_cabeza.png"], RigPartSpec)
    assert isinstance(pack.jerarquia_huesos[0], RigBoneEntry)
    by_id = {b.id: b for b in pack.jerarquia_huesos}
    assert by_id["hip"].padre is None
    assert by_id["hip"].tinte_profundidad is None
    assert by_id["front_thigh_far"].tinte_profundidad == (175, 175, 185)
    assert "idle" in pack.poses_referencia_grados
    assert "zarpazo_golpe" in pack.poses_referencia_grados


def test_load_susurrante_pack() -> None:
    pack = RigPack.load(str(SUSURRANTE_JSON))
    assert pack.personaje == "Jefe 1b - El Susurrante (三人成虎)"
    assert len(pack.partes) == 15
    assert len(pack.jerarquia_huesos) == 17
    by_id = {b.id: b for b in pack.jerarquia_huesos}
    assert by_id["pelvis"].padre is None
    assert by_id["arm_upper_far"].tinte_profundidad == (155, 155, 165)
    assert "agachado_idle" in pack.poses_referencia_grados


def test_validation_missing_part(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"][1]["parte"] = "missing.png"
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_validation_no_root(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"][0]["padre"] = "child"
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_validation_multiple_roots(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"][1]["padre"] = None
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_validation_missing_parent(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"][1]["padre"] = "unknown_bone"
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_validation_duplicate_bone_ids(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"].append(
        {
            "id": "child",
            "parte": "child.png",
            "padre": "root",
            "z_order": 6,
            "anclaje_padre_norm": [0.5, 0.5],
        }
    )
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_validation_cycle(tmp_path: Path) -> None:
    data = _minimal_pack_data()
    data["jerarquia_huesos"].append(
        {
            "id": "grandchild",
            "parte": "child.png",
            "padre": "child",
            "z_order": 6,
            "anclaje_padre_norm": [0.5, 0.5],
        }
    )
    data["jerarquia_huesos"][1]["padre"] = "grandchild"
    with pytest.raises(ValueError):
        _load_from_dict(tmp_path, data)


def test_adapter_coordinate_and_tint_conversions() -> None:
    pack = RigPack.load(TIGRE_JSON)
    rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe1_Tigre/")
    by_name = {bone.name: bone for bone in rig.bones}

    hip = by_name["hip"]
    assert hip.parent is None
    assert hip.image == "sprites/new/Distortium_Jefe1_Tigre/05_torso_cadera.png"
    assert hip.pivot == pytest.approx((0.55 * 679, 0.45 * 597))
    assert hip.anchor == (0.0, 0.0)
    assert hip.z == 5
    assert hip.tint is None

    chest = by_name["chest"]
    assert chest.parent == "hip"
    assert chest.pivot == pytest.approx((0.2 * 610, 0.52 * 718))
    assert chest.anchor == pytest.approx((0.82 * 679, 0.38 * 597))
    assert chest.tint is None

    thigh_far = by_name["front_thigh_far"]
    assert thigh_far.tint == (175, 175, 185)


def test_adapter_asset_prefix_without_trailing_slash() -> None:
    pack = RigPack.load(TIGRE_JSON)
    rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe1_Tigre")
    by_name = {bone.name: bone for bone in rig.bones}
    assert by_name["hip"].image == "sprites/new/Distortium_Jefe1_Tigre/05_torso_cadera.png"


def test_adapter_applies_overlay_and_extra_bones() -> None:
    pack = RigPack.load(TIGRE_JSON)
    extra = BoneSpec(
        "aura",
        "sprites/aura.png",
        (10.0, 20.0),
        parent="hip",
        anchor=(100.0, 120.0),
        scale=0.5,
        z=0,
        measured=False,
    )
    overlay = RigOverlay(
        contacts={"front_paw_near": ((100.0, 200.0), (300.0, 200.0))},
        scale={"head": 0.85},
        rest_angle={"jaw": 5.0},
        inherit_rotation={"front_thigh_near": False},
        measured={"tail_tip": False},
        z_overrides={"head": 20},
        tint_overrides={"front_thigh_far": None, "tail_base": (120, 125, 130)},
        extra_bones=(extra,),
        global_scale=1.2,
    )
    rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe1_Tigre/", overlay)
    by_name = {bone.name: bone for bone in rig.bones}

    assert by_name["front_paw_near"].contacts == ((100.0, 200.0), (300.0, 200.0))
    assert by_name["head"].scale == pytest.approx(1.2 * 0.85)
    assert by_name["chest"].scale == pytest.approx(1.2)
    assert by_name["jaw"].rest_angle == 5.0
    assert by_name["front_thigh_near"].inherit_rotation is False
    assert by_name["chest"].inherit_rotation is True
    assert by_name["tail_tip"].measured is False
    assert by_name["head"].z == 20
    assert by_name["front_thigh_far"].tint is None
    assert by_name["tail_base"].tint == (120, 125, 130)
    assert rig.bones[-1] == extra


def test_adapter_loads_real_skeleton(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        tigre_pack = RigPack.load(TIGRE_JSON)
        tigre_rig = RigPackAdapter.to_rig_spec(tigre_pack, "sprites/new/Distortium_Jefe1_Tigre/partes/")
        tigre_skeleton = Skeleton.load(tigre_rig, AssetManager(Config.ASSETS_DIR), 240.0)
        assert tigre_skeleton.height == pytest.approx(240.0, abs=4.0)
        assert len(tigre_skeleton.bones) == 19

        sus_pack = RigPack.load(SUSURRANTE_JSON)
        sus_rig = RigPackAdapter.to_rig_spec(sus_pack, "sprites/new/Distortium_Jefe1b_Susurrante/partes/")
        sus_skeleton = Skeleton.load(sus_rig, AssetManager(Config.ASSETS_DIR), 180.0)
        assert sus_skeleton.height == pytest.approx(180.0, abs=4.0)
        assert len(sus_skeleton.bones) == 17
    finally:
        pygame.quit()


def test_pose_library_angle_sign_and_pose(tmp_path: Path) -> None:
    pack = _load_from_dict(tmp_path, _minimal_pack_data())
    assert PoseLibrary.DEFAULT_SIGN == 1.0

    lib_default = PoseLibrary(pack)
    assert lib_default.poses["attack"].angles == {"root": -10.0, "child": 45.0}

    lib_flipped = PoseLibrary(pack, angle_sign=-1.0)
    assert lib_flipped.poses["idle"].angles == {"root": 0.0, "child": -15.0}
    assert lib_flipped.poses["attack"].angles == {"root": 10.0, "child": -45.0}

    custom = lib_flipped.pose("attack", grounded=0.25, offset=(12.0, -4.0))
    assert custom == Pose({"root": 10.0, "child": -45.0}, (12.0, -4.0), 0.25)
    assert lib_flipped.poses["attack"].grounded == 1.0
    assert lib_flipped.poses["attack"].offset == (0.0, 0.0)

    with pytest.raises(KeyError):
        lib_flipped.pose("nonexistent")


def test_skeleton_punto(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        root_surf = pygame.Surface((40, 40), pygame.SRCALPHA)
        root_surf.fill((255, 255, 255, 255))
        child_surf = pygame.Surface((20, 20), pygame.SRCALPHA)
        child_surf.fill((255, 255, 255, 255))
        pygame.image.save(root_surf, tmp_path / "root.png")
        pygame.image.save(child_surf, tmp_path / "child.png")

        data = {
            "personaje": "Mini",
            "partes": {
                "root.png": {"ancho_px": 40, "alto_px": 40, "pivote_norm": [0.5, 0.5]},
                "child.png": {"ancho_px": 20, "alto_px": 20, "pivote_norm": [0.25, 0.5]},
            },
            "jerarquia_huesos": [
                {
                    "id": "root",
                    "parte": "root.png",
                    "padre": None,
                    "z_order": 0,
                    "anclaje_padre_norm": None,
                },
                {
                    "id": "child",
                    "parte": "child.png",
                    "padre": "root",
                    "z_order": 1,
                    "anclaje_padre_norm": [0.75, 0.5],
                },
            ],
            "poses_referencia_grados": {},
        }
        pack = _load_from_dict(tmp_path, data)
        overlay = RigOverlay(contacts={"root": ((20.0, 40.0),)})
        rig = RigPackAdapter.to_rig_spec(pack, "", overlay)
        skeleton = Skeleton.load(rig, AssetManager(tmp_path), 40.0)

        rest_pose = Pose(grounded=1.0)
        placements = {p.bone.spec.name: p for p in skeleton.solve(rest_pose)}

        root_pivot_pt = skeleton.punto(rest_pose, "root", rig.bones[0].pivot)
        assert root_pivot_pt.x == pytest.approx(placements["root"].pivot.x)
        assert root_pivot_pt.y == pytest.approx(placements["root"].pivot.y)

        anchor_pt = skeleton.punto(rest_pose, "root", rig.bones[1].anchor)
        assert anchor_pt.x == pytest.approx(placements["child"].pivot.x)
        assert anchor_pt.y == pytest.approx(placements["child"].pivot.y)

        contact_pt = skeleton.punto(rest_pose, "root", (20.0, 40.0))
        assert contact_pt.y == pytest.approx(0.0, abs=1e-4)

        rot_pose = Pose({"root": 90.0}, grounded=0.0)
        origin_pt = skeleton.punto(rot_pose, "root", (20.0, 20.0))
        tip_pt = skeleton.punto(rot_pose, "root", (30.0, 20.0))
        delta = tip_pt - origin_pt
        assert delta.x == pytest.approx(0.0, abs=1e-4)
        assert delta.y == pytest.approx(-10.0, abs=1e-4)

        with pytest.raises(KeyError):
            skeleton.punto(rest_pose, "missing_bone", (0.0, 0.0))
    finally:
        pygame.quit()
