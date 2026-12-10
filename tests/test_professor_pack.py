from __future__ import annotations

from collections.abc import Iterator

import pygame
import pytest
from pygame import Vector2

from distortium.animation.clip import AnimationClip
from distortium.animation.pose import Pose
from distortium.animation.skeleton import Skeleton
from distortium.entities.movement_state import MovementState
from distortium.entities.player import Player
from distortium.entities.skeleton_visual import SkeletonVisual
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.levels.professor_clips import ProfessorClips
from distortium.levels.professor_rig import ProfessorRig
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground

BODY_BONES = (
    "torso",
    "cabeza",
    "faldon",
    "brazo_sup_cercano",
    "antebrazo_cercano",
    "mano_cercana",
    "muslo_cercano",
    "pierna_cercano",
    "zapato_cercano",
    "brazo_sup_lejano",
    "antebrazo_lejano",
    "mano_lejana",
    "muslo_lejano",
    "pierna_lejano",
    "zapato_lejano",
)


@pytest.fixture
def dummy_pygame(monkeypatch: pytest.MonkeyPatch) -> Iterator[AssetManager]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        yield AssetManager(Config.ASSETS_DIR)
    finally:
        pygame.quit()


def _empty_world(assets: AssetManager) -> World:
    return World(Background([]), Ground([]), vfx=VfxLibrary(assets))


def _step_player(player: Player, world: World, steps: int = 1, dt: float = Config.FIXED_DT) -> None:
    for _ in range(steps):
        player.update(dt, world)


def test_professor_rig_spec_and_skeleton(dummy_pygame: AssetManager) -> None:
    spec = ProfessorRig.spec()
    by_name = {bone.name: bone for bone in spec.bones}

    assert set(BODY_BONES).issubset(by_name)
    assert {"weapon_back", "weapon_hand", "weapon_glow"}.issubset(by_name)
    assert len(spec.bones) == 18

    assert by_name["muslo_cercano"].inherit_rotation is False
    assert by_name["muslo_lejano"].inherit_rotation is False

    for shoe_name in ("zapato_cercano", "zapato_lejano"):
        shoe = by_name[shoe_name]
        assert len(shoe.contacts) == 2
        surf = dummy_pygame.load_image(shoe.image)
        bounds = surf.get_bounding_rect(min_alpha=1)
        for cx, cy in shoe.contacts:
            assert bounds.left <= cx <= bounds.right
            assert bounds.bottom - 20 <= cy <= bounds.bottom

    back = by_name["weapon_back"]
    hand = by_name["weapon_hand"]
    glow = by_name["weapon_glow"]

    assert back.parent == "torso"
    assert back.image == "sprites/new/arma/partes/01_diapason.png"
    assert back.pivot == (1482.0, 214.0)
    assert back.z == -1
    assert back.rest_angle == 110.0
    assert back.measured is False
    assert 0.2 <= back.scale <= 0.45

    assert hand.parent == "mano_cercana"
    assert hand.image == "sprites/new/arma/partes/01_diapason.png"
    assert hand.pivot == (1482.0, 214.0)
    assert hand.anchor == (145.0, 75.0)
    assert hand.scale == pytest.approx(back.scale)
    assert hand.z == 12
    assert hand.rest_angle == 0.0
    assert hand.measured is False

    assert glow.parent == "weapon_hand"
    assert glow.image == "sprites/new/arma/partes/02_brillo_puntas.png"
    assert glow.pivot == (1482.0, 214.0)
    assert glow.anchor == (1482.0, 214.0)
    assert glow.scale == pytest.approx(hand.scale)
    assert glow.z == 13
    assert glow.rest_angle == 0.0
    assert glow.measured is False

    skeleton = Skeleton.load(spec, dummy_pygame, Player.BODY_HEIGHT * ProfessorAppearance.HEIGHT_RATIO)
    placements = {p.bone.spec.name: p for p in skeleton.solve(Pose())}
    assert placements["weapon_glow"].bone.size == placements["weapon_hand"].bone.size
    assert placements["weapon_glow"].center.x == pytest.approx(placements["weapon_hand"].center.x, abs=1e-4)
    assert placements["weapon_glow"].center.y == pytest.approx(placements["weapon_hand"].center.y, abs=1e-4)


def test_weapon_length_matches_design_size(dummy_pygame: AssetManager) -> None:
    skeleton = Skeleton.load(ProfessorRig.spec(), dummy_pygame, Player.BODY_HEIGHT * ProfessorAppearance.HEIGHT_RATIO)
    hand = next(bone for bone in skeleton.bones if bone.spec.name == "weapon_hand")
    assert 52 <= max(hand.size) <= 58


def test_professor_clips_cover_all_states_and_faldon_motion() -> None:
    clips = ProfessorClips.all()

    for state in MovementState:
        assert state in clips
        clip = clips[state]
        assert isinstance(clip, AnimationClip)
        for sample_time in (0.0, clip.duration * 0.5, clip.duration):
            pose = clip.sample(sample_time)
            assert isinstance(pose, Pose)

    for extra_name in ("combo_1", "combo_2", "combo_3", "combo_4", "carga_onda"):
        assert extra_name in clips
        assert isinstance(clips[extra_name], AnimationClip)

    run_faldon = [clips[MovementState.RUN].sample(t).angle(ProfessorRig.SKIRT) for t in (0.0, 0.14, 0.28, 0.42)]
    assert max(run_faldon) - min(run_faldon) >= 4.0

    parry_faldon = [clips[MovementState.PARRY].sample(t).angle(ProfessorRig.SKIRT) for t in (0.0, 0.05, 0.18, 0.58)]
    assert max(parry_faldon) - min(parry_faldon) >= 4.0


def test_player_weapon_visibility_idle_attack_parry_and_tuned(dummy_pygame: AssetManager) -> None:
    appearance = ProfessorAppearance.load(dummy_pygame, "skeleton")
    assert appearance.weapon_part == "weapon_back"
    assert appearance.weapon_hand_part == "weapon_hand"
    assert appearance.weapon_glow_part == "weapon_glow"

    input_state = InputState(source=lambda: [False] * 512, mouse_source=lambda: (False, False, False))
    world = _empty_world(dummy_pygame)
    player = Player(Vector2(100, 146), appearance, input_state)
    assert isinstance(player.visual, SkeletonVisual)

    assert "weapon_back" not in player.visual.hidden
    assert "weapon_hand" in player.visual.hidden
    assert "weapon_glow" in player.visual.hidden

    _step_player(player, world, steps=2)
    assert "weapon_back" not in player.visual.hidden
    assert "weapon_hand" in player.visual.hidden
    assert "weapon_glow" in player.visual.hidden

    input_state.pressed.add(Action.ATTACK)
    _step_player(player, world, steps=1)
    input_state.pressed.clear()
    assert player.weapon.busy
    assert "weapon_back" in player.visual.hidden
    assert "weapon_hand" not in player.visual.hidden
    assert "weapon_glow" in player.visual.hidden

    player.weapon.tuned = True
    _step_player(player, world, steps=1)
    assert player.weapon.busy
    assert "weapon_glow" not in player.visual.hidden

    _step_player(player, world, steps=80)
    assert not player.weapon.busy
    assert "weapon_back" not in player.visual.hidden
    assert "weapon_hand" in player.visual.hidden
    assert "weapon_glow" in player.visual.hidden

    player.weapon.tuned = False
    input_state.pressed.add(Action.PARRY)
    _step_player(player, world, steps=1)
    input_state.pressed.clear()
    assert player.parry.busy
    assert "weapon_back" in player.visual.hidden
    assert "weapon_hand" not in player.visual.hidden
    assert "weapon_glow" in player.visual.hidden


def test_professor_appearance_skeleton_and_pixel_art_render(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", 320, 240, "test_professor_pack")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        world = _empty_world(assets)

        for kind in ("skeleton", "pixel_art"):
            appearance = ProfessorAppearance.load(assets, kind)
            input_state = InputState(source=lambda: [False] * 512, mouse_source=lambda: (False, False, False))
            player = Player(Vector2(100, 146), appearance, input_state)
            if kind == "pixel_art":
                assert appearance.weapon_hand_part is None
                assert appearance.weapon_glow_part is None

            _step_player(player, world, steps=2)
            input_state.pressed.add(Action.ATTACK)
            _step_player(player, world, steps=2)
            input_state.pressed.clear()

            renderer.begin_frame((0, 0, 0))
            player.draw(renderer, Vector2(0, 0))
            renderer.end_frame()
    finally:
        renderer.close()
        pygame.quit()
