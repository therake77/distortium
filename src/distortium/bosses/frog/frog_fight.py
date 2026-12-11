from __future__ import annotations

import random
from typing import override

from pygame import Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.boss_fight import BossFight
from distortium.bosses.boss_info import BossInfo
from distortium.bosses.frog.broken_moon_backdrop import BrokenMoonBackdrop
from distortium.bosses.frog.frog import Frog
from distortium.bosses.frog.frog_audio import FrogAudio
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_feedback import FrogFeedback
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_audio import MoonAudio
from distortium.bosses.frog.moon_feedback import MoonFeedback
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.frog.tongue import FrogTongue
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.world.base import World
from distortium.world.fall_zone import FallZone


class FrogFight(BossFight):
    '''Director de la pelea del jefe 3 (井底之蛙): la rana, la luna rota y el final.

    Escucha a la rana (patrón Observer, ``FrogEvent``) y cuida la luna (``MoonField``):

    - la vida de la rana reparte las grietas a lo largo de la pelea: cada vez que baja de uno de los umbrales de
      ``MoonField.crack_schedule`` se agrieta un pedazo (``crack_next``), que brilla un rato y cae al vacío: la
      verdad que se le muestra le quita el suelo. Si a esa hora todas las piezas están ocupadas, lo reintenta
      cada ``MOON_CRACK_RETRY`` s hasta lograrlo;
    - ``DIED``: llegó a 0. Se deshacen los renacuajos y la lengua que queden, ya no cae ninguna pieza ni
      se pierde por el vacío, y la luna del fondo resplandece (``BrokenMoonBackdrop.flare``). La pelea termina
      (``cleared``) cuando la rana terminó de deshacerse y la luz cubre la pantalla: ahí el nivel se completa
      sin más pausa (``clear_pause`` 0) y el final sigue desde ese color.

    Conecta los oyentes de la luna (``MoonAudio``, ``MoonFeedback``) a los pedazos y al fondo. También hace de red
    de seguridad: la rana que cae al vacío (no debería: las piezas esperan a que se baje) vuelve al trono y los
    renacuajos que caen se pierden.

    Fases para el HUD y las estadísticas (``phase``): "pozo" (primera mitad), "tapar_cielo" (segunda mitad:
    intenta tapar el cielo) y "victoria". Lo crea ``FrogArena.start_fight`` al encerrar al jugador.
    '''

    INFO : BossInfo = BossInfo("La Rana en el Pozo", "井底之蛙", "La rana en el fondo del pozo")

    world : World
    player : Player
    arena : ArenaBounds
    field : MoonField
    backdrop : BrokenMoonBackdrop | None    # el fondo de la luna rota: resplandece al vencerla (``None``: sin fondo)
    void : FallZone | None          # el vacío que derrota al jugador: se apaga al vencerla
    frog : Frog
    rng : random.Random
    elapsed : float                 # s desde que empezó la pelea
    hits : int                      # golpes que la dañaron
    schedule : tuple[float, ...]    # fracciones de vida a las que toca agrietar un pedazo (de mayor a menor)
    cracks : int                    # pedazos agrietados por el calendario (los que ya tocaban y se lograron)
    retry : float                   # s hasta el próximo intento de agrietar si el anterior no encontró pieza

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
            backdrop : BrokenMoonBackdrop | None = None,
            void : FallZone | None = None
        ) -> None:
        self.world = world
        self.player = player
        self.arena = arena
        self.field = field
        self.backdrop = backdrop
        self.void = void
        self.rng = rng if rng is not None else random.Random()
        self.elapsed = 0.0
        self.hits = 0
        self.schedule = field.crack_schedule()
        self.cracks = 0
        self.retry = 0.0
        width, height = T.BODY_SIZE
        throne = field.throne
        spawn_x = frog_spawn_x if throne.covers(frog_spawn_x) else throne.center_x
        self.frog = Frog(Vector2(spawn_x - width / 2, throne.surface_y - height), skeleton, player, arena, sprites,
                         self.rng, field)
        field.guard(self.frog)
        self.frog.subscribe(self._on_frog_event)
        FrogAudio().bind(self.frog)
        FrogFeedback().bind(self.frog)
        MoonAudio().bind(field, backdrop)
        MoonFeedback(world).bind(field, backdrop)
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
        '''La rana terminó de deshacerse en niebla y la luz de la luna ya cubre la pantalla.'''
        return self.frog.dying and not self.frog.alive and (self.backdrop is None or self.backdrop.covered)

    @property
    @override
    def clear_pause(self) -> float | None:
        '''Con el resplandor, el remate ya fue la pantalla cubierta de luz: el nivel se completa enseguida.'''
        return None if self.backdrop is None else 0.0

    # ------------------------------------------------------------------ simulación

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.elapsed += dt
        self._catch_fallen(world)
        self._crack_when_due(dt)

    def _crack_when_due(self, dt : float) -> None:
        '''Agrieta un pedazo por cada umbral de vida que la rana ya cruzó y todavía no se cumplió.'''
        health = self.frog.health
        if health is None or self.frog.dying:
            return
        due = sum(1 for threshold in self.schedule if health.fraction <= threshold)
        self.retry = max(0.0, self.retry - dt)
        if due <= self.cracks or self.retry > 0.0:
            return
        if self.field.crack_next(self.rng, self.frog, self.player) is not None:
            self.cracks += 1
        elif not self.field.crackable:
            self.cracks = due               # ya no puede caer ninguna: nada que esperar
        else:
            self.retry = T.MOON_CRACK_RETRY     # todas están ocupadas ahora: de nuevo en un momento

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
        elif event == FrogEvent.DIED:
            self.clear_hazards()
            self.field.calm()
            if self.void is not None:
                self.void.disarm()
            if self.backdrop is not None:
                self.backdrop.flare()
