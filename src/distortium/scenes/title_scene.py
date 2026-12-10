from __future__ import annotations

import math
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Vector2
from pygame.event import Event

from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.render.renderer import Color, Renderer
from distortium.scenes.scene import Scene
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.particle_tuning import ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


class TitleScene(Scene):
    '''Pantalla de título oscura con epígrafe y navegación por teclado y mouse.'''

    BG_COLOR: Color = (10, 8, 14)
    CARD_BG: Color = (18, 15, 24, 235)
    CARD_BORDER: Color = (68, 58, 76, 230)
    ACCENT: Color = (200, 55, 45)
    BONE: Color = (232, 226, 214)
    MUTED: Color = (146, 138, 152)
    OPTION_BG: Color = (28, 24, 36, 220)
    OPTION_ACTIVE_BG: Color = (46, 28, 36, 240)
    OPTIONS: tuple[str, ...] = ("Jugar", "Salir")
    EPIGRAPH: str = "«El sonido verdadero resuena; lo falso se deshace en niebla.»"
    HINT: str = "W/S o Flechas: elegir   Enter/Espacio o Clic: aceptar   Esc: salir"

    flow: GameFlow
    selected_index: int
    option_rects: list[Rect]
    _time: float
    _particles: AmbientParticleLayer

    def __init__(self, flow: GameFlow) -> None:
        super().__init__()
        self.flow = flow
        self.selected_index = 0
        self._time = 0.0
        self._particles = AmbientParticleLayer(VfxLibrary(flow.assets), ParticleTuning.TITLE)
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
                self.flow.quit_game()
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
        self._particles.update(dt)

    @override
    def draw(self, renderer: Renderer) -> None:
        renderer.reset_view()
        size = renderer.size
        width, height = int(size.x), int(size.y)
        renderer.fill_rect(Rect(0, 0, width, height), self.BG_COLOR)
        self._draw_mist_backdrop(renderer, width, height)
        self._particles.draw(renderer, Vector2())

        card_w, card_h = min(680, width - 80), min(430, height - 80)
        card = Rect((width - card_w) // 2, (height - card_h) // 2, card_w, card_h)
        renderer.fill_rect(Rect(card.x - 2, card.y - 2, card.width + 4, card.height + 4), self.CARD_BORDER)
        renderer.fill_rect(card, self.CARD_BG)
        renderer.fill_rect(Rect(card.x + 60, card.y + 118, card.width - 120, 2), (*self.ACCENT, 210))

        cx = width / 2
        renderer.draw_text("DISTORTIUM", Vector2(cx, card.y + 42), size=56, color=self.BONE, align="center")
        renderer.draw_text(self.EPIGRAPH, Vector2(cx, card.y + 136), size=20, color=self.MUTED, align="center")

        self.option_rects = self._build_option_rects()
        for index, label in enumerate(self.OPTIONS):
            rect = self.option_rects[index]
            selected = index == self.selected_index
            bg = self.OPTION_ACTIVE_BG if selected else self.OPTION_BG
            border = (*self.ACCENT, 240) if selected else self.CARD_BORDER
            renderer.fill_rect(Rect(rect.x - 1, rect.y - 1, rect.width + 2, rect.height + 2), border)
            renderer.fill_rect(rect, bg)
            text_color = self.BONE if selected else self.MUTED
            renderer.draw_text(label, Vector2(rect.centerx, rect.y + 12), size=26, color=text_color, align="center")

        renderer.draw_text(self.HINT, Vector2(cx, height - 38), size=16, color=self.MUTED, align="center")

    def _build_option_rects(self) -> list[Rect]:
        cx = int(self.flow.viewport.x // 2)
        cy = int(self.flow.viewport.y // 2) + 28
        btn_w, btn_h, gap = 240, 48, 16
        return [
            Rect(cx - btn_w // 2, cy + index * (btn_h + gap), btn_w, btn_h)
            for index in range(len(self.OPTIONS))
        ]

    def _move(self, delta: int) -> None:
        self.selected_index = (self.selected_index + delta) % len(self.OPTIONS)
        SoundBank.shared().play(SoundCue.UI_MOVE)

    def _activate(self, index: int) -> None:
        SoundBank.shared().play(SoundCue.UI_ACCEPT)
        option = self.OPTIONS[index]
        if option == "Jugar":
            self.flow.start_intro()
        elif option == "Salir":
            self.flow.quit_game()

    def _draw_mist_backdrop(self, renderer: Renderer, width: int, height: int) -> None:
        for band in range(4):
            y = int(height * (0.2 + band * 0.2) + math.sin(self._time * 0.6 + band) * 14)
            band_h = max(32, height // 10)
            renderer.fill_rect(Rect(0, y, width, band_h), (232, 226, 214, 10 + band * 4))
