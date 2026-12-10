'''Escenas de la interfaz y el flujo de la historia, por separado: fondos de menú, viñetas, final, game
over, pausa, cartel de victoria, ``GameMode.begin``, ``GameOverPolicy`` y ``Progression``.

Las escenas reciben un ``GameFlow`` falso (``FakeFlow``) que anota qué se le pidió; la entrada viene de
teclas simuladas. Basado en las pruebas de escenas de feat/combate-rapido, adaptadas a nuestras clases.
'''
import math

import pygame
import pytest
from pygame import Vector2

from distortium.bosses.boss_info import BossInfo
from distortium.challenges.challenge import Challenge
from distortium.input.input_state import InputState
from distortium.levels.level_events import BossDefeated, LevelCompleted, LevelEvents
from distortium.levels.professor_rig import ProfessorRig
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.menu_backdrop import AmbientBackdrop, MistBands, PlainBackdrop
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.config import Config
from distortium.ui.victory_banner import VictoryBanner
from distortium.audio.sound_cue import SoundCue

DT = Config.FIXED_DT


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


class FakeMusic:
    def __init__(self) -> None:
        self.ducked = False

    def duck(self) -> None:
        self.ducked = True

    def restore(self) -> None:
        self.ducked = False


class FakeFlow:
    '''Lo que las escenas le piden a ``GameFlow``: recursos reales y cada pedido anotado en ``calls``.'''

    def __init__(self, assets) -> None:
        self.assets = assets
        self.keys = Keys()
        self.mouse = [False, False, False]
        self.pointer = (0, 0)
        self.input = InputState(source=lambda: self.keys, mouse_source=lambda: self.mouse,
                                pointer_source=lambda: self.pointer)
        self.viewport = Vector2(Config.W_WIDTH, Config.W_HEIGHT)
        self.text = TextCache()
        self.music = FakeMusic()
        self.calls = []

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.calls.append((name, args))

    def called(self, name) -> bool:
        return any(call[0] == name for call in self.calls)


@pytest.fixture
def flow(assets) -> FakeFlow:
    return FakeFlow(assets)


@pytest.fixture
def renderer(display):
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "prueba")
    yield renderer
    renderer.close()


def tap(flow : FakeFlow, scene, key, steps : int = 2) -> None:
    flow.keys.down.add(key)
    scene.update(DT)
    flow.keys.down.discard(key)
    for _ in range(steps):
        scene.update(DT)


def render(renderer, scene) -> pygame.Surface:
    renderer.begin_frame((0, 0, 0))
    scene.draw(renderer)
    return renderer.screenshot()


# ---------------------------------------------------------------------- fondos de menú

def test_main_menu_has_ambient_backdrop_and_story_challenge_quit(flow, renderer):
    scene = MainMenuScene(flow)
    assert isinstance(scene.backdrop, AmbientBackdrop)
    assert [button.label for button in scene.menu.buttons] == ["Historia", "Desafío", "Salir"]
    for _ in range(30):
        scene.update(DT)
    shot = render(renderer, scene)
    assert shot.get_at((scene.card.centerx, scene.card.top + 133))[:3] != Config.UI_BACKGROUND     # la línea roja
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("start_story")


def test_mist_bands_follow_their_formula(assets):
    backdrop = AmbientBackdrop(assets, (0, 0, 0), MistBands.title())
    backdrop.update(1.0)
    bands = MistBands.title()
    layer = backdrop._layers[2]
    backdrop.draw(_NullRenderer(), pygame.Rect(0, 0, 1280, 720))
    expected = 720 * (bands.start + bands.step * 2) + math.sin(1.0 * bands.speed + bands.phase * 2) * bands.amplitude
    assert layer.top == pytest.approx(expected)
    assert layer.alpha == bands.alpha + bands.alpha_step * 2


def test_plain_backdrop_without_color_draws_nothing():
    renderer = _NullRenderer()
    PlainBackdrop(None).draw(renderer, pygame.Rect(0, 0, 10, 10))
    assert renderer.fills == 0


class _NullRenderer:
    size = Vector2(1280, 720)

    def __init__(self) -> None:
        self.fills = 0

    def fill_rect(self, rect, color) -> None:
        self.fills += 1

    def draw(self, *args, **kwargs) -> None:
        pass


# ---------------------------------------------------------------------- viñetas

def test_intro_frames_and_professor_only_from_the_door():
    frames = VignetteScene.INTRO
    assert len(frames) == 6
    assert [frame.professor is not None for frame in frames] == [False, False, True, True, True, True]
    assert [frame.particles is not None for frame in frames] == [False, False, False, False, True, True]
    assert all(frame.professor is None for frame in VignetteScene.ENDING)


def test_vignette_images_exist_at_frame_size(flow):
    scene = VignetteScene.intro(flow, lambda: None)
    box = scene.frame_rect
    assert box.size == (1120, 510)
    for frame in VignetteScene.INTRO + VignetteScene.ENDING:
        assert flow.assets.load_image(frame.image).get_size() == box.size


def test_professor_is_a_black_silhouette_without_the_fork():
    rig = VignetteScene.silhouette_rig()
    assert all(bone.tint == VignetteScene.SILHOUETTE for bone in rig.bones)
    assert {ProfessorRig.WEAPON, ProfessorRig.WEAPON_HAND} <= VignetteScene.HIDDEN_PARTS


def test_vignettes_advance_skip_and_finish_once(flow, renderer):
    done = []
    scene = VignetteScene.intro(flow, lambda: done.append(True))
    scene.enter()
    assert flow.music.ducked
    for index in range(len(scene.frames)):
        render(renderer, scene)                   # cada viñeta se dibuja (con su silueta, niebla y partículas)
        for _ in range(20):
            scene.update(DT)
        render(renderer, scene)
        if index < len(scene.frames) - 1:
            tap(flow, scene, pygame.K_SPACE)
            assert scene.index == index + 1
    tap(flow, scene, pygame.K_SPACE)
    assert done == [True]
    tap(flow, scene, pygame.K_SPACE)
    assert done == [True]                         # una sola vez
    scene.exit()
    assert not flow.music.ducked


def test_escape_and_skip_button_skip(flow):
    done = []
    scene = VignetteScene.intro(flow, lambda: done.append("esc"))
    tap(flow, scene, pygame.K_ESCAPE)
    assert done == ["esc"]
    clicked = []
    scene = VignetteScene.ending(flow, lambda: clicked.append("clic"))
    flow.pointer = scene.skip_rect.center
    flow.mouse[0] = True
    scene.update(DT)
    flow.mouse[0] = False
    assert clicked == ["clic"]


def test_particles_stay_inside_their_area(flow, renderer):
    scene = VignetteScene.intro(flow, lambda: None)
    scene.index = 5                               # el otro lado: chispas alrededor del diapasón
    render(renderer, scene)
    for _ in range(60):
        scene.update(DT)
    layer = scene._particles
    assert layer is not None
    area = VignetteScene.INTRO[5].particle_area
    assert layer._view.topleft == (scene.frame_rect.left + area[0], scene.frame_rect.top + area[1])


# ---------------------------------------------------------------------- final

def test_ending_is_deterministic_and_continues_once(flow, renderer):
    done = []
    scene = EndingScene(flow, lambda: done.append(True))
    other = EndingScene(flow, lambda: None)
    assert scene.stars == other.stars and len(scene.stars) == EndingScene.STAR_COUNT
    assert all(EndingScene.STAR_MIN_ALPHA <= scene.star_alpha(star) <= 255 for star in scene.stars)
    render(renderer, scene)
    tap(flow, scene, pygame.K_RETURN)
    assert done == [True]
    tap(flow, scene, pygame.K_RETURN)
    assert done == [True]


def test_ending_advances_by_itself(flow):
    done = []
    scene = EndingScene(flow, lambda: done.append(True))
    for _ in range(int(EndingScene.AUTO_ADVANCE_TIME / DT) + 2):
        scene.update(DT)
    assert done == [True]


# ---------------------------------------------------------------------- game over y pausa

def test_game_over_retry_is_default_and_esc_goes_to_menu(flow, renderer):
    scene = GameOverScene(flow)
    assert scene.menu.focused.label == "Reintentar"
    assert isinstance(scene.backdrop, AmbientBackdrop)
    scene.enter()
    assert flow.music.ducked
    render(renderer, scene)
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("retry_from_game_over")
    scene = GameOverScene(flow)
    tap(flow, scene, pygame.K_ESCAPE)
    assert flow.called("main_menu")


def test_pause_is_translucent_and_esc_resumes(flow, renderer):
    scene = PauseScene(flow)
    assert not scene.OPAQUE
    assert isinstance(scene.backdrop, PlainBackdrop) and scene.backdrop.color is None
    render(renderer, scene)
    tap(flow, scene, pygame.K_ESCAPE)
    assert flow.called("resume")
    scene = PauseScene(flow)
    tap(flow, scene, pygame.K_DOWN)
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("abandon")


# ---------------------------------------------------------------------- modos y progresión

def test_story_begins_with_the_intro_and_challenge_goes_straight_in(flow):
    story = StoryMode(Progression(("piso1", "piso2")), GameOverPolicy())
    story.begin(flow)
    name, args = flow.calls[-1]
    assert name == "play_intro"
    args[0]()                                     # al terminar la intro
    assert flow.calls[-1] == ("advance_to", ("piso1",))
    challenge = ChallengeMode(Challenge("tigre", "Tigre", "jefe1"), records=None)
    challenge.begin(flow)
    assert flow.calls[-1] == ("advance_to", ("jefe1",))


def test_progression_ends_after_the_last_floor():
    progression = Progression(("piso1", "piso2"))
    assert progression.next_after("piso1") == "piso2"
    assert progression.next_after("piso2") is None
    assert progression.next_after("jefe1") == "piso1"       # fuera del orden: al primero


def test_story_completion_advances_or_ends(flow):
    story = StoryMode(Progression(("piso1", "piso2")), GameOverPolicy())
    flow.session = type("Session", (), {"level": "piso1"})()
    story.on_level_completed(flow)
    assert flow.calls[-1] == ("advance_to", ("piso2",))
    flow.session.level = "piso2"
    story.on_level_completed(flow)
    assert flow.calls[-1] == ("play_ending", ())


def test_game_over_policy_opens_the_game_over(flow):
    GameOverPolicy().on_player_died(flow)
    assert flow.calls[-1] == ("game_over", ())


# ---------------------------------------------------------------------- cartel de victoria

INFO = BossInfo("El Tigre y los Tres que Susurran", "三人成虎", "Tres personas hacen un tigre")


def test_banner_shows_on_boss_defeated_with_victory_cue(display, sounds, renderer):
    events = LevelEvents()
    banner = VictoryBanner(TextCache(), sounds)
    events.subscribe(banner.on_event)
    assert not banner.visible
    events.emit(LevelCompleted())
    assert not banner.visible
    events.emit(BossDefeated(INFO))
    assert banner.visible
    assert sounds.played == [SoundCue.VICTORY]
    assert banner.lines[0] == INFO.name
    assert "«Tres personas hacen un tigre»" in banner.lines
    assert INFO.proverb not in banner.lines     # la fuente provisional no tiene glifos chinos
    renderer.begin_frame((0, 0, 0))
    banner.draw(renderer, Vector2(0, 0))
    banner.update(Config.VICTORY_BANNER_TIME + 0.1)
    assert not banner.visible


def test_encounter_reports_boss_defeated_before_completion():
    from distortium.levels.boss_encounter import ArenaCleared, BossEncounter

    class Fight:
        info = INFO
        cleared = True

    events = LevelEvents()
    seen = []
    events.subscribe(seen.append)
    encounter = BossEncounter.__new__(BossEncounter)
    encounter.events = events
    encounter.fight = Fight()
    machine = type("Machine", (), {"time": 0.0})()
    state = ArenaCleared()
    state.enter(encounter, machine)
    machine.time = BossEncounter.CLEAR_PAUSE
    state.update(encounter, machine, DT)
    assert [type(event) for event in seen] == [BossDefeated, LevelCompleted]
