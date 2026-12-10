from __future__ import annotations

from pygame import Vector2

from distortium.audio.tone_synth import ToneSynth
from distortium.entities.effects import RingEffect
from distortium.entities.health import Health
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config
from distortium.shared.timer import Timer
from distortium.vfx.particles.particle_tuning import ParticleTuning


class Resonance:
    '''Resonancia del diapasón de 4 notas (La, Si, Do#, Mi) y estado afinado.'''

    NOTES: tuple[int, ...] = (0, 2, 4, 7)
    CHORD: tuple[int, ...] = (0, 4, 7, 12)
    PARRY_NOTE: tuple[int, ...] = (12,)
    RING: tuple[int, int, int, int] = (236, 230, 222, 220)

    weapon: TuningFork
    synth: ToneSynth
    chain: int
    window: Timer
    tuned_timer: Timer
    wave_charge: float
    health: Health | None
    _was_tuned: bool

    def __init__(self, weapon: TuningFork, parry: Parry, synth: ToneSynth | None = None) -> None:
        self.weapon = weapon
        self.synth = synth if synth is not None else ToneSynth.shared()
        self.chain = 0
        self.window = Timer(Config.RESONANCE_WINDOW)
        self.tuned_timer = Timer(Config.RESONANCE_TUNED_DURATION)
        self.wave_charge = 0.0
        self.health = None
        self._was_tuned = False
        self.synth.preload(*((note,) for note in self.NOTES), self.CHORD, self.PARRY_NOTE)
        weapon.subscribe(self._on_hit)
        parry.subscribe(self._on_parry)

    @property
    def tuned(self) -> bool:
        return self.tuned_timer.active

    def consume_tuned(self) -> bool:
        if not self.tuned and not self.weapon.tuned:
            return False
        self.tuned_timer.stop()
        self.weapon.tuned = False
        self.weapon.melee_boost = False
        self._was_tuned = False
        return True

    def update(self, dt: float) -> None:
        self.window.update(dt)
        if not self.window.active:
            self.chain = 0
        self.tuned_timer.update(dt)
        if self._was_tuned and not self.tuned:
            self.weapon.tuned = False
            self.weapon.melee_boost = False
            self._was_tuned = False

    def reset(self) -> None:
        self.chain = 0
        self.window.stop()
        self.tuned_timer.stop()
        self.wave_charge = 0.0
        self.weapon.tuned = False
        self.weapon.melee_boost = False
        self._was_tuned = False

    def _on_hit(self, hit: WeaponHit) -> None:
        if not hit.result.landed:
            return
        hit.world.particles.burst(ParticleTuning.HIT, hit.point)
        hit.world.freeze(Config.HIT_STOP)
        hit.world.shake(Config.HIT_SHAKE)
        if self.tuned:
            self.synth.play(self.NOTES[-1])
            return
        self.chain += 1
        self.window.start()
        self.synth.play(self.NOTES[min(self.chain, len(self.NOTES)) - 1])
        if self.chain >= Config.RESONANCE_HITS:
            self.chain = 0
            self.window.stop()
            self._activate_tuned(hit)

    def _activate_tuned(self, hit: WeaponHit) -> None:
        self.synth.play(*self.CHORD)
        self.tuned_timer.start(Config.RESONANCE_TUNED_DURATION)
        self.weapon.tuned = True
        self.weapon.melee_boost = True
        self._was_tuned = True
        center = Vector2(hit.attacker.center)
        radius = Config.RESONANCE_RADIUS
        hit.world.add(RingEffect(hit.world.vfx, center, 12, round(radius), 0.35, self.RING, width=3, frames=8))
        hit.world.add(
            RingEffect(hit.world.vfx, center, 6, round(radius * 0.7), 0.3, self.weapon.impact_color, width=2, frames=6)
        )
        hit.world.shake(Config.HIT_SHAKE * 2)
        if self.weapon.trail is not None:
            self.weapon.trail.brighten()

    def _on_parry(self, event: ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.weapon.empower(Config.PARRY_BONUS_DAMAGE)
            if self.health is not None:
                self.health.heal(Config.PARRY_HEAL)
