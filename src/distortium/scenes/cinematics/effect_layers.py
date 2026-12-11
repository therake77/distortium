from __future__ import annotations

from dataclasses import dataclass
from typing import override

from pygame import Vector2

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
