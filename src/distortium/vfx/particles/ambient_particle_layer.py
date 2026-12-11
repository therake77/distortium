from __future__ import annotations

import random
from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Renderer
from distortium.vfx.particles.particle_emitter import ParticleEmitter
from distortium.vfx.particles.particle_pool import ParticlePool
from distortium.vfx.particles.particle_tuning import AmbientSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.background.background_layer import BackgroundLayer


class AmbientParticleLayer(BackgroundLayer):
    '''Las partículas de ambiente de un piso: caen, suben o derivan por la vista de la cámara.

    Vive en las capas del mundo, así que se congela con el hit-stop. Las partículas están en
    coordenadas de mundo; la capa solo conoce la vista de la cámara cuando se dibuja, de modo que
    espera al primer ``draw`` para poblar la pantalla (``prefill``) y después repone lo que muere
    según la tasa de cada emisor (``AmbientSpec``).
    '''

    pool : ParticlePool
    _emitters : list[tuple[ParticleEmitter, float]]
    _debt : list[float]
    _view : Rect | None
    _bounds : Rect | None

    def __init__(
            self,
            vfx : VfxLibrary,
            spec : AmbientSpec,
            rng : random.Random | None = None,
            bounds : Rect | None = None,
        ) -> None:
        rng = rng if rng is not None else random.Random()
        self.pool = ParticlePool(ParticleTuning.AMBIENT_CAPACITY, vfx,
                                 fade_in=ParticleTuning.AMBIENT_FADE_IN, fade_out=ParticleTuning.AMBIENT_FADE_OUT)
        self._emitters = [(ParticleEmitter(layer.emitter, rng), layer.rate) for layer in spec.layers]
        self._debt = [0.0] * len(self._emitters)
        self._view = None
        self._bounds = bounds

    @classmethod
    def for_floor(cls, vfx : VfxLibrary, floor_id : int, rng : random.Random | None = None) -> AmbientParticleLayer:
        return cls(vfx, ParticleTuning.ambient(floor_id), rng)

    @override
    def update(self, dt : float) -> None:
        self.pool.update(dt)
        if self._view is None:
            return
        for index, (emitter, rate) in enumerate(self._emitters):
            self._debt[index] += rate * dt
            count = int(self._debt[index])
            if count:
                self._debt[index] -= count
                emitter.emit(self.pool, emitter.spec.motion.region(self._view, ParticleTuning.SPAWN_BAND), count)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        margin = ParticleTuning.VIEW_MARGIN
        first = self._view is None
        logical = renderer.logical_size
        self._view = self._bounds if self._bounds is not None else Rect(
            int(camera_offset.x) - margin, int(camera_offset.y) - margin,
            int(logical.x) + 2 * margin, int(logical.y) + 2 * margin)
        if first:
            self._prefill()
        self.pool.draw(renderer, camera_offset)

    def _prefill(self) -> None:
        assert self._view is not None
        for emitter, rate in self._emitters:
            count = round(rate * sum(emitter.spec.life) / 2)
            emitter.emit(self.pool, emitter.spec.motion.region(self._view, ParticleTuning.SPAWN_BAND), count, prefill=True)
