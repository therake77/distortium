from __future__ import annotations

from pygame import Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Renderer
from distortium.world.background.base import Background
from distortium.world.ground.ground import Ground


class World:
    '''Un nivel jugable: fondo, suelo y entidades.

    ``update`` avanza la simulación un paso (el que llama decide el ``dt``, normalmente fijo).
    ``draw`` pinta en orden: fondo -> suelo -> entidades -> primer plano.
    ``foreground``: capas que tapan a las entidades (siluetas negras cercanas, L0); opcional.
    '''

    background : Background
    ground : Ground
    entities : list[Entity]
    foreground : Background

    def __init__(
            self,
            background : Background,
            ground : Ground,
            entities : list[Entity] | None = None,
            foreground : Background | None = None
        ) -> None:
        self.background = background
        self.ground = ground
        self.foreground = foreground if foreground is not None else Background([])
        # Lista propia: no comparte la que pasó quien construye el mundo
        self.entities = list(entities) if entities is not None else []

    def add(self, entity : Entity) -> None:
        self.entities.append(entity)

    def update(self, dt : float) -> None:
        self.background.update(dt)
        self.ground.update(dt)
        self.foreground.update(dt)
        # Se itera sobre una copia: una entidad puede sumar o matar otras durante su update
        for entity in list(self.entities):
            if entity.alive:
                entity.update(dt, self)
        self.entities = [entity for entity in self.entities if entity.alive]

    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self.background.draw(renderer, camera_offset)
        self.ground.draw(renderer, camera_offset)
        for entity in self.entities:
            entity.draw(renderer, camera_offset)
        self.foreground.draw(renderer, camera_offset)
