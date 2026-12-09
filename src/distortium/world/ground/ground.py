
from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.strip_layer import StripLayer


class Ground:

    layers : list[TileLayer | StripLayer]     # las StripLayer solo se ven: ``collidable`` es False

    def __init__(self, layers : list[TileLayer | StripLayer]) -> None:
        self.layers = layers 

    def update(self, dt : float):
        for layer in self.layers:
            layer.update(dt)

    def draw(self, renderer : Renderer, camera_offset : Vector2):
        for layer in self.layers:
            layer.draw(renderer, camera_offset)

    def solid_in(self, rect: Rect):
        return [
            hit
            for layer in self.layers
            if layer.collidable and layer.get_bounds().colliderect(rect)
            for hit in layer.tiles_in(rect)
            if hit[1].solid or hit[1].one_way
        ]