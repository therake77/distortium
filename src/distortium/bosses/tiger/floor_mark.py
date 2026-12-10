from __future__ import annotations

import math
from typing import TYPE_CHECKING, override

from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class FloorMark(Entity):
    '''Marca circular en el suelo donde después sube un pilar: la pista de la fase 1 (sin colisión).

    Vista de costado, la tapa circular se ve como una elipse chata a ras del suelo, con grietas que
    salen de ella y un resplandor tenue encima. Late despacio; ``agitation`` (0..1) la hace latir más
    fuerte (cuando el tigre está por caer). Las dos imágenes son assets (``VfxLibrary.floor_mark`` con
    sus colores y ``VfxLibrary.floor_glow``, blanca, que se tiñe con ``COLOR``); el latido es solo la
    opacidad con la que se dibujan.
    '''

    DRAW_LAYER : int = 5
    COLOR : Color = (0xAF, 0xA9, 0xA4)       # ceniza del piso 1: el tinte del resplandor
    PERIOD : float = 2.4
    ALPHA_STEP : int = 15
    GLOW_LIFT : int = 4                      # px que el resplandor baja por debajo del suelo

    floor_y : float
    image : Surface
    glow : Surface
    time : float
    visible : bool
    agitation : float

    def __init__(self, vfx : VfxLibrary, center_x : float, floor_y : float) -> None:
        super().__init__(Vector2(center_x, floor_y))
        self.floor_y = floor_y
        self.image = vfx.floor_mark()
        self.glow = vfx.floor_glow()
        self.time = 0.0
        self.visible = True
        self.agitation = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt * (1.0 + 2.0 * self.agitation)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.visible:
            return
        pulse = 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.PERIOD)
        base = 0.45 + 0.35 * self.agitation
        step = self.ALPHA_STEP
        alpha = round(255 * min(1.0, base + 0.25 * pulse) / step) * step
        glow_alpha = round(255 * (0.15 + 0.25 * pulse * (0.5 + self.agitation)) / step) * step
        center = Vector2(self.position.x, self.floor_y) - camera_offset
        g = Vector2(self.glow.get_size())
        renderer.draw(self.glow, Vector2(round(center.x - g.x / 2), round(center.y - g.y + self.GLOW_LIFT)),
                      alpha=glow_alpha, tint=self.COLOR)
        m = Vector2(self.image.get_size())
        renderer.draw(self.image, Vector2(round(center.x - m.x / 2), round(center.y - m.y / 2)), alpha=alpha)
