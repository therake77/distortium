from __future__ import annotations

from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Vector2
from pygame.event import Event

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.render.renderer import Color, Renderer
from distortium.scenes.scene import Scene

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class PauseScene(Scene):
    '''Superposición translúcida de pausa sobre la escena congelada debajo.'''

    OPAQUE: bool = False

    SCRIM: Color = (8, 6, 12, 185)
    CARD_BG: Color = (18, 15, 24, 240)
    CARD_BORDER: Color = (76, 68, 86, 235)
    ACCENT: Color = (200, 55, 45)
    BONE: Color = (232, 226, 214)
    MUTED: Color = (146, 138, 152)
    OPTION_BG: Color = (28, 24, 36, 225)
    OPTION_ACTIVE_BG: Color = (46, 28, 36, 245)
    OPTIONS: tuple[str, ...] = ("Continuar", "Reiniciar", "Menú")

    flow: GameFlow
    underlying: Scene | None
    selected_index: int
    option_rects: list[Rect]

    def __init__(self, flow: GameFlow, underlying: Scene | None = None) -> None:
        super().__init__()
        self.flow = flow
        self.underlying = underlying
        self.selected_index = 0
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
                self.flow.resume()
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
        pass

    @override
    def draw(self, renderer: Renderer) -> None:
        if self.underlying is not None:
            self.underlying.draw(renderer)
        renderer.reset_view()
        size = renderer.size
        width, height = int(size.x), int(size.y)
        renderer.fill_rect(Rect(0, 0, width, height), self.SCRIM)

        card_w, card_h = 360, 310
        card = Rect((width - card_w) // 2, (height - card_h) // 2, card_w, card_h)
        renderer.fill_rect(Rect(card.x - 2, card.y - 2, card.width + 4, card.height + 4), self.CARD_BORDER)
        renderer.fill_rect(card, self.CARD_BG)
        renderer.draw_text("PAUSA", Vector2(width / 2, card.y + 28), size=34, color=self.BONE, align="center")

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
        top = int(self.flow.viewport.y // 2) - 52
        btn_w, btn_h, gap = 240, 44, 14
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
        if option == "Continuar":
            self.flow.resume()
        elif option == "Reiniciar":
            self.flow.restart_level()
        elif option == "Menú":
            self.flow.return_to_title()
