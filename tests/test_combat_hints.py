from __future__ import annotations

from pygame import Vector2

from distortium.bosses.chest.chest_fight import MirrorPhase
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.tiger.tiger_fight import WhisperPhase
from distortium.challenges.challenge import Challenge
from distortium.input.input_state import InputState
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.boss_three_arena import BossThreeArenaLevel
from distortium.levels.boss_two_arena import BossTwoArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_session import GameSession
from distortium.scenes.progression import Progression
from distortium.shared.config import Config
from distortium.tutorial.tutorial_script import TutorialScript
from distortium.ui.combat_hint import CombatHintBanner, StoryCombatHints

DT = Config.FIXED_DT


class FlowStub:
    def __init__(self, assets, level_id : str = "piso1") -> None:
        self.assets = assets
        self.input = InputState(source=lambda: [False] * 512, mouse_source=lambda: (False, False, False),
                                pointer_source=lambda: (0, 0))
        self.text = TextCache()
        self.session = GameSession(level_id)
        self.session.tutorial_done = True

    def pause_now(self) -> None:
        pass


def _story() -> StoryMode:
    return StoryMode(Progression(Config.LEVEL_ORDER), GameOverPolicy())


def _challenge(level_id : str = "jefe1") -> ChallengeMode:
    return ChallengeMode(Challenge("test", "Test", level_id), records=None)


def test_floor_one_gate_sign_and_story_attachment(assets):
    signs = TutorialScript.floor_one_gate()
    assert len(signs) == 1
    sign = signs[0]
    assert sign.x == 2200
    assert [line.hint.label for line in sign.lines] == [
        "Destello DORADO → Parry (C / Clic der., cura +1)",
        "Destello ROJO → Esquiva con Dash (Shift) o Salta (Espacio)",
        "Armonía llena → Acorde Perfecto (E) · Boomerang (F)",
    ]
    assert [line.color for line in sign.lines] == [TutorialScript.GOLD, TutorialScript.RED, Config.UI_TEXT]

    flow = FlowStub(assets, "piso1")
    level = FloorOneLevel(assets, flow.input, flow.session)
    assert level.gate_tutorial not in level.world.foreground.layers
    _story().prepare(level, flow)
    assert level.gate_tutorial in level.world.foreground.layers


def test_combat_hint_banner_shows_draws_and_expires():
    banner = CombatHintBanner(TextCache())
    assert not banner.visible
    banner.show("Aviso de prueba", duration=1.0, color=Config.UI_HIGHLIGHT)
    assert banner.visible
    banner.update(0.25)
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "test")
    try:
        renderer.begin_frame((0, 0, 0))
        banner.draw(renderer, Vector2(0, 0))
        shot = renderer.screenshot()
        assert any(shot.get_at((x, y))[:3] != (0, 0, 0) for x in range(300, 980, 10) for y in range(10, 90, 5))
    finally:
        renderer.close()
    banner.update(1.0)
    assert not banner.visible


def test_story_combat_hints_on_tiger_start_and_whisper_phase(assets):
    flow = FlowStub(assets, "piso1")
    level = BossOneArenaLevel(assets, flow.input, flow.session)
    _story().prepare(level, flow)
    banners = [layer for layer in level.world.hud.layers if isinstance(layer, CombatHintBanner)]
    systems = [s for s in level.world.systems if isinstance(s, StoryCombatHints)]
    assert len(banners) == 1 and len(systems) == 1

    level.world.update(DT)
    banner = banners[0]
    assert banner.visible
    assert banner.message == "Destello DORADO: Parry (cura +1) · Destello ROJO: Esquiva con Dash o Salto"

    banner.update(4.5)
    assert not banner.visible

    fight = level.encounter.fight
    assert fight is not None
    fight.machine.change(WhisperPhase())
    level.world.update(DT)
    assert banner.visible
    assert banner.message == "¡Trepa los pilares y silencia las 3 voces antes de que el tigre se cure!"


def test_story_combat_hints_on_chest_start_and_mirror_phase(assets):
    flow = FlowStub(assets, "piso2")
    level = BossTwoArenaLevel(assets, flow.input, flow.session)
    _story().prepare(level, flow)
    banner = next(layer for layer in level.world.hud.layers if isinstance(layer, CombatHintBanner))

    level.world.update(DT)
    assert banner.visible
    assert banner.message == "Espera a que el cofre se abra y golpea la perla"

    banner.update(4.5)
    assert not banner.visible

    fight = level.encounter.fight
    assert fight is not None
    fight.machine.change(MirrorPhase())
    level.world.update(DT)
    assert banner.visible
    assert banner.message == "El espejo es más translúcido: ataca al cofre real"


def test_story_combat_hints_on_frog_crack_and_cover_sky(assets):
    flow = FlowStub(assets, "piso3")
    level = BossThreeArenaLevel(assets, flow.input, flow.session)
    _story().prepare(level, flow)
    banner = next(layer for layer in level.world.hud.layers if isinstance(layer, CombatHintBanner))

    level.world.update(DT)
    assert not banner.visible

    fight = level.encounter.fight
    assert fight is not None
    cracked = fight.field.crack_next(fight.rng, fight.frog, fight.player)
    assert cracked is not None
    assert banner.visible
    assert banner.message == "Salta fuera de las plataformas que brillan antes de que caigan"

    banner.update(4.5)
    assert not banner.visible
    fight.field.crack_next(fight.rng, fight.frog, fight.player)
    assert not banner.visible

    fight.frog.emit(FrogEvent.COVER_SKY_STARTED)
    assert banner.visible
    assert banner.message == "¡Golpea a la rana en el aire para derribarla!"


def test_challenge_mode_never_attaches_combat_hints_or_gate_sign(assets):
    for level_cls, level_id in (
        (FloorOneLevel, "piso1"),
        (BossOneArenaLevel, "jefe1"),
        (BossTwoArenaLevel, "jefe2"),
        (BossThreeArenaLevel, "jefe3"),
    ):
        flow = FlowStub(assets, level_id)
        level = level_cls(assets, flow.input, flow.session)
        _challenge(level_id).prepare(level, flow)
        assert not [layer for layer in level.world.hud.layers if isinstance(layer, CombatHintBanner)]
        assert not [s for s in level.world.systems if isinstance(s, StoryCombatHints)]
        if hasattr(level, "gate_tutorial"):
            assert level.gate_tutorial not in level.world.foreground.layers
