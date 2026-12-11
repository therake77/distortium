from typing import override

from pygame import Rect, Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.gradient_layer import GradientLayer


class GloomLayer(BackgroundLayer):
    '''Oscurece el fondo de una zona cuando hace falta: la sala del jefe se cierra y se apaga.

    Va al final de las capas de fondo, así tapa el cielo, los edificios y la niebla, pero no el suelo,
    las entidades ni el primer plano. Son dos cosas en pantalla completa: un velo negro parejo
    (``VEIL_ALPHA``: 128 equivale a oscurecer la paleta a la mitad) y una banda negra que baja desde el
    techo, como en la arena sola del jefe 1.

    La banda de arriba es un degradado en PNG (``TOP_IMAGE``, ver ``GradientLayer``): se pasa ya cargada.

    Empieza invisible; ``show`` y ``hide`` la hacen aparecer o desaparecer en ``FADE_TIME`` s (o al
    instante, con ``instant``). La opacidad se cuantiza a pasos de ``ALPHA_STEP`` (el backend pygame
    guarda una versión por alfa).
    '''

    TOP_IMAGE : str = "layers/piso1/oscuridad_techo.png"
    COLOR : Color = (0, 0, 0)
    VEIL_ALPHA : int = 128
    FADE_TIME : float = 1.5
    ALPHA_STEP : int = 15

    level : float               # 0 invisible .. 1 del todo
    target : float
    top : GradientLayer

    def __init__(self, top_image : Surface, visible : bool = False) -> None:
        super().__init__()
        self.level = 1.0 if visible else 0.0
        self.target = self.level
        self.top = GradientLayer(top_image)

    def show(self, instant : bool = False) -> None:
        self.target = 1.0
        if instant:
            self.level = 1.0

    def hide(self, instant : bool = False) -> None:
        self.target = 0.0
        if instant:
            self.level = 0.0

    @override
    def update(self, dt : float) -> None:
        step = dt / self.FADE_TIME
        if self.level < self.target:
            self.level = min(self.target, self.level + step)
        elif self.level > self.target:
            self.level = max(self.target, self.level - step)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = self.level * self.level * (3 - 2 * self.level)
        veil = self._quantized(self.VEIL_ALPHA * k)
        if veil > 0:
            logical = renderer.logical_size
            renderer.fill_rect(Rect(0, 0, int(logical.x), int(logical.y)), (*self.COLOR[:3], veil))
        self.top.alpha = self._quantized(255 * k)
        self.top.draw(renderer, camera_offset)

    def _quantized(self, alpha : float) -> int:
        return round(alpha / self.ALPHA_STEP) * self.ALPHA_STEP
