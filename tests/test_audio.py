'''Sonido como archivos: la biblioteca de efectos y quién los toca (CombatAudio, los menús).'''
from pathlib import Path

import pygame
import pytest
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.audio.voice_player import VoicePlayer
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.health import HealthEvent
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.sound_wave import WaveTier
from distortium.entities.thrown_fork import ThrownFork
from distortium.entities.wave_charge import WaveFired
from distortium.entities.weapon import WeaponHit, WeaponPhase
from distortium.input.action import Action
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu
from tests.conftest import RecordingSounds
from tests.support import DT, FakeWorld, make_player, quiet_input, step


# ---------------------------------------------------------------------- SoundLibrary

def test_every_cue_has_its_file():
    for cue in SoundCue:
        assert (Config.ASSETS_DIR / SoundLibrary.path(cue)).is_file(), cue


def test_parry_is_our_mp3():
    assert SoundLibrary.path(SoundCue.PARRY) == Config.PARRY_SOUND
    assert SoundLibrary.path(SoundCue.HURT) == "sounds/hurt.wav"


def test_plays_with_audio_and_sets_volume(display):
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR), volume=0.7)
    assert library.play(SoundCue.HURT)
    assert library.sound(SoundCue.HURT).get_volume() == pytest.approx(0.7, abs=0.01)
    assert library.sound(SoundCue.PARRY).get_volume() == pytest.approx(Config.PARRY_SOUND_VOLUME, abs=0.01)
    assert library.sound(SoundCue.HURT) is library.sound(SoundCue.HURT)     # se carga una vez


def test_silent_without_audio(display, monkeypatch):
    monkeypatch.setattr(Config, "AUDIO_ENABLED", False)
    library = SoundLibrary(AssetManager(Config.ASSETS_DIR))
    assert not library.play(SoundCue.HURT)
    library.preload()


def test_silent_when_the_file_is_missing(display, tmp_path : Path):
    library = SoundLibrary(AssetManager(tmp_path))
    assert not library.play(SoundCue.DASH)


# ---------------------------------------------------------------------- CombatAudio

def test_combat_audio_listens_to_the_player(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()

    player.health.invulnerability.stop()
    player.receive_hit(Attack(origin=Vector2(player.center.x + 60, player.center.y), damage=1))
    assert sounds.played[-1] == SoundCue.HURT

    player.controller.push_timer.stop()
    step(inp, player, world, pressed=[Action.DASH])
    assert sounds.played[-1] == SoundCue.DASH

    for _ in range(int(0.8 / DT)):
        step(inp, player, world)
    step(inp, player, world, pressed=[Action.JUMP])
    assert sounds.played[-1] == SoundCue.JUMP
    player.body.contacts.down = False
    step(inp, player, world)
    player.body.contacts.down = True
    step(inp, player, world)
    assert sounds.played[-1] == SoundCue.LAND


def test_dull_hit_sounds_and_landed_hit_leaves_it_to_the_resonance(assets, sounds):
    inp, player = make_player(assets, sounds)
    weapon = player.weapon
    for result in (HitResult.IGNORED, HitResult.DAMAGED):
        hit = WeaponHit(weapon.moves["sweep"], player, player, result, Vector2(0, 0), FakeWorld())
        for listener in list(weapon.listeners):
            listener(hit)
    assert sounds.played.count(SoundCue.DULL_HIT) == 1
    assert SoundCue.CLEAN_HIT not in sounds.played


def test_wave_cues(assets, sounds):
    inp, player = make_player(assets, sounds)
    tiers = WaveTier.all()
    for tier, tuned in ((tiers[0], False), (tiers[2], True)):
        for listener in list(player.controller.charge.listeners):
            listener(WaveFired(tier, Vector2(0, 0), tuned))
    assert sounds.played == [SoundCue.WAVE_CAST, SoundCue.TUNED_WAVE]


# ---------------------------------------------------------------------- menús

def test_menu_sounds(display, sounds):
    pressed = []
    menu = Menu.column([Button("A", lambda: pressed.append("A")), Button("B", lambda: pressed.append("B"))],
                       Vector2(320, 240), on_back=lambda: pressed.append("back"))
    menu.sounds = sounds
    inp = quiet_input()
    inp.pressed = {Action.DOWN}
    menu.update(inp)
    assert sounds.played == [SoundCue.UI_MOVE]
    inp.pressed = {Action.CONFIRM}
    inp.held = {Action.CONFIRM}
    menu.update(inp)
    assert pressed == ["B"] and sounds.played[-1] == SoundCue.UI_ACCEPT
    assert pygame.get_init()



def emit_move(player, event : MovementEvent) -> None:
    for listener in list(player.controller.listeners):
        listener(event)


def test_movement_events_add_their_physical_layer_under_the_tone(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    expected = {
        MovementEvent.JUMPED: [SoundCue.JUMP_FOLEY, SoundCue.JUMP],
        MovementEvent.LANDED: [SoundCue.LAND_FOLEY, SoundCue.LAND],
        MovementEvent.DASHED: [SoundCue.DASH_WHOOSH, SoundCue.DASH],
        MovementEvent.STEPPED: [SoundCue.STEP_FOLEY, SoundCue.STEP],
    }
    for event, cues in expected.items():
        sounds.played.clear()
        emit_move(player, event)
        assert sounds.played == cues, event


def test_pain_death_and_metal_parry_layers(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    player.health.invulnerability.stop()
    player.receive_hit(Attack(origin=Vector2(player.center.x + 60, player.center.y), damage=1))
    assert sounds.played == [SoundCue.PAIN, SoundCue.HURT]
    sounds.played.clear()
    for listener in list(player.health.listeners):
        listener(HealthEvent.DIED, 0.0)
    assert sounds.played == [SoundCue.DEATH]
    sounds.played.clear()
    for listener in list(player.parry.listeners):
        listener(ParryEvent.SUCCEEDED)
    assert sounds.played == [SoundCue.PARRY_METAL, SoundCue.PARRY]


def test_melee_hit_sounds_like_flesh_and_swing_starts_with_the_move(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    weapon = player.weapon
    hit = WeaponHit(weapon.moves["sweep"], player, player, HitResult.DAMAGED, Vector2(0, 0), FakeWorld())
    for listener in list(weapon.listeners):
        listener(hit)
    assert sounds.played == [SoundCue.FLESH_HIT]
    sounds.played.clear()
    weapon.start("sweep")
    player.audio.update()
    assert sounds.played == []
    weapon.phase = WeaponPhase.ACTIVE
    player.audio.update()
    player.audio.update()
    assert sounds.played == [SoundCue.SWING]
    weapon.phase = WeaponPhase.RECOVERY
    player.audio.update()
    weapon.phase = WeaponPhase.ACTIVE
    player.audio.update()
    assert sounds.played == [SoundCue.SWING, SoundCue.SWING]


def test_throw_starts_the_spin_loop_and_catching_stops_it(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    emit_move(player, MovementEvent.THROWN)
    assert sounds.played == [SoundCue.FORK_THROW]
    assert sounds.looped == [SoundCue.FORK_SPIN]
    assert not sounds.channels[0].stopped
    emit_move(player, MovementEvent.CAUGHT)
    assert sounds.channels[0].stopped
    assert sounds.played == [SoundCue.FORK_THROW, SoundCue.FORK_CATCH]


def test_spin_loop_stops_if_the_fork_disappears_without_being_caught(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    player.controller.fork_out = True
    emit_move(player, MovementEvent.THROWN)
    player.audio.update()
    assert not sounds.channels[0].stopped
    player.controller.fork_out = False
    player.audio.update()
    assert sounds.channels[0].stopped
    player.audio.update()
    assert len(sounds.channels) == 1


def test_reset_stops_a_dangling_spin_loop(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    emit_move(player, MovementEvent.THROWN)
    player.audio.reset()
    assert sounds.channels[0].stopped


def test_fork_hit_sounds_as_fork_impact_not_flesh(assets):
    sounds = RecordingSounds()
    _inp, player = make_player(assets, sounds)
    hit = WeaponHit(ThrownFork.MOVE, player, player, HitResult.DAMAGED, Vector2(0, 0), FakeWorld())
    for listener in list(player.weapon.listeners):
        listener(hit)
    assert sounds.played == [SoundCue.FORK_IMPACT]
    sounds.played.clear()
    dull = WeaponHit(ThrownFork.MOVE, player, player, HitResult.IGNORED, Vector2(0, 0), FakeWorld())
    for listener in list(player.weapon.listeners):
        listener(dull)
    assert sounds.played == [SoundCue.DULL_HIT]


def test_voice_player_plays_stops_and_handles_missing(display, monkeypatch):
    player = VoicePlayer(AssetManager(Config.ASSETS_DIR), volume=0.8)
    assert player.play("voice/intro/i1.ogg")
    assert player.current == "voice/intro/i1.ogg"
    assert player.play("voice/final/f0.ogg")
    assert player.current == "voice/final/f0.ogg"
    player.stop()
    assert player.current is None and not player.active
    assert not player.play("voice/missing.ogg")
    assert not player.play(None)
    monkeypatch.setattr(Config, "AUDIO_ENABLED", False)
    assert not player.play("voice/intro/i1.ogg")
