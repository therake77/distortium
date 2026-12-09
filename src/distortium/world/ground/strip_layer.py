from pygame import Surface, Vector2

from distortium.render.renderer import Color
from distortium.world.background.image_layer import ImageLayer


class StripLayer(ImageLayer):
    '''Suelo dibujado como una tira de imagen que se repite a lo ancho, en lugar de tiles.

    Solo se ve: no colisiona. La colisión sigue saliendo de la ``TileLayer`` del mismo suelo, con
    sus tiles marcados como invisibles (``Material.visible``). La tira está anclada al mundo
    (parallax 1), así que el jugador camina sobre ella.

    ``top`` es la y del mundo donde debe quedar el borde superior visible de la tira (normalmente el
    borde superior de los tiles sólidos). El margen transparente de la imagen se compensa solo.
    '''

    collidable : bool = False

    def __init__(self, image : Surface, top : float, tint : Color | None = None) -> None:
        margin = image.get_bounding_rect().top
        super().__init__(
            image,
            parallax=Vector2(1, 1),
            offset=Vector2(0, top - margin),
            repeat_x=True,
            repeat_y=False,
            tint=tint
        )
