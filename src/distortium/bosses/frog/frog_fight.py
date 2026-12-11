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
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.frog.well import WellLayer
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.world.base import World


class FrogFight(BossFight):
    '''Director de la pelea del jefe 3 (井底之蛙): la rana, el pozo y el final.

    Escucha a la rana (patrón Observer, ``FrogEvent``) y mueve el pozo (``WellLayer``):

    - ``HIT_LANDED``: cada golpe que la daña ensancha el pozo (``widen``): la verdad que se le muestra
      agranda el cielo que cree que existe;
    - ``DIED``: llegó a 0. Se abre el cielo entero (``open_sky``) y se deshacen los renacuajos y la lengua
      que queden. La pelea termina (``cleared``) cuando la rana terminó de deshacerse.

    Fases para el HUD y las estadísticas (``phase``): "pozo" (primera mitad), "tapar_cielo" (segunda mitad:
    intenta tapar el cielo) y "victoria". Lo crea ``FrogArena.start_fight`` al encerrar al jugador.
    '''

    INFO : BossInfo = BossInfo("La Rana en el Pozo", "井底之蛙", "La rana en el fondo del pozo")

    world : World
    player : Player
    arena : ArenaBounds
    well : WellLayer
    frog : Frog
    rng : random.Random
    elapsed : float                 # s desde que empezó la pelea

    def __init__(
            self,
            world : World,
            player : Player,
            arena : ArenaBounds,
            frog_spawn_x : float,
            skeleton : Skeleton,
            sprites : FrogSprites,
            well : WellLayer,
            rng : random.Random | None = None
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.well = well
        self.rng = rng if rng is not None else random.Random()
        self.elapsed = 0.0
        width, height = T.BODY_SIZE
        self.frog = Frog(Vector2(frog_spawn_x - width / 2, arena.floor_y - height), skeleton, player, arena, sprites, self.rng)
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

    def clear_hazards(self) -> None:
        '''Los renacuajos se deshacen y la lengua se suelta (con su plataforma, si estaba clavada).'''
        for entity in list(self.world.entities):
            if isinstance(entity, FrogTongue):
                entity.release(self.world)
            elif isinstance(entity, Tadpole):
                entity.kill()

    def _on_frog_event(self, event : FrogEvent) -> None:
        if event == FrogEvent.HIT_LANDED:
            self.well.widen()
        elif event == FrogEvent.DIED:
            self.well.open_sky()
            self.clear_hazards()
