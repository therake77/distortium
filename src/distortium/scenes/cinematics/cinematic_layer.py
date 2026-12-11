from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar

from pygame import Rect, Vector2

from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.scenes.cinematics.cinematic_stage import CinematicStage


@dataclass(frozen=True)
class ShotView:
    '''Lo que una capa necesita para dibujarse en un instante del plano: el cuadro de la viñeta en
    pantalla (``box``), los segundos que lleva el plano (``elapsed``), su avance de 0 a 1 (``progress``,
    lineal) y el ``stage`` con las imágenes escaladas.'''

    box : Rect
    elapsed : float
    progress : float
    stage : CinematicStage

    @property
    def ease(self) -> float:
        '''El avance con la salida suave de los movimientos de cámara: arranca rápido y frena.'''
        return 1.0 - (1.0 - self.progress) ** 2


@dataclass(frozen=True)
class LayerMotion:
    '''Cómo se mueve una capa durante el plano (la cámara: parallax, zoom y respiración).

    El desplazamiento va de ``start`` a ``end`` px y la escala de ``scale_from`` a ``scale_to`` con el ease
    del plano (``ShotView.ease``; ``eased`` False usa el avance lineal). Cada capa tiene su propio
    recorrido: las del fondo se mueven poco y las del primer plano más, y eso da el parallax. ``bounce`` es
    un rebote (px, rad/s) que sube con ``|sin|`` y ``breath`` una respiración (px, rad/s) con ``sin``.

    La escala se redondea a centésimas: el renderer guarda una imagen escalada por cada valor distinto y
    una escala continua llenaría su caché.
    '''

    start : tuple[float, float] = (0.0, 0.0)
    end : tuple[float, float] = (0.0, 0.0)
    scale_from : float = 1.0
    scale_to : float = 1.0
    bounce : tuple[float, float] = (0.0, 0.0)
    breath : tuple[float, float] = (0.0, 0.0)
    eased : bool = True

    def _t(self, view : ShotView) -> float:
        return view.ease if self.eased else view.progress

    def offset(self, view : ShotView) -> Vector2:
        t = self._t(view)
        x = self.start[0] + (self.end[0] - self.start[0]) * t
        y = self.start[1] + (self.end[1] - self.start[1]) * t
        y -= abs(math.sin(self.bounce[1] * view.elapsed)) * self.bounce[0]
        y += math.sin(self.breath[1] * view.elapsed) * self.breath[0]
        return Vector2(x, y)

    def scale(self, view : ShotView) -> float:
        return round(self.scale_from + (self.scale_to - self.scale_from) * self._t(view), 2)


@dataclass(frozen=True)
class GlowSpec:
    '''Un resplandor: la textura ``vfx/particulas/luz.png`` (un círculo suave) sumada (ADD) y teñida.
    Su opacidad es ``alpha + pulse * |sin(speed * t)|``: con ``pulse`` 0 queda fija.'''

    IMAGE : ClassVar[str] = "vfx/particulas/luz.png"

    size : int                      # diámetro en px
    tint : Color
    alpha : int                     # opacidad base (0-255)
    pulse : float = 0.0             # cuánto sube la opacidad al latir
    speed : float = 0.0             # rad/s del latido

    def draw(self, renderer : Renderer, view : ShotView, center : Vector2) -> None:
        alpha = min(255, round(self.alpha + self.pulse * abs(math.sin(self.speed * view.elapsed))))
        if alpha <= 0:
            return
        image = view.stage.scaled_to(self.IMAGE, self.size, self.size)
        renderer.draw(image, center - Vector2(self.size, self.size) / 2, blend=BlendMode.ADD, tint=self.tint, alpha=alpha)


class CinematicLayer(ABC):
    '''Una capa de un plano (patrón Composite con ``LayeredShot``): fondo, personaje, objeto, primer plano,
    niebla, luz o sombra. Las capas son datos que se dibujan en orden, de atrás hacia adelante; no guardan
    estado, todo sale de ``ShotView``.'''

    @property
    @abstractmethod
    def images(self) -> tuple[str, ...]:
        '''Los archivos de ``assets/`` que necesita (para saber si el arte está).'''

    @abstractmethod
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        pass
