from dataclasses import dataclass
from typing import ClassVar

import pygame
from pygame import Surface, Vector2

from distortium.shared.config import Config
from distortium.world.backdrops.backdrop_tuning import BackdropTuning as T
from distortium.world.backdrops.palettes import FLOOR_3, RGB, FloorPalette, palette_for
from distortium.world.backdrops.silhouette_builders import (
    build_floor_silhouettes,
    build_starry_sky,
)
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.base import Background
from distortium.world.background.gradient_layer import GradientLayer
from distortium.world.background.image_layer import ImageLayer
from distortium.world.background.sliding_layer import SlidingLayer


def _lerp_rgb(a: RGB, b: RGB, t: float) -> RGB:
    clamped = max(0.0, min(1.0, t))
    return (
        round(a[0] + (b[0] - a[0]) * clamped),
        round(a[1] + (b[1] - a[1]) * clamped),
        round(a[2] + (b[2] - a[2]) * clamped),
    )


def _build_vertical_gradient(height: int, stops: list[tuple[float, tuple[int, int, int, int]]]) -> Surface:
    column = Surface((1, max(1, height)), pygame.SRCALPHA)
    h = column.get_height()
    for y in range(h):
        pos = y / max(1, h - 1)
        left_pos, left_col = stops[0]
        right_pos, right_col = stops[-1]
        for idx in range(len(stops) - 1):
            if stops[idx][0] <= pos <= stops[idx + 1][0]:
                left_pos, left_col = stops[idx]
                right_pos, right_col = stops[idx + 1]
                break
        span = max(1e-6, right_pos - left_pos)
        t = (pos - left_pos) / span
        color = (
            round(left_col[0] + (right_col[0] - left_col[0]) * t),
            round(left_col[1] + (right_col[1] - left_col[1]) * t),
            round(left_col[2] + (right_col[2] - left_col[2]) * t),
            round(left_col[3] + (right_col[3] - left_col[3]) * t),
        )
        column.set_at((0, y), color)
    return column


@dataclass(frozen=True)
class BackdropStrips:
    '''Tiras procedurales pre-renderizadas en caché para un piso y tamaño.'''

    floor_id: int
    width: int
    height: int
    sky_gradient: Surface
    starry_sky: Surface | None
    horizon_fog: Surface
    darkness_gradient: Surface
    l4: Surface
    l3: Surface
    l2: Surface
    l0: Surface


class ProceduralBackdrop:
    '''Genera y cachea capas procedurales de fondo y primer plano para los pisos 1, 2 y 3.'''

    _CACHE: ClassVar[dict[tuple[int, int, int], BackdropStrips]] = {}

    palette: FloorPalette
    width: int
    height: int
    starry: bool
    horizon_y: int

    def __init__(
        self,
        floor: FloorPalette | int,
        width: int = Config.W_WIDTH,
        height: int = Config.W_HEIGHT,
        *,
        starry: bool | None = None,
        horizon_y: int | None = None,
    ) -> None:
        self.palette = floor if isinstance(floor, FloorPalette) else palette_for(floor)
        self.width = max(1, width)
        self.height = max(1, height)
        self.starry = (self.palette.floor_id == 3) if starry is None else starry
        self.horizon_y = round(self.height * T.HORIZON_RATIO) if horizon_y is None else horizon_y

    @classmethod
    def clear_cache(cls) -> None:
        cls._CACHE.clear()

    @classmethod
    def strips_for(
        cls,
        floor_id: int,
        width: int = Config.W_WIDTH,
        height: int = Config.W_HEIGHT,
        *,
        include_stars: bool = False,
    ) -> BackdropStrips:
        palette = palette_for(floor_id)
        return cls._get_or_build(palette, width, height, include_stars or floor_id == 3)

    def strips(self, *, starry: bool | None = None) -> BackdropStrips:
        want_stars = self.starry if starry is None else starry
        return self._get_or_build(self.palette, self.width, self.height, want_stars)

    def build_background(self, *, starry: bool | None = None) -> Background:
        want_stars = self.starry if starry is None else starry
        strips = self.strips(starry=want_stars)
        p = self.palette
        horizon = self.horizon_y
        fog_top = horizon - round(strips.horizon_fog.get_height() * T.FOG_OFFSET_RATIO)
        l3_top = round(self.height * T.L3_TOP_RATIO)
        l2_top = round(self.height * T.L2_BOTTOM_RATIO) - strips.l2.get_height()
        dark_top = horizon - round(self.height * 0.03)

        layers: list[BackgroundLayer] = [
            GradientLayer(strips.sky_gradient),
        ]
        if want_stars and strips.starry_sky is not None:
            layers.append(
                ImageLayer(
                    strips.starry_sky,
                    parallax=Vector2(T.STAR_PARALLAX),
                    offset=Vector2(0, 0),
                    repeat_x=True,
                    repeat_y=False,
                    tint=FLOOR_3.accent,
                )
            )
        layers.extend([
            ImageLayer(
                strips.l4,
                parallax=Vector2(T.L4_PARALLAX),
                offset=Vector2(0, horizon - strips.l4.get_height()),
                repeat_x=True,
                repeat_y=False,
                tint=p.l4,
            ),
            GradientLayer(strips.horizon_fog, top=fog_top, parallax_y=T.FOG_PARALLAX_Y),
            ImageLayer(
                strips.l3,
                parallax=Vector2(T.L3_PARALLAX),
                offset=Vector2(0, l3_top),
                repeat_x=True,
                repeat_y=False,
                tint=p.l3,
            ),
            ImageLayer(
                strips.l2,
                parallax=Vector2(T.L2_PARALLAX),
                offset=Vector2(0, l2_top),
                repeat_x=True,
                repeat_y=False,
                tint=p.l2,
            ),
            GradientLayer(strips.darkness_gradient, top=dark_top, parallax_y=T.DARKNESS_PARALLAX_Y),
        ])
        return Background(layers)

    def build_ceiling(self) -> SlidingLayer:
        strips = self.strips()
        near_layer = ImageLayer(
            strips.l0,
            parallax=Vector2(T.L0_PARALLAX),
            offset=Vector2(0, 0),
            repeat_x=True,
            repeat_y=False,
            tint=self.palette.l0,
        )
        return SlidingLayer(near_layer)

    def build_foreground(self) -> Background:
        return Background([self.build_ceiling()])

    def build(self, *, starry: bool | None = None) -> tuple[Background, Background]:
        return self.build_background(starry=starry), self.build_foreground()

    @classmethod
    def _get_or_build(
        cls,
        palette: FloorPalette,
        width: int,
        height: int,
        include_stars: bool,
    ) -> BackdropStrips:
        key = (palette.floor_id, width, height)
        cached = cls._CACHE.get(key)
        strip_w = max(T.MIN_STRIP_WIDTH, width)
        if cached is not None:
            if include_stars and cached.starry_sky is None:
                stars = build_starry_sky(palette.floor_id, strip_w, height)
                cached = BackdropStrips(
                    floor_id=cached.floor_id,
                    width=cached.width,
                    height=cached.height,
                    sky_gradient=cached.sky_gradient,
                    starry_sky=stars,
                    horizon_fog=cached.horizon_fog,
                    darkness_gradient=cached.darkness_gradient,
                    l4=cached.l4,
                    l3=cached.l3,
                    l2=cached.l2,
                    l0=cached.l0,
                )
                cls._CACHE[key] = cached
            return cached

        sky_gradient = _build_vertical_gradient(
            height,
            [
                (0.0, (*palette.sky_top, 255)),
                (0.42, (*palette.sky_mid, 255)),
                (0.68, (*palette.sky_horizon, 255)),
                (1.0, (*palette.l1, 255)),
            ],
        )
        fog_h = max(24, round(height * T.FOG_HEIGHT_RATIO))
        horizon_fog = _build_vertical_gradient(
            fog_h,
            [
                (0.0, (*palette.fog, 0)),
                (0.45, (*palette.fog, 210)),
                (0.75, (*palette.fog, 140)),
                (1.0, (*palette.fog, 0)),
            ],
        )
        dark_h = max(32, round(height * T.DARKNESS_HEIGHT_RATIO))
        dark_rgb = _lerp_rgb(palette.l1, palette.ground_tint, 0.5)
        darkness_gradient = _build_vertical_gradient(
            dark_h,
            [
                (0.0, (*dark_rgb, 0)),
                (0.55, (*dark_rgb, 130)),
                (1.0, (*dark_rgb, 240)),
            ],
        )
        starry_sky = build_starry_sky(palette.floor_id, strip_w, height) if include_stars else None

        l4_h = max(48, round(height * T.L4_HEIGHT_RATIO))
        l3_h = max(48, round(height * T.L3_HEIGHT_RATIO))
        l2_h = max(48, round(height * T.L2_HEIGHT_RATIO))
        l0_h = max(48, round(height * T.L0_HEIGHT_RATIO))

        l4, l3, l2, l0 = build_floor_silhouettes(palette.floor_id, strip_w, l4_h, l3_h, l2_h, l0_h)
        strips = BackdropStrips(
            floor_id=palette.floor_id,
            width=width,
            height=height,
            sky_gradient=sky_gradient,
            starry_sky=starry_sky,
            horizon_fog=horizon_fog,
            darkness_gradient=darkness_gradient,
            l4=l4,
            l3=l3,
            l2=l2,
            l0=l0,
        )
        cls._CACHE[key] = strips
        return strips
