from __future__ import annotations

import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.particle_tuning import AmbientSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.gradient_layer import GradientLayer


class MenuBackdrop(ABC):
    '''Lo que se ve detrás de un menú (patrón Strategy): ``MenuScene`` lo compone y le delega el fondo,
    así cualquier pantalla de menú puede ser lisa o tener ambiente sin cambiar su clase.

    Se dibuja en coordenadas de pantalla, sobre ``screen`` (el rectángulo de la vista).
    '''

    @abstractmethod
    def update(self, dt : float) -> None:
        pass

    @abstractmethod
    def draw(self, renderer : Renderer, screen : Rect) -> None:
        pass


class PlainBackdrop(MenuBackdrop):
    '''Un color liso. Con ``color`` None no pinta nada: la pausa deja ver el juego congelado debajo.'''

    color : Color | None

    def __init__(self, color : Color | None) -> None:
        self.color = color

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, screen : Rect) -> None:
        if self.color is not None:
            renderer.fill_rect(screen, self.color)


@dataclass(frozen=True)
class MistBands:
    '''Bandas de niebla que flotan de lado a lado de la pantalla: ``count`` bandas del PNG ``image`` (una
    columna de 1 px que se estira al ancho, ver ``GradientLayer``). La banda ``b`` está en
    ``alto * (start + step * b) + sin(speed * t + phase * b) * amplitude`` y tiene opacidad
    ``alpha + alpha_step * b``.'''

    image : str
    count : int
    start : float               # fracción del alto de pantalla de la primera banda
    step : float                # fracción del alto entre una banda y la siguiente
    speed : float               # rad/s de la ondulación
    phase : float               # desfase entre bandas (rad)
    amplitude : float           # px que sube y baja cada banda
    alpha : int                 # opacidad de la primera banda (0-255)
    alpha_step : int            # cuánto más opaca es cada banda siguiente

    @classmethod
    def title(cls) -> MistBands:
        '''Cuatro bandas anchas y lentas (la pantalla de título de la rama).'''
        return cls("ui/niebla_banda.png", 4, 0.2, 0.2, 0.6, 1.0, 14.0, 10, 4)

    @classmethod
    def game_over(cls) -> MistBands:
        '''Cinco bandas más bajas, más densas y algo más rápidas: la niebla que se tragó al profesor.'''
        return cls("ui/niebla_banda_baja.png", 5, 0.15, 0.17, 0.8, 1.1, 16.0, 14, 4)


class AmbientBackdrop(MenuBackdrop):
    '''Fondo con ambiente: color liso, bandas de niebla que ondulan (``MistBands``) y, si hay ``particles``,
    partículas que flotan por toda la pantalla (``AmbientParticleLayer``, p. ej. ``ParticleTuning.TITLE``).

    Las bandas son ``GradientLayer`` sobre el mismo PNG: cada paso se les cambia la altura y la opacidad.
    '''

    color : Color
    bands : MistBands
    time : float
    _layers : list[GradientLayer]
    _particles : AmbientParticleLayer | None

    def __init__(
            self,
            assets : AssetManager,
            color : Color,
            bands : MistBands,
            particles : AmbientSpec | None = None,
            rng : random.Random | None = None
        ) -> None:
        self.color = color
        self.bands = bands
        self.time = 0.0
        column = assets.load_image(bands.image)
        self._layers = [GradientLayer(column) for _ in range(bands.count)]
        self._particles = AmbientParticleLayer(VfxLibrary(assets), particles, rng) if particles is not None else None

    @classmethod
    def title(cls, assets : AssetManager) -> AmbientBackdrop:
        '''El ambiente de las pantallas del menú: niebla lenta y motas que suben (``ParticleTuning.TITLE``).'''
        return cls(assets, Config.UI_BACKGROUND, MistBands.title(), ParticleTuning.TITLE)

    @classmethod
    def game_over(cls, assets : AssetManager) -> AmbientBackdrop:
        '''El del game over: más pálido, con la niebla densa y sin partículas.'''
        return cls(assets, Config.UI_GAME_OVER_BACKGROUND, MistBands.game_over())

    @override
    def update(self, dt : float) -> None:
        self.time += dt
        if self._particles is not None:
            self._particles.update(dt)

    @override
    def draw(self, renderer : Renderer, screen : Rect) -> None:
        renderer.fill_rect(screen, self.color)
        bands = self.bands
        for index, layer in enumerate(self._layers):
            layer.top = screen.height * (bands.start + bands.step * index) + math.sin(self.time * bands.speed + bands.phase * index) * bands.amplitude
            layer.alpha = bands.alpha + bands.alpha_step * index
            layer.draw(renderer, Vector2(0, 0))
        if self._particles is not None:
            self._particles.draw(renderer, Vector2(0, 0))
