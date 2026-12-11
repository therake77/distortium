'''El flujo de menús en el juego real, sin ventana: desafío ganado y perdido, pausa, historia (intro, game
over, final) y salir.

Es un solo recorrido, en orden: cada prueba sigue donde dejó la anterior (``game`` vive todo el módulo).
Los registros van a una carpeta temporal, nunca al %APPDATA% real.
'''
import json

import pygame
import pytest
from pygame import Vector2

from distortium.bosses.tiger.tiger_tuning import TigerTuning
from distortium.challenges.records import ChallengeRecords
from distortium.entities.attack import Attack
from distortium.game import Game
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.level_events import LevelCompleted
from distortium.scenes.challenge_result_scene import ChallengeResultScene
from distortium.scenes.challenge_select_scene import ChallengeSelectScene
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.gameplay_scene import GameplayScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.config import Config


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


class Driver:
    '''Maneja el juego como un jugador: teclas, mouse y pasos fijos.'''

    def __init__(self, game : Game, records_path) -> None:
        self.game = game
        self.records_path = records_path
        self.keys = Keys()
        self.mouse = [False, False, False]
        self.pointer = [0, 0]
        game.input.source = lambda: self.keys
        game.input.mouse_source = lambda: self.mouse
        game.input.pointer_source = lambda: tuple(self.pointer)
        game.running = True

    @property
    def scene(self):
        return self.game.scenes.current

    def steps(self, n : int = 1) -> None:
        for _ in range(n):
            self.game.scenes.update(Config.FIXED_DT)
            self.game.scenes.take_loaded()

    def tap(self, key, hold : int = 2, after : int = 2) -> None:
        self.keys.down.add(key)
        self.steps(hold)
        self.keys.down.discard(key)
        self.steps(after)

    def click(self) -> None:
        self.mouse[0] = True
        self.steps(2)
        self.mouse[0] = False
        self.steps(2)

    def wait_for(self, cls, limit : float = 6.0) -> bool:
        for _ in range(int(limit / Config.FIXED_DT)):
            if isinstance(self.scene, cls) and not self.game.scenes.transitioning:
                return True
            self.steps()
        return False

    def wait_for_new(self, old, limit : float = 15.0) -> None:
        for _ in range(int(limit / Config.FIXED_DT)):
            self.steps()
            if self.scene is not old and not self.game.scenes.transitioning:
                return

    def stored(self) -> dict:
        return json.loads(self.records_path.read_text(encoding="utf-8"))

    def kill_player(self, player) -> None:
        player.health.invulnerability.stop()
        player.health.current = 1
        player.receive_hit(Attack(origin=Vector2(player.center.x + 50, player.center.y), damage=1))


ARENA_SEED : int = 7      # el azar del tigre fijo: el recorrido se repite igual en cada corrida


@pytest.fixture(scope="module")
def driver(tmp_path_factory):
    '''El juego entero, con los registros en una carpeta temporal y la pelea del tigre con azar fijo (los
    niveles dejan elegir la semilla para las pruebas: ``RANDOM_SEED`` / ``ARENA_SEED``).'''
    records_path = tmp_path_factory.mktemp("records") / "records.json"
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(BossOneArenaLevel, "RANDOM_SEED", ARENA_SEED)
        patch.setattr(FloorOneLevel, "ARENA_SEED", ARENA_SEED)
        game = Game(records=ChallengeRecords(records_path))
        yield Driver(game, records_path)
        game.renderer.close()
        pygame.quit()


def test_starts_in_the_main_menu(driver):
    assert isinstance(driver.scene, MainMenuScene)
    driver.steps(2)
    driver.game.draw()


def test_challenge_won(driver):
    driver.tap(pygame.K_DOWN)
    assert driver.scene.menu.focus == 1
    driver.tap(pygame.K_RETURN)
    assert driver.wait_for(ChallengeSelectScene)
    driver.game.draw()

    # Confirmar con Espacio y mantenerlo durante el fundido: no salta al empezar
    driver.keys.down.add(pygame.K_SPACE)
    driver.steps(2)
    assert driver.wait_for(GameplayScene)
    scene = driver.scene
    assert isinstance(driver.game.flow.session.mode, ChallengeMode)
    player = scene.level.player
    player.health.locked = True                     # el tigre ataca rápido: solo cuenta el golpe de la prueba
    min_vy = 0.0
    for _ in range(60):
        driver.steps()
        min_vy = min(min_vy, player.body.velocity.y)
    assert min_vy >= 0
    driver.keys.down.discard(pygame.K_SPACE)
    driver.steps(2)
    driver.tap(pygame.K_SPACE, hold=3)
    assert player.body.velocity.y < 0 or player.controller.jumping
    driver.steps(90)

    recorder = driver.game.flow.session.mode.recorder
    fight = scene.level.fight
    assert recorder is not None and recorder.started and recorder.fight is fight

    player.health.invulnerability.stop()
    player.health.locked = False
    player.receive_hit(Attack(origin=Vector2(player.center.x + 50, player.center.y), damage=1))
    player.health.locked = True                     # el tigre ataca de verdad: el resto de los golpes no cuentan
    driver.steps(130)
    driver.tap(pygame.K_c, after=60)
    driver.tap(pygame.K_v, after=60)
    driver.game.draw()

    time_before = recorder.stats.time
    fight.final = True
    tiger = fight.tiger
    tiger.health.invulnerability.stop()
    tiger.health.locked = False
    tiger.health.damage(tiger.health.current)
    assert driver.wait_for(ChallengeResultScene, limit=12)
    result = driver.scene
    stats = result.stats
    assert stats.victory
    assert abs(stats.time - time_before) < 0.1
    assert stats.damage_taken == 1 and stats.hits_taken == 1
    assert stats.parries == 1 and stats.dashes == 1
    assert stats.damage_dealt >= TigerTuning.MAX_HEALTH and stats.boss_remaining == 0.0
    assert "tigre" in stats.phase_times
    assert result.update_info.best_time and result.update_info.least_damage
    data = driver.stored()
    record = data["challenges"]["tigre"]
    assert data["version"] == 1 and record["attempts"] == 1 and record["victories"] == 1
    assert record["best_time"] == stats.time and record["least_damage"] == 1
    assert driver.game.flow.session.mode is None
    driver.game.draw()


def test_challenge_lost(driver):
    driver.tap(pygame.K_RETURN)                     # Reintentar
    assert driver.wait_for(GameplayScene)
    driver.steps(60)
    driver.kill_player(driver.scene.level.player)
    assert driver.wait_for(ChallengeResultScene, limit=15)
    stats = driver.scene.stats
    assert not stats.victory and 0 < stats.boss_remaining <= 1
    assert driver.scene.update_info.best_progress
    record = driver.stored()["challenges"]["tigre"]
    assert record["attempts"] == 2 and record["victories"] == 1 and record["best_progress"] == stats.boss_remaining
    assert len(record["recent"]) == 2
    driver.game.draw()


def test_pause_and_abandon_record_nothing(driver):
    driver.tap(pygame.K_ESCAPE)                     # Esc en resultados: a la selección
    assert driver.wait_for(ChallengeSelectScene)
    driver.tap(pygame.K_RETURN)
    assert driver.wait_for(GameplayScene)
    driver.steps(60)
    fight = driver.scene.level.fight
    driver.tap(pygame.K_ESCAPE, hold=3)
    assert isinstance(driver.scene, PauseScene)
    elapsed = fight.elapsed
    driver.steps(60)
    assert fight.elapsed == elapsed                 # en pausa el mundo no corre
    driver.game.draw()
    driver.tap(pygame.K_ESCAPE)
    assert isinstance(driver.scene, GameplayScene)
    driver.steps(10)
    assert fight.elapsed > elapsed
    driver.tap(pygame.K_ESCAPE)
    driver.tap(pygame.K_DOWN)
    driver.tap(pygame.K_z)                          # Abandonar
    assert driver.wait_for(ChallengeSelectScene)
    assert driver.stored()["challenges"]["tigre"]["attempts"] == 2


def test_story(driver):
    driver.tap(pygame.K_ESCAPE)
    assert driver.wait_for(MainMenuScene)
    driver.tap(pygame.K_RETURN)                     # Historia: primero la intro
    assert driver.wait_for(VignetteScene)
    assert isinstance(driver.game.flow.session.mode, StoryMode)
    intro = driver.scene
    driver.tap(pygame.K_SPACE)
    assert intro.index == 1                         # Espacio pasa a la viñeta siguiente
    driver.game.draw()
    driver.tap(pygame.K_ESCAPE)                     # Esc salta el resto
    assert driver.wait_for(GameplayScene, limit=10)
    assert driver.game.flow.session.level == "piso1"
    assert not driver.scene.level.player.controller.jumping     # el Espacio de la intro no saltó
    scene = driver.scene
    driver.steps(30)
    driver.kill_player(scene.level.player)
    assert driver.wait_for(GameOverScene, limit=10)                     # morir abre el game over
    assert isinstance(driver.game.flow.session.mode, StoryMode)         # la partida sigue
    driver.game.draw()
    driver.tap(pygame.K_RETURN)                     # Reintentar
    assert driver.wait_for(GameplayScene, limit=6)
    assert driver.scene is not scene
    scene = driver.scene
    order = Config.LEVEL_ORDER
    for following in order[1:]:
        scene.level.events.emit(LevelCompleted())
        assert driver.wait_for(VignetteScene, limit=6)
        driver.tap(pygame.K_ESCAPE)
        assert driver.wait_for(GameplayScene, limit=6)
        assert driver.game.flow.session.level == following
        scene = driver.scene
    scene.level.events.emit(LevelCompleted())       # el último piso: su interludio y las viñetas de la mañana
    assert driver.wait_for(VignetteScene, limit=6)
    interlude = driver.scene
    driver.tap(pygame.K_ESCAPE)
    driver.wait_for_new(interlude)
    assert driver.wait_for(VignetteScene, limit=6) and driver.scene is not interlude
    driver.game.draw()
    driver.tap(pygame.K_ESCAPE)
    assert driver.wait_for(MainMenuScene)
    assert driver.game.flow.session.mode is None


def test_mouse_and_quit(driver):
    menu = driver.scene.menu
    quit_button = menu.buttons[2]
    driver.pointer[:] = [10, 10]
    driver.steps(2)
    driver.pointer[:] = list(quit_button.rect.center)
    driver.steps(2)
    assert menu.focus == 2
    driver.pointer[:] = [5, 5]
    driver.steps(2)
    driver.click()                                  # fuera de los botones: nada
    assert driver.game.running
    driver.pointer[:] = list(quit_button.rect.center)
    driver.steps(2)
    driver.click()
    assert not driver.game.running


def test_broken_or_missing_records(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{ esto no es json", encoding="utf-8")
    assert ChallengeRecords(bad).challenges == {}
    assert (tmp_path / "bad.json.corrupt").exists()
    assert ChallengeRecords(tmp_path / "nada" / "records.json").challenges == {}
