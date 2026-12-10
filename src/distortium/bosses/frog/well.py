from __future__ import annotations

import math
from typing import ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.render.renderer import Renderer
from distortium.world.backdrops import FLOOR_3
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.sliding_layer import SlidingLayer


class WellSystem(BackgroundLayer):
    '''Controla los muros del pozo y la apertura hacia el cielo estrellado.'''

    ALPHA_STEP : int = 15
    _BEAM_CACHE : ClassVar[Surface | None] = None

    ceiling : SlidingLayer | None
    manage_ceiling : bool
    opening : float
    target_opening : float
    sky_opened : bool
    active : bool
    hits_taken : int

    def __init__(
            self,
            ceiling : SlidingLayer | None = None,
            initial_opening : float = T.WELL_INITIAL_OPENING,
            *,
            active : bool = True,
            manage_ceiling : bool = True
        ) -> None:
        super().__init__()
        self.ceiling = ceiling
        self.manage_ceiling = manage_ceiling
        self.opening = max(0.0, min(1.0, initial_opening))
        self.target_opening = self.opening
        self.sky_opened = False
        self.active = active
        self.hits_taken = 0

    @property
    def starlight_alpha(self) -> int:
        raw = 35 + 115 * self.opening
        return round(raw / self.ALPHA_STEP) * self.ALPHA_STEP

    def enter_well(self, instant : bool = False) -> None:
        self.active = True
        if instant and not self.sky_opened:
            self.opening = self.target_opening

    def widen(self) -> None:
        if self.sky_opened:
            return
        self.hits_taken += 1
        self.target_opening = min(
            T.WELL_MAX_OPENING_ALIVE,
            self.target_opening + T.WELL_OPENING_PER_HIT,
        )
        if self.ceiling is not None:
            span = max(1e-6, T.WELL_MAX_OPENING_ALIVE - T.WELL_INITIAL_OPENING)
            progress = max(0.0, min(1.0, (self.target_opening - T.WELL_INITIAL_OPENING) / span))
            lift = T.WELL_CEILING_LIFT * 0.45 * progress
            self.ceiling.slide(Vector2(0, -lift), 0.45)

    def open_sky(self, instant : bool = False) -> None:
        self.active = True
        self.sky_opened = True
        self.target_opening = 1.0
        if instant:
            self.opening = 1.0
        if self.ceiling is not None:
            duration = 0.0 if instant else T.WELL_SKY_OPEN_TIME
            self.ceiling.slide(Vector2(0, -T.WELL_CEILING_LIFT), duration)

    @override
    def update(self, dt : float) -> None:
        if self.manage_ceiling and self.ceiling is not None:
            self.ceiling.update(dt)
        if not self.active:
            return
        speed = T.WELL_OPEN_SPEED * (1.4 if self.sky_opened else 1.0)
        if self.opening < self.target_opening:
            self.opening = min(self.target_opening, self.opening + speed * dt)
        elif self.opening > self.target_opening:
            self.opening = max(self.target_opening, self.opening - speed * dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.active:
            return
        w = int(renderer.size.x)
        h = int(renderer.size.y)
        curtain_w = round((w * 0.42) * max(0.0, 1.0 - self.opening))
        if curtain_w > 0:
            wall_color = (*FLOOR_3.l0, 235)
            rim_color = (*FLOOR_3.l1, 200)
            renderer.fill_rect(Rect(0, 0, curtain_w, h), wall_color)
            renderer.fill_rect(Rect(w - curtain_w, 0, curtain_w, h), wall_color)
            rim = min(8, curtain_w)
            renderer.fill_rect(Rect(curtain_w - rim, 0, rim, h), rim_color)
            renderer.fill_rect(Rect(w - curtain_w, 0, rim, h), rim_color)

        gap_w = max(0, w - 2 * curtain_w)
        if gap_w > 0:
            beam = self._beam()
            alpha = self.starlight_alpha
            scale_x = gap_w / beam.get_width()
            x = (w - beam.get_width()) / 2
            steps = max(1, math.ceil(scale_x))
            strip_w = gap_w / steps
            start_x = curtain_w
            for i in range(steps):
                cx = start_x + (i + 0.5) * strip_w - beam.get_width() / 2
                renderer.draw(beam, Vector2(round(cx), 0), alpha=alpha, tint=FLOOR_3.accent)
            if steps == 1:
                _ = x

    @classmethod
    def _beam(cls) -> Surface:
        if cls._BEAM_CACHE is None:
            w, h = 160, 260
            surf = Surface((w, h), pygame.SRCALPHA)
            for y in range(h):
                fade = max(0.0, 1.0 - y / (h - 1))
                alpha = round(140 * (fade ** 1.7))
                pygame.draw.line(surf, (255, 255, 255, alpha), (0, y), (w - 1, y))
            cls._BEAM_CACHE = surf
        return cls._BEAM_CACHE
