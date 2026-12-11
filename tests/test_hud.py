'''El HUD: dibuja con y sin jefe, lee al jugador por ``ProfessorReadout`` y el aviso del tigre suena.'''
import pygame
from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.tiger.tiger_audio import TigerAudio
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.entities.health import Health
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.ui.hud import Hud, ProfessorReadout
from distortium.ui.hud_sprites import HudSprites
from distortium.ui.ui_skin import Icon, UiSkin
from distortium.ui.widgets.player_widgets import HealthRow, HurtVignette
from tests.support import make_player


class RecordingRenderer:
    '''Anota lo que se dibuja (imágenes y rectángulos).'''

    def __init__(self) -> None:
        self.size = Vector2(1280, 720)
        self.images = []
        self.rects = []

    def draw(self, image, position, **kwargs) -> None:
        self.images.append((image, Vector2(position), kwargs))

    def fill_rect(self, rect, color) -> None:
        self.rects.append((Rect(rect), color))


class StubReadout:
    def __init__(self) -> None:
        self.health = Health(7)
        self.chain = 2
        self.tuned = False
        self.wave_charge = 0.5
        self.harmony = 1.0
        self.dash_ready = True
        self.hurt_flash = 0.0


class StubBoss:
    info = BossInfo("El Tigre", "三人成虎", "Tres personas hacen un tigre")
    boss_fraction = 0.6
    phase = "tigre"
    pending_fraction = 0.2
    timer_fraction = 0.5


def _hud(assets, readout=None) -> Hud:
    return Hud(readout or StubReadout(), HudSprites.load(assets), UiSkin.shared(assets), TextCache.from_config())


def test_draws_without_boss(assets):
    hud = _hud(assets)
    renderer = RecordingRenderer()
    hud.update(0.1)
    hud.draw(renderer, Vector2(0, 0))
    skin = UiSkin.shared(assets)
    lives = [i for i in renderer.images if i[0] is skin.icons[Icon.LIFE] or i[0] is skin.icons[Icon.LIFE_LOST]]
    assert len(lives) == 7
    assert not any(i[0] is hud.boss_bar.sprites.boss_frame for i in renderer.images)
    notes = [i for i in renderer.images if i[0] is skin.icons[Icon.NOTE]]
    assert len(notes) == 4
    assert len(renderer.rects) > 0


def test_draws_the_boss_bar_and_hurt_border(assets):
    readout = StubReadout()
    readout.hurt_flash = 1.0
    hud = _hud(assets, readout)
    hud.show_boss(StubBoss(), 0.5)
    renderer = RecordingRenderer()
    hud.draw(renderer, Vector2(0, 0))
    sprites, skin = hud.boss_bar.sprites, UiSkin.shared(assets)
    assert any(i[0] is sprites.boss_frame for i in renderer.images)
    assert any(i[0] is sprites.boss_marker for i in renderer.images)
    assert len([i for i in renderer.images if i[0] is skin.bar_cap]) == 2
    red = [i for i in renderer.images if i[0] is skin.hurt_vignette and i[2]["tint"][:3] == HurtVignette.COLOR]
    assert len(red) == 1


def test_low_health_pulses_red(assets):
    readout = StubReadout()
    readout.health.damage(7 - Config.LOW_HEALTH_THRESHOLD)
    hud = _hud(assets, readout)
    renderer = RecordingRenderer()
    hud.draw(renderer, Vector2(0, 0))
    life = UiSkin.shared(assets).icons[Icon.LIFE]
    tinted = [i for i in renderer.images if i[0] is life and i[2].get("tint") == HealthRow.LOW]
    assert len(tinted) == Config.LOW_HEALTH_THRESHOLD


def test_professor_readout(assets, sounds):
    inp, player = make_player(assets, sounds)
    readout = ProfessorReadout(player)
    assert readout.health is player.health
    assert readout.harmony == 0.0 and readout.dash_ready and readout.wave_charge == 0.0
    player.controller.harmony.add(Config.HARMONY_MAX)
    player.health.damage(1)
    assert readout.harmony == 1.0 and readout.hurt_flash == 1.0
    player.controller.dash_cooldown.start()
    assert not readout.dash_ready


def test_level_hud_shows_the_fight(assets):
    from distortium.input.input_state import InputState
    from distortium.levels.boss_one_arena import BossOneArenaLevel
    level = BossOneArenaLevel(assets, InputState(source=lambda: [False] * 512))
    assert level.hud in level.world.hud.layers and level.hud.boss is None
    level.world.update(Config.FIXED_DT)
    assert level.fight is not None and level.hud.boss is level.fight
    screen = pygame.display.get_surface()
    assert screen is not None


def test_tiger_warning_sounds(sounds):
    audio = TigerAudio(sounds)
    audio._on_event(TigerEvent.WARNED_PARRY)
    audio._on_event(TigerEvent.WARNED_DANGER)
    audio._on_event(TigerEvent.ROARED)
    assert sounds.played == [SoundCue.GOLDEN_CHIME, SoundCue.TIGER_GROWL, SoundCue.RED_DISSONANCE, SoundCue.TIGER_ROAR]
