from __future__ import annotations

import random
from typing import override

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.frog.frog import Frog
from distortium.bosses.frog.frog_audio import FrogAudio
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_feedback import FrogFeedback
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World


class FrogFight(BossFight):
    '''Director de la pelea del jefe 3 (井底之蛙): la rana, la luna rota y el final.

    Escucha a la rana (patrón Observer, ``FrogEvent``) y cuida la luna (``MoonField``):

    - ``HIT_LANDED``: cada ``MOON_HITS_PER_CRACK`` golpes que la dañan agrietan un pedazo de la luna
      (``crack_next``), que brilla un rato y cae al vacío: la verdad que se le muestra le quita el suelo;
    - ``DIED``: llegó a 0. Se deshacen los renacuajos y la lengua que queden y sube el primer plano
      (``ceiling``). La pelea termina (``cleared``) cuando la rana terminó de deshacerse.

    También hace de red de seguridad: la rana que cae al vacío (no debería: las piezas esperan a que se
    baje) vuelve al trono y los renacuajos que caen se pierden.

    Fases para el HUD y las estadísticas (``phase``): "pozo" (primera mitad), "tapar_cielo" (segunda mitad:
    intenta tapar el cielo) y "victoria". Lo crea ``FrogArena.start_fight`` al encerrar al jugador.
    '''

    INFO : BossInfo = BossInfo("La Rana en el Pozo", "井底之蛙", "La rana en el fondo del pozo")

    world : World
    player : Player
    arena : ArenaBounds
    field : MoonField
    ceiling : SlidingLayer | None   # el primer plano del piso: sube al vencerla
    frog : Frog
    rng : random.Random
    elapsed : float                 # s desde que empezó la pelea
    hits : int                      # golpes que la dañaron

    def __init__(
            self,
            world : World,
            player : Player,
            arena : ArenaBounds,
            frog_spawn_x : float,
            skeleton : Skeleton,
            sprites : FrogSprites,
            field : MoonField,
            rng : random.Random | None = None,
            ceiling : SlidingLayer | None = None
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.field = field
        self.ceiling = ceiling
        self.rng = rng if rng is not None else random.Random()
        self.elapsed = 0.0
        self.hits = 0
        width, height = T.BODY_SIZE
        throne = field.throne
        spawn_x = frog_spawn_x if throne.covers(frog_spawn_x) else throne.center_x
        self.frog = Frog(Vector2(spawn_x - width / 2, throne.surface_y - height), skeleton, player, arena, sprites,
                         self.rng, field)
        field.guard(self.frog)
        self.frog.subscribe(self._on_frog_event)
        FrogAudio().bind(self.frog)
        FrogFeedback().bind(self.frog)
        world.add(self.frog)

    # ------------------------------------------------------------------ consultas (HUD, estadísticas)

    @property
    @override
    def info(self) -> BossInfo:
        return self.INFO

    @property
    @override
    def phase(self) -> str:
        if self.frog.dying or not self.frog.alive:
            return "victoria"
        return "tapar_cielo" if self.frog.phase_two else "pozo"

    @property
    @override
    def boss_fraction(self) -> float:
        health = self.frog.health
        if health is None or self.frog.dying or not self.frog.alive:
            return 0.0
        return health.fraction

    @property
    @override
    def finished(self) -> bool:
        '''La rana llegó a 0 (puede estar deshaciéndose todavía).'''
        return self.frog.dying

    @property
    @override
    def cleared(self) -> bool:
        '''La rana terminó de deshacerse en niebla.'''
        return self.frog.dying and not self.frog.alive

    # ------------------------------------------------------------------ simulación

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        self._catch_fallen(world)

    def _catch_fallen(self, world : World) -> None:
        '''Red de seguridad: lo que cruza la línea del vacío sin ser el jugador no se queda cayendo para siempre.'''
        if self.frog.alive and self.frog.rect.top > self.field.void_y and self.frog.body is not None:
            throne = self.field.throne
            self.frog.position = Vector2(throne.center_x - self.frog.body.size.x / 2,
                                         throne.surface_y - self.frog.body.size.y)
            self.frog.body.velocity = Vector2(0, 0)
        for entity in world.entities:
            if isinstance(entity, Tadpole) and entity.alive and entity.rect.top > self.field.void_y:
                entity.kill()

    def clear_hazards(self) -> None:
        '''Los renacuajos se deshacen y la lengua se suelta (con su plataforma, si estaba clavada).'''
        for entity in list(self.world.entities):
            if isinstance(entity, FrogTongue):
                entity.release(self.world)
            elif isinstance(entity, Tadpole):
                entity.kill()

    def _on_frog_event(self, event : FrogEvent) -> None:
        if event == FrogEvent.HIT_LANDED:
            self.hits += 1
            if self.hits % T.MOON_HITS_PER_CRACK == 0:
                self.field.crack_next(self.rng, self.frog, self.player)
        elif event == FrogEvent.DIED:
            self.clear_hazards()
            if self.ceiling is not None:
                self.ceiling.slide(Vector2(0, -T.CEILING_LIFT), T.CEILING_LIFT_TIME)
