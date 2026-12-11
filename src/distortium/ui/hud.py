from __future__ import annotations

import math
from typing import TYPE_CHECKING, Protocol, override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config
from distortium.ui.hud_sprites import HudSprites
from distortium.world.background.background_layer import BackgroundLayer

from distortium.render.text import TextCache

if TYPE_CHECKING:
    from distortium.bosses.boss_info import BossInfo
    from distortium.entities.health import Health
    from distortium.entities.player import Player
    from distortium.shared.asset_manager import AssetManager


class PlayerReadout(Protocol):
    '''Lo que el HUD lee del jugador. ``ProfessorReadout`` lo arma a partir de un ``Player``.'''

    @property
    def health(self) -> Health: ...

    @property
    def chain(self) -> int: ...             # notas encadenadas de la resonancia (0..4)

    @property
    def tuned(self) -> bool: ...            # el diapasón está afinado

    @property
    def wave_charge(self) -> float: ...     # carga de la onda, 0..1 (1: completa)

    @property
    def harmony(self) -> float: ...         # Armonía, 0..1 (1: el acorde está disponible)

    @property
    def dash_ready(self) -> bool: ...

    @property
    def hurt_flash(self) -> float: ...      # cuánto se ve el borde rojo de un golpe recibido, 0..1


class BossReadout(Protocol):
    '''Lo que el HUD lee de una pelea de jefe (``BossFight`` lo cumple).'''

    @property
    def info(self) -> BossInfo: ...

    @property
    def boss_fraction(self) -> float: ...       # vida del jefe, 0..1 (0: no mostrar la barra)

    @property
    def phase(self) -> str: ...

    @property
    def pending_fraction(self) -> float: ...    # vida que recuperaría el jefe (0: nada)

    @property
    def timer_fraction(self) -> float: ...      # lo que queda de la fase con tiempo (0: no mostrar)


class ProfessorReadout:
    '''Adapta un ``Player`` a ``PlayerReadout`` (patrón Adapter): el HUD no conoce al jugador ni a sus
    componentes (controlador, resonancia, onda, Armonía, dash, ``HurtFeedback``).'''

    player : Player

    def __init__(self, player : Player) -> None:
        self.player = player

    @property
    def health(self) -> Health:
        assert self.player.health is not None
        return self.player.health

    @property
    def chain(self) -> int:
        return self.player.controller.resonance.chain

    @property
    def tuned(self) -> bool:
        return self.player.controller.resonance.tuned

    @property
    def wave_charge(self) -> float:
        charge = self.player.controller.charge
        if not charge.charging:
            return 0.0
        return max(0.0, min(1.0, charge.charge / Config.WAVE_FULL_CHARGE))

    @property
    def harmony(self) -> float:
        return self.player.controller.harmony.fraction

    @property
    def dash_ready(self) -> bool:
        controller = self.player.controller
        return not controller.dash.active and not controller.dash_cooldown.active

    @property
    def hurt_flash(self) -> float:
        return self.player.hurt_feedback.intensity


class Hud(BackgroundLayer):
    '''El HUD del juego, en coordenadas de pantalla (ignora la cámara).

    Arriba a la izquierda, lo del profesor (``PlayerReadout``):

    - la vida: los cuadros de ``assets/ui/`` (``HudSprites``); con ``LOW_HEALTH_THRESHOLD`` o menos laten
      en rojo;
    - las cuatro notas de la resonancia (La, Si, Do#, Mi) que se encienden con la cadena, todas en dorado
      con el diapasón afinado;
    - la carga de la onda sonora;
    - la Armonía; llena, late y muestra la tecla del acorde;
    - un cuadro que dice si el dash está listo.

    Abajo, si hay pelea (``boss``, un ``BossReadout``): el nombre del jefe y su traducción (el proverbio en
    chino solo con una fuente propia, ``Config.UI_FONT``: la de pygame no tiene esos glifos), la barra de
    vida con el tramo que recuperaría (latiendo en rojo), la línea del tiempo de la fase y la marca de
    ``threshold``. Al recibir daño, un borde rojo en la pantalla (``hurt_flash``).

    Las barras y rectángulos son de interfaz (``fill_rect``); el texto sale de ``TextCache``. Se suma como
    capa de ``World.hud`` y la pelea se conecta al empezar con ``show_boss``.
    '''

    MARGIN : int = 24
    PIP : int = 14                  # lado del cuadro de vida, sin contorno
    PIP_GAP : int = 6
    PIP_OUTLINE : int = 2           # grosor del contorno del cuadro (ya está en la imagen)
    NOTE_LABELS : tuple[str, ...] = ("La", "Si", "Do#", "Mi")
    NOTE_SIZE : tuple[int, int] = (34, 20)
    NOTE_GAP : int = 6
    NOTE_TEXT : int = 15
    BAR_WIDTH : int = 154           # carga de la onda y Armonía
    CHARGE_HEIGHT : int = 6
    HARMONY_HEIGHT : int = 8
    DASH_SIZE : int = 10
    CHORD_KEY : str = "E"
    BOSS_BAR : tuple[int, int] = (560, 8)
    BOSS_OUTLINE : int = 3          # grosor del contorno de la barra (ya está en el marco)
    BOSS_BOTTOM : int = 30
    MARKER_SIZE : tuple[int, int] = (2, 18)
    TIMER_GAP : int = 6             # px entre la barra y la línea del tiempo
    TIMER_HEIGHT : int = 2
    PULSE : float = 0.6             # s de un latido (vida baja, Armonía llena, tramo por recuperar)
    VIGNETTE_EDGE : int = 70
    VIGNETTE_MAX_ALPHA : int = 130

    FULL : Color = (232, 226, 214)
    BOSS : Color = (226, 220, 212)
    REGEN : Color = (196, 52, 52)
    GOLD : Color = (242, 206, 116)
    MUTED : Color = (130, 124, 136)
    DARK_TEXT : Color = (18, 14, 22)
    SLOT : Color = (24, 20, 30, 210)            # fondo de una nota apagada o de una barra vacía
    SLOT_BORDER : Color = (72, 66, 80, 220)
    LOW_HEALTH : Color = (214, 52, 52)
    VIGNETTE : tuple[int, int, int] = (190, 20, 20)

    player : PlayerReadout
    sprites : HudSprites
    text : TextCache
    boss : BossReadout | None
    threshold : float
    time : float

    def __init__(
            self,
            player : PlayerReadout,
            sprites : HudSprites,
            text : TextCache,
            boss : BossReadout | None = None,
            threshold : float = 0.5
        ) -> None:
        self.player = player
        self.sprites = sprites
        self.text = text
        self.boss = boss
        self.threshold = threshold
        self.time = 0.0

    @classmethod
    def for_player(cls, player : Player, assets : AssetManager) -> Hud:
        '''El HUD de un nivel: lee a ``player`` (``ProfessorReadout``), con las imágenes de ``assets/ui/`` y
        la fuente de ``Config.UI_FONT``. Sin pelea hasta ``show_boss``.'''
        return cls(ProfessorReadout(player), HudSprites.load(assets), TextCache.from_config())

    def show_boss(self, boss : BossReadout, threshold : float = 0.5) -> None:
        '''Empezó una pelea: muestra su barra, con la marca en ``threshold`` (donde cambia de fase).'''
        self.boss = boss
        self.threshold = threshold

    @property
    def pulse(self) -> float:
        '''Un latido de 0 a 1 (para lo que llama la atención).'''
        return 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.PULSE)

    @override
    def update(self, dt : float) -> None:
        self.time += dt

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self._draw_health(renderer)
        self._draw_notes(renderer)
        self._draw_charge(renderer)
        self._draw_harmony(renderer)
        if self.boss is not None:
            self._draw_boss(renderer, self.boss)
        self._draw_hurt(renderer)

    # ------------------------------------------------------------------ profesor

    def _draw_health(self, renderer : Renderer) -> None:
        health = self.player.health
        low = health.alive and health.current <= Config.LOW_HEALTH_THRESHOLD
        edge = self.MARGIN - self.PIP_OUTLINE
        for index in range(round(health.maximum)):
            x = self.MARGIN + index * (self.PIP + self.PIP_GAP) - self.PIP_OUTLINE
            filled = index < health.current
            image = self.sprites.pip_full if filled else self.sprites.pip_empty
            if filled and low:
                alpha = round((140 + 115 * self.pulse) / 15) * 15
                renderer.draw(image, Vector2(x, edge), alpha=alpha, tint=self.LOW_HEALTH)
            else:
                renderer.draw(image, Vector2(x, edge))

    def _draw_notes(self, renderer : Renderer) -> None:
        tuned = self.player.tuned
        lit = len(self.NOTE_LABELS) if tuned else min(self.player.chain, len(self.NOTE_LABELS))
        width, height = self.NOTE_SIZE
        y = self.MARGIN + self.PIP + 12
        for index, label in enumerate(self.NOTE_LABELS):
            x = self.MARGIN + index * (width + self.NOTE_GAP)
            on = index < lit
            background = (self.GOLD if tuned else self.FULL) if on else self.SLOT
            renderer.fill_rect(Rect(x, y, width, height), background)
            self.text.draw(renderer, label, Vector2(x + width / 2, y + 3), self.NOTE_TEXT,
                           self.DARK_TEXT if on else self.MUTED, align="center")

    def _draw_charge(self, renderer : Renderer) -> None:
        charge = self.player.wave_charge
        y = self.MARGIN + self.PIP + 40
        self._bar(renderer, y, self.CHARGE_HEIGHT, charge, self.GOLD if charge >= 1.0 else self.FULL)

    def _draw_harmony(self, renderer : Renderer) -> None:
        harmony = self.player.harmony
        full = harmony >= 1.0
        y = self.MARGIN + self.PIP + 54
        if full:
            alpha = round((60 + 80 * self.pulse) / 15) * 15
            renderer.fill_rect(Rect(self.MARGIN - 3, y - 3, self.BAR_WIDTH + 6, self.HARMONY_HEIGHT + 6), (*self.GOLD[:3], alpha))
        self._bar(renderer, y, self.HARMONY_HEIGHT, harmony, self.GOLD if full else self.FULL)
        x = self.MARGIN + self.BAR_WIDTH + 12
        if full:
            self.text.draw(renderer, self.CHORD_KEY, Vector2(x + 2, y - 5), 16, self.GOLD, align="center")
            x += 22
        size = self.DASH_SIZE
        renderer.fill_rect(Rect(x, y - 1, size, size), self.FULL if self.player.dash_ready else self.SLOT)

    def _bar(self, renderer : Renderer, y : int, height : int, fraction : float, color : Color) -> None:
        '''Una barra de ``BAR_WIDTH`` con su borde, llena hasta ``fraction``.'''
        x = self.MARGIN
        renderer.fill_rect(Rect(x - 1, y - 1, self.BAR_WIDTH + 2, height + 2), self.SLOT_BORDER)
        renderer.fill_rect(Rect(x, y, self.BAR_WIDTH, height), self.SLOT)
        filled = round(self.BAR_WIDTH * max(0.0, min(1.0, fraction)))
        if filled > 0:
            renderer.fill_rect(Rect(x, y, filled, height), color)

    def _draw_hurt(self, renderer : Renderer) -> None:
        '''El borde rojo de la pantalla al recibir daño.'''
        alpha = round(self.VIGNETTE_MAX_ALPHA * max(0.0, min(1.0, self.player.hurt_flash)) / 15) * 15
        if alpha <= 0:
            return
        width, height = int(renderer.size.x), int(renderer.size.y)
        edge = self.VIGNETTE_EDGE
        color = (*self.VIGNETTE, alpha)
        for rect in (Rect(0, 0, width, edge), Rect(0, height - edge, width, edge),
                     Rect(0, edge, edge, height - 2 * edge), Rect(width - edge, edge, edge, height - 2 * edge)):
            renderer.fill_rect(rect, color)

    # ------------------------------------------------------------------ jefe

    def _draw_boss(self, renderer : Renderer, boss : BossReadout) -> None:
        fraction = max(0.0, min(1.0, boss.boss_fraction))
        if fraction <= 0:
            return
        width, height = self.BOSS_BAR
        x = round((renderer.size.x - width) / 2)
        y = round(renderer.size.y - self.BOSS_BOTTOM - height)
        self._draw_boss_name(renderer, boss.info, x + width / 2, y)
        outline = self.BOSS_OUTLINE
        renderer.draw(self.sprites.boss_frame, Vector2(x - outline, y - outline))
        filled = round(width * fraction)
        fill = self.sprites.fill(filled)
        if fill is not None:
            renderer.draw(fill, Vector2(x, y), tint=self.BOSS)
        pending = self.sprites.fill(min(width - filled, round(width * boss.pending_fraction)))
        if pending is not None:
            alpha = round((120 + 110 * self.pulse) / 15) * 15
            renderer.draw(pending, Vector2(x + filled, y), alpha=alpha, tint=self.REGEN)
        left = round(width * max(0.0, min(1.0, boss.timer_fraction)))
        if left > 0:
            renderer.fill_rect(Rect(x, y + height + outline + self.TIMER_GAP, left, self.TIMER_HEIGHT), self.REGEN)
        marker_width, marker_height = self.MARKER_SIZE
        marker = x + round(width * self.threshold)
        renderer.draw(self.sprites.boss_marker, Vector2(marker - marker_width // 2, y - (marker_height - height) // 2),
                      tint=self.FULL)

    def _draw_boss_name(self, renderer : Renderer, info : BossInfo, center_x : float, bar_y : int) -> None:
        '''El nombre arriba y, debajo, el proverbio (con fuente propia) o su traducción.'''
        subtitle = info.proverb if self.text.font_path is not None else info.translation
        self.text.draw(renderer, subtitle, Vector2(center_x, bar_y - 24), 16, self.GOLD, align="center")
        self.text.draw(renderer, info.name, Vector2(center_x, bar_y - 46), 20, self.FULL, align="center")
