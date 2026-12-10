from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class StabTrail(Entity):
    '''La estela de una estocada del diapasón: lo único que se ve del golpe (el arma no se dibuja al atacar).

    Son dos trazos finos y paralelos (las dos púas), afilados atrás y brillantes en la punta. Aparece
    completa, de golpe, cuando el golpe entra en su fase activa, mide lo mismo que el área que golpea
    (``area``, se pide a cada paso: sigue al jugador si se mueve) y se desvanece en
    ``Config.WEAPON_TRAIL_TIME`` s recorriendo los cuadros de ``assets/vfx/estocada.png``
    (``VfxLibrary.stab``). Siempre se dibuja como la estocada hacia la derecha, girada o espejada
    según ``axis``: la misma hoja sirve para las tres direcciones.

    Variantes (el arma se las pide mientras dura el golpe, antes de que se dibuje):

    - ``dull``: el golpe suena opaco (``HitResult.IGNORED``, p. ej. el tigre tendido): más corta y gris.
    - ``brighten``: el tercer golpe de la resonancia: más brillante.
    '''

    DRAW_LAYER : int = 35
    NORMAL : Color = (224, 218, 210)
    BRIGHT : Color = (255, 252, 244)
    DULL : Color = (150, 148, 146, 170)

    vfx : VfxLibrary
    area : Callable[[], Rect]       # el área del golpe en este momento (mundo)
    axis : Vector2                  # hacia dónde apunta: (±1, 0) horizontal, (0, ±1) vertical
    color : Color
    shortened : bool
    time : float

    def __init__(self, vfx : VfxLibrary, area : Callable[[], Rect], axis : Vector2) -> None:
        super().__init__(Vector2(area().topleft))
        self.vfx = vfx
        self.area = area
        self.axis = Vector2(axis)
        self.color = self.NORMAL
        self.shortened = False
        self.time = 0.0

    def dull(self) -> None:
        '''El golpe suena opaco: estela corta y gris.'''
        self.shortened = True
        self.color = self.DULL

    def brighten(self) -> None:
        '''El golpe dispara la resonancia: estela más brillante.'''
        self.shortened = False
        self.color = self.BRIGHT

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= Config.WEAPON_TRAIL_TIME:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        box = self._box()
        horizontal = self.axis.x != 0
        length, thickness = (box.width, box.height) if horizontal else (box.height, box.width)
        frames = self.vfx.stab(length, thickness)
        frame = frames[min(int(self.time / Config.WEAPON_TRAIL_TIME * len(frames)), len(frames) - 1)]
        corner = Vector2(box.center) - camera_offset - Vector2(frame.get_size()) / 2
        angle = 0.0 if horizontal else (90.0 if self.axis.y < 0 else -90.0)
        renderer.draw(frame, Vector2(round(corner.x), round(corner.y)),
                      angle=angle, flip_x=horizontal and self.axis.x < 0, tint=self.color)

    def _box(self) -> Rect:
        '''Lo que ocupa la estela: el área del golpe o, si es corta, solo su tramo junto al jugador.'''
        box = Rect(self.area())
        if not self.shortened:
            return box
        if self.axis.x != 0:
            short = max(1, round(box.width * Config.WEAPON_TRAIL_DULL_LENGTH))
            box.width = short
            if self.axis.x < 0:
                box.right = self.area().right
        else:
            short = max(1, round(box.height * Config.WEAPON_TRAIL_DULL_LENGTH))
            box.height = short
            if self.axis.y < 0:
                box.bottom = self.area().bottom
        return box
