from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import override

from pygame import Rect

from distortium.render.renderer import Color, Renderer
from distortium.scenes.cinematics.cinematic_layer import CinematicLayer, ShotView
from distortium.scenes.cinematics.cinematic_stage import CinematicStage


class CinematicShot(ABC):
    '''Un plano de una cinemática 2.5D (patrón Strategy): cada viñeta con arte nuevo se dibuja con uno,
    igual que ``VignetteOverlay`` anima la imagen fija de las demás. ``VignetteFrame`` lo guarda y
    ``VignetteScene`` lo dibuja; si falta alguno de sus archivos (``required``) la viñeta usa su imagen fija.

    ``particle_area``: el rectángulo (relativo al cuadro) por donde flotan las partículas de la viñeta
    mientras se ve el plano; ``None``: el de la viñeta.
    '''

    particle_area : tuple[int, int, int, int] | None = None

    @property
    @abstractmethod
    def required(self) -> tuple[str, ...]:
        '''Los archivos de ``assets/`` que necesita para dibujarse.'''

    def available(self, stage : CinematicStage) -> bool:
        return all(stage.has(name) for name in self.required)

    @abstractmethod
    def draw(self, renderer : Renderer, stage : CinematicStage, box : Rect, elapsed : float) -> None:
        '''Dibuja el plano dentro de ``box`` (el cuadro de la viñeta) a los ``elapsed`` segundos de verse.'''


@dataclass(frozen=True)
class LayeredShot(CinematicShot):
    '''Un plano armado con capas (patrón Composite): se dibujan en orden, de atrás hacia adelante, y cada
    una lleva su movimiento de cámara. ``duration``: los segundos en que termina el movimiento (después
    la imagen queda quieta).'''

    layers : tuple[CinematicLayer, ...]
    duration : float = 5.5
    particle_area : tuple[int, int, int, int] | None = None

    @property
    @override
    def required(self) -> tuple[str, ...]:
        names : dict[str, None] = {}
        for layer in self.layers:
            names.update(dict.fromkeys(layer.images))
        return tuple(names)

    @override
    def draw(self, renderer : Renderer, stage : CinematicStage, box : Rect, elapsed : float) -> None:
        view = ShotView(box, elapsed, max(0.0, min(1.0, elapsed / self.duration)), stage)
        for layer in self.layers:
            layer.draw(renderer, view)


class FrameMatte:
    '''El marco negro que tapa lo que un plano dibuja fuera del cuadro (los fondos y las capas son más
    grandes que el cuadro para poder moverse): cuatro franjas de encuadre alrededor de ``box``.'''

    @staticmethod
    def draw(renderer : Renderer, box : Rect, width : int, height : int, color : Color) -> None:
        renderer.fill_rect(Rect(0, 0, width, box.y), color)
        renderer.fill_rect(Rect(0, box.bottom, width, max(0, height - box.bottom)), color)
        renderer.fill_rect(Rect(0, box.y, box.x, box.height), color)
        renderer.fill_rect(Rect(box.right, box.y, max(0, width - box.right), box.height), color)
