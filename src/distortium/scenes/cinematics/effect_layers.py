from __future__ import annotations

import math
from dataclasses import dataclass
from typing import ClassVar, override

from pygame import Rect, Vector2

from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.scenes.cinematics.cinematic_layer import CinematicLayer, GlowSpec, LayerMotion, ShotView


@dataclass(frozen=True)
class GlowLayer(CinematicLayer):
    '''Un resplandor suelto (la luz de una lámpara o de un monitor): ``GlowSpec`` con su centro en el punto
    ``at`` del cuadro (fracciones) más ``offset`` px.'''

    glow : GlowSpec
    at : tuple[float, float]
    offset : tuple[float, float] = (0.0, 0.0)
    motion : LayerMotion = LayerMotion()

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (GlowSpec.IMAGE,)

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        box = view.box
        center = Vector2(box.x + self.at[0] * box.width, box.y + self.at[1] * box.height) + Vector2(self.offset) + self.motion.offset(view)
        self.glow.draw(renderer, view, center)


@dataclass(frozen=True)
class ShadeLayer(CinematicLayer):
    '''Una sombra negra con el borde difuso: el piso del plano. Es un PNG (``sombra_piso.png``) estirado a
    ``size`` px (0 en un lado: el del cuadro). Se coloca clavando su ``pivot`` en ``at`` (fracciones del cuadro)
    más ``offset`` px.'''

    FLOOR : ClassVar[str] = "vignettes/story/efectos/sombra_piso.png"

    image : str
    size : tuple[int, int]
    at : tuple[float, float] = (0.0, 0.0)
    pivot : tuple[float, float] = (0.0, 0.0)
    offset : tuple[float, float] = (0.0, 0.0)
    motion : LayerMotion = LayerMotion()

    @classmethod
    def floor(cls, height : int) -> ShadeLayer:
        '''El piso: una franja de ``height`` px pegada al borde de abajo, de lado a lado.'''
        return cls(cls.FLOOR, (0, height), at=(0.0, 1.0), pivot=(0.0, 1.0))

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (self.image,)

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        box = view.box
        width, height = self.size[0] or box.width, self.size[1] or box.height
        image = view.stage.scaled_to(self.image, width, height)
        position = (Vector2(box.x + self.at[0] * box.width, box.y + self.at[1] * box.height)
                    - Vector2(width * self.pivot[0], height * self.pivot[1]) + Vector2(self.offset) + self.motion.offset(view))
        renderer.draw(image, position)


@dataclass(frozen=True)
class LetterboxLayer(CinematicLayer):
    '''Las franjas negras de encuadre de arriba y de abajo del cuadro: ``(alto en px, opacidad)`` de cada una.
    Es lo único de un plano que se dibuja con rectángulos.'''

    top : tuple[int, int]
    bottom : tuple[int, int]

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return ()

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        box = view.box
        renderer.fill_rect(Rect(box.x, box.y, box.width, self.top[0]), (0, 0, 0, self.top[1]))
        renderer.fill_rect(Rect(box.x, box.bottom - self.bottom[0], box.width, self.bottom[0]), (0, 0, 0, self.bottom[1]))


@dataclass(frozen=True)
class FlashLayer(CinematicLayer):
    '''Un destello que llena el cuadro al empezar el plano y se apaga en ``fade`` s: ``color`` con opacidad
    ``alpha`` que cae con una curva suave (la transformación del arma). Es un rectángulo, como las franjas de
    ``LetterboxLayer``.'''

    color : Color
    alpha : int
    fade : float

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return ()

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        if view.elapsed >= self.fade:
            return
        alpha = round(self.alpha * (1.0 - view.elapsed / self.fade) ** 2)
        if alpha > 0:
            renderer.fill_rect(view.box, (*self.color[:3], alpha))
