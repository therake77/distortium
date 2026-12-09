
from abc import ABC, abstractmethod

from pygame import Vector2

from distortium.render.renderer import Renderer


class BackgroundLayer(ABC):

    @abstractmethod
    def update(self, dt: float) -> None:
        pass

    @abstractmethod
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        pass
