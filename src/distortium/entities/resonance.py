from __future__ import annotations

from pygame import Vector2

from distortium.audio.tone_synth import ToneSynth
from distortium.entities.effects import FlareEffect, RingEffect
from distortium.entities.parry import Parry, ParryEvent
from distortium.entities.weapon import TuningFork, WeaponHit
from distortium.shared.config import Config
from distortium.shared.timer import Timer


class Resonance:
    '''Resonancia del diapasón y la retroalimentación de cada golpe (temp/jefes.md, "Arma: el diapasón").

    - Cada golpe que acierta dentro de ``RESONANCE_WINDOW`` s del anterior sube una nota (``NOTES``). Al
      golpe número ``RESONANCE_HITS`` (un combo entero que acierta: barrido, contrabarrido, golpe
      descendente y estocada final) suena un acorde y el diapasón queda **afinado** ``RESONANCE_TUNED_TIME``
      s (``tuned``): la próxima onda sonora sale al instante y amplificada (``WaveCharge`` la gasta con
      ``consume``). La verdad que se repite afina el instrumento. Después la cadena vuelve a empezar.
    - Cada acierto congela el mundo un instante (*hit stop*, ``HIT_STOP``) y hace temblar un poco la
      cámara; los anillos de vibración los suelta el propio ``TuningFork``.
    - Rebatir deja el próximo golpe con daño extra (``PARRY_BONUS_DAMAGE``). El sonido del parry no es
      un tono: es un archivo (``Config.PARRY_SOUND``) y lo hace sonar ``ParryFeedback``.

    Se engancha a los eventos del arma y del parry: ninguno de los dos sabe que existe. Las ondas sonoras
    no suben la cadena: solo los golpes del diapasón la afinan.
    '''

    NOTES : tuple[int, ...] = (0, 2, 4, 7)      # semitonos sobre La 440: La, Si, Do#, Mi
    CHORD : tuple[int, ...] = (0, 4, 7, 12)      # La mayor con la octava
    RING : tuple[int, int, int, int] = (236, 230, 222, 220)
    FLARE : tuple[int, int, int] = (255, 236, 220)
    TUNE_STOP : float = 0.1                      # s de hit stop al afinarse (más que un golpe normal)

    weapon : TuningFork
    synth : ToneSynth
    chain : int
    window : Timer
    tuned_timer : Timer
    tunings : int                  # veces que se afinó (estadísticas del modo desafío)

    def __init__(self, weapon : TuningFork, parry : Parry, synth : ToneSynth | None = None) -> None:
        self.weapon = weapon
        self.synth = synth if synth is not None else ToneSynth.shared()
        self.chain = 0
        self.window = Timer(Config.RESONANCE_WINDOW)
        self.tuned_timer = Timer(Config.RESONANCE_TUNED_TIME)
        self.tunings = 0
        self.synth.preload(*((note,) for note in self.NOTES), self.CHORD)
        weapon.subscribe(self._on_hit)
        parry.subscribe(self._on_parry)

    @property
    def tuned(self) -> bool:
        '''¿El diapasón está afinado? (la próxima onda sale al instante y amplificada).'''
        return self.tuned_timer.active

    def consume(self) -> None:
        '''La onda afinada salió: el diapasón deja de estar afinado.'''
        self.tuned_timer.stop()

    def update(self, dt : float) -> None:
        self.window.update(dt)
        self.tuned_timer.update(dt)
        if not self.window.active:
            self.chain = 0

    def reset(self) -> None:
        self.chain = 0
        self.window.stop()
        self.tuned_timer.stop()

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
            self._tune(hit)

    def _tune(self, hit : WeaponHit) -> None:
        '''El diapasón se afina: acorde, anillos amplios desde el impacto, un destello y una pausa más larga.'''
        self.synth.play(*self.CHORD)
        self.tuned_timer.start()
        self.tunings += 1
        point = Vector2(hit.point)
        radius = round(Config.RESONANCE_RADIUS)
        hit.world.add(RingEffect(hit.world.vfx, point, 10, radius, 0.4, self.RING, width=3, frames=8))
        hit.world.add(RingEffect(hit.world.vfx, point, 6, round(radius * 0.65), 0.32, self.weapon.impact_color, width=3, frames=6))
        hit.world.add(FlareEffect(hit.world.vfx, lambda: point, 70.0, 0.4, self.FLARE))
        hit.world.freeze(self.TUNE_STOP)
        hit.world.shake(Config.HIT_SHAKE * 2)
        if self.weapon.trail is not None:
            self.weapon.trail.brighten()        # el golpe que afina deja una estela más brillante

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.weapon.empower(Config.PARRY_BONUS_DAMAGE)
