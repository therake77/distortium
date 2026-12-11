from __future__ import annotations

import math
from abc import ABC, abstractmethod

from pygame import Rect

from distortium.render.renderer import Color, Renderer


class HudPulse:
    '''Un latido compartido de 0 a 1 (vida baja, Armonía llena, tramo que recupera el jefe): todos los
    widgets del HUD laten juntos.'''

    period : float
    time : float

    def __init__(self, period : float) -> None:
        self.period = period
        self.time = 0.0

    def update(self, dt : float) -> None:
        self.time += dt

    @property
    def value(self) -> float:
        return 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.period)

    def alpha(self, low : int, high : int, step : int = 15) -> int:
        '''Una opacidad que late entre ``low`` y ``high``, en pasos de ``step`` (menos imágenes distintas).'''
        return round((low + (high - low) * self.value) / step) * step


class HudWidget(ABC):
    '''Una pieza del HUD (patrón Composite: ``Hud`` es la capa que las agrupa y las dibuja en orden). Cada
    una lee lo suyo (``PlayerReadout`` o ``BossReadout``) y dibuja en coordenadas de pantalla.'''

    def update(self, dt : float) -> None:
        '''Por defecto no tiene estado propio (el latido lo lleva ``HudPulse``).'''

    @abstractmethod
    def draw(self, renderer : Renderer) -> None:
        pass


class Gauge:
    '''Una barra de interfaz con fondo, borde fino y relleno hasta ``fraction`` (rectángulos de interfaz).'''

    SLOT : Color = (24, 20, 30, 210)
    BORDER : Color = (72, 66, 80, 220)

    @classmethod
    def draw(cls, renderer : Renderer, rect : Rect, fraction : float, color : Color) -> None:
        renderer.fill_rect(rect.inflate(2, 2), cls.BORDER)
        renderer.fill_rect(rect, cls.SLOT)
        filled = round(rect.width * max(0.0, min(1.0, fraction)))
        if filled > 0:
            renderer.fill_rect(Rect(rect.left, rect.top, filled, rect.height), color)
