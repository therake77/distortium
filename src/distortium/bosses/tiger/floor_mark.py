from __future__ import annotations

import math
from typing import TYPE_CHECKING, override

import pygame
from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.world.base import World


class FloorMark(Entity):
    '''Marca circular en el suelo donde después sube un pilar: la pista de la fase 1 (sin colisión).

    Vista de costado, la tapa circular se ve como una elipse chata a ras del suelo, con grietas que
    salen de ella y un resplandor tenue encima. Late despacio; ``agitation`` (0..1) la hace latir más
    fuerte (cuando el tigre está por caer). Todo dibujado por código una vez (no hay arte para esto).
    '''

    DRAW_LAYER : int = 5
    SIZE : tuple[int, int] = (120, 16)
    COLOR : Color = (0xAF, 0xA9, 0xA4)       # ceniza del piso 1
    ACCENT : Color = (170, 40, 40)
    PERIOD : float = 2.4

    floor_y : float
    image : Surface
    glow : Surface
    time : float
    visible : bool
    agitation : float

    def __init__(self, center_x : float, floor_y : float) -> None:
        super().__init__(Vector2(center_x, floor_y))
        self.floor_y = floor_y
        self.image = FloorMark._build_mark()
        self.glow = FloorMark._build_glow()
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
        alpha = round(255 * min(1.0, base + 0.25 * pulse) / 15) * 15
        glow_alpha = round(255 * (0.15 + 0.25 * pulse * (0.5 + self.agitation)) / 15) * 15
        center = Vector2(self.position.x, self.floor_y) - camera_offset
        g = Vector2(self.glow.get_size())
        renderer.draw(self.glow, Vector2(round(center.x - g.x / 2), round(center.y - g.y + 4)), alpha=glow_alpha)
        m = Vector2(self.image.get_size())
        renderer.draw(self.image, Vector2(round(center.x - m.x / 2), round(center.y - m.y / 2)), alpha=alpha)

    @classmethod
    def _build_mark(cls) -> Surface:
        '''Elipse doble (la tapa) con grietas cortas hacia los lados y un toque del acento rojo.'''
        w, h = cls.SIZE
        surface = Surface((w + 40, h + 16), pygame.SRCALPHA)
        cx, cy = surface.get_width() // 2, surface.get_height() // 2
        pygame.draw.ellipse(surface, (*cls.COLOR, 230), pygame.Rect(cx - w // 2, cy - h // 2, w, h), 2)
        pygame.draw.ellipse(surface, (*cls.COLOR, 130), pygame.Rect(cx - w // 3, cy - h // 3, 2 * w // 3, 2 * h // 3), 1)
        pygame.draw.ellipse(surface, (*cls.ACCENT, 150), pygame.Rect(cx - w // 6, cy - h // 6, w // 3, h // 3), 0)
        for side in (-1, 1):
            x0 = cx + side * w // 2
            points = [(x0, cy), (x0 + side * 7, cy - 3), (x0 + side * 12, cy + 1), (x0 + side * 19, cy - 2)]
            pygame.draw.lines(surface, (*cls.COLOR, 170), False, points, 1)
            pygame.draw.line(surface, (*cls.COLOR, 120), (x0 - side * 18, cy + h // 2 - 1), (x0 - side * 26, cy + h // 2 + 6), 1)
        return surface

    @classmethod
    def _build_glow(cls) -> Surface:
        '''Resplandor que sube desde la tapa: un óvalo que se desvanece hacia arriba.'''
        w, h = cls.SIZE[0], 70
        surface = Surface((w, h), pygame.SRCALPHA)
        for y in range(h):
            k = y / (h - 1)                         # 0 arriba, 1 abajo
            half = w / 2 * (0.35 + 0.65 * k)
            alpha = round(120 * k * k)
            pygame.draw.line(surface, (*cls.COLOR, alpha), (w / 2 - half, y), (w / 2 + half, y))
        return surface
