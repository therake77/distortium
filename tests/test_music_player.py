from pathlib import Path

import pygame
import pytest

from distortium.audio.music_player import MusicPlayer
from distortium.input.input_state import InputState
from distortium.render.renderer_factory import RendererFactory
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.game_flow import GameFlow
from distortium.scenes.game_session import GameSession
from distortium.scenes.progression import Progression
from distortium.scenes.scene_manager import SceneManager
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class FakeBackend:
    def __init__(self) -> None:
        self.loaded: list[Path] = []
        self.plays: list[tuple[float, int]] = []
        self.volume = 1.0
        self.position_ms = 0
        self.stopped = False

    def load(self, path: Path) -> None:
        self.loaded.append(path)

    def play(self, start: float, fade_ms: int) -> None:
        self.plays.append((start, fade_ms))
        self.position_ms = int(start * 1000)

    def get_pos(self) -> int:
        return self.position_ms

    def set_volume(self, volume: float) -> None:
        self.volume = volume

    def stop(self) -> None:
        self.stopped = True


TRACK = Path("track.mp3")


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def player(backend: FakeBackend) -> MusicPlayer:
    return MusicPlayer(backend, TRACK)


def test_start_loads_track_and_plays_from_zero(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    assert backend.loaded == [TRACK]
    assert backend.plays == [(0.0, 0)]
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)


def test_update_before_loop_end_does_not_restart(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    backend.position_ms = int((Config.MUSIC_LOOP_END - Config.MUSIC_LOOP_FADE - 1.0) * 1000)
    player.update(0.016)
    assert len(backend.plays) == 1
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)


def test_volume_fades_out_approaching_loop_end(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    backend.position_ms = int((Config.MUSIC_LOOP_END - Config.MUSIC_LOOP_FADE / 2) * 1000)
    player.update(0.016)
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME * 0.5, abs=0.02)


def test_restarts_at_zero_when_reaching_loop_end(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    backend.position_ms = int(Config.MUSIC_LOOP_END * 1000)
    player.update(0.016)
    assert backend.plays[-1] == (0.0, int(Config.MUSIC_LOOP_FADE * 1000))
    assert backend.position_ms == 0
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)


def test_duck_and_restore_scale_volume(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    player.duck()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME * Config.MUSIC_DUCK_FACTOR)
    player.restore()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)


def test_duck_persists_across_loop_restart(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    player.duck()
    backend.position_ms = int(Config.MUSIC_LOOP_END * 1000)
    player.update(0.016)
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME * Config.MUSIC_DUCK_FACTOR)


def test_disabled_player_ignores_everything() -> None:
    player = MusicPlayer(None, TRACK)
    player.start()
    player.update(0.016)
    player.duck()
    player.restore()
    player.stop()


def test_stop_stops_backend(player: MusicPlayer, backend: FakeBackend) -> None:
    player.start()
    player.stop()
    assert backend.stopped


def test_create_is_disabled_when_audio_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Config, "AUDIO_ENABLED", False)
    player = MusicPlayer.create(Config.ASSETS_DIR)
    assert not player.enabled
    player.start()
    player.update(0.016)


def test_flow_ducks_on_pause_and_restores_on_resume(monkeypatch: pytest.MonkeyPatch, backend: FakeBackend) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "music-flow")
    music = MusicPlayer(backend, TRACK)
    music.start()
    flow = GameFlow(
        SceneManager(), AssetManager(Config.ASSETS_DIR), InputState(),
        pygame.Vector2(Config.W_WIDTH, Config.W_HEIGHT), GameSession("piso1"),
        Progression(Config.LEVEL_ORDER), GameOverPolicy(), music=music,
    )
    flow.start("piso1")
    flow.pause()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME * Config.MUSIC_DUCK_FACTOR)
    flow.resume()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)
    flow.open_game_over()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME * Config.MUSIC_DUCK_FACTOR)
    flow.retry_level()
    assert backend.volume == pytest.approx(Config.MUSIC_VOLUME)
