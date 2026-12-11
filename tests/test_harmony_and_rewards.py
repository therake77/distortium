'''Armonía, recompensas del parry, modificadores de daño y retroalimentación de daño recibido.'''
from pygame import Vector2

from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult
from distortium.entities.damage_modifier import ModifierStage, ParryBonus, TunedMultiplier
from distortium.entities.harmony import Harmony, HarmonyEvent
from distortium.entities.health import Health
from distortium.entities.hurt_feedback import HurtFeedback
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.parry_rewards import ParryRewards
from distortium.entities.resonance import Resonance
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config
from tests.support import FakeWorld


class SilentSynth:
    def preload(self, *chords) -> None:
        pass

    def play(self, *semitones) -> None:
        pass


def _hit(weapon : TuningFork, result : HitResult) -> None:
    move = weapon.moves["sweep"]
    hit = WeaponHit(move, None, None, result, Vector2(0, 0), FakeWorld())
    for listener in list(weapon.listeners):
        listener(hit)


# ---------------------------------------------------------------------- Armonía

def test_harmony_fills_from_hits_parries_and_hurt():
    weapon, parry, health = TuningFork(), Parry(), Health(7)
    harmony = Harmony(weapon, parry)
    harmony.watch(health)
    _hit(weapon, HitResult.DAMAGED)
    _hit(weapon, HitResult.IGNORED)                 # lo que no daña no suma
    assert harmony.value == Config.HARMONY_PER_HIT
    parry._emit(ParryEvent.SUCCEEDED)
    assert harmony.value == Config.HARMONY_PER_HIT + Config.HARMONY_PER_PARRY
    health.damage(1)
    assert harmony.value == Config.HARMONY_PER_HIT + Config.HARMONY_PER_PARRY + Config.HARMONY_PER_HURT


def test_harmony_caps_and_announces_ready_and_spent():
    harmony = Harmony(TuningFork(), Parry())
    events = []
    harmony.subscribe(events.append)
    assert not harmony.consume()                    # vacía: no sale el acorde
    harmony.add(Config.HARMONY_MAX + 5)
    harmony.add(1)
    assert harmony.full and harmony.fraction == 1.0
    assert events == [HarmonyEvent.READY]           # una sola vez
    assert harmony.consume()
    assert harmony.value == 0 and events == [HarmonyEvent.READY, HarmonyEvent.SPENT]


# ---------------------------------------------------------------------- modificadores de daño

def test_modifiers_add_then_multiply():
    weapon = TuningFork()
    resonance = Resonance(weapon, synth=SilentSynth())
    bonus = ParryBonus()
    weapon.add_modifier(TunedMultiplier(resonance))         # se agrega primero, pero multiplica después
    weapon.add_modifier(bonus)
    assert [m.STAGE for m in weapon.modifiers] == [ModifierStage.ADD, ModifierStage.MULTIPLY]
    move = weapon.moves["sweep"]
    assert weapon.damage_of(move) == move.damage
    bonus.arm()
    assert weapon.damage_of(move) == move.damage + Config.PARRY_BONUS_DAMAGE
    resonance.tuned_timer.start()
    assert weapon.damage_of(move) == (move.damage + Config.PARRY_BONUS_DAMAGE) * Config.TUNED_MELEE_MULTIPLIER
    bonus.clear()
    assert weapon.damage_of(move) == move.damage * Config.TUNED_MELEE_MULTIPLIER
    resonance.consume()
    assert weapon.damage_of(move) == move.damage


def test_parry_bonus_is_spent_by_a_landed_hit_only():
    bonus = ParryBonus()
    bonus.arm(1)
    bonus.arm(1)
    assert bonus.amount == 1                         # dos parries seguidos no se acumulan
    bonus.landed()
    assert not bonus.armed


# ---------------------------------------------------------------------- recompensas del parry

def test_parry_rewards_heal_and_arm_the_bonus():
    parry, health, bonus = Parry(), Health(7), ParryBonus()
    ParryRewards(parry, bonus, health)
    health.damage(3)
    parry._emit(ParryEvent.WHIFFED)
    assert health.current == 4 and not bonus.armed
    parry._emit(ParryEvent.SUCCEEDED)
    assert health.current == 4 + Config.PARRY_HEAL
    assert bonus.amount == Config.PARRY_BONUS_DAMAGE


# ---------------------------------------------------------------------- daño recibido

def test_hurt_feedback_flashes_freezes_and_shakes():
    health = Health(7, 1.0)
    feedback = HurtFeedback(health)
    world = FakeWorld()
    assert feedback.intensity == 0.0
    health.damage(1)
    assert feedback.intensity == 1.0
    feedback.update(0.0, world)
    assert world.frozen == Config.HURT_FREEZE and world.trauma == Config.HURT_SHAKE
    feedback.update(Config.HURT_FLASH_TIME / 2, world)
    assert 0.4 < feedback.intensity < 0.6
    assert world.trauma == Config.HURT_SHAKE        # el temblor sale una vez por golpe
    feedback.reset()
    assert feedback.intensity == 0.0


def test_shield_protects_without_blinking():
    health = Health(7, 1.0)
    health.shield_for(0.6)
    assert health.invulnerable and not health.invulnerability.active
    assert not health.damage(1)
    health.update(0.61)
    assert health.damage(1)


def test_real_parry_on_a_player_heals(assets, sounds):
    from tests.support import make_player, step
    from distortium.input.action import Action
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    player.health.damage(2)
    player.health.invulnerability.stop()
    step(inp, player, world, pressed=[Action.PARRY])
    attack = Attack(origin=player.center + Vector2(120, 0), damage=1)
    assert player.receive_hit(attack) is HitResult.PARRIED
    assert player.health.current == player.health.maximum - 2 + Config.PARRY_HEAL
    assert player.controller.parry_bonus.armed
    assert player.controller.parry_bonus.amount == Config.PARRY_BONUS_DAMAGE
    assert player.controller.harmony.value == Config.HARMONY_PER_HURT + Config.HARMONY_PER_PARRY


def test_balance_combo_wave_and_harmony_contracts():
    from distortium.entities.sound_wave import WaveTier
    from distortium.entities.weapon import WeaponMove
    from distortium.levels.boss_encounter import BossEncounter

    combo = {m.name: m for m in WeaponMove.defaults()}
    assert combo["slam"].damage == 2
    assert combo["slam"].move_factor == 0.25
    assert combo["thrust"].damage == 3
    total = sum(combo[name].damage for name in Config.WEAPON_COMBO)
    assert total == 7
    assert (Config.WAVE_HOLD_START, Config.WAVE_MIN_CHARGE, Config.WAVE_FULL_CHARGE) == (0.16, 0.20, 0.55)
    assert tuple(tier.damage for tier in WaveTier.all()) == (2, 3, 5)
    assert Config.HARMONY_MAX == 12
    assert (BossEncounter.CLEAR_PAUSE, BossEncounter.KEY_COLLECT_PAUSE) == (0.75, 0.35)
