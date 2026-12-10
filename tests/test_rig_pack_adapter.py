'''El ``RigSpec`` que sale de los packs del cofre y la rana arma un esqueleto y se dibuja como cualquier
otro jefe (``SkeletonVisual`` dentro de una ``RiggedCreature``).'''

from __future__ import annotations

from collections.abc import Iterator

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.rig_pack import RigOverlay
from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import RiggedCreature
from distortium.entities.health import Health
from distortium.physics.body import Body
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.rig_pack.reference_sheets import SurfaceRenderer

PACKS = {
    # carpeta: (overlay con los apoyos que usaban los jefes en la rama, alto en pantalla)
    "sprites/cofre": (RigOverlay(
        contacts={bone: ((28.0, 78.0), (92.0, 78.0)) for bone in ("front_paw_near", "front_paw_far")}
        | {bone: ((28.0, 78.0), (94.0, 78.0)) for bone in ("rear_paw_near", "rear_paw_far")},
        measured={"crown_f2": False},
    ), 240.0),
    "sprites/rana": (RigOverlay(
        contacts={bone: ((200.0, 303.0), (450.0, 437.0), (660.0, 349.0)) for bone in ("pie_near", "pie_far")},
    ), 200.0),
}


@pytest.fixture
def display(monkeypatch : pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


def _skeleton(folder : str) -> tuple[RigPackAdapter, Skeleton, float]:
    overlay, height = PACKS[folder]
    adapter = RigPackAdapter.load(folder)
    return adapter, Skeleton.load(adapter.spec(overlay), AssetManager(Config.ASSETS_DIR), height), height


@pytest.mark.parametrize("folder", PACKS)
def test_pack_skeleton_has_requested_height(folder : str, display : None) -> None:
    adapter, skeleton, height = _skeleton(folder)
    assert skeleton.height == pytest.approx(height, abs=4.0)
    assert len(skeleton.bones) == len(adapter.pack.bones)


@pytest.mark.parametrize("folder", PACKS)
def test_joints_stay_attached_in_every_reference_pose(folder : str, display : None) -> None:
    adapter, skeleton, _ = _skeleton(folder)
    poses = adapter.poses()
    for name in poses.names:
        pose = poses.pose(name)
        placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
        for bone in skeleton.bones:
            if bone.parent is None:
                continue
            anchor = skeleton.locate(pose, bone.parent.spec.name, bone.spec.anchor)
            assert anchor is not None
            assert (placements[bone.spec.name].pivot - anchor[0]).length() <= 2.0, (name, bone.spec.name)


def test_cofre_lid_opens_and_bites() -> None:
    poses = RigPackAdapter.load("sprites/cofre").poses()
    lid = poses.poses["idle"].angle("lid")
    assert poses.poses["boca_abierta"].angle("lid") > lid
    assert poses.poses["mordida_golpe"].angle("lid") < lid


@pytest.mark.parametrize("folder", PACKS)
def test_rigged_creature_draws_pack_in_every_pose(folder : str, display : None) -> None:
    adapter, skeleton, height = _skeleton(folder)
    poses = adapter.poses()
    clips = {name: AnimationClip(name, [Keyframe(0.0, poses.pose(name))], 0.5) for name in poses.names}
    creature = RiggedCreature(Vector2(100, 100), skeleton, clips, poses.names[0], Body(size=Vector2(120, 80)),
                              health=Health(10))
    canvas = Surface((800, 600), pygame.SRCALPHA)
    renderer = SurfaceRenderer(canvas)
    for facing in (1, -1):
        creature.facing = facing
        for name in poses.names:
            renderer.begin_frame((0, 0, 0, 0))
            creature.play(name)
            creature.skeleton_visual.update(1 / 60, creature)
            creature.draw(renderer, Vector2(-200, -300))
            assert canvas.get_bounding_rect(min_alpha=1).height > height * 0.5, (folder, name, facing)


def test_part_point_reaches_cofre_pearl(display : None) -> None:
    '''Los jefes ubican sus puntos (la perla, la boca de la rana) con ``RiggedCreature.part_point``.'''
    adapter, skeleton, _ = _skeleton("sprites/cofre")
    poses = adapter.poses()
    creature = RiggedCreature(Vector2(0, 0), skeleton, {"idle": AnimationClip("idle", [Keyframe(0.0, poses.pose("idle"))], 1.0)},
                              "idle", Body(size=Vector2(120, 80)))
    creature.skeleton_visual.update(1 / 60, creature)
    pearl = creature.part_point("pearl_weakpoint", (36.0, 36.0))
    assert pearl != Vector2(creature.center)        # la encontró (si no, devuelve el centro)
    assert creature.rect.left - 200 < pearl.x < creature.rect.right + 200
