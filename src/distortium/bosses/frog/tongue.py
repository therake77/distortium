from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import RingEffect
from distortium.render.renderer import Renderer
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

if TYPE_CHECKING:
    from distortium.world.base import World


class FrogTongue(Entity):
    '''La lengua de la rana: sale de la boca hacia donde estaba el jugador, se estira y se recoge.

    Antes de salir brilla un anillo dorado en la boca (``windup``): se puede rebatir. Rebatida queda
    **clavada** ``TONGUE_PIN_TIME`` s y sirve de plataforma one-way (una ``TileLayer`` invisible que se
    suma al suelo del mundo y se quita al soltarse): así se sube a golpear a la rana cuando tapa el cielo.

    Se dibuja repitiendo el tramo ``sprite`` a lo largo de la dirección, rotado; clavada se aclara
    (``PIN_TINT``). ``on_pinned`` avisa a la rana (que se lo pasa a la pelea como ``FrogEvent``).
    '''

    DRAW_LAYER : int = 25
    MIN_LENGTH : float = 40.0               # largo mínimo de la lengua
    HIDDEN_BELOW : float = 4.0              # con menos largo que esto no se dibuja
    RING_RADII : tuple[int, int] = (6, 44)  # el anillo dorado de la anticipación
    PIN_LENGTH : float = 0.75               # al clavarse queda al menos a esta fracción de su largo

    origin : Vector2
    direction : Vector2
    max_length : float
    windup : float
    length : float
    elapsed : float
    pinned : bool
    pin_time : float
    platform_layer : TileLayer | None
    sprite : Surface
    strike : Strike
    world : World | None
    on_pinned : Callable[[], None] | None
    _telegraphed : bool

    def __init__(
            self,
            origin : Vector2,
            direction : Vector2,
            sprite : Surface,
            max_length : float = T.TONGUE_LENGTH,
            windup : float = T.TONGUE_WINDUP,
            on_pinned : Callable[[], None] | None = None
        ) -> None:
        super().__init__(Vector2(origin), team=Team.ENEMY)
        self.origin = Vector2(origin)
        norm = direction.length()
        self.direction = Vector2(direction) / norm if norm > 1e-6 else Vector2(-1.0, 0.0)
        self.max_length = max(self.MIN_LENGTH, max_length)
        self.windup = max(0.0, windup)
        self.length = 0.0
        self.elapsed = 0.0
        self.pinned = False
        self.pin_time = 0.0
        self.platform_layer = None
        self.sprite = sprite
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.world = None
        self.on_pinned = on_pinned
        self._telegraphed = False

    @property
    def tip(self) -> Vector2:
        return self.origin + self.direction * self.length

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        if self.pinned:
            self.pin_time -= dt
            if self.pin_time <= 0.0:
                self._detach_platform(world)
                self.kill()
            return
        self.elapsed += dt
        if not self._telegraphed:
            self._telegraphed = True
            world.add(RingEffect(world.vfx, self.origin, *self.RING_RADII, max(0.2, self.windup), T.GLINT_PARRY,
                                 width=3, frames=8))
        if self.elapsed < self.windup:
            return
        strike_t = self.elapsed - self.windup
        if strike_t < T.TONGUE_STRIKE_TIME:
            self.length = self.max_length * min(1.0, strike_t / T.TONGUE_STRIKE_TIME)
            self.strike.sweep(self._area(), world)
            return
        retract_t = strike_t - T.TONGUE_STRIKE_TIME
        if retract_t < T.TONGUE_RETRACT_TIME:
            self.length = self.max_length * max(0.0, 1.0 - retract_t / T.TONGUE_RETRACT_TIME)
            return
        self.length = 0.0
        self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.length <= self.HIDDEN_BELOW:
            return
        angle = -math.degrees(math.atan2(self.direction.y, self.direction.x))
        width, height = self.sprite.get_size()
        steps = max(1, math.ceil(self.length / width))
        step = self.length / steps
        tint = T.PIN_TINT if self.pinned else None
        for i in range(steps):
            center = self.origin + self.direction * ((i + 0.5) * step) - camera_offset
            renderer.draw(self.sprite, Vector2(round(center.x - width / 2), round(center.y - height / 2)),
                          angle=angle, tint=tint)

    def release(self, world : World) -> None:
        '''Se suelta sin más (la pelea terminó): si estaba clavada, la plataforma desaparece.'''
        self._detach_platform(world)
        self.kill()

    # ------------------------------------------------------------------ golpe y rebatir

    def _area(self) -> Rect:
        '''La caja que cubre la lengua estirada, con su grosor.'''
        pad = round(T.TONGUE_THICKNESS / 2)
        p0, p1 = self.origin, self.tip
        left, top = round(min(p0.x, p1.x)) - pad, round(min(p0.y, p1.y)) - pad
        right, bottom = round(max(p0.x, p1.x)) + pad, round(max(p0.y, p1.y)) + pad
        return Rect(left, top, max(12, right - left), max(12, bottom - top))

    def _build_attack(self) -> Attack:
        return Attack(origin=Vector2(self.origin), source=self, damage=T.TONGUE_DAMAGE,
                      knockback=Vector2(T.TONGUE_KNOCKBACK), knockback_time=0.2, on_parried=self._on_parried)

    def _on_parried(self, defender : Entity) -> None:
        if self.pinned:
            return
        self.pinned = True
        self.pin_time = T.TONGUE_PIN_TIME
        self.length = max(self.length, self.max_length * self.PIN_LENGTH)
        if self.world is not None:
            self._attach_platform(self.world)
            self.world.add(RingEffect(self.world.vfx, self.tip, 8, 56, 0.35, T.GLINT_PARRY, width=3, frames=8))
        if self.on_pinned is not None:
            self.on_pinned()

    # ------------------------------------------------------------------ plataforma

    def _attach_platform(self, world : World) -> None:
        self._detach_platform(world)
        self.platform_layer = self._platform()
        world.ground.layers.append(self.platform_layer)

    def _detach_platform(self, world : World) -> None:
        if self.platform_layer is None:
            return
        self.platform_layer.collidable = False
        if self.platform_layer in world.ground.layers:
            world.ground.layers.remove(self.platform_layer)

    def _platform(self) -> TileLayer:
        '''Celdas one-way invisibles a lo largo de la lengua clavada.'''
        ts = T.TONGUE_PLATFORM_TILE
        p0, p1 = self.origin, self.tip
        left = math.floor(min(p0.x, p1.x) / ts) * ts - ts
        top = math.floor(min(p0.y, p1.y) / ts) * ts - ts
        right = math.ceil(max(p0.x, p1.x) / ts) * ts + ts
        bottom = math.ceil(max(p0.y, p1.y) / ts) * ts + ts
        cols, rows = max(2, (right - left) // ts), max(2, (bottom - top) // ts)
        grid = [["."] * cols for _ in range(rows)]
        samples = max(4, math.ceil(self.length / (ts * 0.5)))
        for index in range(samples + 1):
            point = p0 + (p1 - p0) * (index / samples)
            col = max(0, min(cols - 1, int((point.x - left) // ts)))
            row = max(0, min(rows - 1, int((point.y - top) // ts)))
            grid[row][col] = "="
        tongue = Material.invisible(one_way=True)
        return TileLayer(["".join(row) for row in grid], {"=": tongue}, ts, origin=Vector2(left, top))
