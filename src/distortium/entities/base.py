from abc import ABC, abstractmethod
import pygame
from pygame.sprite import AbstractGroup, Sprite

class BaseEntity(Sprite,ABC):

    position : pygame.Vector2
    size : pygame.Vector2
    alive : bool

    def __init__(self, position : pygame.Vector2, size : pygame.Vector2, *groups: AbstractGroup) -> None:
        super().__init__(*groups)
        self.position = position
        self.size = size
        self.alive = True

    def get_rect(self):
        return self.position, self.size

    @abstractmethod
    def update(self, dt : float):
        pass
    
    def kill(self):
        self.alive = False
        

    @abstractmethod
    def draw(self, surface : pygame.Surface, camera_offset : pygame.Vector2):
        pass