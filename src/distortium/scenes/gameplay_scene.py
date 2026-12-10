from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.camera.behaviors import CameraBounds
from distortium.camera.camera import Camera
from distortium.input.action import Action
from distortium.levels.level import Level
from distortium.levels.level_events import ArenaLocked, CheckpointReached, LevelCompleted, LevelEvent, PlayerDied
from distortium.levels.level_registry import LevelRegistry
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
      en el primer paso, como al reaparecer en el checkpoint de la arena con la pantalla cubierta);
    - ``CheckpointReached``: se guarda en la sesión;
    - ``LevelCompleted`` y ``PlayerDied``: se los pasa a ``GameFlow``, que decide la escena siguiente
      (según el modo de juego de la sesión).

    Al nivel le suma el cartel de victoria (``VictoryBanner``, en el HUD del mundo), que escucha el
    ``BossDefeated`` del encuentro: así cualquier nivel con jefe lo tiene, en la historia y en el desafío.

    Esc (``Action.BACK``) abre la pausa (``GameFlow.pause``): el juego queda congelado debajo.
    '''

    ARENA_PAN_TIME : float = 0.9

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
        if self.input_enabled and self.flow.input.was_pressed(Action.BACK):
            self.flow.pause()                   # el mundo queda congelado debajo (no da este paso)
            return
        self.skipped = world.frozen > 0
        world.update(dt)
        self.camera.shake.add(world.take_trauma())
        self.camera.update(dt)                  # después del mundo: sigue la posición ya resuelta
        self.started = True

    @override
    def draw(self, renderer : Renderer) -> None:
        # camera.offset ya viene en enteros: fondo, suelo y entidades se redondean igual
        self.level.world.draw(renderer, self.camera.offset)

    def _on_level_event(self, event : LevelEvent) -> None:
        match event:
            case ArenaLocked(rect=rect):
                self._lock_camera(rect)
            case CheckpointReached(position=position):
                self.flow.reach_checkpoint(position)
            case LevelCompleted():
                self.flow.complete_level()
            case PlayerDied():
                self.flow.player_died()
            case _:
                pass

    def _lock_camera(self, rect : Rect) -> None:
        self.camera.change_bounds(CameraBounds(rect), self.ARENA_PAN_TIME if self.started else 0.0)
