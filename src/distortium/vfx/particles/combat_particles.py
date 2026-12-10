from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.entities.harmony import HarmonyEvent
from distortium.entities.parry import ParryEvent
from distortium.vfx.particles.particle_tuning import BurstSpec, ParticleTuning

if TYPE_CHECKING:
    from distortium.entities.player import Player
    from distortium.entities.wave_charge import WaveFired
    from distortium.entities.weapon import WeaponHit
    from distortium.render.renderer import Color
    from distortium.world.base import World


class CombatParticles:
    '''Las ráfagas de partículas del combate del profesor (patrón Observer).

    Escucha eventos que ya existen y pide ráfagas al mundo (``world.particles``); las entidades no saben
    de partículas:

    - un golpe del diapasón que daña -> ``ParticleTuning.HIT`` en el punto de impacto;
    - rebatir -> ``ParticleTuning.PARRY`` en las púas del diapasón (``tines``, lo da el ``Player``);
    - la onda afinada -> ``ParticleTuning.WAVE`` donde golpeó el pomo, con el color del acento;
    - el acorde perfecto (la Armonía se gasta) -> ``ParticleTuning.WAVE`` en dorado, desde el profesor
      (``center``, lo da el ``Player``).

    Los eventos llegan cuando ocurren (un parry, durante el ``update`` del enemigo que atacó) y las ráfagas
    salen en el siguiente ``update``, que trae el mundo, igual que ``ParryFeedback``.
    '''

    CHORD_TINT : tuple[int, int, int] = (242, 206, 116)     # el dorado del acorde perfecto

    tines : Callable[[], Vector2]
    center : Callable[[], Vector2]
    accent : Color
    pending : list[tuple[BurstSpec, Callable[[], Vector2], Color | None]]

    def __init__(self, tines : Callable[[], Vector2], accent : Color, center : Callable[[], Vector2] | None = None) -> None:
        self.tines = tines
        self.center = center if center is not None else tines
        self.accent = accent
        self.pending = []

    def bind(self, player : Player) -> None:
        '''Se suscribe a los eventos de ``player`` (una vez, al crearlo).'''
        controller = player.controller
        controller.weapon.subscribe(self._on_hit)
        controller.parry.subscribe(self._on_parry)
        controller.charge.subscribe(self._on_wave)
        controller.harmony.subscribe(self._on_harmony)

    def update(self, world : World) -> None:
        bursts, self.pending = self.pending, []
        for spec, point, tint in bursts:
            world.particles.burst(spec, point(), tint)

    def reset(self) -> None:
        self.pending.clear()

    def _on_hit(self, hit : WeaponHit) -> None:
        if hit.result.landed:
            point = Vector2(hit.point)
            self.pending.append((ParticleTuning.HIT, lambda: point, None))

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.pending.append((ParticleTuning.PARRY, self.tines, None))

    def _on_harmony(self, event : HarmonyEvent) -> None:
        if event == HarmonyEvent.SPENT:
            self.pending.append((ParticleTuning.WAVE, self.center, self.CHORD_TINT))

    def _on_wave(self, fired : WaveFired) -> None:
        if fired.tuned:
            point = Vector2(fired.point)
            self.pending.append((ParticleTuning.WAVE, lambda: point, self.accent))
