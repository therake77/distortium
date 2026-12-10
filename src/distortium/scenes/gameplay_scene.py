from __future__ import annotations

from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Vector2
from pygame.event import Event

from distortium.camera.behaviors import CameraBounds
from distortium.camera.camera import Camera
from distortium.levels.level import Level
from distortium.levels.level_events import (
    ArenaLocked,
    CheckpointReached,
    LevelCompleted,
    LevelEvent,
    PlayerDied,
)
from distortium.levels.level_registry import LevelRegistry
from distortium.render.renderer import Renderer
from distortium.scenes.scene import Scene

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
    - ``LevelCompleted`` y ``PlayerDied``: se los pasa a ``GameFlow``, que decide la escena siguiente.
    '''

    ARENA_PAN_TIME : float = 0.9

    flow : GameFlow
    level : Level
    camera : Camera
    started : bool              # ya dio al menos un paso

    def __init__(self, flow : GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.level = LevelRegistry.create(flow.session.level, flow.assets, flow.input, flow.session)
        self.camera = Camera(flow.viewport, bounds=CameraBounds(self.level.bounds))
        self.camera.follow(self.level.player)
        self.started = False
        self.level.events.subscribe(self._on_level_event)

    @override
    def handle_event(self, event : Event) -> None:
        if not self.input_enabled:
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.flow.pause()

    @override
    def update(self, dt : float) -> None:
        if self.input_enabled:
            self.flow.input.update()
            if pygame.mouse.get_focused() and (
                pygame.mouse.get_rel() != (0, 0) or any(pygame.mouse.get_pressed())
            ):
                self.flow.input.set_aim(Vector2(pygame.mouse.get_pos()) + self.camera.offset)
        else:
            self.flow.input.clear()
        world = self.level.world
        world.update(dt)
        self.camera.shake.add(world.take_trauma())
        self.camera.update(dt)                  # después del mundo: sigue la posición ya resuelta
        self.started = True
        self.flow.session.tick(dt)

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
                session = self.flow.session
                print(f"[run] {session.level} completado en {session.level_time:.1f} s (total {session.run_time:.1f} s)", flush=True)
                self.flow.complete_level()
            case PlayerDied():
                self.flow.player_died()
            case _:
                pass

    def _lock_camera(self, rect : Rect) -> None:
        self.camera.change_bounds(CameraBounds(rect), self.ARENA_PAN_TIME if self.started else 0.0)
