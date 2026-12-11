'''El tutorial en el juego real, sin ventana: se instala al empezar la historia, Esc se reparte entre pausar
(un toque) y saltarlo (mantener), no vuelve tras un game over y el desafío nunca lo muestra.

Es un solo recorrido, en orden (``driver`` vive todo el módulo), como ``test_ui_flow``.
'''
import pygame
import pytest
from pygame import Vector2

from distortium.challenges.challenge import ChallengeCatalog
from distortium.challenges.records import ChallengeRecords
from distortium.entities.attack import Attack
from distortium.game import Game
from distortium.levels.tutorial.tutorial_system import TutorialSystem
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.config import Config

DT = Config.FIXED_DT


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


class Driver:
    def __init__(self, game : Game) -> None:
        self.game = game
        self.keys = Keys()
        game.input.source = lambda: self.keys
        game.input.mouse_source = lambda: [False, False, False]
        game.input.pointer_source = lambda: (0, 0)
        game.running = True

    @property
    def scene(self):
        return self.game.scenes.current

    @property
    def session(self):
        return self.game.flow.session

    def steps(self, n : int = 1) -> None:
        for _ in range(n):
            self.game.scenes.update(DT)
            self.game.scenes.take_loaded()

    def tap(self, key, hold : int = 2, after : int = 2) -> None:
        self.keys.down.add(key)
        self.steps(hold)
        self.keys.down.discard(key)
        self.steps(after)

    def wait_for(self, cls, limit : float = 8.0) -> bool:
        for _ in range(int(limit / DT)):
            if isinstance(self.scene, cls) and not self.game.scenes.transitioning:
                return True
            self.steps()
        return False

    def tutorials(self) -> list[TutorialSystem]:
        return [s for s in self.scene.level.world.systems if isinstance(s, TutorialSystem)]

    def start_story_on_floor_one(self) -> None:
        self.game.flow.start_story()
        assert self.wait_for(VignetteScene)
        self.tap(pygame.K_ESCAPE)
        assert self.wait_for(GameplayScene, limit=10)
        self.steps(5)


@pytest.fixture(scope="module")
def driver(tmp_path_factory):
    game = Game(records=ChallengeRecords(tmp_path_factory.mktemp("records") / "records.json"))
    yield Driver(game)
    game.renderer.close()
    pygame.quit()


def test_the_story_installs_it_on_the_first_floor(driver):
    driver.start_story_on_floor_one()
    assert driver.session.level == "piso1"
    assert len(driver.tutorials()) == 1
    assert driver.session.tutorial is driver.tutorials()[0]
    driver.game.draw()


def test_a_short_tap_of_esc_opens_the_pause_when_released(driver):
    driver.keys.down.add(pygame.K_ESCAPE)
    driver.steps(20)
    assert isinstance(driver.scene, GameplayScene)
    driver.keys.down.discard(pygame.K_ESCAPE)
    driver.steps(3)
    assert isinstance(driver.scene, PauseScene)
    driver.tap(pygame.K_ESCAPE)
    assert driver.wait_for(GameplayScene)
    assert not driver.session.tutorial_done and driver.session.tutorial is not None


def test_esc_still_held_after_resuming_does_not_skip(driver):
    driver.tap(pygame.K_ESCAPE)
    assert isinstance(driver.scene, PauseScene)
    driver.keys.down.add(pygame.K_ESCAPE)
    driver.steps(int((Config.TUTORIAL_SKIP_HOLD + 0.5) / DT))
    assert isinstance(driver.scene, GameplayScene)
    assert not driver.session.tutorial_done
    driver.keys.down.discard(pygame.K_ESCAPE)
    driver.steps(10)
    assert isinstance(driver.scene, GameplayScene)


def test_holding_esc_skips_it_without_pausing(driver):
    driver.start_story_on_floor_one()
    assert driver.session.tutorial is not None
    driver.keys.down.add(pygame.K_ESCAPE)
    driver.steps(int((Config.TUTORIAL_SKIP_HOLD + 0.3) / DT))
    assert driver.session.tutorial_done and driver.session.tutorial is None
    assert isinstance(driver.scene, GameplayScene)
    driver.keys.down.discard(pygame.K_ESCAPE)
    driver.steps(10)
    assert isinstance(driver.scene, GameplayScene)
    driver.tap(pygame.K_ESCAPE)
    assert isinstance(driver.scene, PauseScene)
    driver.tap(pygame.K_ESCAPE)
    assert driver.wait_for(GameplayScene)


def test_it_does_not_come_back_after_a_game_over(driver):
    scene = driver.scene
    player = scene.level.player
    player.health.invulnerability.stop()
    player.health.current = 1
    player.receive_hit(Attack(origin=Vector2(player.center.x + 50, player.center.y), damage=1))
    assert driver.wait_for(GameOverScene, limit=10)
    driver.tap(pygame.K_RETURN)
    assert driver.wait_for(GameplayScene, limit=6)
    assert driver.scene is not scene
    assert driver.tutorials() == []
    assert driver.session.tutorial is None


def test_a_new_story_brings_it_back(driver):
    driver.start_story_on_floor_one()
    assert len(driver.tutorials()) == 1


def test_challenge_mode_never_shows_it(driver):
    driver.game.flow.start_challenge(ChallengeCatalog.all()[0])
    assert driver.wait_for(GameplayScene, limit=10)
    driver.steps(30)
    assert driver.tutorials() == []
    assert driver.session.tutorial is None
