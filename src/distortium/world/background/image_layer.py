
from typing import override

from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer


class ImageLayer(BackgroundLayer):
    '''Capa de fondo con una imagen, con parallax, desplazamiento propio y repetición opcional.

    ``tint``: color por el que se multiplica la imagen al dibujarla (``None``: sin tinte). Las
    tiras de silueta son máscaras blancas: el tinte les da el tono de su capa y piso
    (ver temp/arte_y_estetica.md). Se puede cambiar en cualquier momento.

    ``mirror_x``: al repetirse en x, las copias alternas van espejadas. Así una tira cuyos bordes no
    coinciden empalma sin costura (cada borde se encuentra con su reflejo).
    '''

    image : Surface
    parallax : Vector2
    scroll : Vector2
    offset : Vector2
    repeat_x : bool
    repeat_y : bool
    tint : Color | None
    mirror_x : bool

    def __init__(
            self,
            image : Surface,
            parallax : Vector2 | None = None,
            velocity : Vector2 | None = None,
            offset : Vector2 | None = None,
            repeat_x : bool = True,
            repeat_y : bool = True,
            tint : Color | None = None,
            mirror_x : bool = False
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
        self.tint = tint
        self.mirror_x = mirror_x
    
    @override
    def update(self, dt: float) -> None:
        self.scroll += self.velocity*dt

    @override
    def draw(self, renderer: Renderer, camera_offset: Vector2) -> None:
        w,h = self.image.get_size()
        logical = renderer.logical_size
        surface_w, surface_h = int(logical.x), int(logical.y)
        origin = self.offset + self.scroll - camera_offset.elementwise() * self.parallax
        xs = range( int(origin.x % w) - w, surface_w, w ) if self.repeat_x else [int(origin.x)]
        ys = range( int(origin.y % h) - h, surface_h, h ) if self.repeat_y else [int(origin.y)]
        for x in xs:
            flip = self.mirror_x and round((x - origin.x) / w) % 2 == 1
            for y in ys:
                renderer.draw(self.image, Vector2(x, y), tint=self.tint, flip_x=flip)
