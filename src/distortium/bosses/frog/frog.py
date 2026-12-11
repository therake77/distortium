from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog.frog_clips import FrogClips
from distortium.bosses.frog.frog_events import FrogEvent
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_sprites import FrogSprites
from distortium.bosses.frog.frog_states import CoverSky, Croak, Dissolve, IdleWait, OnBack
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.bosses.frog.moon_field import MoonField
from distortium.bosses.frog.tadpole import Tadpole
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.health import Health, HealthEvent
from distortium.entities.state_machine import StateMachine
from distortium.physics.body import Body

if TYPE_CHECKING:
    from distortium.world.base import World


class Frog(RiggedCreature):
    '''La rana en el fondo del pozo (jefe 3, 井底之蛙): cree que el círculo de cielo es todo lo que existe.

    El comportamiento es una máquina de estados (patrón State, ver ``frog_states``): espera, elige un
    ataque (lengua dorada que se rebate, salto aplastante rojo, croar que tira hacia ella, renacuajos) y,
    en la segunda mitad de su vida, salta a tapar el cielo. Golpeada en el aire mientras lo tapa, cae de
    espaldas (``OnBack``); el acorde perfecto también la tumba (``stun``).

    Pelea sobre los pedazos de la luna rota (``field``, un ``MoonField``): no hay suelo corrido. Sus
    ataques le preguntan dónde está el suelo (``slam_landing``, ``tadpole_spot``, ``field`` mismo); sin
    ``field`` (las pruebas sueltas) vuelve a haber un suelo plano en ``arena.floor_y``.

    Avisa a quien escuche (``subscribe``, patrón Observer) con ``FrogEvent``: el director de la pelea
    agrieta la luna con cada golpe (``HIT_LANDED``) y despeja lo que quede al caer (``DIED``);
    ``FrogAudio`` hace sonar los avisos. La rana no sabe de la luna que se agrieta ni de sonidos.
    '''

    DRAW_LAYER : int = 10
    MAX_FALL : float = 1400.0
    FLICKER_TIME : float = T.HURT_FLICKER

    target : Entity
    arena : ArenaBounds
    rng : random.Random
    sprites : FrogSprites
    field : MoonField | None        # los pedazos de luna donde pelea (``None``: suelo plano en ``arena.floor_y``)
    machine : StateMachine[Frog]
    strike : Strike                 # el golpe en curso (el salto): se reinicia en cada ataque
    listeners : list[Callable[[FrogEvent], None]]
    cover_cooldown : float          # s hasta que puede volver a tapar el cielo
    dying : bool
    _attack_spec : tuple[int, tuple[float, float]]      # daño y empuje del golpe en curso

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            target : Entity,
            arena : ArenaBounds,
            sprites : FrogSprites,
            rng : random.Random | None = None,
            field : MoonField | None = None
        ) -> None:
        super().__init__(position, skeleton, FrogClips.all(), FrogClips.IDLE,
                         Body(size=Vector2(T.BODY_SIZE), max_fall=self.MAX_FALL), health=Health(T.MAX_HEALTH), facing=-1)
        self.target = target
        self.arena = arena
        self.sprites = sprites
        self.field = field
        self.rng = rng if rng is not None else random.Random()
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.cover_cooldown = 0.0
        self.dying = False
        self._attack_spec = (0, (0.0, 0.0))
        self.machine = StateMachine(self, IdleWait(0.5))

    # ------------------------------------------------------------------ consultas

    @property
    def phase_two(self) -> bool:
        '''Con la mitad de la vida o menos intenta tapar el cielo.'''
        return self.health is not None and self.health.fraction <= T.PHASE_TWO_AT

    @property
    def on_back(self) -> bool:
        return self.machine.is_in(OnBack)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        '''De espaldas queda más baja; deshaciéndose ya no se la puede golpear.'''
        if self.health is None or not self.alive or self.dying:
            return None
        if self.on_back:
            box = self.rect
            return Rect(box.left, box.bottom - T.ON_BACK_HURTBOX_HEIGHT, box.width, T.ON_BACK_HURTBOX_HEIGHT)
        return self.rect

    def target_dx(self) -> float:
        return self.target.center.x - self.center.x

    def mouth_world(self) -> Vector2:
        '''La comisura de la boca en el mundo (de ahí salen la lengua y los anillos).'''
        return self.part_point(FrogRig.MOUTH_BONE, FrogRig.MOUTH_LOCAL)

    def count(self, kind : type[Entity]) -> int:
        '''Cuántas entidades vivas de ``kind`` hay en el mundo (lenguas afuera, renacuajos).'''
        if self.world is None:
            return 0
        return sum(1 for entity in self.world.entities if isinstance(entity, kind) and entity.alive)

    # ------------------------------------------------------------------ órdenes

    @override
    def stun(self, duration : float) -> None:
        '''Un golpe fuerte (el acorde perfecto) la tumba de espaldas ``duration`` s.'''
        if not self.dying:
            self.machine.change(OnBack(duration))

    def trigger_croak(self) -> None:
        self.machine.change(Croak())

    def spawn_tadpoles(self, world : World | None = None) -> list[Tadpole]:
        '''Suelta ``TADPOLE_GROUP_SIZE`` renacuajos a su alrededor, con los saltos escalonados.'''
        target_world = world if world is not None else self.world
        if target_world is None:
            return []
        spawned : list[Tadpole] = []
        width, height = T.TADPOLE_SIZE
        middle = (T.TADPOLE_GROUP_SIZE - 1) / 2
        for index in range(T.TADPOLE_GROUP_SIZE):
            x, surface = self.tadpole_spot(self.center.x + (index - middle) * T.TADPOLE_SPACING, width)
            tadpole = Tadpole(Vector2(x - width / 2, surface - height), self.target, self.sprites.tadpole,
                              facing=self.facing, hop_delay=T.TADPOLE_HOP_STAGGER * index)
            target_world.add(tadpole)
            spawned.append(tadpole)
        return spawned

    @property
    def body_half_width(self) -> float:
        assert self.body is not None
        return self.body.size.x / 2

    def cover_spot(self) -> tuple[float, float]:
        '''Sobre qué punto sube a tapar el cielo: el centro del trono (sin ``field``, el de la arena).'''
        if self.field is None:
            return self.arena.clamp_x(self.arena.center_x, self.body_half_width + 8.0), self.arena.floor_y
        throne = self.field.throne
        return throne.center_x, throne.surface_y

    def slam_landing(self, x : float) -> tuple[float, float]:
        '''Dónde cae el salto aplastante que apunta a ``x``: ``(x, y de la superficie)``. Sobre la pieza que
        tiene el jugador debajo (o la más cercana si está en el aire sobre el vacío), con la rana entera
        sobre ella; sin ``field``, el suelo plano de la arena.'''
        assert self.body is not None
        half = self.body.size.x / 2
        if self.field is None:
            return self.arena.clamp_x(x, half + 8.0), self.arena.floor_y
        shard = self.field.shard_under(self.target) or self.field.nearest(x)
        margin = min(half + 4.0, shard.width / 2)
        return max(shard.left + margin, min(shard.right - margin, x)), shard.surface_y

    def tadpole_spot(self, x : float, width : float) -> tuple[float, float]:
        '''Dónde nace un renacuajo que iba a salir en ``x``: encima de una pieza, a la altura de sus pies o más
        abajo (nunca sobre una que quede por encima de la rana).'''
        if self.field is None:
            return self.arena.clamp_x(x, width / 2 + 8.0), self.arena.floor_y
        shard = self.field.shard_at(x, self.rect.bottom)
        margin = min(width / 2 + 2.0, shard.width / 2)
        return max(shard.left + margin, min(shard.right - margin, x)), shard.surface_y

    def begin_attack(self, damage : int, knockback : tuple[float, float]) -> None:
        '''Prepara el golpe que sigue (los estados lo llaman al empezar cada ataque).'''
        self._attack_spec = (damage, knockback)
        self.strike.reset()

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    # ------------------------------------------------------------------ eventos

    def subscribe(self, listener : Callable[[FrogEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : FrogEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.cover_cooldown = max(0.0, self.cover_cooldown - dt)
        self.machine.update(dt)
        super().update(dt, world)

    def _build_attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(origin=self.center, parryable=False, source=self, damage=damage,
                      knockback=Vector2(knockback), knockback_time=0.22)

    @override
    def _on_health(self, event : HealthEvent, amount : float) -> None:
        '''Golpeada en el aire mientras tapa el cielo, cae de espaldas. Al llegar a 0 se deshace.'''
        super()._on_health(event, amount)
        if event == HealthEvent.DAMAGED and (self.health is None or self.health.alive):
            if self.machine.is_in(CoverSky) and self.body is not None and not self.body.contacts.down:
                self.emit(FrogEvent.CRASHED_ON_BACK)
                self.machine.change(OnBack())
            self.emit(FrogEvent.HIT_LANDED)
        elif event == HealthEvent.DIED and not self.dying:
            self.dying = True
            if self.health is not None:
                self.health.locked = True
            self.machine.change(Dissolve())
            self.emit(FrogEvent.DIED)
