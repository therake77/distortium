from __future__ import annotations

import math
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Vector2
from pygame.event import Event

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.render.renderer import Color, Renderer
from distortium.scenes.scene import Scene

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class GameOverScene(Scene):
    '''Pantalla de derrota en niebla pálida: reintentar desde el checkpoint o volver al título.'''

    BG_COLOR: Color = (24, 22, 28)
    MIST_COLOR: Color = (232, 226, 214)
    CARD_BG: Color = (18, 16, 22, 230)
    CARD_BORDER: Color = (110, 104, 112, 220)
    ACCENT: Color = (200, 55, 45)
    BONE: Color = (232, 226, 214)
    MUTED: Color = (156, 150, 158)
    OPTION_BG: Color = (32, 29, 38, 220)
    OPTION_ACTIVE_BG: Color = (54, 34, 40, 240)
    OPTIONS: tuple[str, ...] = ("Reintentar", "Menú")

    flow: GameFlow
    selected_index: int
    option_rects: list[Rect]
    _time: float

    def __init__(self, flow: GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.selected_index = 0
        self._time = 0.0
        self.option_rects = self._build_option_rects()

    @override
    def handle_event(self, event: Event) -> None:
        if not self.input_enabled:
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._move(-1)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._move(1)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_z):
                self._activate(self.selected_index)
            elif event.key == pygame.K_ESCAPE:
                self.flow.return_to_title()
        elif event.type == pygame.MOUSEMOTION:
            for index, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    if self.selected_index != index:
                        self.selected_index = index
                        SoundBank.shared().play(SoundCue.UI_MOVE)
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for index, rect in enumerate(self.option_rects):
                if rect.collidepoint(event.pos):
                    self.selected_index = index
                    self._activate(index)
                    break

    @override
    def update(self, dt: float) -> None:
        self._time += dt

    @override
    def draw(self, renderer: Renderer) -> None:
        renderer.reset_view()
        size = renderer.size
        width, height = int(size.x), int(size.y)
        renderer.fill_rect(Rect(0, 0, width, height), self.BG_COLOR)
        for band in range(5):
            y = int(height * (0.15 + band * 0.17) + math.sin(self._time * 0.8 + band * 1.1) * 16)
            renderer.fill_rect(Rect(0, y, width, 46), (*self.MIST_COLOR, 14 + band * 4))

        card_w, card_h = min(560, width - 80), 330
        card = Rect((width - card_w) // 2, (height - card_h) // 2, card_w, card_h)
        renderer.fill_rect(Rect(card.x - 2, card.y - 2, card.width + 4, card.height + 4), self.CARD_BORDER)
        renderer.fill_rect(card, self.CARD_BG)

        cx = width / 2
        renderer.draw_text("CEDIÓ A LA NIEBLA", Vector2(cx, card.y + 34), size=40, color=self.MIST_COLOR, align="center")
        renderer.draw_text(
            "La niebla pálida cubre el pasillo, pero el tono persiste.",
            Vector2(cx, card.y + 94),
            size=19,
            color=self.MUTED,
            align="center",
        )

        self.option_rects = self._build_option_rects()
        for index, label in enumerate(self.OPTIONS):
            rect = self.option_rects[index]
            selected = index == self.selected_index
            border = (*self.ACCENT, 240) if selected else self.CARD_BORDER
            bg = self.OPTION_ACTIVE_BG if selected else self.OPTION_BG
            renderer.fill_rect(Rect(rect.x - 1, rect.y - 1, rect.width + 2, rect.height + 2), border)
            renderer.fill_rect(rect, bg)
            color = self.BONE if selected else self.MUTED
            renderer.draw_text(label, Vector2(rect.centerx, rect.y + 10), size=24, color=color, align="center")

    def _build_option_rects(self) -> list[Rect]:
        cx = int(self.flow.viewport.x // 2)
        top = int(self.flow.viewport.y // 2) + 8
        btn_w, btn_h, gap = 240, 46, 16
        return [
            Rect(cx - btn_w // 2, top + index * (btn_h + gap), btn_w, btn_h)
            for index in range(len(self.OPTIONS))
        ]

    def _move(self, delta: int) -> None:
        self.selected_index = (self.selected_index + delta) % len(self.OPTIONS)
        SoundBank.shared().play(SoundCue.UI_MOVE)

    def _activate(self, index: int) -> None:
        SoundBank.shared().play(SoundCue.UI_ACCEPT)
        option = self.OPTIONS[index]
        if option == "Reintentar":
            self.flow.retry_level()
        elif option == "Menú":
            self.flow.return_to_title()
