from __future__ import annotations

import random
from typing import override

from pygame import Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.frog.frog import Frog
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.frog.well import WellSystem
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.world.base import World


class FrogFight(BossFight):
    '''Director de la pelea del jefe 3 (La Rana en el Pozo, 井底之蛙).'''

    world : World
    player : Player
    arena : ArenaBounds
    well : WellSystem
    frog : Frog
    rng : random.Random
    elapsed : float
    _sky_opened : bool
    _hazards_cleared : bool

    def __init__(
            self,
            world : World,
            player : Player,
            arena : ArenaBounds,
            frog_spawn_x : float,
            skeleton : Skeleton,
            well : WellSystem,
            tongue_sprite : Surface | None = None,
            rng : random.Random | None = None,
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.well = well
        self.rng = rng if rng is not None else random.Random()
        self.elapsed = 0.0
        self._sky_opened = False
        self._hazards_cleared = False
        size = Vector2(T.BODY_SIZE)
        spawn = Vector2(frog_spawn_x - size.x / 2.0, arena.floor_y - size.y)
        self.frog = Frog(spawn, skeleton, player, arena, self.rng, tongue_sprite)
        self.frog.subscribe(self._on_frog_event)
        self.world.add(self.frog)

    @property
    def boss_name(self) -> str:
        return "La Rana en el Pozo"

    @property
    def boss_proverb(self) -> str:
        return "井底之蛙"

    @property
    def boss_translation(self) -> str:
        return "La rana en el fondo del pozo"

    @property
    def boss_fraction(self) -> float:
        health = self.frog.health
        if health is None or not self.frog.alive or not health.alive:
            return 0.0
        return health.fraction

    @property
    def phase(self) -> str:
        if self.frog.dying or not self.frog.alive:
            return "victoria"
        if self.frog.phase_two:
            return "tapar_cielo"
        return "pozo"

    @property
    def regen_fraction(self) -> float:
        return 0.0

    @property
    @override
    def cleared(self) -> bool:
        return self.frog.dying and not self.frog.alive

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        if self.frog.dying:
            if not self._sky_opened:
                self._sky_opened = True
                self.well.open_sky()
            self.clear_hazards(world)

    def clear_hazards(self, world : World) -> None:
        if self._hazards_cleared:
            return
        self._hazards_cleared = True
        for entity in list(world.entities):
            if isinstance(entity, (Tadpole, FrogTongue)):
                if isinstance(entity, FrogTongue) and entity.platform_layer is not None:
                    entity.platform_layer.collidable = False
                entity.kill()

    def _on_frog_event(self, event : FrogEvent) -> None:
        if event == FrogEvent.HIT_LANDED:
            if self.frog.dying:
                if not self._sky_opened:
                    self._sky_opened = True
                    self.well.open_sky()
                self.clear_hazards(self.world)
            else:
                self.well.widen()
