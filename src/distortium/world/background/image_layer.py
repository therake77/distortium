
from typing import override

from pygame import Surface, Vector2

from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer


class ImageLayer(BackgroundLayer):

    image : Surface
    parallax : Vector2
    scroll : Vector2
    offset : Vector2
    repeat_x : bool
    repeat_y : bool

    def __init__(
            self,
            image : Surface,
            parallax : Vector2 | None = None,
            velocity : Vector2 | None = None,
            offset : Vector2 | None = None,
            repeat_x : bool = True,
            repeat_y : bool = True
        ) -> None:
        super().__init__()
        self.image = image 
        # Copias propias: evita que varias capas compartan (y modifiquen) el mismo Vector2
        self.parallax = Vector2(parallax) if parallax is not None else Vector2(0.5, 0.5)
        self.velocity = Vector2(velocity) if velocity is not None else Vector2(0, 0)
        self.offset = Vector2(offset) if offset is not None else Vector2(0, 0)
        self.repeat_x = repeat_x 
        self.repeat_y = repeat_y 
        self.scroll = Vector2(0,0)
    
    @override
    def update(self, dt: float) -> None:
        self.scroll += self.velocity*dt

    @override
    def draw(self, renderer: Renderer, camera_offset: Vector2) -> None:
        w,h = self.image.get_size()
        surface_w, surface_h = int(renderer.size.x), int(renderer.size.y)
        origin = self.offset + self.scroll - camera_offset.elementwise() * self.parallax
        xs = range( int(origin.x % w) - w, surface_w, w ) if self.repeat_x else [int(origin.x)]
        ys = range( int(origin.y % h) - h, surface_h, h ) if self.repeat_y else [int(origin.y)]
        for x in xs:
            for y in ys:
                renderer.draw(self.image, Vector2(x, y))
