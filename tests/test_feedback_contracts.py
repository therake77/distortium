'''Los contratos de efectos-y-feedback: audio de los efectos nuevos, impactos, texturas y controles.'''
from __future__ import annotations

import dataclasses
from pathlib import Path

import pygame
import pytest
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.audio.sound_tuning import SoundTuning
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.entities.base import Entity
from distortium.entities.movement_event import MovementEvent
from distortium.entities.movement_state import MovementState
from distortium.entities.player import Player
from distortium.input.action import Action
from distortium.input.key_bindings import KeyBindings
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.impact import ImpactPreset
from distortium.vfx.impact_tuning import ImpactTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.base import Background
from distortium.world.base import World
from distortium.world.ground.ground import Ground

EFFECT_FILES = sorted(SoundTuning.EFFECTS, key=lambda cue: cue.value)
PRESETS = {name: value for name, value in vars(ImpactTuning).items() if isinstance(value, ImpactPreset)}


@pytest.mark.parametrize("cue", EFFECT_FILES, ids=lambda cue: cue.value)
def test_every_new_effect_resolves_to_an_ogg_on_disk(cue):
    path = SoundLibrary.path(cue)
    assert path == f"sound-effects/{cue.value}.ogg"
    assert (Config.ASSETS_DIR / path).is_file()


def test_all_effects_play_and_get_their_tuned_volume(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    for cue in EFFECT_FILES:
        assert library.play(cue), cue
    for cue, volume in SoundTuning.VOLUMES.items():
        assert library.sound(cue).get_volume() == pytest.approx(volume, abs=0.01)
    assert pygame.mixer.get_num_channels() == Config.SFX_CHANNELS


def test_variants_are_found_next_to_the_main_file(display, tmp_path : Path):
    folder = tmp_path / "sound-effects"
    folder.mkdir()
    source = Config.ASSETS_DIR / SoundLibrary.path(SoundCue.STEP_FOLEY)
    for name in ("paso", "paso_2", "paso_3"):
        (folder / f"{name}.ogg").write_bytes(source.read_bytes())
    library = SoundLibrary(AssetManager(tmp_path))
    assert library.paths(SoundCue.STEP_FOLEY) == ("sound-effects/paso.ogg", "sound-effects/paso_2.ogg", "sound-effects/paso_3.ogg")
    assert library.play(SoundCue.STEP_FOLEY)
    assert library.paths(SoundCue.SWING) == ("sound-effects/swing.ogg",)


def test_loop_returns_a_channel_that_can_be_stopped(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    channel = library.loop(SoundCue.GROUND_TREMOR)
    assert channel is not None and channel.get_busy()
    channel.stop()
    assert not channel.get_busy()


def test_silent_fallbacks(display, tmp_path : Path, monkeypatch):
    assert SoundLibrary(AssetManager(tmp_path)).loop(SoundCue.FORK_SPIN) is None
    assert not SoundLibrary(AssetManager(tmp_path)).play(SoundCue.TIGER_ROAR)
    monkeypatch.setattr(Config, "AUDIO_ENABLED", False)
    silent = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    assert silent.loop(SoundCue.FORK_SPIN) is None
    silent.preload()


def test_throw_is_a_default_control():
    bindings = KeyBindings.default()
    assert bindings.keys_for(Action.THROW) == (pygame.K_f,)


def test_new_contract_members_exist():
    assert {MovementEvent.STEPPED, MovementEvent.THROWN, MovementEvent.CAUGHT}
    assert MovementState.THROW in Player.FALLBACKS
    assert {TigerEvent.SWIPED, TigerEvent.CHARGED, TigerEvent.CRASHED, TigerEvent.LANDED, TigerEvent.PILLARS_RISING}
    assert {ChestEvent.GEM_RAIN_STARTED, ChestEvent.GEM_RAIN_ENDED, ChestEvent.BIT, ChestEvent.COINS_THROWN}
    assert {FrogEvent.TONGUE_LASHED, FrogEvent.SLAMMED, FrogEvent.TADPOLES_SPAWNED}


@pytest.fixture
def world(display) -> World:
    return World(Background([]), Ground([]), vfx=VfxLibrary(AssetManager(Config.ASSETS_DIR)))


def test_impact_applies_every_field_of_the_preset(world):
    produced = []
    preset = ImpactPreset(shake=0.4, quake=0.5, freeze=0.1, zoom_punch=0.08, burst=ImpactTuning.DUST_PUFF,
                          effect=lambda vfx, point, facing: produced.append((point, facing)) or None)
    world.impact(preset, Vector2(100, 50), -1)
    assert world.take_trauma() == pytest.approx(0.4)
    assert world.take_quake() == pytest.approx(0.5)
    assert world.take_zoom_punch() == pytest.approx(0.08)
    assert world.frozen == pytest.approx(0.1)
    assert world.particles.pool.alive > 0
    assert produced == [(Vector2(100, 50), -1)]


def test_camera_requests_accumulate_and_reset(world):
    world.zoom_punch(0.05)
    world.zoom_punch(-0.02)
    world.quake(0.2)
    world.quake(0.1)
    assert world.take_zoom_punch() == pytest.approx(0.03)
    assert world.take_quake() == pytest.approx(0.2)
    assert world.take_zoom_punch() == 0.0 and world.take_quake() == 0.0


def test_impact_adds_the_effect_entity(world):
    marker = Entity(Vector2(0, 0))
    world.impact(ImpactPreset(effect=lambda vfx, point, facing: marker), Vector2(0, 0))
    assert marker in world.entities


def test_optional_textures_are_missing_safe(display, tmp_path : Path):
    library = VfxLibrary.__new__(VfxLibrary)
    library.assets = AssetManager(tmp_path)
    library._scaled = {}
    for name in ("claw", "spark", "ground_wave", "spin", "splash", "ground_crack"):
        assert getattr(library, name)(64) is None
    assert library.speed_lines() is None


@pytest.mark.parametrize("name", ["claw", "spark", "ground_wave", "spin", "splash"])
def test_new_vfx_sheets_give_four_frames(world, name):
    frames = getattr(world.vfx, name)(64)
    assert len(frames) == 4
    assert frames[0].get_width() == 64


def test_new_vfx_singles_load(world):
    assert world.vfx.ground_crack(200).get_width() == 200
    assert world.vfx.speed_lines().get_size() == (1280, 720)


@pytest.mark.parametrize("name", sorted(PRESETS))
def test_every_preset_is_applicable(world, name):
    preset = PRESETS[name]
    assert dataclasses.is_dataclass(preset)
    world.impact(preset, Vector2(10, 10), 1)


def test_stop_loops_cuts_every_running_loop(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    channels = [library.loop(SoundCue.GROUND_TREMOR), library.loop(SoundCue.FORK_SPIN)]
    assert all(channel.get_busy() for channel in channels)
    library.stop_loops()
    assert not any(channel.get_busy() for channel in channels)


def test_pause_all_freezes_sounds_and_resume_all_restores_them(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    channel = library.loop(SoundCue.GROUND_TREMOR)
    SoundLibrary.pause_all()
    SoundLibrary.resume_all()
    assert channel.get_busy()
    library.stop_loops()


def test_release_forgets_the_loop_so_it_is_not_stopped_twice(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    channel = library.loop(SoundCue.FORK_SPIN)
    library.release(channel)
    assert not channel.get_busy()
    assert library._loops == []
