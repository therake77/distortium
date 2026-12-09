

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer


class Background:

    layers : list[BackgroundLayer]

    def __init__(self, layers : list[BackgroundLayer]) -> None:
        '''Creates a new background. Display order is from left to right'''
        self.layers = layers

    def update(self, dt: float) -> None:
        for layer in self.layers:
            layer.update(dt)

    def draw(self, renderer : Renderer, camera_offset : Vector2):
        for layer in self.layers:
            layer.draw(renderer, camera_offset)

