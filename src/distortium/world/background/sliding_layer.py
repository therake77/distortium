from typing import override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.image_layer import ImageLayer


class SlidingLayer(BackgroundLayer):
    '''Una ``ImageLayer`` que se puede correr suavemente de su lugar (patrón Decorator).

    Sirve para que el techo del piso 1 (el primer plano L0, con las lámparas colgando) suba al
    encerrarse en la arena y no tape la cima de los pilares. ``slide`` lleva el desplazamiento a
    ``shift`` en ``duration`` s, con una curva suave (smoothstep).
    '''

    layer : ImageLayer
    base : Vector2                  # el ``offset`` original de la capa
    start : Vector2
    target : Vector2
    duration : float
    elapsed : float

    def __init__(self, layer : ImageLayer) -> None:
        super().__init__()
        self.layer = layer
        self.base = Vector2(layer.offset)
        self.start = Vector2(0, 0)
        self.target = Vector2(0, 0)
        self.duration = 0.0
        self.elapsed = 0.0

    @property
    def shift(self) -> Vector2:
        return self.layer.offset - self.base

    def slide(self, shift : Vector2, duration : float) -> None:
        self.start = self.shift
        self.target = Vector2(shift)
        self.duration = duration
        self.elapsed = 0.0
        if duration <= 0:
            self.layer.offset = self.base + self.target

    @override
    def update(self, dt : float) -> None:
        self.layer.update(dt)
        if self.elapsed >= self.duration:
            return
        self.elapsed = min(self.elapsed + dt, self.duration)
        k = self.elapsed / self.duration
        k = k * k * (3 - 2 * k)
        self.layer.offset = self.base + self.start + (self.target - self.start) * k

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self.layer.draw(renderer, camera_offset)
