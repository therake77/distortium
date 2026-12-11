from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer


class VeilLayer(BackgroundLayer):
    '''Un velo de color liso que cubre la pantalla entera con la opacidad que se le ponga (``alpha``, 0-255).

    Es de las pocas cosas que se dibujan con un rectángulo y no con una imagen: un fundido de pantalla
    completa (como ``FadeTransition`` o ``FlashLayer``). Quien lo usa le cambia ``alpha`` en cada paso:
    el destello de la rotura de la luna y la luz que la cubre al final de la pelea con la rana. Dibuja en
    espacio de pantalla (vuelve a la vista identidad), así que un zoom de cámara no lo achica.
    '''

    color : Color
    alpha : int

    def __init__(self, color : Color, alpha : int = 0) -> None:
        super().__init__()
        self.color = color
        self.alpha = alpha

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        alpha = max(0, min(255, self.alpha))
        if alpha <= 0:
            return
        renderer.reset_view()
        size = renderer.size
        renderer.fill_rect(Rect(0, 0, int(size.x), int(size.y)), (*self.color[:3], alpha))
