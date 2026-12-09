from pygame import Surface, Vector2
from pygame.sprite import AbstractGroup, Sprite

from distortium.entities.base import BaseEntity

class Player(BaseEntity):
    def __init__(self, position: Vector2, size: Vector2, *groups: AbstractGroup) -> None:
        super().__init__(position, size, *groups)

    
    def update(self, dt: float):
        return super().update(dt)

    def draw(self, surface: Surface, camera_offset: Vector2):
        return super().draw(surface, camera_offset)
