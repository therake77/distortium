from __future__ import annotations

import math
from typing import ClassVar

from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.vfx.particles.particle_kind import ParticleKind
from distortium.vfx.vfx_library import VfxLibrary


class ParticlePool:
    '''Reserva fija de partículas (patrón Object Pool) con listas paralelas preasignadas.

    Nada se crea ni se destruye mientras se juega: ``spawn`` ocupa un slot libre (si no hay, descarta la
    partícula) y al morir el slot vuelve a la pila de libres. Cada atributo vive en su propia lista
    (``x``, ``y``, ``vx``...) para no crear un objeto por partícula.

    ``update`` mueve y envejece; ``draw`` descarta lo que cae fuera de la pantalla y dibuja por tipo
    (``ParticleKind``) en tandas consecutivas. La opacidad sigue un trapecio (sube durante ``fade_in`` de
    la vida, baja durante ``fade_out``) y se cuantiza a ``ALPHA_STEP`` para acotar la
    caché de transformaciones del backend pygame. Siempre se dibuja a escala 1 y sin rotación: los
    tamaños salen de ``VfxLibrary.particle``.
    '''

    ALPHA_STEP : ClassVar[int] = 16
    KINDS : ClassVar[tuple[ParticleKind, ...]] = tuple(ParticleKind)

    capacity : int
    fade_in : float
    fade_out : float
    alive : int
    _vfx : VfxLibrary
    _x : list[float]
    _y : list[float]
    _vx : list[float]
    _vy : list[float]
    _age : list[float]
    _life : list[float]
    _damping : list[float]
    _peak : list[int]
    _kind : list[int]
    _size : list[int]
    _tint : list[Color]
    _free : list[int]
    _position : Vector2
    _surfaces : list[list[Surface]]
    _batches : list[list[tuple[Surface, float, float, int, Color]]]

    def __init__(self, capacity : int, vfx : VfxLibrary, *, fade_in : float = 0.0, fade_out : float = 1.0) -> None:
        self.capacity = capacity
        self.fade_in = fade_in
        self.fade_out = fade_out
        self.alive = 0
        self._vfx = vfx
        self._x = [0.0] * capacity
        self._y = [0.0] * capacity
        self._vx = [0.0] * capacity
        self._vy = [0.0] * capacity
        self._age = [0.0] * capacity
        self._life = [0.0] * capacity
        self._damping = [0.0] * capacity
        self._peak = [0] * capacity
        self._kind = [0] * capacity
        self._size = [0] * capacity
        self._tint = [(255, 255, 255)] * capacity
        self._free = list(range(capacity - 1, -1, -1))
        self._position = Vector2()
        self._surfaces = [vfx.particle_set(kind.asset, kind.sizes) for kind in self.KINDS]
        self._batches = [[] for _ in self.KINDS]

    def spawn(
            self,
            kind : ParticleKind,
            x : float,
            y : float,
            vx : float,
            vy : float,
            life : float,
            size : int,
            tint : Color,
            *,
            damping : float = 0.0,
            peak : int = 255,
            age : float = 0.0
        ) -> bool:
        '''Ocupa un slot libre. ``False`` si el pool está lleno (la partícula se descarta).'''
        if not self._free:
            return False
        i = self._free.pop()
        self._x[i], self._y[i], self._vx[i], self._vy[i] = x, y, vx, vy
        self._age[i], self._life[i] = age, life
        self._damping[i], self._peak[i] = damping, peak
        self._kind[i], self._size[i], self._tint[i] = self.KINDS.index(kind), size, tint
        self.alive += 1
        return True

    def update(self, dt : float) -> None:
        for i in range(self.capacity):
            life = self._life[i]
            if life <= 0.0:
                continue
            age = self._age[i] + dt
            if age >= life:
                self._life[i] = 0.0
                self._free.append(i)
                self.alive -= 1
                continue
            self._age[i] = age
            damping = self._damping[i]
            if damping > 0.0:
                k = math.exp(-damping * dt)
                self._vx[i] *= k
                self._vy[i] *= k
            self._x[i] += self._vx[i] * dt
            self._y[i] += self._vy[i] * dt

    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.alive == 0:
            return
        width, height = renderer.size.x, renderer.size.y
        cam_x, cam_y = camera_offset.x, camera_offset.y
        step, fade_in, fade_out = self.ALPHA_STEP, self.fade_in, self.fade_out
        life_of, age_of, peak_of = self._life, self._age, self._peak
        x_of, y_of, size_of, tint_of, kind_of = self._x, self._y, self._size, self._tint, self._kind
        batches = self._batches
        for batch in batches:
            batch.clear()
        for i in range(self.capacity):
            life = life_of[i]
            if life <= 0.0:
                continue
            kind = kind_of[i]
            image = self._surfaces[kind][size_of[i]]
            half_w, half_h = image.get_width() * 0.5, image.get_height() * 0.5
            sx, sy = x_of[i] - cam_x, y_of[i] - cam_y
            if sx + half_w < 0 or sx - half_w > width or sy + half_h < 0 or sy - half_h > height:
                continue
            t = age_of[i] / life
            envelope = min(1.0, (1.0 - t) / fade_out, t / fade_in if fade_in > 0.0 else 1.0)
            alpha = round(peak_of[i] * envelope / step) * step
            if alpha > 0:
                batches[kind].append((image, sx - half_w, sy - half_h, min(alpha, 255), tint_of[i]))
        position = self._position
        draw = renderer.draw
        for kind, batch in zip(self.KINDS, batches):
            blend = kind.blend
            for image, x, y, alpha, tint in batch:
                position.update(x, y)
                draw(image, position, alpha=alpha, blend=blend, tint=tint)

    def clear(self) -> None:
        self._life = [0.0] * self.capacity
        self._free = list(range(self.capacity - 1, -1, -1))
        self.alive = 0
