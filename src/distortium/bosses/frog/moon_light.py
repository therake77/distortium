from __future__ import annotations

import math
from typing import TYPE_CHECKING, override

import pygame
from pygame import Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.veil_layer import VeilLayer

if TYPE_CHECKING:
    from distortium.bosses.frog.broken_moon_backdrop import BrokenMoonBackdrop


class GlowLadder:
    '''Halos de luz de tamaños discretos, hechos de una sola textura (patrón Flyweight).

    Escalar una textura chica a un halo de mil píxeles en cada cuadro sería carísimo (y en pygame cada
    tamaño distinto guarda una copia). Aquí se prepara, perezosamente y una sola vez, una escalera de
    ``steps`` tamaños geométricos entre ``smallest`` y ``largest`` (escalados con suavizado: es un degradado)
    y ``nearest`` devuelve el más cercano al diámetro pedido. El resplandor crece por saltos tan finos
    (~10 %) que no se notan.
    '''

    source : Surface
    smallest : int
    largest : int
    steps : int
    _cache : dict[int, Surface]

    def __init__(self, source : Surface, smallest : int, largest : int, steps : int = T.GLOW_SIZE_STEPS) -> None:
        self.source = source
        self.smallest = smallest
        self.largest = largest
        self.steps = max(2, steps)
        self._cache = {}

    def size(self, diameter : float) -> int:
        '''El diámetro de la escalera más cercano a ``diameter`` (en el rango de la escalera).'''
        ratio = (self.largest / self.smallest) ** (1.0 / (self.steps - 1))
        index = round(math.log(max(diameter, 1.0) / self.smallest) / math.log(ratio))
        index = max(0, min(self.steps - 1, index))
        return round(self.smallest * ratio ** index)

    def nearest(self, diameter : float) -> Surface:
        size = self.size(diameter)
        halo = self._cache.get(size)
        if halo is None:
            halo = self._cache[size] = pygame.transform.smoothscale(self.source, (size, size))
        return halo

    def prepare(self) -> None:
        '''Prepara toda la escalera de antemano (para que el primer cuadro del resplandor no se trabe).'''
        for index in range(self.steps):
            ratio = (self.largest / self.smallest) ** (1.0 / (self.steps - 1))
            self.nearest(self.smallest * ratio ** index)


def smooth(k : float) -> float:
    '''Curva suave (smoothstep) de 0 a 1.'''
    k = max(0.0, min(1.0, k))
    return k * k * (3.0 - 2.0 * k)


def stepped(alpha : float, step : int) -> int:
    '''``alpha`` cuantizada a pasos de ``step`` (el backend pygame guarda una versión por opacidad).'''
    return max(0, min(255, round(alpha / step) * step))


class MoonLight(BackgroundLayer):
    '''La luz de la luna rota que va por delante de todo (patrón Observer sobre el estado del fondo): lo que
    tapa al mundo entero y por eso vive en el HUD del mundo, en coordenadas de pantalla, después de todo.

    Lee el estado de ``BrokenMoonBackdrop`` y dibuja dos cosas:

    - el destello blanco que se apaga cuando se rompe el reflejo (``shatter``): un velo de pantalla completa;
    - el resplandor final (``flare``): el halo cálido (textura de luz sumada, en aumento) que sale de la luna
      y, hacia el final, un velo de ``Config.ENDING_FADE_COLOR`` que sube hasta cubrir la pantalla, el mismo
      color con el que arranca el fundido hacia el final (``GameFlow.play_ending``).

    Los velos son ``VeilLayer`` (pantalla completa, como ``FadeTransition``); el halo es una imagen.
    '''

    FLASH_COLOR : Color = (244, 240, 255)

    moon : BrokenMoonBackdrop
    flash : VeilLayer
    veil : VeilLayer

    def __init__(self, moon : BrokenMoonBackdrop) -> None:
        super().__init__()
        self.moon = moon
        self.flash = VeilLayer(self.FLASH_COLOR)
        self.veil = VeilLayer(Config.ENDING_FADE_COLOR)

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        moon = self.moon
        flash = moon.flash_level
        progress = moon.flare_progress
        self.flash.alpha = stepped(T.SHATTER_FLASH_ALPHA * flash * flash, 5)
        self.veil.alpha = round(255 * smooth((progress - T.FLARE_VEIL_AT) / (1.0 - T.FLARE_VEIL_AT)))
        if flash <= 0.0 and progress <= 0.0:
            return
        renderer.reset_view()
        self.flash.draw(renderer, camera_offset)
        if progress > 0.0:
            self._draw_halo(renderer, progress)
        self.veil.draw(renderer, camera_offset)

    def _draw_halo(self, renderer : Renderer, progress : float) -> None:
        '''El halo cálido que crece desde la luna y se traga el mapa: tamaño en aumento (acelera) y opacidad que
        sube enseguida.'''
        moon = self.moon
        grow = progress ** 1.6
        low, high = T.FLARE_SIZE
        diameter = (low + (high - low) * grow) * moon.view_scale
        alpha = stepped(T.FLARE_ALPHA * smooth(progress / 0.5), T.ALPHA_STEP)
        if alpha <= 0:
            return
        halo = moon.glow.nearest(diameter)
        center = moon.moon_screen(renderer.size)
        renderer.draw(halo, center - Vector2(halo.get_size()) / 2, blend=BlendMode.ADD, tint=T.FLARE_TINT, alpha=alpha)
