from __future__ import annotations

import random
from collections.abc import Iterator
from typing import TYPE_CHECKING

import pygame
from pygame import Surface

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_layout import Ledge, MoonLayout, MoonPiece, MoonReach
from distortium.bosses.frog.moon_shard import MoonShard, ShardListener, ShardState
from distortium.entities.base import Entity
from distortium.shared.asset_manager import AssetManager

if TYPE_CHECKING:
    from distortium.world.base import World


class MoonField:
    '''La luna rota entera: el conjunto de pedazos sobre los que se pelea (patrón Composite).

    Reúne los ``MoonShard`` y contesta lo que la pelea pregunta de ellos como conjunto:

    - dónde hay suelo (``floor_at``), qué pieza pisa alguien (``shard_under``) y cuánto margen le queda
      hacia un lado (``room_ahead``): lo usan los ataques de la rana para caer, tirar y soltar renacuajos
      siempre sobre una pieza;
    - cuál agrietar cuando toca (``crack_next``) sin dejar la arena injugable, y cuándo toca
      (``crack_schedule``: umbrales de vida de la rana, repartidos a lo largo de la pelea);
    - a quién proteger (``guarded``): una pieza que acaba su aviso con la rana encima espera a que se baje;
    - ``calm``: ninguna pieza más se suelta (al morir la rana, mientras la luz se lo traga todo).

    El ``origin_x`` es el borde izquierdo de la arena y ``water_y`` el nivel del agua: las coordenadas del
    plano (``MoonLayout``) son relativas a ellos. ``void_y`` es la línea del vacío: lo que la cruza se pierde
    (el jugador pierde, ver ``FallZone``). ``subscribe`` escucha a todos los pedazos (``ShardEvent``).
    '''

    layout : MoonLayout
    shards : list[MoonShard]
    origin_x : float
    water_y : float
    void_y : float
    guarded : list[Entity]
    steady : bool                   # ya no se suelta ninguna pieza (``calm``)

    def __init__(self, layout : MoonLayout, shards : list[MoonShard], origin_x : float, water_y : float, void_y : float) -> None:
        self.layout = layout
        self.shards = shards
        self.origin_x = origin_x
        self.water_y = water_y
        self.void_y = void_y
        self.guarded = []
        self.steady = False
        for shard in self.shards:
            shard.hold = self._is_guarded

    @classmethod
    def build(cls, assets : AssetManager, layout : MoonLayout, origin_x : float, water_y : float, void_y : float) -> MoonField:
        '''Carga y reduce los PNG de cada pieza (``MoonPiece.scale``) y arma los pedazos.'''
        shards = [MoonShard(piece, cls._sprite(assets, piece), origin_x, water_y, round(layout.SURFACE_INSET * piece.scale))
                  for piece in layout.pieces]
        return cls(layout, shards, origin_x, water_y, void_y)

    @staticmethod
    def _sprite(assets : AssetManager, piece : MoonPiece) -> Surface:
        image = assets.load_image(piece.image)
        if piece.scale == 1.0:
            return image
        size = (round(image.get_width() * piece.scale), round(image.get_height() * piece.scale))
        return pygame.transform.smoothscale(image, size)

    # ------------------------------------------------------------------ el mundo

    def attach(self, world : World) -> None:
        '''Suma todos los pedazos (dibujo y plataforma) al mundo.'''
        for shard in self.shards:
            shard.attach(world)

    def release(self, world : World) -> None:
        for shard in self.shards:
            shard.release(world)

    def subscribe(self, listener : ShardListener) -> None:
        for shard in self.shards:
            shard.subscribe(listener)

    def guard(self, entity : Entity) -> None:
        '''Que ninguna pieza se suelte con ``entity`` encima (la rana).'''
        self.guarded.append(entity)

    def calm(self) -> None:
        '''Las piezas que ya brillan por sus grietas se quedan donde están, sin caer (el final de la pelea: nadie
        debe perder el suelo mientras la luz crece).'''
        self.steady = True

    def _is_guarded(self, shard : MoonShard) -> bool:
        return self.steady or any(self.shard_under(entity) is shard for entity in self.guarded if entity.alive)

    # ------------------------------------------------------------------ consultas

    def __iter__(self) -> Iterator[MoonShard]:
        return iter(self.shards)

    @property
    def throne(self) -> MoonShard:
        return next(shard for shard in self.shards if shard.is_throne)

    @property
    def entry(self) -> MoonShard:
        '''La pieza de la entrada: la primera del plano (se pisa al aparecer o reaparecer).'''
        return self.shards[0]

    @property
    def alive(self) -> list[MoonShard]:
        '''Las piezas que siguen en juego (cualquiera menos las ya perdidas), cayendo incluidas.'''
        return [shard for shard in self.shards if shard.state is not ShardState.GONE]

    @property
    def standable(self) -> list[MoonShard]:
        return [shard for shard in self.shards if shard.standable]

    @property
    def firm(self) -> list[MoonShard]:
        return [shard for shard in self.shards if shard.state is ShardState.FIRM]

    @property
    def crackable(self) -> bool:
        '''Todavía puede caer alguna pieza más (quedan más de ``MOON_MIN_OUTER`` firmes además del trono).'''
        return len([shard for shard in self.firm if not shard.is_throne]) > T.MOON_MIN_OUTER

    def floor_at(self, x : float) -> float | None:
        '''La superficie más alta que se pisa en ``x`` (``None`` si ahí solo hay vacío).'''
        tops = [shard.surface_y for shard in self.standable if shard.covers(x)]
        return min(tops) if tops else None

    def shard_under(self, entity : Entity) -> MoonShard | None:
        '''La pieza que ``entity`` pisa o que tiene debajo si está en el aire: la más alta que se superpone
        con su hitbox a lo ancho y queda a sus pies (o hasta ``MOON_STAND_TOLERANCE`` px más arriba).'''
        box = entity.rect
        feet = box.bottom - T.MOON_STAND_TOLERANCE
        below = [shard for shard in self.standable
                 if shard.right > box.left and shard.left < box.right and shard.surface_y >= feet]
        return min(below, key=lambda shard: shard.surface_y, default=None)

    def shard_at(self, x : float, not_above : float | None = None) -> MoonShard:
        '''La pieza donde cae un cuerpo que está en ``x``: la más alta que lo cubre y no queda por encima de
        ``not_above`` (una altura de pies); si no hay, la más cercana a lo ancho (``nearest``).'''
        floor = float("-inf") if not_above is None else not_above - T.MOON_STAND_TOLERANCE
        under = [shard for shard in self.standable if shard.covers(x) and shard.surface_y >= floor]
        return min(under, key=lambda shard: shard.surface_y) if under else self.nearest(x)

    def nearest(self, x : float) -> MoonShard:
        '''La pieza en pie más cercana a ``x`` a lo ancho (la propia si ``x`` cae sobre una).'''
        pieces = self.standable or [self.throne]
        return min(pieces, key=lambda shard: 0.0 if shard.covers(x) else min(abs(x - shard.left), abs(x - shard.right)))

    def room_ahead(self, entity : Entity, direction : int) -> float:
        '''Cuánto le falta a ``entity`` para llegar al borde de su pieza yendo hacia ``direction`` (-1 o 1):
        0 si no tiene pieza debajo.'''
        shard = self.shard_under(entity)
        if shard is None:
            return 0.0
        box = entity.rect
        return max(0.0, shard.right - box.right) if direction > 0 else max(0.0, box.left - shard.left)

    # ------------------------------------------------------------------ agrietar

    def crack_schedule(self) -> tuple[float, ...]:
        '''Las fracciones de vida de la rana (de mayor a menor) a las que toca agrietar una pieza: tantas como
        piezas pueden caer todavía (las firmes de afuera menos ``MOON_MIN_OUTER``), parejas entre
        ``MOON_CRACK_FIRST`` y ``MOON_CRACK_LAST``. Así las grietas se reparten por toda la pelea y no se
        gastan en los primeros golpes. Con una sola, cae a medio camino entre las dos marcas.'''
        count = max(0, len([shard for shard in self.firm if not shard.is_throne]) - T.MOON_MIN_OUTER)
        if count == 0:
            return ()
        if count == 1:
            return ((T.MOON_CRACK_FIRST + T.MOON_CRACK_LAST) / 2,)
        step = (T.MOON_CRACK_FIRST - T.MOON_CRACK_LAST) / (count - 1)
        return tuple(T.MOON_CRACK_FIRST - step * index for index in range(count))

    def crack_next(self, rng : random.Random, frog : Entity | None = None, player : Entity | None = None) -> MoonShard | None:
        '''Agrieta una pieza de las de afuera (la elige el azar entre las que no estorban). Nunca el trono ni una que pisan la rana o el jugador en ese
        momento (ni la que esperan los protegidos), y se detiene cuando quedan solo el trono y
        ``MOON_MIN_OUTER`` piezas firmes. Tampoco deja una pieza aislada: lo que queda siempre se alcanza
        desde el trono (``MoonReach.connected``). Devuelve la pieza agrietada o ``None``.'''
        outer = [shard for shard in self.firm if not shard.is_throne]
        if not self.crackable:
            return None
        busy = {self.shard_under(entity) for entity in (frog, player, *self.guarded) if entity is not None}
        options = [shard for shard in outer if shard not in busy and self._leaves_connected(shard)]
        if not options:
            return None
        chosen = rng.choice(options)
        chosen.crack()
        return chosen

    def _leaves_connected(self, removed : MoonShard) -> bool:
        '''¿Sin ``removed``, las piezas firmes siguen alcanzándose desde el trono?'''
        rest : list[Ledge] = [shard.ledge for shard in self.firm if shard is not removed and not shard.is_throne]
        return MoonReach.connected(self.throne.ledge, rest)
