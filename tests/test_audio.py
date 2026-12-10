'''Sonido como archivos: la biblioteca de efectos y quién los toca (CombatAudio, los menús).'''
from pathlib import Path

import pygame
import pytest
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.sound_wave import WaveTier
from distortium.entities.wave_charge import WaveFired
from distortium.entities.weapon import WeaponHit
from distortium.input.action import Action
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.button import Button
from distortium.ui.menu import Menu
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
