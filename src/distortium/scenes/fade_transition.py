from typing import override

from pygame import Rect

from distortium.render.renderer import Renderer
from distortium.scenes.transition import Transition
from distortium.shared.config import Config


class FadeTransition(Transition):
    '''Fundido: la pantalla se cubre de ``color`` (negro por defecto), recién cubierta se cambia de
    escena (la carga no se ve), se sostiene un instante y se descubre la escena nueva.

    Tiempos (s): ``out_time`` cubriéndose, ``hold_time`` cubierta (ya con la escena nueva corriendo
    detrás) e ``in_time`` descubriéndose. La opacidad sigue una curva suave (smoothstep).

    El velo es un ``Renderer.fill_rect`` de pantalla completa con alfa, como la niebla que dibujaba
    el HUD provisional: en pygame es una superficie con alfa por píxel y en OpenGL un quad teñido con
    alfa premultiplicado, y los dos mezclan igual (``color * a + fondo * (1 - a)``). Antes de dibujar
    se vuelve a la vista identidad, para que una vista con zoom no lo achique.
    '''

    color : tuple[int, int, int]
    out_time : float
    hold_time : float
    in_time : float
    time : float                # s desde que empezó
    _covered_at : float         # cuándo se completó el cambio (puede ser después de out_time si un paso fue largo)

    def __init__(
            self,
            color : tuple[int, int, int] | None = None,
            out_time : float | None = None,
            hold_time : float | None = None,
            in_time : float | None = None
        ) -> None:
        super().__init__()
        self.color = color if color is not None else Config.FADE_COLOR
        self.out_time = out_time if out_time is not None else Config.FADE_OUT_TIME
        self.hold_time = hold_time if hold_time is not None else Config.FADE_HOLD_TIME
        self.in_time = in_time if in_time is not None else Config.FADE_IN_TIME
        self.time = 0.0
        self._covered_at = 0.0

    @property
    def opacity(self) -> float:
        '''Cuánto tapa el velo, de 0 (nada) a 1 (pantalla cubierta).'''
        if not self.swapped:
            k = self.time / self.out_time if self.out_time > 0 else 1.0
        else:
            uncovering = self.time - self._covered_at - self.hold_time
            k = 1.0 - (uncovering / self.in_time if self.in_time > 0 else 1.0)
        k = max(0.0, min(1.0, k))
        return k * k * (3 - 2 * k)

    @property
    @override
    def finished(self) -> bool:
        return self.swapped and self.time >= self._covered_at + self.hold_time + self.in_time

    @override
    def update(self, dt : float) -> None:
        self.time += dt
        if not self.swapped and self.time >= self.out_time:
            self._covered_at = self.time
            self._swap_now()

    @override
    def draw(self, renderer : Renderer) -> None:
        alpha = round(255 * self.opacity)
        if alpha <= 0:
            return
        renderer.reset_view()
        renderer.fill_rect(Rect(0, 0, int(renderer.size.x), int(renderer.size.y)), (*self.color, alpha))
