from __future__ import annotations

import math
from collections.abc import Callable
from enum import StrEnum
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_layout import Ledge, MoonPiece
from distortium.entities.base import Entity
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material

if TYPE_CHECKING:
    from distortium.world.base import World


class ShardState(StrEnum):
    '''Las etapas de un pedazo de luna, en orden. Solo ``FIRM`` y ``CRACKED`` se pueden pisar.'''
    FIRM = "firme"              # entero
    CRACKED = "agrietado"       # brilla por sus grietas: aviso de que va a caer
    FALLING = "cayendo"         # soltó la plataforma y cae al vacío acelerando
    GONE = "perdido"            # ya no está (se quitó del mundo)


class ShardEvent(StrEnum):
    '''Lo que un pedazo avisa a quien escuche (patrón Observer): el sonido y los efectos se enganchan aquí.'''
    CRACKED = "cracked"         # empezó a brillar por las grietas
    FELL = "fell"               # se soltó y empezó a caer


ShardListener = Callable[[ShardEvent, "MoonShard"], None]


class MoonShard(Entity):
    '''Un pedazo de la luna rota: una plataforma que flota sobre el vacío y que se puede agrietar y caer.

    Es una entidad sin cuerpo (se dibuja detrás de la rana y del jugador) con su propia plataforma: una
    ``TileLayer`` one-way invisible que se suma al suelo del mundo al ``attach`` y se quita al caer, como
    la lengua clavada (``FrogTongue``). Los cuerpos aterrizan sobre ella desde arriba.

    Su ciclo es una máquina simple de cuatro estados (``ShardState``): ``FIRM`` -> ``CRACKED`` (``crack``:
    brilla por sus grietas ``MOON_CRACK_WARNING`` s, cada vez más rápido y con un temblor) -> ``FALLING``
    (suelta la plataforma y cae acelerando mientras se desvanece) -> ``GONE`` (``kill``: el mundo la retira).
    Si ``hold`` (lo pone el ``MoonField``) dice que el aviso terminó pero alguien que no debe caer la está
    pisando (la rana), espera sin dejar de brillar.

    El brillo es el mismo PNG dibujado otra vez, sumando luz (``BlendMode.ADD``) con la opacidad latiendo:
    no hay formas dibujadas con código. ``position`` es la esquina del dibujo; la superficie caminable queda
    ``inset`` px más abajo.
    '''

    DRAW_LAYER : int = 4                    # detrás de las marcas del suelo (5), de la rana (10) y del jugador
    GLOW : Color = (255, 240, 214)
    ALPHA_STEP : int = 15                   # opacidad cuantizada: el backend pygame guarda una versión por valor

    piece : MoonPiece
    sprite : Surface
    inset : float                           # px entre el borde de arriba del dibujo y la superficie
    surface_y : float                       # y de la superficie mientras no cae
    state : ShardState
    elapsed : float                         # s en el estado actual
    fallen : float                          # px que lleva cayendo
    fall_speed : float
    platform_layer : TileLayer
    listeners : list[ShardListener]
    hold : Callable[[MoonShard], bool] | None
    world : World | None
    _left : float
    _right : float

    def __init__(self, piece : MoonPiece, sprite : Surface, origin_x : float, water_y : float, inset : float) -> None:
        super().__init__(Vector2(origin_x + piece.x, water_y + piece.top - inset))
        self.piece = piece
        self.sprite = sprite
        self.inset = inset
        self.surface_y = water_y + piece.top
        self.state = ShardState.FIRM
        self.elapsed = 0.0
        self.fallen = 0.0
        self.fall_speed = 0.0
        self.listeners = []
        self.hold = None
        self.world = None
        trim = T.MOON_EDGE_TRIM
        self._left = round(self.position.x + trim)
        columns = max(1, int((sprite.get_width() - 2 * trim) // T.MOON_PLATFORM_TILE))
        self._right = self._left + columns * T.MOON_PLATFORM_TILE       # la plataforma y ``right`` miden lo mismo
        self.platform_layer = self._platform(columns)

    # ------------------------------------------------------------------ consultas

    @property
    @override
    def rect(self) -> Rect:
        '''El dibujo entero, donde esté ahora (cae con la pieza).'''
        return Rect(round(self.position.x), round(self.position.y), self.sprite.get_width(), self.sprite.get_height())

    @property
    def left(self) -> float:
        return self._left

    @property
    def right(self) -> float:
        return self._right

    @property
    def width(self) -> float:
        return self._right - self._left

    @property
    def center_x(self) -> float:
        return (self._left + self._right) / 2

    @property
    def ledge(self) -> Ledge:
        return Ledge(self._left, self._right, self.surface_y)

    @property
    def standable(self) -> bool:
        '''Se puede pisar: entera o agrietada (todavía sostiene).'''
        return self.state in (ShardState.FIRM, ShardState.CRACKED)

    @property
    def is_throne(self) -> bool:
        return self.piece.throne

    def covers(self, x : float) -> bool:
        return self._left <= x <= self._right

    # ------------------------------------------------------------------ eventos

    def subscribe(self, listener : ShardListener) -> None:
        self.listeners.append(listener)

    def _emit(self, event : ShardEvent) -> None:
        for listener in list(self.listeners):
            listener(event, self)

    # ------------------------------------------------------------------ mundo y plataforma

    def attach(self, world : World) -> None:
        '''La suma al mundo: la entidad (se dibuja y avanza) y su plataforma (se pisa).'''
        self.world = world
        world.add(self)
        self._attach_platform(world)

    def release(self, world : World) -> None:
        '''La quita sin más (se acabó la arena): ni plataforma ni dibujo.'''
        self._detach_platform(world)
        self.state = ShardState.GONE
        self.kill()

    def _attach_platform(self, world : World) -> None:
        if self.platform_layer not in world.ground.layers:
            self.platform_layer.collidable = True
            world.ground.layers.append(self.platform_layer)

    def _detach_platform(self, world : World) -> None:
        self.platform_layer.collidable = False
        if self.platform_layer in world.ground.layers:
            world.ground.layers.remove(self.platform_layer)

    def _platform(self, columns : int) -> TileLayer:
        '''Celdas one-way invisibles a lo ancho de la superficie, ``MOON_PLATFORM_ROWS`` filas de grosor.'''
        tile = T.MOON_PLATFORM_TILE
        grid = ["=" * columns] * T.MOON_PLATFORM_ROWS
        origin = Vector2(self._left, round(self.surface_y))
        return TileLayer(grid, {"=": Material.invisible(one_way=True)}, tile, origin=origin)

    # ------------------------------------------------------------------ ciclo

    def crack(self) -> bool:
        '''Empieza a brillar por las grietas. Devuelve ``False`` si no estaba entera.'''
        if self.state is not ShardState.FIRM:
            return False
        self.state = ShardState.CRACKED
        self.elapsed = 0.0
        self._emit(ShardEvent.CRACKED)
        return True

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        if self.state is ShardState.CRACKED:
            if self.elapsed >= T.MOON_CRACK_WARNING and not (self.hold is not None and self.hold(self)):
                self._fall(world)
        elif self.state is ShardState.FALLING:
            self.fall_speed += T.MOON_FALL_GRAVITY * dt
            step = self.fall_speed * dt
            self.position.y += step
            self.fallen += step
            if self.fallen >= T.MOON_FALL_GONE:
                self.state = ShardState.GONE
                self.kill()

    def _fall(self, world : World) -> None:
        self.state = ShardState.FALLING
        self.elapsed = 0.0
        self._detach_platform(world)
        self._emit(ShardEvent.FELL)

    # ------------------------------------------------------------------ dibujo

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.state is ShardState.GONE:
            return
        shiver = self._shiver()
        at = self.position - camera_offset
        position = Vector2(round(at.x + shiver.x), round(at.y + shiver.y))
        renderer.draw(self.sprite, position, alpha=self._alpha())
        glow = self._glow_alpha()
        if glow > 0:
            renderer.draw(self.sprite, position, alpha=glow, blend=BlendMode.ADD, tint=self.GLOW)

    def _progress(self) -> float:
        '''0..1 a lo largo del aviso (1 si ya lo cumplió y espera).'''
        return min(1.0, self.elapsed / T.MOON_CRACK_WARNING)

    def _shiver(self) -> Vector2:
        if self.state is not ShardState.CRACKED:
            return Vector2(0, 0)
        k = self._progress() ** 2 * T.MOON_SHIVER
        return Vector2(math.sin(self.elapsed * 71.0) * k, math.sin(self.elapsed * 53.0 + 1.3) * k * 0.5)

    def _alpha(self) -> int:
        if self.state is not ShardState.FALLING:
            return 255
        fade = max(0.0, 1.0 - self.fallen / T.MOON_FALL_FADE)
        return round(255 * fade / self.ALPHA_STEP) * self.ALPHA_STEP

    def _glow_alpha(self) -> int:
        '''Latido del brillo por las grietas: cada vez más rápido y más fuerte, hasta que cae.'''
        if self.state is ShardState.FALLING:
            return self._alpha() * T.MOON_GLOW_ALPHA // 255
        if self.state is not ShardState.CRACKED:
            return 0
        k = self._progress()
        period = T.MOON_GLOW_PERIOD + (T.MOON_GLOW_PERIOD_END - T.MOON_GLOW_PERIOD) * k
        pulse = 0.5 + 0.5 * math.sin(self.elapsed * 2.0 * math.pi / period)
        level = (0.35 + 0.65 * k) * (0.45 + 0.55 * pulse)
        return round(T.MOON_GLOW_ALPHA * level / self.ALPHA_STEP) * self.ALPHA_STEP
