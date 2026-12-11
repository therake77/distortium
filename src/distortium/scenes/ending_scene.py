from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2
from pygame.event import Event

from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.scenes.scene import Scene

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


@dataclass(frozen=True)
class _Star:
    x_ratio: float
    y_ratio: float
    size: int
    speed: float
    phase: float


class EndingScene(Scene):
    '''Cielo de estrellas al abrirse el pozo: transición luminosa hacia las viñetas finales.'''

    SKY_TOP: Color = (6, 8, 22)
    SKY_BOTTOM: Color = (16, 22, 48)
    STARLIGHT: Color = (255, 246, 216)
    SILHOUETTE: Color = (0, 0, 0)
    MUTED: Color = (182, 186, 206)
    AUTO_ADVANCE_TIME: float = 6.0
    STAR_COUNT: int = 84
    BG_IMAGE: ClassVar[str] = "vignettes/story/ending/final_00_cielo_pozo_bg.png"
    PROFESSOR_IMAGE: ClassVar[str] = "vignettes/story/ending/final_00_profesor_cielo.png"

    flow: GameFlow
    stars: tuple[_Star, ...]
    _time: float
    _advanced: bool
    _scaled: dict[tuple[str, int, int], Surface | None]

    def __init__(self, flow: GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self._time = 0.0
        self._advanced = False
        self._scaled = {}
        rng = random.Random(440)
        self.stars = tuple(
            _Star(
                x_ratio=rng.random(),
                y_ratio=rng.uniform(0.04, 0.74),
                size=rng.choice((2, 2, 3, 4)),
                speed=rng.uniform(1.2, 3.4),
                phase=rng.uniform(0.0, math.tau),
            )
            for _ in range(self.STAR_COUNT)
        )

    @override
    def handle_event(self, event: Event) -> None:
        if not self.input_enabled or self._advanced:
            return
        if (
            event.type == pygame.KEYDOWN
            and event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z, pygame.K_ESCAPE)
        ) or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
            self._advance()

    @override
    def update(self, dt: float) -> None:
        self._time += dt
        if not self._advanced and self._time >= self.AUTO_ADVANCE_TIME:
            self._advance()

    @override
    def draw(self, renderer: Renderer) -> None:
        renderer.reset_view()
        size = renderer.size
        width, height = int(size.x), int(size.y)
        if self._supports_story_art():
            self._draw_story_sky(renderer, width, height)
        else:
            self._draw_procedural_sky(renderer, width, height)

        text_alpha = max(0, min(255, round(255 * min(1.0, self._time / 1.2))))
        renderer.draw_text(
            "El cielo entero. La, 440 hercios.",
            Vector2(width / 2, height * 0.12),
            size=30,
            color=self.STARLIGHT,
            align="center",
            alpha=text_alpha,
        )
        renderer.draw_text(
            "Pulsa Enter, Espacio o Clic para continuar",
            Vector2(width / 2, height - 42),
            size=16,
            color=self.MUTED,
            align="center",
            alpha=text_alpha,
        )

    def _supports_story_art(self) -> bool:
        root = self.flow.assets.root
        return (root / self.BG_IMAGE).is_file() and (root / self.PROFESSOR_IMAGE).is_file()

    def _draw_story_sky(self, renderer: Renderer, width: int, height: int) -> None:
        renderer.fill_rect(Rect(0, 0, width, height), self.SKY_TOP)
        ease = max(0.0, min(1.0, self._time / self.AUTO_ADVANCE_TIME))
        bg = self._load_scaled(self.BG_IMAGE, height, width)
        if bg is not None:
            scale = round(1.05 - 0.05 * ease, 2)
            renderer.draw(bg, Vector2(0.0, 0.0), scale=scale)

        glow = self._load_scaled("vfx/particulas/luz.png", 18, 18)
        if glow is not None:
            for star in self.stars[:10]:
                if not (0.24 <= star.x_ratio <= 0.76 and 0.16 <= star.y_ratio <= 0.48):
                    continue
                twinkle = 0.35 + 0.65 * abs(math.sin(self._time * star.speed + star.phase))
                renderer.draw(
                    glow,
                    Vector2(star.x_ratio * width - 9, star.y_ratio * height - 9),
                    blend=BlendMode.ADD,
                    tint=self.STARLIGHT,
                    alpha=max(20, min(140, round(130 * twinkle))),
                )

        prof = self._load_scaled(self.PROFESSOR_IMAGE, max(1, int(height * 0.44)))
        if prof is not None:
            scale = round(1.0 + 0.03 * ease, 2)
            px = width * 0.46 - prof.get_width() * 0.5
            py = height * 0.96 - prof.get_height() + 4.0 * (1.0 - ease)
            glow = self._load_scaled("vfx/particulas/luz.png", 140, 140)
            if glow is not None:
                renderer.draw(
                    glow,
                    Vector2(px - 10, py - 24),
                    blend=BlendMode.ADD,
                    tint=self.STARLIGHT,
                    alpha=65,
                )
            renderer.draw(prof, Vector2(px, py), scale=scale)

    def _draw_procedural_sky(self, renderer: Renderer, width: int, height: int) -> None:
        renderer.fill_rect(Rect(0, 0, width, height), self.SKY_TOP)
        renderer.fill_rect(Rect(0, height // 2, width, height - height // 2), (*self.SKY_BOTTOM, 150))

        for star in self.stars:
            twinkle = 0.55 + 0.45 * math.sin(self._time * star.speed + star.phase)
            alpha = max(60, min(255, round(255 * twinkle)))
            x = int(star.x_ratio * width)
            y = int(star.y_ratio * height)
            renderer.fill_rect(Rect(x, y, star.size, star.size), (*self.STARLIGHT, alpha))

        ground_y = int(height * 0.78)
        renderer.fill_rect(Rect(0, ground_y, width, height - ground_y), self.SILHOUETTE)
        well_w = min(380, width // 3)
        renderer.fill_rect(Rect(0, ground_y - 36, (width - well_w) // 2, 36), self.SILHOUETTE)
        renderer.fill_rect(Rect((width + well_w) // 2, ground_y - 36, width, 36), self.SILHOUETTE)

        px = width // 2 - 12
        renderer.fill_rect(Rect(px, ground_y - 68, 24, 68), self.SILHOUETTE)
        renderer.fill_rect(Rect(px + 9, ground_y - 54, 6, 24), self.STARLIGHT)

    def _load_scaled(self, name: str, target_height: int, target_width: int = 0) -> Surface | None:
        key = (name, target_height, target_width)
        if key not in self._scaled:
            if not (self.flow.assets.root / name).is_file():
                self._scaled[key] = None
            else:
                try:
                    raw = self.flow.assets.load_image(name)
                except pygame.error:
                    self._scaled[key] = None
                else:
                    w = target_width if target_width > 0 else max(1, round(raw.get_width() * (target_height / raw.get_height())))
                    self._scaled[key] = pygame.transform.smoothscale(raw, (w, target_height))
        return self._scaled[key]

    def _advance(self) -> None:
        if self._advanced:
            return
        self._advanced = True
        self.flow.start_ending_vignettes()
