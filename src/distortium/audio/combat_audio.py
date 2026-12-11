from __future__ import annotations

from typing import TYPE_CHECKING

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.combat import HitResult
from distortium.entities.harmony import HarmonyEvent
from distortium.entities.health import HealthEvent
from distortium.entities.movement_event import MovementEvent
from distortium.entities.parry import ParryEvent

if TYPE_CHECKING:
    from distortium.entities.player import Player
    from distortium.entities.wave_charge import WaveFired
    from distortium.entities.weapon import WeaponHit


class CombatAudio:
    '''Los sonidos del profesor en combate (patrón Observer).

    Escucha los eventos que ya existen y elige qué suena; ninguna mecánica llama a un sonido:

    - ``Parry``: rebatir -> ``PARRY`` (el golpe metálico, en el instante del impacto).
    - ``TuningFork``: un golpe que no daña (lo falso, invulnerable) -> ``DULL_HIT``. Un golpe que acierta
      ya suena: la nota de la resonancia (``Resonance`` con ``ToneSynth``), que sube con la cadena.
    - ``Health``: recibir daño -> ``HURT``.
    - ``PlayerController``: saltar, aterrizar y el dash -> ``JUMP``, ``LAND``, ``DASH``.
    - ``WaveCharge``: sale la onda -> ``WAVE_CAST``, o ``TUNED_WAVE`` si es la afinada.
    - ``Harmony``: se llena -> ``HARMONY_READY``; se gasta (sale el acorde perfecto) -> ``CHORD``.

    Los pasos (``STEP``) no suenan todavía: el controlador no sabe cuándo apoya cada pie (eso es de la
    animación de correr).
    '''

    sounds : SoundLibrary

    def __init__(self, sounds : SoundLibrary | None = None) -> None:
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()

    def bind(self, player : Player) -> None:
        '''Se suscribe a los eventos de ``player`` (una vez, al crearlo).'''
        controller = player.controller
        controller.parry.subscribe(self._on_parry)
        controller.weapon.subscribe(self._on_hit)
        controller.subscribe(self._on_move)
        controller.charge.subscribe(self._on_wave)
        controller.harmony.subscribe(self._on_harmony)
        if player.health is not None:
            player.health.subscribe(self._on_health)

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.sounds.play(SoundCue.PARRY)

    def _on_hit(self, hit : WeaponHit) -> None:
        if hit.result is HitResult.IGNORED:
            self.sounds.play(SoundCue.DULL_HIT)

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.sounds.play(SoundCue.HURT)

    def _on_move(self, event : MovementEvent) -> None:
        cue = {MovementEvent.JUMPED: SoundCue.JUMP, MovementEvent.LANDED: SoundCue.LAND,
               MovementEvent.DASHED: SoundCue.DASH}.get(event)
        if cue is not None:
            self.sounds.play(cue)

    def _on_harmony(self, event : HarmonyEvent) -> None:
        self.sounds.play(SoundCue.HARMONY_READY if event == HarmonyEvent.READY else SoundCue.CHORD)

    def _on_wave(self, fired : WaveFired) -> None:
        self.sounds.play(SoundCue.TUNED_WAVE if fired.tuned else SoundCue.WAVE_CAST)
