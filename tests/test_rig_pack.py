from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from distortium.animation.bone import BoneSpec
from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigBoneEntry, RigOverlay, RigPack, RigPartSpec
from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config

COFRE_JSON = Config.ASSETS_DIR / "sprites/cofre/rig_cofre.json"
RANA_JSON = Config.ASSETS_DIR / "sprites/rana/rig_rana.json"


def _minimal() -> dict:
    return {
        "personaje": "Test Rig",
        "partes": {
            "root.png": {"ancho_px": 100, "alto_px": 200, "pivote_norm": [0.5, 0.5]},
            "child.png": {"ancho_px": 80, "alto_px": 40, "pivote_norm": [0.25, 0.5]},
        },
        "jerarquia_huesos": [
            {"id": "root", "parte": "root.png", "padre": None, "z_order": 2, "anclaje_padre_norm": None},
            {"id": "child", "parte": "child.png", "padre": "root", "z_order": 5, "anclaje_padre_norm": [0.5, 0.25]},
        ],
        "poses_referencia_grados": {"idle": {"root": 0, "child": 15}, "attack": {"root": -10, "child": 45}},
    }


def _load(tmp_path : Path, data : dict) -> RigPack:
    path = tmp_path / "rig_test.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return RigPack.load(path)


@pytest.fixture
def display(monkeypatch : pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


# ---------------------------------------------------------------------- carga y validación

def test_load_cofre_pack() -> None:
    pack = RigPack.load(COFRE_JSON)
    assert pack.character == "Jefe 2 - El Cofre (买椟还珠)"
    assert pack.orientation == "derecha (+X)"
    assert pack.notes
    assert pack.floor and pack.floor.startswith("Piso 2")
    assert len(pack.parts) == 17
    assert len(pack.bones) == 19
    assert isinstance(pack.parts["02_caja_cofre.png"], RigPartSpec)
    assert isinstance(pack.bones[0], RigBoneEntry)
    assert pack.bone("box_root").parent is None
    assert pack.bone("front_thigh_far").tint == (150, 145, 130)
    assert "mordida_golpe" in pack.poses


def test_load_rana_pack() -> None:
    pack = RigPack.load(str(RANA_JSON))
    assert len(pack.parts) == 10
    assert len(pack.bones) == 15
    assert pack.bone("cuerpo").parent is None
    assert pack.bone("muslo_far").tint == (170, 170, 185)
    assert "lengua_golpe" in pack.poses


@pytest.mark.parametrize("path", [COFRE_JSON, RANA_JSON])
def test_to_dict_is_inverse_of_from_dict(path : Path) -> None:
    original = json.loads(path.read_text(encoding="utf-8"))
    pack = RigPack.from_dict(original)
    assert pack.to_dict() == original
    assert RigPack.from_dict(pack.to_dict()) == pack


def test_part_pivot_in_pixels() -> None:
    part = RigPartSpec(width=100, height=40, pivot_norm=(0.25, 0.5))
    assert part.pivot == (25.0, 20.0)
    assert part.point((1.0, 0.0)) == (100.0, 0.0)


@pytest.mark.parametrize("change", [
    lambda d: d["jerarquia_huesos"][1].update(parte="missing.png"),                     # pieza inexistente
    lambda d: d["jerarquia_huesos"][0].update(padre="child"),                           # sin raíz
    lambda d: d["jerarquia_huesos"][1].update(padre=None),                              # dos raíces
    lambda d: d["jerarquia_huesos"][1].update(padre="unknown"),                         # padre inexistente
    lambda d: d["jerarquia_huesos"].append(dict(d["jerarquia_huesos"][1])),             # id repetido
    lambda d: d.pop("partes"),                                                          # falta una clave
])
def test_invalid_packs_are_rejected(tmp_path : Path, change) -> None:
    data = _minimal()
    change(data)
    with pytest.raises(ValueError):
        _load(tmp_path, data)


def test_cycle_is_rejected(tmp_path : Path) -> None:
    data = _minimal()
    data["jerarquia_huesos"].append(
        {"id": "grandchild", "parte": "child.png", "padre": "child", "z_order": 6, "anclaje_padre_norm": [0.5, 0.5]})
    data["jerarquia_huesos"][1]["padre"] = "grandchild"
    with pytest.raises(ValueError):
        _load(tmp_path, data)


def test_bone_lookup_raises_on_unknown(tmp_path : Path) -> None:
    with pytest.raises(KeyError):
        _load(tmp_path, _minimal()).bone("nope")


# ---------------------------------------------------------------------- adaptador

def test_adapter_converts_coordinates_and_tint() -> None:
    adapter = RigPackAdapter.load("sprites/cofre")
    bones = {bone.name: bone for bone in adapter.spec().bones}
    pack = adapter.pack

    root = bones["box_root"]
    box = pack.parts["02_caja_cofre.png"]
    assert root.parent is None
    assert root.image == "sprites/cofre/partes/02_caja_cofre.png"
    assert root.pivot == pytest.approx((box.pivot_norm[0] * box.width, box.pivot_norm[1] * box.height))
    assert root.anchor == (0.0, 0.0)
    assert root.tint is None

    lid = bones["lid"]
    entry = pack.bone("lid")
    parent_part = pack.parts[pack.bone(entry.parent).part]
    assert lid.parent == entry.parent
    assert lid.anchor == pytest.approx((entry.anchor_norm[0] * parent_part.width, entry.anchor_norm[1] * parent_part.height))
    assert lid.z == entry.z
    assert bones["front_thigh_far"].tint == (150, 145, 130)


def test_adapter_image_paths(tmp_path : Path) -> None:
    pack = _load(tmp_path, _minimal())
    assert RigPackAdapter(pack, "sprites/x/").image("a.png") == "sprites/x/partes/a.png"
    assert RigPackAdapter(pack).image("a.png") == "partes/a.png"


def test_adapter_applies_overlay_and_extra_bones() -> None:
    adapter = RigPackAdapter.load("sprites/cofre")
    extra = BoneSpec("aura", "sprites/aura.png", (10.0, 20.0), parent="box_root", anchor=(100.0, 120.0), measured=False)
    overlay = RigOverlay(
        contacts={"front_paw_near": ((28.0, 78.0), (92.0, 78.0))},
        scale={"lid": 0.85},
        rest_angle={"lid": 5.0},
        inherit_rotation={"front_thigh_near": False},
        measured={"crown_f2": False},
        z_overrides={"lid": 20},
        tint_overrides={"front_thigh_far": None, "rear_thigh_near": (120, 125, 130)},
        extra_bones=(extra,),
        global_scale=1.2,
    )
    spec = adapter.spec(overlay)
    bones = {bone.name: bone for bone in spec.bones}
    assert bones["front_paw_near"].contacts == ((28.0, 78.0), (92.0, 78.0))
    assert bones["lid"].scale == pytest.approx(1.2 * 0.85)
    assert bones["box_root"].scale == pytest.approx(1.2)
    assert bones["lid"].rest_angle == 5.0
    assert bones["front_thigh_near"].inherit_rotation is False
    assert bones["box_root"].inherit_rotation is True
    assert bones["crown_f2"].measured is False
    assert bones["lid"].z == 20
    assert bones["front_thigh_far"].tint is None
    assert bones["rear_thigh_near"].tint == (120, 125, 130)
    assert spec.bones[-1] == extra


def test_adapter_reads_each_pack_once() -> None:
    RigPackAdapter.clear_cache()
    first = RigPackAdapter.load("sprites/rana")
    second = RigPackAdapter.load("sprites/rana")
    assert first.pack is second.pack
    RigPackAdapter.clear_cache()
    assert RigPackAdapter.load("sprites/rana").pack is not first.pack


def test_adapter_requires_a_single_rig_json(tmp_path : Path) -> None:
    with pytest.raises(FileNotFoundError):
        RigPackAdapter.load("", tmp_path)


# ---------------------------------------------------------------------- poses

def test_pose_library_sign_and_pose(tmp_path : Path) -> None:
    pack = _load(tmp_path, _minimal())
    default = RigPackAdapter(pack).poses()
    assert default.poses["attack"].angles == {"root": -10.0, "child": 45.0}
    assert default.names == ["idle", "attack"]

    flipped = PoseLibrary(pack, angle_sign=-1.0)
    assert flipped.poses["idle"].angles == {"root": 0.0, "child": -15.0}
    custom = flipped.pose("attack", grounded=0.25, offset=(12.0, -4.0))
    assert custom == Pose({"root": 10.0, "child": -45.0}, (12.0, -4.0), 0.25)
    assert flipped.poses["attack"].grounded == 1.0         # la de la biblioteca no cambia
    with pytest.raises(KeyError):
        flipped.pose("nonexistent")


def test_locate_follows_pack_anchors(tmp_path : Path, display : None) -> None:
    '''El pivote de un hijo cae en el ancla del padre medida con ``Skeleton.locate`` (lo que en la rama
    era ``Skeleton.punto``), y un punto de contacto queda sobre el suelo.'''
    for name, size in (("root.png", (40, 40)), ("child.png", (20, 20))):
        surface = pygame.Surface(size, pygame.SRCALPHA)
        surface.fill((255, 255, 255, 255))
        (tmp_path / "partes").mkdir(exist_ok=True)
        pygame.image.save(surface, tmp_path / "partes" / name)
    data = _minimal()
    data["partes"] = {
        "root.png": {"ancho_px": 40, "alto_px": 40, "pivote_norm": [0.5, 0.5]},
        "child.png": {"ancho_px": 20, "alto_px": 20, "pivote_norm": [0.25, 0.5]},
    }
    data["jerarquia_huesos"][1]["anclaje_padre_norm"] = [0.75, 0.5]
    spec = RigPackAdapter(_load(tmp_path, data)).spec(RigOverlay(contacts={"root": ((20.0, 40.0),)}))
    skeleton = Skeleton.load(spec, AssetManager(tmp_path), 40.0)

    pose = Pose(grounded=1.0)
    placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
    anchor = skeleton.locate(pose, "root", spec.bones[1].anchor)
    assert anchor is not None
    assert (anchor[0] - placements["child"].pivot).length() == pytest.approx(0.0, abs=1e-4)
    contact = skeleton.locate(pose, "root", (20.0, 40.0))
    assert contact is not None and contact[0].y == pytest.approx(0.0, abs=1e-4)
    assert skeleton.locate(pose, "missing", (0.0, 0.0)) is None
