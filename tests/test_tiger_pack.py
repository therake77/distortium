from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import patch

import pygame
import pytest
from pygame import Surface, Vector2

from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.bosses.tiger.pillar import Pillar, PillarSprite
from distortium.bosses.tiger.tiger import Tiger
from distortium.bosses.tiger.tiger_clips import TigerClips
from distortium.bosses.tiger.tiger_fight import TigerFight
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_states import (
    ChargeWindup,
    Lying,
    LyingSwipe,
    PounceWindup,
    Stalk,
    Swipe,
)
from distortium.bosses.tiger.tiger_tuning import TigerTuning
from distortium.bosses.tiger.whisperer import Whisperer, WhisperWave
from distortium.bosses.tiger.whisperer_clips import WhispererClips
from distortium.bosses.tiger.whisperer_rig import WhispererRig
from distortium.entities.base import Entity
from distortium.entities.combat import Team
from distortium.entities.perfect_chord import PerfectChord
from distortium.input.input_state import InputState
from distortium.levels.level_registry import LevelRegistry
from distortium.physics.body import Body
from distortium.render.blend_mode import BlendMode
from distortium.render.pygame_renderer import PygameRenderer
from distortium.render.renderer import Color
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.rig_pack.reference_sheets import OffscreenSurfaceRenderer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground


@pytest.fixture
def dummy_pygame(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        yield
    finally:
        pygame.quit()


class _RecordingRenderer(PygameRenderer):
    calls: list[tuple[Surface, Vector2, float, float, BlendMode, Color | None]]

    def __init__(self, width: int = 800, height: int = 600) -> None:
        super().__init__(width, height, "recording")
        self.calls = []

    def draw(
            self,
            image: Surface,
            position: Vector2,
            *,
            angle: float = 0.0,
            scale: float = 1.0,
            flip_x: bool = False,
            flip_y: bool = False,
            alpha: int = 255,
            blend: BlendMode = BlendMode.NORMAL,
            tint: Color | None = None,
        ) -> None:
        self.calls.append((image, Vector2(position), angle, scale, blend, tint))
        super().draw(
            image,
            position,
            angle=angle,
            scale=scale,
            flip_x=flip_x,
            flip_y=flip_y,
            alpha=alpha,
            blend=blend,
            tint=tint,
        )


def _dummy_world(vfx: VfxLibrary) -> World:
    return World(Background([]), Ground([]), vfx=vfx)


def test_tiger_rig_19_bones_contacts_and_eye_punto(dummy_pygame: None) -> None:
    spec = TigerRig.spec()
    expected_bones = {
        "hip",
        "chest",
        "neck",
        "head",
        "jaw",
        "tail_base",
        "tail_tip",
        "front_thigh_far",
        "front_shin_far",
        "front_paw_far",
        "front_thigh_near",
        "front_shin_near",
        "front_paw_near",
        "hind_thigh_far",
        "hind_shin_far",
        "hind_paw_far",
        "hind_thigh_near",
        "hind_shin_near",
        "hind_paw_near",
    }
    assert len(spec.bones) == 19
    assert {bone.name for bone in spec.bones} == expected_bones
    by_name = {bone.name: bone for bone in spec.bones}
    for paw_name in ("front_paw_near", "front_paw_far", "hind_paw_near", "hind_paw_far"):
        assert len(by_name[paw_name].contacts) > 0
    assert len(by_name["hip"].contacts) > 0 or len(by_name["chest"].contacts) > 0

    assets = AssetManager(Config.ASSETS_DIR)
    skeleton = Skeleton.load(spec, assets, TigerTuning.HEIGHT)
    assert len(skeleton.bones) == 19

    ex, ey = TigerRig.EYE_LOCAL
    assert 300 <= ex <= 370
    assert 130 <= ey <= 190
    idle_eye = skeleton.punto(Pose(grounded=1.0), TigerRig.HEAD, TigerRig.EYE_LOCAL)
    nod_eye = skeleton.punto(Pose({TigerRig.HEAD: -20.0}, grounded=1.0), TigerRig.HEAD, TigerRig.EYE_LOCAL)
    assert nod_eye.y > idle_eye.y


def _tiger_skeleton() -> Skeleton:
    return Skeleton.load(TigerRig.spec(), AssetManager(Config.ASSETS_DIR), TigerTuning.HEIGHT)


def test_tiger_idle_silhouette_proportion(dummy_pygame: None) -> None:
    skeleton = _tiger_skeleton()
    pose = TigerClips.idle().keyframes[0].pose
    canvas = Surface((900, 500), pygame.SRCALPHA)
    renderer = OffscreenSurfaceRenderer(canvas)
    skeleton.draw(renderer, Vector2(450.0, 450.0), pose)
    box = canvas.get_bounding_rect(min_alpha=40)
    assert 1.35 <= box.width / box.height <= 1.70


def test_tiger_no_piece_larger_than_chest(dummy_pygame: None) -> None:
    bones = {bone.spec.name: bone for bone in _tiger_skeleton().bones}
    chest = bones[TigerRig.CHEST].size
    chest_area = chest.x * chest.y
    for name, bone in bones.items():
        assert bone.size.x * bone.size.y <= chest_area, name


def test_tiger_paw_drawn_over_its_shin(dummy_pygame: None) -> None:
    skeleton = _tiger_skeleton()
    order = [skeleton.bones[index].spec.name for index in skeleton.draw_order]
    for shin, paw in (
        (TigerRig.FRONT_SHIN_NEAR, TigerRig.FRONT_PAW_NEAR),
        (TigerRig.FRONT_SHIN_FAR, TigerRig.FRONT_PAW_FAR),
        (TigerRig.HIND_SHIN_NEAR, TigerRig.HIND_PAW_NEAR),
        (TigerRig.HIND_SHIN_FAR, TigerRig.HIND_PAW_FAR),
    ):
        assert order.index(paw) > order.index(shin)


@pytest.mark.parametrize("pose_name", sorted(PoseLibrary(TigerRig.pack()).poses))
def test_tiger_paws_reach_the_floor_in_reference_poses(dummy_pygame: None, pose_name: str) -> None:
    skeleton = _tiger_skeleton()
    pose = TigerClips._from_ref(pose_name)
    paws = {TigerRig.FRONT_PAW_NEAR, TigerRig.FRONT_PAW_FAR, TigerRig.HIND_PAW_NEAR, TigerRig.HIND_PAW_FAR}
    gaps = {
        placement.bone.spec.name: -max(point.y for point in Skeleton._points(placement, placement.bone.contacts))
        for placement in skeleton.solve(pose)
        if placement.bone.spec.name in paws
    }
    assert min(gaps.values()) <= 2.0
    if pose_name == "idle":
        assert max(gaps.values()) <= 2.0


def test_tiger_clips_use_19_bone_ids_and_cover_states() -> None:
    clips = TigerClips.all()
    required = {
        TigerClips.IDLE,
        TigerClips.WALK,
        TigerClips.SWIPE,
        TigerClips.CHARGE_WINDUP,
        TigerClips.CHARGE,
        TigerClips.POUNCE_WINDUP,
        TigerClips.POUNCE_AIR,
        TigerClips.LAND,
        TigerClips.STUNNED,
        TigerClips.COLLAPSE,
        TigerClips.ROAR,
        TigerClips.LYING,
        TigerClips.LYING_SWIPE,
        TigerClips.RISE,
        TigerClips.DISSOLVE,
    }
    assert required.issubset(clips.keys())
    valid_bones = {bone.name for bone in TigerRig.spec().bones}
    for clip in clips.values():
        assert len(clip.keyframes) >= 2
        for kf in clip.keyframes:
            assert set(kf.pose.angles.keys()).issubset(valid_bones)


def test_tiger_hurtbox_tight_and_eye_glint_windups(dummy_pygame: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    vfx = VfxLibrary(assets)
    world = _dummy_world(vfx)
    skeleton = Skeleton.load(TigerRig.spec(), assets, TigerTuning.HEIGHT)
    target = Entity(Vector2(1100.0, 500.0), body=Body(size=Vector2(30, 58)), team=Team.PLAYER)
    arena = ArenaBounds(0.0, 1536.0, 640.0)
    tiger = Tiger(Vector2(700.0, 640.0 - TigerTuning.BODY_SIZE[1]), skeleton, target, arena)
    tiger.update(0.01, world)

    assert tiger.facing == 1
    assert TigerTuning.BODY_SIZE[0] <= 150
    assert tiger.hurtbox == tiger.rect
    assert tiger.eye_anchor.x > tiger.rect.right

    target.position.x = 200.0
    tiger.update(0.01, world)
    assert tiger.facing == -1
    assert tiger.eye_anchor.x < tiger.rect.left

    renderer = _RecordingRenderer()
    try:
        for state, expected_color in (
            (Swipe(), TigerTuning.GLINT_GOLD),
            (ChargeWindup(), TigerTuning.GLINT_RED),
            (PounceWindup(), TigerTuning.GLINT_RED),
        ):
            tiger.machine.change(state)
            tiger.update(0.05, world)
            renderer.calls.clear()
            renderer.begin_frame((0, 0, 0))
            tiger.draw(renderer, Vector2(0, 0))
            renderer.end_frame()
            glint_draws = [c for c in renderer.calls if c[4] is BlendMode.ADD and c[5] == expected_color]
            assert len(glint_draws) >= 1

        tiger.machine.change(Lying())
        tiger.update(0.05, world)
        tiger.machine.change(LyingSwipe())
        tiger.update(0.05, world)
        renderer.calls.clear()
        renderer.begin_frame((0, 0, 0))
        tiger.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        lying_glints = [c for c in renderer.calls if c[4] is BlendMode.ADD and c[5] == TigerTuning.GLINT_GOLD]
        assert len(lying_glints) >= 1

        tiger.machine.change(Stalk())
        tiger.update(0.05, world)
        renderer.calls.clear()
        renderer.begin_frame((0, 0, 0))
        tiger.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        stalk_glints = [c for c in renderer.calls if c[4] is BlendMode.ADD]
        assert stalk_glints == []
    finally:
        renderer.close()


def test_whisperer_hand_not_wider_than_forearm(dummy_pygame: None) -> None:
    skeleton = Skeleton.load(WhispererRig.spec(), AssetManager(Config.ASSETS_DIR), TigerTuning.FIGURE_REST_HEIGHT)
    bones = {bone.spec.name: bone for bone in skeleton.bones}
    for hand, forearm in (
        (WhispererRig.HAND_NEAR, WhispererRig.ARM_LOWER_NEAR),
        (WhispererRig.HAND_FAR, WhispererRig.ARM_LOWER_FAR),
    ):
        assert bones[hand].bounds.width <= bones[forearm].bounds.width


def test_whisperer_rig_and_clips_new_pack(dummy_pygame: None) -> None:
    spec = WhispererRig.spec()
    expected_bones = {
        "pelvis",
        "chest",
        "neck",
        "head",
        "jaw",
        "arm_upper_far",
        "arm_lower_far",
        "hand_far",
        "leg_upper_far",
        "leg_lower_far",
        "foot_far",
        "leg_upper_near",
        "leg_lower_near",
        "foot_near",
        "arm_upper_near",
        "arm_lower_near",
        "hand_near",
    }
    assert len(spec.bones) == 17
    assert {bone.name for bone in spec.bones} == expected_bones
    by_name = {bone.name: bone for bone in spec.bones}
    assert len(by_name["foot_near"].contacts) > 0
    assert len(by_name["foot_far"].contacts) > 0
    assert by_name["leg_upper_near"].inherit_rotation is False
    assert by_name["leg_upper_far"].inherit_rotation is False

    assets = AssetManager(Config.ASSETS_DIR)
    skeleton = Skeleton.load(spec, assets, TigerTuning.FIGURE_REST_HEIGHT)
    assert len(skeleton.bones) == 17

    clips = WhispererClips.all()
    assert {WhispererClips.WHISPER, WhispererClips.HURT, WhispererClips.DIE}.issubset(clips.keys())
    for clip in clips.values():
        for kf in clip.keyframes:
            assert set(kf.pose.angles.keys()).issubset(expected_bones)

    sprite = PillarSprite(assets, 500)
    pillar = Pillar(sprite, 400.0, 640.0, (255, 255, 255))
    target = Entity(Vector2(600.0, 500.0), body=Body(size=Vector2(30, 58)), team=Team.PLAYER)
    whisperer = Whisperer(skeleton, pillar, target, facing=1, first_wave_delay=0.2)
    vfx = VfxLibrary(assets)
    world = _dummy_world(vfx)
    pillar.raise_up(0.5, delay=0.0)
    for _ in range(10):
        pillar.update(0.1, world)
        whisperer.update(0.1, world)
    assert whisperer.voice
    assert whisperer.rect.bottom == pytest.approx(pillar.top_y, abs=1.5)


def test_pillar_sprite_uses_chair_pack_and_preserves_collision(dummy_pygame: None) -> None:
    assert "13_silla_pilar.png" in PillarSprite.IMAGE
    assert (Config.ASSETS_DIR / PillarSprite.IMAGE).is_file()

    assets = AssetManager(Config.ASSETS_DIR)
    sprite = PillarSprite(assets, 500)
    assert sprite.image.get_height() == 500
    assert 70 <= sprite.image.get_width() <= 180
    assert len(PillarSprite.LEDGES) >= 6

    pillar = Pillar(sprite, 400.0, 640.0, (255, 255, 255))
    assert pillar.layer.collidable is False
    assert any("=" in row for row in pillar.layer.grid)
    assert pillar.top_y == pytest.approx(640.0, abs=120.0)

    pillar.raise_up(1.0, delay=0.0)
    vfx = VfxLibrary(assets)
    world = _dummy_world(vfx)
    for _ in range(15):
        pillar.update(0.1, world)
    assert pillar.is_up
    assert pillar.layer.collidable is True
    assert pillar.top_y < 640.0 - 300.0

    pillar.lower(1.0)
    assert pillar.layer.collidable is False


def test_whisper_wave_uses_onda_susurro_asset(dummy_pygame: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    vfx = VfxLibrary(assets)
    target = Entity(Vector2(600.0, 400.0), body=Body(size=Vector2(30, 58)), team=Team.PLAYER)

    orig_load = assets.load_image
    loaded_names: list[str] = []

    def spy_load(name: str) -> Surface:
        loaded_names.append(name)
        return orig_load(name)

    with patch.object(assets, "load_image", side_effect=spy_load):
        wave = WhisperWave(vfx, Vector2(200.0, 400.0), target)

    assert any("15_onda_susurro.png" in name for name in loaded_names)

    renderer = _RecordingRenderer()
    try:
        renderer.begin_frame((0, 0, 0))
        wave.draw(renderer, Vector2(0, 0))
        renderer.end_frame()
        assert len(renderer.calls) == 1
        drawn_surf = renderer.calls[0][0]
        assert drawn_surf.get_height() == round(TigerTuning.WAVE_RADIUS * 2)
    finally:
        renderer.close()


@pytest.mark.parametrize("level_name", ["jefe1", "piso1"])
def test_jefe1_and_piso1_smoke_and_fight_metadata(level_name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, f"smoke-{level_name}")
    try:
        assets = AssetManager(Config.ASSETS_DIR)
        input_state = InputState()
        level = LevelRegistry.create(level_name, assets, input_state)
        for _ in range(180):
            level.world.update(Config.FIXED_DT)
        renderer.begin_frame((0, 0, 0))
        level.world.draw(renderer, Vector2(0, 0))
        renderer.end_frame()

        if hasattr(level, "arena"):
            arena = level.arena
            if arena.fight is None:
                fight = arena.start_fight(level.world, level.player, instant=True)
            else:
                fight = arena.fight
            assert isinstance(fight, TigerFight)
            assert fight.boss_name == "El Tigre y los Tres que Susurran"
            assert fight.boss_proverb == "三人成虎"
            assert fight.regen_fraction == 0.0
    finally:
        renderer.close()
        pygame.quit()


def test_tiger_tuning_after_fast_combat() -> None:
    assert TigerTuning.MAX_HEALTH == 40
    assert TigerTuning.FIGURE_HEALTH == 2
    assert TigerTuning.REGEN_PER_VOICE == 0.25
    assert TigerTuning.STALK_TIME == (0.35, 0.7)
    for windup in (TigerTuning.SWIPE_WINDUP, TigerTuning.CHARGE_WINDUP, TigerTuning.POUNCE_WINDUP, TigerTuning.LYING_SWIPE_WINDUP):
        assert windup >= 0.42


def test_perfect_chord_hurts_whisperer_and_clears_whispers(dummy_pygame: None) -> None:
    assets = AssetManager(Config.ASSETS_DIR)
    skeleton = Skeleton.load(WhispererRig.spec(), assets, TigerTuning.FIGURE_REST_HEIGHT)
    pillar = Pillar(PillarSprite(assets, 500), 400.0, 640.0, (255, 255, 255))
    player = Entity(Vector2(380.0, 540.0), body=Body(size=Vector2(30, 58)), team=Team.PLAYER)
    whisperer = Whisperer(skeleton, pillar, player, facing=1, first_wave_delay=5.0)
    world = _dummy_world(VfxLibrary(assets))
    wave = WhisperWave(world.vfx, Vector2(400.0, 560.0), player)
    for entity in (player, pillar, whisperer, wave):
        world.add(entity)
    assert whisperer.health is not None
    pillar.raise_up(0.01)
    for _ in range(10):
        world.update(Config.FIXED_DT)
    assert pillar.is_up
    wave.position = Vector2(whisperer.center) + Vector2(60.0, 0.0)
    world.add(PerfectChord(world.vfx, Vector2(whisperer.center), player))
    world.update(Config.FIXED_DT)
    assert not wave.alive
    assert whisperer.health.current < TigerTuning.FIGURE_HEALTH
