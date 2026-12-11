from __future__ import annotations

import math
from collections.abc import Callable
from enum import StrEnum
from typing import override

import pygame
from pygame import Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_light import GlowLadder, MoonLight, smooth, stepped
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.world.background.background_layer import BackgroundLayer


class BackdropEvent(StrEnum):
    '''Lo que el fondo de la luna rota avisa a quien escuche (patrón Observer): el sonido y la cámara se
    enganchan aquí, igual que con ``ShardEvent``.'''
    SHATTERED = "shattered"     # el reflejo se rompió en pedazos
    FLARED = "flared"           # la luna empezó a resplandecer (murió la rana)


BackdropListener = Callable[[BackdropEvent], None]


class BrokenMoonBackdrop(BackgroundLayer):
    '''El fondo de la arena del jefe 3: el vacío violeta con la luna rota en la distancia (``fondo_luna_rota.png``,
    del tamaño de la pantalla) y las paredes del pozo en silueta.

    Es una capa de fondo (``BackgroundLayer``) que va al final de las del piso, encima de ellas: empieza
    invisible (``level`` 0) y toma la arena con ``reveal`` cuando se rompe el reflejo, con un fundido corto
    (bajo el destello). En el desafío está desde el principio (``reveal(instant=True)``). Toda su imagen es el PNG;
    la vida que tiene sale de dibujarlo bien: un vaivén muy lento y un leve parallax con la cámara, y un
    brillo suave que late en la luna (la textura de luz de ``vfx/particulas/luz.png``, sumada).

    Hace tres cosas, cada una un método (con su ``BackdropEvent`` para el sonido y la cámara):

    - ``reveal``: el fondo toma la arena;
    - ``shatter``: el reflejo se rompe, un destello blanco que se apaga (lo dibuja ``MoonLight``);
    - ``flare``: la rana murió. La luna resplandece como una estrella fugaz y su luz crece hasta cubrir la
      pantalla entera en ``T.FLARE_TIME`` s: primero el propio fondo se ilumina y la luna se hincha en un
      halo, y hacia el final sube un velo de la luz cálida del amanecer. Cuando la pantalla queda cubierta
      (``covered``) el nivel puede completarse: ``GameFlow.play_ending`` sigue desde ese mismo color.

    El brillo del resplandor que va por delante de todo (y los velos) no se dibuja aquí sino en ``overlay``
    (``MoonLight``), una capa del HUD del mundo: tiene que tapar también a la rana, los pedazos y la interfaz.

    Se adapta al zoom de la cámara: toma de ``Renderer.logical_size`` la escena visible y se escala (cuantizado,
    se reconstruye pocas veces) para cubrirla con un margen. Guarda dónde dibujó la luna para que el halo
    salga de ahí (``moon_screen``).
    '''

    IMAGE : str = "sprites/rana/luna/fondo_luna_rota.png"
    GLOW_IMAGE : str = "vfx/particulas/luz.png"
    SCALE_STEP : float = 0.02
    MARGIN : tuple[int, int] = T.BACKDROP_MARGIN
    GLOW_ALPHA_STEP : int = 17          # el brillo en reposo es chico: admite pasos finos
    GLOW_SMALLEST : int = 256
    GLOW_LARGEST : int = 1500

    image : Surface
    glow : GlowLadder
    anchor : Vector2                    # desplazamiento de cámara con el que la arena queda centrada (sin parallax)
    level : float                       # 0 invisible .. 1 del todo
    target : float
    elapsed : float
    flash_time : float                  # s desde el destello de la rotura (``inf``: sin destello)
    flare_time : float | None           # s desde que empezó el resplandor final (``None``: todavía no)
    listeners : list[BackdropListener]
    overlay : MoonLight
    view_scale : float                  # pantalla / escena visible, del último dibujo
    moon_logical : Vector2 | None       # dónde quedó la luna en la escena visible, del último dibujo
    _scaled : Surface
    _scale : float

    def __init__(self, image : Surface, glow_image : Surface, anchor : Vector2 | None = None, visible : bool = False) -> None:
        super().__init__()
        self.image = image
        self.glow = GlowLadder(glow_image, self.GLOW_SMALLEST, self.GLOW_LARGEST)
        self.anchor = Vector2(anchor) if anchor is not None else Vector2(0, 0)
        self.level = 1.0 if visible else 0.0
        self.target = self.level
        self.elapsed = 0.0
        self.flash_time = math.inf
        self.flare_time = None
        self.listeners = []
        self.overlay = MoonLight(self)
        self.view_scale = 1.0
        self.moon_logical = None
        self._scaled = image
        self._scale = 1.0

    @classmethod
    def load(cls, assets : AssetManager, anchor : Vector2 | None = None, visible : bool = False) -> BrokenMoonBackdrop:
        return cls(assets.load_image(cls.IMAGE), assets.load_image(cls.GLOW_IMAGE), anchor, visible)

    # ------------------------------------------------------------------ consultas

    @property
    def visible(self) -> bool:
        return self.level > 0.0

    @property
    def flaring(self) -> bool:
        return self.flare_time is not None

    @property
    def flare_progress(self) -> float:
        '''0 antes del resplandor .. 1 con la pantalla cubierta.'''
        return 0.0 if self.flare_time is None else min(1.0, self.flare_time / T.FLARE_TIME)

    @property
    def covered(self) -> bool:
        '''El resplandor terminó: la luz cubre la pantalla entera.'''
        return self.flare_time is not None and self.flare_time >= T.FLARE_TIME

    @property
    def flash_level(self) -> float:
        '''1 en el instante de la rotura .. 0 cuando el destello se apagó.'''
        return max(0.0, 1.0 - self.flash_time / T.SHATTER_FLASH_TIME)

    def moon_screen(self, size : Vector2) -> Vector2:
        '''Dónde está la luna en la pantalla (``size``): donde se dibujó por última vez, o el centro.'''
        if self.moon_logical is None:
            return Vector2(size) / 2
        return self.moon_logical * self.view_scale

    # ------------------------------------------------------------------ eventos

    def subscribe(self, listener : BackdropListener) -> None:
        self.listeners.append(listener)

    def _emit(self, event : BackdropEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    # ------------------------------------------------------------------ órdenes

    def reveal(self, instant : bool = False) -> None:
        '''El fondo de la luna toma la arena (con ``instant``, de golpe).'''
        self.target = 1.0
        if instant:
            self.level = 1.0

    def shatter(self, instant : bool = False) -> None:
        '''El reflejo se rompe: destello que se apaga y aviso. Con ``instant`` (la pelea ya empezada bajo un
        fundido) no hay destello ni aviso.'''
        if instant:
            return
        self.flash_time = 0.0
        self._emit(BackdropEvent.SHATTERED)

    def flare(self) -> None:
        '''Empieza el resplandor final (una sola vez). Prepara los halos de antemano.'''
        if self.flare_time is not None:
            return
        self.glow.prepare()
        self.flare_time = 0.0
        self._emit(BackdropEvent.FLARED)

    # ------------------------------------------------------------------ simulación

    @override
    def update(self, dt : float) -> None:
        self.elapsed += dt
        if self.flash_time != math.inf:
            self.flash_time += dt
        if self.flare_time is not None:
            self.flare_time = min(T.FLARE_TIME, self.flare_time + dt)
        step = dt / T.BACKDROP_FADE_TIME
        if self.level < self.target:
            self.level = min(self.target, self.level + step)

    # ------------------------------------------------------------------ dibujo

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.level <= 0.0:
            return
        logical = renderer.logical_size
        image, scale = self._cover(logical)
        origin = self._origin(logical, image, camera_offset)
        self.view_scale = renderer.size.x / logical.x
        self.moon_logical = origin + Vector2(T.MOON_CENTER) * scale
        alpha = round(255 * smooth(self.level))
        renderer.draw(image, Vector2(round(origin.x), round(origin.y)), alpha=alpha)
        if self.level < 1.0:
            return                          # tomando la arena: todavía sin brillos
        progress = self.flare_progress
        if progress > 0.0:
            self._draw_flare(renderer, image, origin, scale, progress)
        else:
            self._draw_breath(renderer, scale)

    def _cover(self, logical : Vector2) -> tuple[Surface, float]:
        '''El PNG escalado (por pasos de ``SCALE_STEP``) para cubrir la escena visible con margen.'''
        margin_x, margin_y = self.MARGIN
        need = max((logical.x + 2 * margin_x) / self.image.get_width(), (logical.y + 2 * margin_y) / self.image.get_height())
        scale = round(max(1.0, math.ceil(need / self.SCALE_STEP - 1e-9) * self.SCALE_STEP), 3)
        if scale != self._scale:
            width, height = round(self.image.get_width() * scale), round(self.image.get_height() * scale)
            self._scaled = self.image if scale == 1.0 else pygame.transform.smoothscale(self.image, (width, height))
            self._scale = scale
        return self._scaled, self._scale

    def _origin(self, logical : Vector2, image : Surface, camera_offset : Vector2) -> Vector2:
        '''La esquina de arriba a la izquierda del dibujo: centrado a lo ancho y pegado arriba (el vacío de abajo
        sobra), más el vaivén lento y el parallax de la cámara (acotados al margen).'''
        margin_x, margin_y = self.MARGIN
        drift_x, drift_y = T.BACKDROP_DRIFT
        period_x, period_y = T.BACKDROP_DRIFT_PERIOD
        shift = Vector2(math.sin(self.elapsed * 2 * math.pi / period_x) * drift_x,
                        math.sin(self.elapsed * 2 * math.pi / period_y + 1.1) * drift_y)
        shift -= (camera_offset - self.anchor) * T.BACKDROP_PARALLAX
        shift.x = max(-margin_x + 1.0, min(margin_x - 1.0, shift.x))
        shift.y = max(-margin_y + 1.0, min(margin_y - 1.0, shift.y))
        return Vector2((logical.x - image.get_width()) / 2 + shift.x, -margin_y + shift.y)

    def _draw_breath(self, renderer : Renderer, scale : float) -> None:
        '''El brillo suave que late en la luna (en reposo).'''
        assert self.moon_logical is not None
        beat = math.sin(self.elapsed * 2 * math.pi / T.MOON_GLOW_BREATH_PERIOD)
        alpha = stepped(T.MOON_GLOW_BASE + T.MOON_GLOW_BREATH * beat, self.GLOW_ALPHA_STEP)
        halo = self.glow.nearest(T.MOON_GLOW_SIZE * scale)
        renderer.draw(halo, self.moon_logical - Vector2(halo.get_size()) / 2, blend=BlendMode.ADD,
                      tint=T.MOON_GLOW_TINT, alpha=alpha)

    def _draw_flare(self, renderer : Renderer, image : Surface, origin : Vector2, scale : float, progress : float) -> None:
        '''El resplandor por detrás de todo: el propio fondo se ilumina (el dibujo, sumado a sí mismo) y la luna se
        hincha en un halo violeta pálido que prende de golpe (la luna "se enciende" como una estrella fugaz).'''
        assert self.moon_logical is not None
        ignite = smooth(progress / T.FLARE_IGNITE)
        lit = stepped(T.FLARE_LIT_ALPHA * smooth(progress / 0.8), T.ALPHA_STEP)
        if lit > 0:
            renderer.draw(image, Vector2(round(origin.x), round(origin.y)), blend=BlendMode.ADD, alpha=lit)
        diameter = (T.MOON_GLOW_SIZE + (T.FLARE_SIZE[1] * 0.55 - T.MOON_GLOW_SIZE) * progress ** 1.3) * scale
        alpha = stepped(max(T.MOON_GLOW_BASE, 255 * ignite), T.ALPHA_STEP)
        halo = self.glow.nearest(diameter)
        renderer.draw(halo, self.moon_logical - Vector2(halo.get_size()) / 2, blend=BlendMode.ADD,
                      tint=T.MOON_GLOW_TINT, alpha=alpha)
