from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class SweepTrail(Entity):
    '''La estela de un barrido del diapasón: dos arcos paralelos (las púas) alrededor del hombro.

    Mientras el golpe daña (``grow`` s) el arco se dibuja de su inicio a su fin, como si el asta lo
    recorriera; después se recoge desde la cola y se apaga en ``fade`` s. Los cuadros salen de
    ``assets/vfx/barrido.png`` (``VfxLibrary.sweep``): un arco que baja por delante, de +85° a -85°.
    Cada golpe lo acomoda con:

    - ``rotation``: grados que se gira el arco hacia atrás (antihorario mirando a la derecha). Con 35 el
      barrido sale de arriba-atrás y termina adelante-abajo.
    - ``rising``: el arco se recorre de abajo hacia arriba (el contrabarrido): se espeja en vertical.
    - ``facing``: mirando a la izquierda se espeja en horizontal y se gira al revés.

    ``pivot`` se pide a cada paso: la estela sigue al jugador si se mueve. Tiene las mismas variantes
    que ``StabTrail``: ``dull`` (gris, el golpe sonó opaco) y ``brighten`` (dispara la resonancia).
    '''

    DRAW_LAYER : int = 35
    NORMAL : Color = (224, 218, 210)
    BRIGHT : Color = (255, 252, 244)
    DULL : Color = (150, 148, 146, 170)

    pivot : Callable[[], Vector2]
    frames : list[Surface]
    grow_frames : int
    rotation : float
    rising : bool
    facing : int
    grow : float
    fade : float
    color : Color
    time : float

    def __init__(
            self,
            vfx : VfxLibrary,
            pivot : Callable[[], Vector2],
            radius : float,
            rotation : float,
            rising : bool,
            facing : int,
            grow : float,
            fade : float
        ) -> None:
        super().__init__(Vector2(pivot()))
        self.pivot = pivot
        self.frames = vfx.sweep(radius)
        self.grow_frames = vfx.SWEEP_GROW_FRAMES
        self.rotation = rotation
        self.rising = rising
        self.facing = facing
        self.grow = max(1e-3, grow)
        self.fade = max(1e-3, fade)
        self.color = self.NORMAL
        self.time = 0.0

    def dull(self) -> None:
        self.color = self.DULL

    def brighten(self) -> None:
        self.color = self.BRIGHT

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.grow + self.fade:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.time < self.grow:
            index = int(self.time / self.grow * self.grow_frames)
        else:
            rest = len(self.frames) - self.grow_frames
            index = self.grow_frames + int((self.time - self.grow) / self.fade * rest)
        frame = self.frames[min(index, len(self.frames) - 1)]
        corner = self.pivot() - camera_offset - Vector2(frame.get_size()) / 2
        renderer.draw(frame, Vector2(round(corner.x), round(corner.y)),
                      angle=self.rotation * self.facing, flip_x=self.facing < 0, flip_y=self.rising, tint=self.color)
