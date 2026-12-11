from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.bosses.boss_fight import BossFight
from distortium.bosses.chest.chest_fight import ChestFight, MirrorPhase
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.moon_shard import MoonShard, ShardEvent
from distortium.bosses.tiger.tiger_fight import TigerFight, WhisperPhase
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import ArenaLocked, LevelEvent, LevelEvents
from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.base import World, WorldSystem

if TYPE_CHECKING:
    from distortium.levels.level import Level
    from distortium.scenes.game_flow import GameFlow


class CombatHintBanner(BackgroundLayer):
    TOP : int = 26
    PADDING : tuple[int, int] = (24, 10)
    TEXT_SIZE : int = 20
    FADE_IN : float = 0.2
    FADE_OUT : float = 0.35
    FILL : Color = (14, 12, 18, 210)

    text : TextCache
    message : str
    color : Color
    timer : Timer
    elapsed : float

    def __init__(self, text : TextCache) -> None:
        super().__init__()
        self.text = text
        self.message = ""
        self.color = Config.UI_TEXT
        self.timer = Timer(4.0)
        self.elapsed = 0.0

    @property
    def visible(self) -> bool:
        return self.timer.active and bool(self.message)

    def show(self, text : str, duration : float = 4.0, color : Color = Config.UI_TEXT) -> None:
        self.message = text
        self.color = color
        self.timer = Timer(duration)
        self.timer.start()
        self.elapsed = 0.0

    @override
    def update(self, dt : float) -> None:
        if self.timer.active:
            self.timer.update(dt)
            self.elapsed += dt

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.visible:
            return
        fade_in = min(1.0, self.elapsed / self.FADE_IN)
        fade_out = min(1.0, self.timer.remaining / self.FADE_OUT)
        alpha = round(255 * min(fade_in, fade_out))
        if alpha <= 0:
            return
        renderer.reset_view()
        size = self.text.measure(self.message, self.TEXT_SIZE)
        pad_x, pad_y = self.PADDING
        width = round(size.x) + 2 * pad_x
        height = round(size.y) + 2 * pad_y
        center = renderer.size.x / 2
        rect = Rect(round(center - width / 2), self.TOP, width, height)
        renderer.fill_rect(rect, (*self.FILL[:3], self.FILL[3] * alpha // 255))
        border = (*self.color[:3], 150 * alpha // 255)
        renderer.fill_rect(Rect(rect.left, rect.top, rect.width, 1), border)
        renderer.fill_rect(Rect(rect.left, rect.bottom - 1, rect.width, 1), border)
        renderer.fill_rect(Rect(rect.left, rect.top, 1, rect.height), border)
        renderer.fill_rect(Rect(rect.right - 1, rect.top, 1, rect.height), border)
        self.text.draw(renderer, self.message, Vector2(center, rect.top + pad_y), self.TEXT_SIZE,
                       (*self.color[:3], alpha), "center")


class StoryCombatHints(WorldSystem):
    encounter : BossEncounter
    events : LevelEvents
    banner : CombatHintBanner
    _fight : BossFight | None
    _whisper_shown : bool
    _mirror_shown : bool
    _crack_shown : bool
    _cover_sky_shown : bool

    def __init__(self, encounter : BossEncounter, events : LevelEvents, banner : CombatHintBanner) -> None:
        self.encounter = encounter
        self.events = events
        self.banner = banner
        self._fight = None
        self._whisper_shown = False
        self._mirror_shown = False
        self._crack_shown = False
        self._cover_sky_shown = False
        self.events.subscribe(self._on_level_event)
        if getattr(self.encounter, "fight", None) is not None:
            self._bind(self.encounter.fight)

    @classmethod
    def attach(cls, level : Level, flow : GameFlow) -> StoryCombatHints | None:
        if not hasattr(level, "world") or not hasattr(level.world, "hud") or not hasattr(level.world, "vfx"):
            return None
        if not hasattr(level, "events") or not hasattr(level, "encounter"):
            return None
        _ = getattr(flow, "assets", None) or level.world.vfx.assets
        text = getattr(flow, "text", None) or TextCache.from_config()
        banner = CombatHintBanner(text)
        level.world.hud.layers.append(banner)
        hints = cls(level.encounter, level.events, banner)
        level.world.add_system(hints)
        return hints

    @override
    def update(self, dt : float, world : World) -> None:
        if self._fight is None and getattr(self.encounter, "fight", None) is not None:
            self._bind(self.encounter.fight)
        if isinstance(self._fight, TigerFight):
            if not self._whisper_shown and self._fight.machine.is_in(WhisperPhase):
                self._whisper_shown = True
                self.banner.show("¡Trepa los pilares y silencia las 3 voces antes de que el tigre se cure!",
                                 4.0, Config.UI_HIGHLIGHT)
        elif isinstance(self._fight, ChestFight):
            if not self._mirror_shown and self._fight.machine.is_in(MirrorPhase):
                self._mirror_shown = True
                self.banner.show("El espejo es más translúcido: ataca al cofre real", 4.0, Config.UI_HIGHLIGHT)

    def _on_level_event(self, event : LevelEvent) -> None:
        if isinstance(event, ArenaLocked) and getattr(self.encounter, "fight", None) is not None:
            self._bind(self.encounter.fight)

    def _bind(self, fight : BossFight | None) -> None:
        if fight is None or self._fight is fight:
            return
        self._fight = fight
        if isinstance(fight, TigerFight):
            self.banner.show("Destello DORADO: Parry (cura +1) · Destello ROJO: Esquiva con Dash o Salto",
                             4.0, Config.UI_HIGHLIGHT)
        elif isinstance(fight, ChestFight):
            self.banner.show("Espera a que el cofre se abra y golpea la perla", 4.0, Config.UI_TEXT)
        elif isinstance(fight, FrogFight):
            fight.field.subscribe(self._on_shard_event)
            fight.frog.subscribe(self._on_frog_event)

    def _on_shard_event(self, event : ShardEvent, shard : MoonShard) -> None:
        if event is ShardEvent.CRACKED and not self._crack_shown:
            self._crack_shown = True
            self.banner.show("Salta fuera de las plataformas que brillan antes de que caigan",
                             4.0, Config.UI_HIGHLIGHT)

    def _on_frog_event(self, event : FrogEvent) -> None:
        if event == FrogEvent.COVER_SKY_STARTED and not self._cover_sky_shown:
            self._cover_sky_shown = True
            self.banner.show("¡Golpea a la rana en el aire para derribarla!", 4.0, Config.UI_HIGHLIGHT)
