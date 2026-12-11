from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.combat import HitResult
from distortium.entities.harmony import HarmonyEvent
from distortium.entities.health import HealthEvent
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.thrown_fork import ThrownFork
from distortium.entities.weapon import WeaponPhase

if TYPE_CHECKING:
    from pygame.mixer import Channel

    from distortium.entities.player import Player
    from distortium.entities.player_controller import PlayerController
    from distortium.entities.wave_charge import WaveFired
    from distortium.entities.weapon import TuningFork, WeaponHit


class CombatAudio:
    '''Los sonidos del profesor en combate (patrón Observer).

    Escucha los eventos que ya existen y elige qué suena; ninguna mecánica llama a un sonido. Las capas
    físicas (``*_FOLEY``, ``PAIN``, ``DASH_WHOOSH``, ``PARRY_METAL``) suenan JUNTO a los tonos afinados de
    siempre, antes que ellos:

    - ``Parry``: rebatir -> ``PARRY_METAL`` + ``PARRY`` (el golpe metálico, en el instante del impacto).
    - ``TuningFork``: un golpe que no daña (lo falso, invulnerable) -> ``DULL_HIT``. Uno cuerpo a cuerpo que
      daña -> ``FLESH_HIT`` (además de la nota de la resonancia, ``Resonance`` con ``ToneSynth``); el del
      diapasón lanzado -> ``FORK_IMPACT``. Cada golpe del combo suena al entrar en su fase activa
      (``SWING``, ``update``).
    - ``Health``: recibir daño -> ``PAIN`` + ``HURT``; morir -> ``DEATH``.
    - ``PlayerController``: saltar, aterrizar, el dash y los pasos -> ``JUMP``, ``LAND``, ``DASH``, ``STEP``
      con su capa; lanzar el diapasón -> ``FORK_THROW`` y el giro en bucle (``FORK_SPIN``) hasta que vuelve
      a la mano (``FORK_CATCH``) o desaparece (``update``).
    - ``WaveCharge``: sale la onda -> ``WAVE_CAST``, o ``TUNED_WAVE`` si es la afinada.
    - ``Harmony``: se llena -> ``HARMONY_READY``; se gasta (sale el acorde perfecto) -> ``CHORD``.
    '''

    MOVES : ClassVar[dict[MovementEvent, tuple[SoundCue, ...]]] = {
        MovementEvent.JUMPED: (SoundCue.JUMP_FOLEY, SoundCue.JUMP),
        MovementEvent.LANDED: (SoundCue.LAND_FOLEY, SoundCue.LAND),
        MovementEvent.DASHED: (SoundCue.DASH_WHOOSH, SoundCue.DASH),
        MovementEvent.STEPPED: (SoundCue.STEP_FOLEY, SoundCue.STEP),
    }

    sounds : SoundLibrary
    weapon : TuningFork | None
    controller : PlayerController | None
    spin : Channel | None           # el bucle del diapasón girando, mientras vuela
    _phase : WeaponPhase

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.weapon = None
        self.controller = None
        self.spin = None
        self._phase = WeaponPhase.READY

    def bind(self, player : Player) -> None:
        '''Se suscribe a los eventos de ``player`` (una vez, al crearlo).'''
        controller = player.controller
        self.controller = controller
        self.weapon = controller.weapon
        controller.parry.subscribe(self._on_parry)
        controller.weapon.subscribe(self._on_hit)
        controller.subscribe(self._on_move)
        controller.charge.subscribe(self._on_wave)
        controller.harmony.subscribe(self._on_harmony)
        if player.health is not None:
            player.health.subscribe(self._on_health)

    def update(self) -> None:
        '''Lo que no avisa con un evento: el golpe que entra en su fase activa (``SWING``) y el bucle del
        diapasón, que se corta si ya no anda lanzado.'''
        if self.weapon is not None:
            phase = self.weapon.phase
            if phase == WeaponPhase.ACTIVE and self._phase != WeaponPhase.ACTIVE:
                self.sounds.play(SoundCue.SWING)
            self._phase = phase
        if self.spin is not None and self.controller is not None and not self.controller.fork_out:
            self._stop_spin()

    def reset(self) -> None:
        '''Al reaparecer: ningún bucle queda sonando.'''
        self._stop_spin()
        self._phase = WeaponPhase.READY

    def _stop_spin(self) -> None:
        if self.spin is not None:
            self.spin.stop()
            self.spin = None

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.sounds.play(SoundCue.PARRY_METAL)
            self.sounds.play(SoundCue.PARRY)

    def _on_hit(self, hit : WeaponHit) -> None:
        if hit.result is HitResult.IGNORED:
            self.sounds.play(SoundCue.DULL_HIT)
        elif hit.result.landed:
            self.sounds.play(SoundCue.FORK_IMPACT if hit.move is ThrownFork.MOVE else SoundCue.FLESH_HIT)

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.sounds.play(SoundCue.PAIN)
            self.sounds.play(SoundCue.HURT)
        elif event == HealthEvent.DIED:
            self.sounds.play(SoundCue.DEATH)

    def _on_move(self, event : MovementEvent) -> None:
        for cue in self.MOVES.get(event, ()):
            self.sounds.play(cue)
        if event == MovementEvent.THROWN:
            self.sounds.play(SoundCue.FORK_THROW)
            self._stop_spin()
            self.spin = self.sounds.loop(SoundCue.FORK_SPIN)
        elif event == MovementEvent.CAUGHT:
            self._stop_spin()
            self.sounds.play(SoundCue.FORK_CATCH)

    def _on_harmony(self, event : HarmonyEvent) -> None:
        self.sounds.play(SoundCue.HARMONY_READY if event == HarmonyEvent.READY else SoundCue.CHORD)

    def _on_wave(self, fired : WaveFired) -> None:
        self.sounds.play(SoundCue.TUNED_WAVE if fired.tuned else SoundCue.WAVE_CAST)
