
from abc import ABC, abstractmethod

from pygame import Surface, Vector2


class BackgroundLayer(ABC):

    @abstractmethod
    def update(self, dt: float) -> None:
        pass

    @abstractmethod
    def draw(self, surface : Surface, camera_offset : Vector2) -> None:
        pass