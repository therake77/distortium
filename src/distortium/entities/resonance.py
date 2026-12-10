from __future__ import annotations

from pygame import Rect, Vector2

from distortium.audio.tone_synth import ToneSynth
from distortium.entities.attack import Attack
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import RingEffect
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config
from distortium.shared.timer import Timer


class Resonance:
    '''Resonancia del diapasón y la retroalimentación de cada golpe (temp/jefes.md, "Arma: el diapasón").

    - Cada golpe que acierta dentro de ``RESONANCE_WINDOW`` s del anterior sube una nota (``NOTES``). Al
      golpe número ``RESONANCE_HITS`` suena un acorde y sale una onda corta que daña alrededor del
      profesor: tres golpes, tres voces, la verdad que se repite. Después la cadena vuelve a empezar.
    - Cada acierto congela el mundo un instante (*hit stop*, ``HIT_STOP``) y hace temblar un poco la
      cámara; los anillos de vibración los suelta el propio ``TuningFork``.
    - Rebatir suena como un tono puro y deja la próxima estocada con daño extra (``PARRY_BONUS_DAMAGE``).

    Se engancha a los eventos del arma y del parry: ninguno de los dos sabe que existe.
    '''

    NOTES : tuple[int, ...] = (0, 2, 4)         # semitonos sobre La 440: La, Si, Do#
    CHORD : tuple[int, ...] = (0, 4, 7, 12)      # La mayor con la octava
    PARRY_NOTE : tuple[int, ...] = (12,)         # tono puro, una octava arriba
    RING : tuple[int, int, int, int] = (236, 230, 222, 220)

    weapon : TuningFork
    synth : ToneSynth
    chain : int
    window : Timer
    strike : Strike
    _center : Vector2

    def __init__(self, weapon : TuningFork, parry : Parry, synth : ToneSynth | None = None) -> None:
        self.weapon = weapon
        self.synth = synth if synth is not None else ToneSynth.shared()
        self.chain = 0
        self.window = Timer(Config.RESONANCE_WINDOW)
        self.strike = Strike(Team.PLAYER, self._attack)
        self._center = Vector2(0, 0)
        self.synth.preload(*((note,) for note in self.NOTES), self.CHORD, self.PARRY_NOTE)
        weapon.subscribe(self._on_hit)
        parry.subscribe(self._on_parry)

    def update(self, dt : float) -> None:
        self.window.update(dt)
        if not self.window.active:
            self.chain = 0

    def reset(self) -> None:
        self.chain = 0
        self.window.stop()

    def _on_hit(self, hit : WeaponHit) -> None:
        if not hit.result.landed:
            return
        hit.world.freeze(Config.HIT_STOP)
        hit.world.shake(Config.HIT_SHAKE)
        self.chain += 1
        self.window.start()
        self.synth.play(self.NOTES[min(self.chain, len(self.NOTES)) - 1])
        if self.chain >= Config.RESONANCE_HITS:
            self.chain = 0
            self.window.stop()
            self._release(hit)

    def _release(self, hit : WeaponHit) -> None:
        '''La onda de la resonancia: daña una vez a todo lo que esté cerca del profesor.'''
        self.synth.play(*self.CHORD)
        self._center = Vector2(hit.attacker.center)
        radius = Config.RESONANCE_RADIUS
        hit.world.add(RingEffect(hit.world.vfx, self._center, 12, round(radius), 0.35, self.RING, width=3, frames=8))
        hit.world.add(RingEffect(hit.world.vfx, self._center, 6, round(radius * 0.7), 0.3, self.weapon.impact_color, width=2, frames=6))
        hit.world.shake(Config.HIT_SHAKE * 2)
        if self.weapon.trail is not None:
            self.weapon.trail.brighten()        # el tercer golpe deja una estela más brillante
        self.strike.reset()
        area = Rect(0, 0, round(2 * radius), round(2 * radius))
        area.center = (round(self._center.x), round(self._center.y))
        self.strike.sweep(area, hit.world)

    def _attack(self) -> Attack:
        return Attack(origin=Vector2(self._center), damage=Config.RESONANCE_DAMAGE)

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.synth.play(*self.PARRY_NOTE)
            self.weapon.empower(Config.PARRY_BONUS_DAMAGE)
