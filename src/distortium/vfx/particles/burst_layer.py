from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.vfx.particles.particle_emitter import EmitterSpec, ParticleEmitter
from distortium.vfx.particles.particle_pool import ParticlePool
from distortium.vfx.particles.particle_tuning import BurstSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.background_layer import BackgroundLayer


class BurstLayer(BackgroundLayer):
    '''Ráfagas de partículas de impacto: golpe que conecta, parry y onda afinada.

    Cada ``World`` tiene una (``world.particles``) en su primer plano. ``burst`` lanza un
    ``BurstSpec`` desde un punto del mundo; el pool es de capacidad fija, así que si se llena las
    partículas sobrantes se descartan.
    '''

    pool : ParticlePool
    _rng : random.Random
    _emitters : dict[EmitterSpec, ParticleEmitter]

    def __init__(self, vfx : VfxLibrary, rng : random.Random | None = None) -> None:
        self.pool = ParticlePool(ParticleTuning.BURST_CAPACITY, vfx,
                                 fade_in=ParticleTuning.BURST_FADE_IN, fade_out=ParticleTuning.BURST_FADE_OUT)
        self._rng = rng if rng is not None else random.Random()
        self._emitters = {}

    def burst(self, spec : BurstSpec, point : Vector2, tint : Color | None = None) -> None:
        region = Rect(int(point.x), int(point.y), 0, 0)
        for emitter_spec, count in spec.emitters:
            emitter = self._emitters.get(emitter_spec)
            if emitter is None:
                emitter = self._emitters[emitter_spec] = ParticleEmitter(emitter_spec, self._rng)
            emitter.emit(self.pool, region, count, tint=tint)

    @override
    def update(self, dt : float) -> None:
        self.pool.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self.pool.draw(renderer, camera_offset)
