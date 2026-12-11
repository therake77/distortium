from __future__ import annotations

import pygame
from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.bosses.boss_info import BossInfo
from distortium.entities.boss_key import BossKey
from distortium.levels.boss_encounter import BossEncounter, WaitingForKey
from distortium.levels.level_events import ArenaLocked, BossDefeated, CheckpointReached, KeyCollected, LevelCompleted, LevelEvents
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.config import Config
from distortium.vfx.particles.particle_tuning import ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from tests.conftest import RecordingSounds
from tests.support import DT, FakeWorld, make_player

INFO = BossInfo("El Tigre", "三人成虎", "Tres personas hacen un tigre")


class DummyFight:
    def __init__(self, cleared : bool = True) -> None:
        self.info = INFO
        self.cleared = cleared

    def update(self, dt : float, world : World) -> None:
        pass


def _real_world(assets) -> World:
    return World(Background([]), Ground([]), vfx=VfxLibrary(assets))


def test_encounter_spawns_key_after_clear_pause_and_blocks_completion(assets):
    _inp, player = make_player(assets)
    player.position = Vector2(100, 586)
    world = _real_world(assets)
    events = LevelEvents()
    seen = []
    events.subscribe(seen.append)

    encounter = BossEncounter(
        arena=Rect(0, 0, 1536, 736),
        entry_x=96.0,
        checkpoint=Vector2(220, 586),
        player=player,
        gates=[],
        start_fight=lambda w, p, instant: DummyFight(cleared=True),
        events=events,
    )
    encounter.require_key("llave_tigre")
    world.add_system(encounter)

    steps = int(BossEncounter.CLEAR_PAUSE / DT) + 5
    for _ in range(steps):
        world.update(DT)

    assert encounter.machine.is_in(WaitingForKey)
    keys = [e for e in world.entities if isinstance(e, BossKey)]
    assert len(keys) == 1
    assert keys[0].anchor == Vector2(768, 640)
    assert [type(ev) for ev in seen] == [ArenaLocked, CheckpointReached, BossDefeated]

    for _ in range(30):
        world.update(DT)
    assert [type(ev) for ev in seen] == [ArenaLocked, CheckpointReached, BossDefeated]


def test_touching_key_emits_key_collected_then_level_completed(assets):
    _inp, player = make_player(assets)
    player.position = Vector2(100, 586)
    world = _real_world(assets)
    events = LevelEvents()
    seen = []
    events.subscribe(seen.append)

    encounter = BossEncounter(
        arena=Rect(0, 0, 1536, 736),
        entry_x=96.0,
        checkpoint=Vector2(220, 586),
        player=player,
        gates=[],
        start_fight=lambda w, p, instant: DummyFight(cleared=True),
        events=events,
    )
    encounter.require_key("llave_cofre")
    world.add_system(encounter)

    for _ in range(int(BossEncounter.CLEAR_PAUSE / DT) + 5):
        world.update(DT)

    key = next(e for e in world.entities if isinstance(e, BossKey))
    player.position = Vector2(key.pickup_rect.centerx - player.rect.width / 2, key.pickup_rect.centery - player.rect.height / 2)
    world.update(DT)

    assert not key.alive
    assert [type(ev) for ev in seen] == [ArenaLocked, CheckpointReached, BossDefeated, KeyCollected]
    assert seen[-1].key_id == "llave_cofre"

    for _ in range(int(BossEncounter.KEY_COLLECT_PAUSE / DT) + 2):
        world.update(DT)

    assert [type(ev) for ev in seen] == [ArenaLocked, CheckpointReached, BossDefeated, KeyCollected, LevelCompleted]


def test_encounter_without_key_completes_immediately_after_clear_pause(assets):
    _inp, player = make_player(assets)
    player.position = Vector2(100, 586)
    world = _real_world(assets)
    events = LevelEvents()
    seen = []
    events.subscribe(seen.append)

    encounter = BossEncounter(
        arena=Rect(0, 0, 1536, 736),
        entry_x=96.0,
        checkpoint=Vector2(220, 586),
        player=player,
        gates=[],
        start_fight=lambda w, p, instant: DummyFight(cleared=True),
        events=events,
    )
    world.add_system(encounter)

    for _ in range(int(BossEncounter.CLEAR_PAUSE / DT) + 5):
        world.update(DT)

    assert not any(isinstance(e, BossKey) for e in world.entities)
    assert [type(ev) for ev in seen] == [ArenaLocked, CheckpointReached, BossDefeated, LevelCompleted]


def test_boss_key_feedback_fallback_and_pygame_render(assets, display):
    _inp, player = make_player(assets)
    sounds = RecordingSounds()
    collected = []
    key = BossKey("llave_inexistente", Vector2(300, 400), player, lambda: collected.append(True), sounds=sounds, assets=assets)
    world = FakeWorld()

    key.update(DT, world)
    assert sounds.played == [SoundCue.GOLDEN_CHIME]
    assert world.particles.bursts[0][0] == ParticleTuning.KEY_SPAWN
    assert key.sprite.get_size() == assets.load_image("sprites/llave/llave_tigre.png").get_size()

    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "test_key")
    try:
        renderer.begin_frame((10, 8, 14))
        key.draw(renderer, Vector2(0, 0))
        shot = renderer.screenshot()
        assert shot.get_at((300, 400 - int(BossKey.HOVER_HEIGHT)))[:3] != (10, 8, 14)
    finally:
        renderer.close()

    player.position = Vector2(key.pickup_rect.centerx - player.rect.width / 2, key.pickup_rect.centery - player.rect.height / 2)
    key.update(DT, world)
    assert collected == [True]
    assert not key.alive
    assert sounds.played[-1] == SoundCue.HARMONY_READY
    assert world.particles.bursts[-1][0] == ParticleTuning.KEY_PICKUP
    assert world.zoom > 0
