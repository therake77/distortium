from __future__ import annotations

import math
from typing import Any, Protocol, override

from pygame import Rect, Vector2

from distortium.entities.health import Health
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.ui.hud_sprites import HudSprites
from distortium.ui.provisional_hud import BossReadout
from distortium.world.background.background_layer import BackgroundLayer


class ResonanceReadout(Protocol):
    '''Lectura mínima de resonancia para los indicadores de notas y carga.'''

    @property
    def chain(self) -> int: ...


class CombatReadout(Protocol):
    '''Lectura del kit del jugador para el HUD: medidor de Armonía y recarga de la esquiva.'''

    @property
    def harmony_fraction(self) -> float: ...

    @property
    def dodge_ready(self) -> bool: ...

    @property
    def hurt_flash(self) -> float: ...


class Hud(BackgroundLayer):
    '''HUD principal del juego: vida del jugador, resonancia, carga de onda y barra del jefe.'''

    MARGIN: int = 24
    PIP: int = 14
    PIP_GAP: int = 6
    PIP_OUTLINE: int = 2
    NOTE_LABELS: tuple[str, ...] = ("La", "Si", "Do#", "Mi")
    NOTE_SIZE: tuple[int, int] = (34, 20)
    NOTE_GAP: int = 6
    CHARGE_SIZE: tuple[int, int] = (154, 6)
    BAR_SIZE: tuple[int, int] = (560, 8)
    BAR_OUTLINE: int = 3
    BAR_BOTTOM: int = 30
    MARKER_SIZE: tuple[int, int] = (2, 18)

    FULL: Color = (232, 226, 214)
    BOSS: Color = (226, 220, 212)
    REGEN: Color = (196, 52, 52)
    GOLD: Color = (242, 206, 116)
    GOLD_GLOW: Color = (255, 224, 140, 95)
    NOTE_OFF_BG: Color = (24, 20, 30, 210)
    NOTE_OFF_TEXT: Color = (130, 124, 136)
    NOTE_ON_BG: Color = (232, 226, 214, 235)
    NOTE_ON_TEXT: Color = (18, 14, 22)
    CHARGE_BG: Color = (22, 18, 28, 220)
    CHARGE_BORDER: Color = (72, 66, 80, 220)
    LOW_HEALTH: Color = (214, 52, 52)
    PIP_PULSE_PERIOD: float = 0.6
    HARMONY_SIZE: tuple[int, int] = (154, 8)
    DODGE_SIZE: int = 10
    VIGNETTE_EDGE: int = 70
    VIGNETTE_COLOR: tuple[int, int, int] = (190, 20, 20)
    VIGNETTE_MAX_ALPHA: int = 130
    REGEN_PHASES: frozenset[str] = frozenset({"susurros", "regeneracion"})

    health: Health
    sprites: HudSprites
    boss: BossReadout | None
    threshold: float
    resonance: Any | None
    wave_charge: float
    combat: CombatReadout | None
    time: float

    def __init__(
            self,
            health: Health,
            sprites: HudSprites,
            boss: BossReadout | None = None,
            threshold: float = 0.5,
            resonance: Any | None = None,
            wave_charge: float = 0.0,
            combat: CombatReadout | None = None,
        ) -> None:
        self.health = health
        self.sprites = sprites
        self.boss = boss
        self.threshold = threshold
        self.resonance = resonance
        self.wave_charge = wave_charge
        self.combat = combat
        self.time = 0.0

    @override
    def update(self, dt: float) -> None:
        self.time += dt

    @property
    def low_health(self) -> bool:
        return self.health.alive and self.health.current <= Config.LOW_HEALTH_THRESHOLD

    @property
    def pip_pulse(self) -> float:
        '''Brillo del latido de los pips con vida baja, de 0 a 1 (0 si la vida no está baja).'''
        if not self.low_health:
            return 0.0
        return 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.PIP_PULSE_PERIOD)

    @override
    def draw(self, renderer: Renderer, camera_offset: Vector2) -> None:
        renderer.reset_view()
        self._draw_health(renderer)
        self._draw_resonance(renderer)
        self._draw_wave_charge(renderer)
        self._draw_combat(renderer)
        if self.boss is not None:
            self._draw_boss(renderer, self.boss)
        self._draw_hurt_vignette(renderer)

    def _draw_health(self, renderer: Renderer) -> None:
        edge = self.MARGIN - self.PIP_OUTLINE
        for index in range(round(self.health.maximum)):
            x = self.MARGIN + index * (self.PIP + self.PIP_GAP) - self.PIP_OUTLINE
            filled = index < self.health.current
            image = self.sprites.pip_full if filled else self.sprites.pip_empty
            if filled and self.low_health:
                renderer.draw(image, Vector2(x, edge), tint=self.LOW_HEALTH, alpha=round((140 + 115 * self.pip_pulse) / 15) * 15)
            else:
                renderer.draw(image, Vector2(x, edge))

    def _draw_resonance(self, renderer: Renderer) -> None:
        chain, tuned = self._resonance_state()
        note_w, note_h = self.NOTE_SIZE
        y = self.MARGIN + self.PIP + 12
        active_count = len(self.NOTE_LABELS) if tuned else min(chain, len(self.NOTE_LABELS))
        for index, label in enumerate(self.NOTE_LABELS):
            x = self.MARGIN + index * (note_w + self.NOTE_GAP)
            active = index < active_count
            if tuned:
                renderer.fill_rect(Rect(x - 2, y - 2, note_w + 4, note_h + 4), self.GOLD_GLOW)
            bg = (self.GOLD if tuned else self.NOTE_ON_BG) if active else self.NOTE_OFF_BG
            fg = self.NOTE_ON_TEXT if active else self.NOTE_OFF_TEXT
            renderer.fill_rect(Rect(x, y, note_w, note_h), bg)
            renderer.draw_text(label, Vector2(x + note_w / 2, y + 3), size=15, color=fg, align="center")

    def _draw_wave_charge(self, renderer: Renderer) -> None:
        _, tuned = self._resonance_state()
        charge = self._current_wave_charge()
        width, height = self.CHARGE_SIZE
        x = self.MARGIN
        y = self.MARGIN + self.PIP + 38
        renderer.fill_rect(Rect(x - 1, y - 1, width + 2, height + 2), self.CHARGE_BORDER)
        renderer.fill_rect(Rect(x, y, width, height), self.CHARGE_BG)
        fill_w = round(width * charge)
        if fill_w > 0:
            color = self.GOLD if tuned or charge >= 0.99 else self.FULL
            renderer.fill_rect(Rect(x, y, fill_w, height), color)

    def _draw_combat(self, renderer: Renderer) -> None:
        if self.combat is None:
            return
        width, height = self.HARMONY_SIZE
        x = self.MARGIN
        y = self.MARGIN + self.PIP + 54
        fraction = max(0.0, min(1.0, self.combat.harmony_fraction))
        full = fraction >= 1.0
        if full:
            glow = 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.PIP_PULSE_PERIOD)
            renderer.fill_rect(Rect(x - 3, y - 3, width + 6, height + 6), (*self.GOLD[:3], round(60 + 80 * glow)))
        renderer.fill_rect(Rect(x - 1, y - 1, width + 2, height + 2), self.CHARGE_BORDER)
        renderer.fill_rect(Rect(x, y, width, height), self.CHARGE_BG)
        fill_w = round(width * fraction)
        if fill_w > 0:
            renderer.fill_rect(Rect(x, y, fill_w, height), self.GOLD if full else self.FULL)
        if full:
            renderer.draw_text("E", Vector2(x + width + 14, y - 5), size=16, color=self.GOLD, align="center")
        dodge = self.DODGE_SIZE
        dodge_x = x + width + (34 if full else 12)
        renderer.fill_rect(Rect(dodge_x, y - 1, dodge, dodge), self.FULL if self.combat.dodge_ready else self.NOTE_OFF_BG)

    def _draw_hurt_vignette(self, renderer: Renderer) -> None:
        flash = 0.0 if self.combat is None else max(0.0, min(1.0, self.combat.hurt_flash))
        if flash <= 0.0:
            return
        alpha = round(self.VIGNETTE_MAX_ALPHA * flash / 15) * 15
        if alpha <= 0:
            return
        width, height = int(renderer.size.x), int(renderer.size.y)
        edge = self.VIGNETTE_EDGE
        color = (*self.VIGNETTE_COLOR, alpha)
        for rect in (Rect(0, 0, width, edge), Rect(0, height - edge, width, edge), Rect(0, edge, edge, height - 2 * edge), Rect(width - edge, edge, edge, height - 2 * edge)):
            renderer.fill_rect(rect, color)

    def _draw_boss(self, renderer: Renderer, boss: BossReadout) -> None:
        fraction = max(0.0, min(1.0, boss.boss_fraction))
        if fraction <= 0:
            return
        width, height = self.BAR_SIZE
        x = round((renderer.size.x - width) / 2)
        y = round(renderer.size.y - self.BAR_BOTTOM - height)
        self._draw_boss_header(renderer, boss, x + width / 2, y)
        outline = self.BAR_OUTLINE
        renderer.draw(self.sprites.boss_frame, Vector2(x - outline, y - outline))
        fill = self.sprites.fill(round(width * fraction))
        if fill is not None:
            color = self.REGEN if boss.phase in self.REGEN_PHASES else self.BOSS
            renderer.draw(fill, Vector2(x, y), tint=color)
        regen = max(0.0, min(1.0, float(getattr(boss, "regen_fraction", 0.0))))
        if regen > 0.0:
            regen_w = round(width * regen)
            if regen_w > 0:
                renderer.fill_rect(Rect(x, y + height - 2, regen_w, 2), self.GOLD)
        marker_width, marker_height = self.MARKER_SIZE
        marker = x + round(width * self.threshold)
        renderer.draw(
            self.sprites.boss_marker,
            Vector2(marker - marker_width // 2, y - (marker_height - height) // 2),
            tint=self.FULL,
        )

    def _draw_boss_header(self, renderer: Renderer, boss: BossReadout, center_x: float, bar_y: int) -> None:
        name = str(getattr(boss, "boss_name", ""))
        proverb = str(getattr(boss, "boss_proverb", ""))
        if proverb:
            renderer.draw_text(proverb, Vector2(center_x, bar_y - 24), size=18, color=self.GOLD, align="center")
        if name:
            name_y = bar_y - (44 if proverb else 24)
            renderer.draw_text(name, Vector2(center_x, name_y), size=20, color=self.FULL, align="center")

    def _resonance_state(self) -> tuple[int, bool]:
        if self.resonance is None:
            return 0, False
        chain = max(0, int(getattr(self.resonance, "chain", 0)))
        tuned = bool(getattr(self.resonance, "tuned", False)) or chain >= len(self.NOTE_LABELS)
        return chain, tuned

    def _current_wave_charge(self) -> float:
        if self.resonance is not None:
            explicit = getattr(self.resonance, "wave_charge", None)
            if explicit is not None:
                return max(0.0, min(1.0, float(explicit)))
            window = getattr(self.resonance, "window", None)
            if window is not None and getattr(window, "active", False):
                duration = max(1e-6, float(getattr(window, "duration", 1.0)))
                remaining = float(getattr(window, "remaining", 0.0))
                return max(0.0, min(1.0, remaining / duration))
        return max(0.0, min(1.0, float(self.wave_charge)))
