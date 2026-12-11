'''Los carteles del pasillo del piso 1 (``tutorial/``): aparecen al acercarse, solo en la historia y solo
con ``Config.TUTORIAL_SIGNS`` (el tutorial principal es el interactivo, ``levels/tutorial/``).'''
from pygame import Vector2

from distortium.challenges.challenge import Challenge
from distortium.input.input_state import InputState
from distortium.levels.floor_one import FloorOneLevel
from distortium.render.text import TextCache
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.progression import Progression
from distortium.shared.config import Config
from distortium.tutorial.tutorial_layer import TeachesControls, TutorialLayer
from distortium.tutorial.tutorial_script import TutorialScript
from distortium.ui.ui_skin import UiSkin


class Walker:
    '''Lo único que el tutorial lee del profesor: dónde está.'''

    def __init__(self, x : float) -> None:
        self.center = Vector2(x, 500)


class Recorder:
    size = Vector2(1280, 720)

    def __init__(self) -> None:
        self.images = []
        self.rects = []

    def draw(self, image, position, **kwargs) -> None:
        self.images.append((image, Vector2(position), kwargs))

    def fill_rect(self, rect, color) -> None:
        self.rects.append((rect, color))


def _floor_one(assets) -> FloorOneLevel:
    return FloorOneLevel(assets, InputState(source=lambda: [False] * 512))


def test_the_script_covers_every_mechanic_before_the_arena():
    signs = TutorialScript.floor_one()
    titles = [sign.title for sign in signs]
    assert titles == ["Caminar", "El arma", "La onda", "Dash", "Rebatir", "Armonía"]
    xs = [sign.x for sign in signs]
    assert xs == sorted(xs) and xs[-1] < len(FloorOneLevel.GRID[0]) * FloorOneLevel.TILE_SIZE
    gaps = [b - a for a, b in zip(xs, xs[1:])]
    assert min(gaps) < TutorialLayer.LINGER + TutorialLayer.REACH     # entre cartel y cartel siempre hay uno


def test_one_sign_at_a_time(assets):
    signs = TutorialScript.floor_one()
    walker = Walker(0)
    layer = TutorialLayer(signs, walker, UiSkin.shared(assets), TextCache.from_config())
    assert layer.active is None                                   # antes del primero
    for x in range(0, 3200, 10):
        walker.center.x = x
        layer.update(0.05)
        assert sum(1 for v in layer.visibility if v > 0) <= 2       # a lo sumo uno entra mientras otro sale
    walker.center.x = signs[-1].x + TutorialLayer.LINGER + 1
    assert layer.active is None                                   # pasado el último (ya en la arena)


def test_signs_fade_in_near_and_out_far(assets):
    signs = TutorialScript.floor_one()
    walker = Walker(signs[0].x)
    layer = TutorialLayer(signs, walker, UiSkin.shared(assets), TextCache.from_config())
    layer.update(TutorialLayer.FADE_TIME / 2)
    assert 0 < layer.visibility[0] < 1 and layer.visibility[1:] == [0.0] * (len(signs) - 1)
    layer.update(TutorialLayer.FADE_TIME)
    assert layer.visibility[0] == 1.0
    recorder = Recorder()
    layer.draw(recorder, Vector2(0, 0))
    assert recorder.rects and recorder.images             # el panel, el marco y el texto
    walker.center.x = signs[1].x - TutorialLayer.REACH
    layer.update(2 * TutorialLayer.FADE_TIME)
    assert layer.visibility[0] == 0.0 and layer.visibility[1] == 1.0
    width, height = layer.size(signs[1])
    assert width > 200 and height > 80


class DoneFlow:
    '''Un flujo cuya partida ya pasó el tutorial interactivo: ``prepare`` solo decide los carteles.'''

    class session:
        tutorial_done = True
        level = "piso1"


def test_signs_are_off_unless_config_turns_them_on(assets, monkeypatch):
    level = _floor_one(assets)
    StoryMode(Progression(Config.LEVEL_ORDER), GameOverPolicy()).prepare(level, DoneFlow())
    assert level.tutorial not in level.world.foreground.layers


def test_only_the_story_shows_the_tutorial(assets, monkeypatch):
    monkeypatch.setattr(Config, "TUTORIAL_SIGNS", True)
    level = _floor_one(assets)
    assert isinstance(level, TeachesControls)
    assert level.tutorial not in level.world.foreground.layers      # el nivel solo lo arma
    ChallengeMode(Challenge("tigre", "Tigre", "jefe1"), records=None)    # el desafío no usa el piso 1
    StoryMode(Progression(Config.LEVEL_ORDER), GameOverPolicy()).prepare(level, DoneFlow())
    assert level.world.foreground.layers[-1] is level.tutorial
    level.world.update(Config.FIXED_DT)
    assert level.tutorial.visibility[0] > 0                         # el profesor aparece junto al primero
