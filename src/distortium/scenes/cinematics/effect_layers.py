from __future__ import annotations

import math
from dataclasses import dataclass
from typing import ClassVar, override

from pygame import Rect, Vector2

from distortium.levels.professor_rig import ProfessorRig
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.scenes.cinematics.cinematic_layer import CinematicLayer, GlowSpec, LayerMotion, ShotView
from distortium.scenes.cinematics.professor_silhouette import ProfessorSilhouette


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
class ConeLayer(CinematicLayer):
    '''Un cono de luz: el PNG ``cono_luz.png`` (blanco, con el alfa de la forma) estirado a ``size`` px,
    teñido y sumado (ADD). Su esquina superior izquierda va en ``at`` (fracciones del cuadro) más ``offset`` px.'''

    IMAGE : ClassVar[str] = "vignettes/story/efectos/cono_luz.png"

    size : tuple[int, int]
    tint : Color
    alpha : int
    at : tuple[float, float] = (0.0, 0.0)
    offset : tuple[float, float] = (0.0, 0.0)
    motion : LayerMotion = LayerMotion()

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (self.IMAGE,)

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        self.draw_cone(renderer, view, self.at, self.offset, self.alpha)

    def draw_cone(self, renderer : Renderer, view : ShotView, at : tuple[float, float], offset : tuple[float, float], alpha : int) -> None:
        if alpha <= 0:
            return
        box = view.box
        image = view.stage.scaled_to(self.IMAGE, self.size[0], self.size[1])
        position = Vector2(box.x + at[0] * box.width, box.y + at[1] * box.height) + Vector2(offset) + self.motion.offset(view)
        renderer.draw(image, position, blend=BlendMode.ADD, tint=self.tint, alpha=min(255, alpha))


@dataclass(frozen=True)
class LightRowLayer(CinematicLayer):
    '''Una fila de conos de luz que pasan de largo (los tubos del techo del pasillo): uno cada ``spacing``
    px, que se deslizan a ``speed`` px/s. Los de índice ``flicker_index`` (cada ``flicker_every``) parpadean:
    su opacidad es ``flicker_base + flicker_pulse * |sin(flicker_speed * t)|``; los demás quedan en ``alpha``.'''

    cone : ConeLayer
    spacing : float
    speed : float
    first : int = -1                # índices de las copias que se dibujan: de first a last
    last : int = 4
    flicker_every : int = 3
    flicker_index : int = 1
    flicker_base : int = 22
    flicker_pulse : float = 33.0
    flicker_speed : float = 14.0

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return self.cone.images

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        scroll = (self.speed * view.elapsed) % self.spacing
        flicker = self.flicker_base + round(self.flicker_pulse * abs(math.sin(self.flicker_speed * view.elapsed)))
        for index in range(self.first, self.last + 1):
            alpha = flicker if index % self.flicker_every == self.flicker_index else self.cone.alpha
            self.cone.draw_cone(renderer, view, self.cone.at, (index * self.spacing - scroll + self.cone.offset[0], self.cone.offset[1]), alpha)


@dataclass(frozen=True)
class ShadeLayer(CinematicLayer):
    '''Una sombra negra con el borde difuso: el piso del plano y los bordes de la cámara. Es un PNG
    (``sombra_piso.png`` o ``sombra_lado.png``) estirado a ``size`` px (0 en un lado: el del cuadro). Se
    coloca clavando su ``pivot`` en ``at`` (fracciones del cuadro) más ``offset`` px.'''

    FLOOR : ClassVar[str] = "vignettes/story/efectos/sombra_piso.png"
    SIDE : ClassVar[str] = "vignettes/story/efectos/sombra_lado.png"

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
class ProfessorLayer(CinematicLayer):
    '''El profesor caminando, con su propio esqueleto en silueta (``ProfessorRig.spec()`` teñido, ver
    ``ProfessorSilhouette``) animado con un clip de ``ProfessorClips`` (``clip``, por ejemplo el de correr
    o el de reposo), a ``clip_speed`` veces su velocidad. ``height`` px de alto y los pies en ``at`` (fracciones
    del cuadro) más ``offset`` px.'''

    clip : str
    height : float
    at : tuple[float, float]
    offset : tuple[float, float] = (0.0, 0.0)
    motion : LayerMotion = LayerMotion()
    clip_speed : float = 1.0

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (ProfessorRig.DIR,)

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        box = view.box
        pose = view.stage.pose(self.clip, view.elapsed * self.clip_speed)
        ground = Vector2(box.x + self.at[0] * box.width, box.y + self.at[1] * box.height) + Vector2(self.offset) + self.motion.offset(view)
        view.stage.skeleton(self.height).draw(renderer, ground, pose, hidden=ProfessorSilhouette.HIDDEN_PARTS)
