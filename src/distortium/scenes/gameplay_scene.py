from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.bosses.boss_fight import BossFight
from distortium.camera.arena_frame import ArenaFrame
from distortium.camera.behaviors import CameraBounds
from distortium.camera.camera import Camera
from distortium.camera.screen_space_layer import ScreenSpaceLayer
from distortium.input.action import Action
from distortium.levels.level import Level
from distortium.levels.level_events import ArenaLocked, CheckpointReached, LevelCompleted, LevelEvent, PlayerDied
from distortium.levels.level_registry import LevelRegistry
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.renderer import Renderer
from distortium.scenes.scene import Scene
from distortium.ui.victory_banner import VictoryBanner

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class GameplayScene(Scene):
    '''El juego en sí: un nivel (``Level``) y la cámara que sigue al jugador.

    Construye el nivel de la sesión (``GameSession.level``) con ``LevelRegistry``; el nivel lee de la
    sesión dónde poner al jugador (el checkpoint, si hay). Cada paso fijo: entrada -> mundo ->
    temblor de cámara -> cámara.

    Escucha los eventos del nivel (``LevelEvents``):

    - ``ArenaLocked``: la cámara queda limitada a la arena, con un paneo suave (o de golpe si pasa
      en el primer paso, como al reaparecer en el checkpoint de la arena con la pantalla cubierta), pasa a
      encuadrar al jugador y al jefe (``ArenaFrame``) y suena la reja;
    - ``CheckpointReached``: se guarda en la sesión;
    - ``LevelCompleted``: se lo pasa a ``GameFlow``, que decide la escena siguiente (según el modo de juego
      de la sesión);
    - ``PlayerDied``: la cámara se acerca despacio al jugador y se lo pasa a ``GameFlow``.

    Zoom: el mundo se dibuja con ``Renderer.view`` = zoom de la cámara, y la interfaz del mundo (``world.hud``)
    vuelve a espacio de pantalla (``ScreenSpaceLayer``). Cada paso recoge del mundo los pedidos de la cámara:
    temblor (``take_trauma``), golpe de zoom (``take_zoom_punch``) y temblor sostenido (``take_quake``).

    Al nivel le suma el cartel de victoria (``VictoryBanner``, en el HUD del mundo), que escucha el
    ``BossDefeated`` del encuentro: así cualquier nivel con jefe lo tiene, en la historia y en el desafío.

    Esc (``Action.BACK``) abre la pausa (``GameFlow.pause``): el juego queda congelado debajo.
    '''

    ARENA_PAN_TIME : float = 0.9
    DEATH_ZOOM_FACTOR : float = 1.25        # cuánto se acerca al jugador al morir, sobre el zoom base
    DEATH_ZOOM_TIME : float = 1.8           # s que tarda en acercarse

    flow : GameFlow
    level : Level
    camera : Camera
    banner : VictoryBanner
    started : bool              # ya dio al menos un paso
    skipped : bool              # el paso anterior el mundo estaba congelado: nadie vio sus toques

    def __init__(self, flow : GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.level = LevelRegistry.create(flow.session.level, flow.assets, flow.input, flow.session)
        self.camera = Camera(flow.viewport, bounds=CameraBounds(self.level.bounds))
        self.camera.follow(self.level.player)
        self.level.world.hud.layers.insert(0, ScreenSpaceLayer())
        self.started = False
        self.skipped = False
        self.level.events.subscribe(self._on_level_event)
        self.banner = VictoryBanner.attach(self.level.world, self.level.events, flow.text)

    @override
    def update(self, dt : float) -> None:
        world = self.level.world
        if self.input_enabled:
            # pressed/released se calculan respecto al paso anterior; si ese paso el mundo estaba congelado
            # (hit stop), sus toques se guardan para este: así un toque rápido durante la pausa no se pierde
            self.flow.input.update(accumulate=self.skipped)
        else:
            self.flow.input.clear()
        self.flow.input.view_offset = Vector2(self.camera.offset)     # para ubicar el cursor en el mundo
        self.flow.input.view_zoom = self.camera.zoom.current
        if self.input_enabled and self.flow.input.was_pressed(Action.BACK):
            self.flow.pause()                   # el mundo queda congelado debajo (no da este paso)
            return
        self.skipped = world.frozen > 0
        world.update(dt)
        self.camera.shake.add(world.take_trauma())
        self.camera.zoom.add_punch(world.take_zoom_punch())
        self.camera.quake.start(world.take_quake())
        self.camera.update(dt)                  # después del mundo: sigue la posición ya resuelta
        self.started = True

    @override
    def draw(self, renderer : Renderer) -> None:
        # camera.offset ya viene en enteros: fondo, suelo y entidades se redondean igual
        renderer.view = Matrix3.scale(self.camera.zoom.current)
        self.level.world.draw(renderer, self.camera.offset)
        renderer.reset_view()

    def _on_level_event(self, event : LevelEvent) -> None:
        match event:
            case ArenaLocked(rect=rect):
                self._lock_camera(rect)
            case CheckpointReached(position=position):
                self.flow.reach_checkpoint(position)
            case LevelCompleted():
                self.flow.complete_level()
            case PlayerDied():
                self._zoom_in_on_player()
                self.flow.player_died()
            case _:
                pass

    def _lock_camera(self, rect : Rect) -> None:
        self.camera.change_bounds(CameraBounds(rect), self.ARENA_PAN_TIME if self.started else 0.0)
        fight = next((system for system in self.level.world.systems if isinstance(system, BossFight)), None)
        if fight is not None:
            self.camera.frame_pair(ArenaFrame(self.level.player, fight).pair(), instant=not self.started)
        SoundLibrary.shared().play(SoundCue.GATE_CLOSE)

    def _zoom_in_on_player(self) -> None:
        self.camera.release_frame()
        self.camera.zoom.zoom_to(self.camera.zoom.base * self.DEATH_ZOOM_FACTOR, self.DEATH_ZOOM_TIME)
