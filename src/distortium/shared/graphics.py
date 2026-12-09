

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import override

from pygame import Surface

class Graphic(ABC):
    @abstractmethod
    def frame_at(self, time : float) -> Surface: ...

    @staticmethod
    def from_frames(frames : list[Surface], fps: float= 0.0) -> "Graphic":
        if len(frames) == 1 or fps <= 0:
            return Still(frames[0])
        else:
            return Animation(frames,fps)

@dataclass
class Animation(Graphic):
    frames : list[Surface]
    fps : float

    def __post_init__(self):
        if len(self.frames) < 2:
            raise ValueError("[Animation]: Animación vacía")

    @override
    def frame_at(self, time: float):
        if self.fps <= 0 or len(self.frames) == 1:
            return self.frames[0]
        return self.frames[int(time*self.fps) % len(self.frames)]

@dataclass
class Still(Graphic):

    image : Surface

    @override
    def frame_at(self, time: float) -> Surface:
        return self.image