from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.bosses.tiger.tiger_clips import TigerClips
from distortium.bosses.tiger.tiger_events import TigerEvent
from distortium.bosses.tiger.tiger_rig import TigerRig
from distortium.bosses.tiger.tiger_states import (
    Charge, ChargeWindup, Dissolve, Land, Lying, PounceWindup, Recover, Retreat, Rise, Stalk, Stunned, Swipe,
)
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import FlareEffect
from distortium.entities.health import Health
from distortium.entities.state_machine import StateMachine
from distortium.physics.body import Body
from distortium.render.blend_mode import BlendMode

if TYPE_CHECKING:
    from distortium.world.base import World


class Tiger(RiggedCreature):
    '''El tigre que no es real (jefe 1, fase 1): enorme, pálido, se deshace un poco con cada golpe.

    El comportamiento es una máquina de estados (patrón State, ver ``tiger_states``): acecha, elige un
    ataque según la distancia (zarpazo, embestida, salto), cada uno con anticipación y ventana para
    castigar. Antes de cada ataque le destellan los ojos (``warn``): dorado si se puede rebatir (los
    zarpazos; rebatido queda aturdido, ``on_parried``), rojo si no (la embestida se salta, del salto
    hay que alejarse). En la fase 2 queda tendido, rendido e inerte.

    El director de la pelea (``TigerFight``) le ordena las transiciones: ``retreat`` (caer derrotado en
    el centro y rugir), ``rise`` (regenerado, vuelve a pelear) y ``dissolve`` (fin). Mientras está
    tendido no se le puede dañar (``health.locked``).
    '''

    DRAW_LAYER : int = 10
    STAGGERABLE : tuple[type, ...] = (Stalk, Swipe, ChargeWindup, Charge, Recover, PounceWindup, Land)
    EYE : tuple[float, float] = (352, 173)     # el ojo, medido en cabeza.png (de ahí sale el aviso de cada ataque)
    FORWARD : float = -30.0         # px que el dibujo se corre hacia adelante: negativo, porque la melena y la
                                    # garra estiran la silueta adelante y el cuerpo queda detrás de su centro

    target : Entity
    arena : ArenaBounds
    rng : random.Random
    machine : StateMachine[Tiger]
    strike : Strike                 # el golpe en curso (zarpazo, embestida, salto): se reinicia en cada ataque
    listeners : list[Callable[[TigerEvent], None]]
    _attack_spec : tuple[int, tuple[float, float]]      # daño y empuje del golpe en curso
    _parryable : bool                                    # el golpe en curso se puede rebatir

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            target : Entity,
            arena : ArenaBounds,
            rng : random.Random | None = None
        ) -> None:
        body = Body(size=Vector2(T.BODY_SIZE), max_fall=1400.0)
        super().__init__(
            position, skeleton, TigerClips.all(), TigerClips.IDLE, body,
            health=Health(T.MAX_HEALTH), forward=self.FORWARD, facing=-1
        )
        self.target = target
        self.arena = arena
        self.rng = rng if rng is not None else random.Random()
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self._attack_spec = (0, (0.0, 0.0))
        self._parryable = True
        self.machine = StateMachine(self, Stalk())

    # ------------------------------------------------------------------ órdenes del director

    def retreat(self) -> None:
        '''Llegó a la mitad de su vida: salta al centro, cae derrotado y ruge.'''
        self._lock()
        self.machine.change(Retreat())

    def rise(self) -> None:
        '''Regenerado por completo: se levanta y vuelve a pelear.'''
        self.machine.change(Rise())

    def dissolve(self) -> None:
        '''Cayó la última voz: se deshace en niebla (nunca existió).'''
        self._lock()
        self.machine.change(Dissolve())

    @override
    def stun(self, duration : float) -> None:
        self.machine.change(Stunned(duration))

    @override
    def stagger(self, duration : float) -> None:
        '''Un golpe fuerte de lejos (la onda afinada) lo aturde un instante, solo si está de pie peleando
        en el suelo (no en el aire, ni tendido, ni ya aturdido, ni en una transición).'''
        if any(self.machine.is_in(kind) for kind in self.STAGGERABLE):
            self.stun(duration)

    # ------------------------------------------------------------------ consultas

    @property
    def is_down(self) -> bool:
        '''Tendido (fase 2): rendido, no ataca.'''
        return self.machine.is_in(Lying)

    def target_dx(self) -> float:
        '''Distancia horizontal con signo del centro del tigre al del objetivo.'''
        return self.target.center.x - self.center.x

    def front_area(self, width : float, height : float, overlap : float) -> Rect:
        '''Rectángulo delante del tigre, apoyado en el suelo, que se mete ``overlap`` px en su cuerpo.'''
        box = self.rect
        if self.facing > 0:
            x = box.right - overlap
        else:
            x = box.left + overlap - width
        return Rect(round(x), round(box.bottom - height), round(width), round(height))

    @property
    def mouth(self) -> Vector2:
        '''Más o menos dónde está la boca (para la onda del rugido).'''
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.55, box.bottom - box.height * 0.55)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        if self.health is None or not self.alive:
            return None
        if self.is_down:
            box = self.rect
            return Rect(box.left, box.bottom - T.LYING_HURTBOX_HEIGHT, box.width, T.LYING_HURTBOX_HEIGHT)
        return self.rect

    # ------------------------------------------------------------------ ataques

    def begin_attack(self, damage : int, knockback : tuple[float, float], parryable : bool = True) -> None:
        '''Un golpe nuevo: cada objetivo puede recibirlo una sola vez. ``parryable`` False: no se rebate.'''
        self._attack_spec = (damage, knockback)
        self._parryable = parryable
        self.strike.reset()

    def warn(self, parryable : bool) -> None:
        '''El aviso de un ataque: un destello en el ojo, dorado si se puede rebatir y rojo si no. Avisa
        también con un evento (``WARNED_PARRY`` o ``WARNED_DANGER``): el sonido lo pone ``TigerAudio``.'''
        self.emit(TigerEvent.WARNED_PARRY if parryable else TigerEvent.WARNED_DANGER)
        if self.world is None:
            return
        color = T.GLINT_PARRY if parryable else T.GLINT_DANGER
        self.world.add(FlareEffect(self.world.vfx, lambda: self.part_point(TigerRig.HEAD, self.EYE),
                                   T.GLINT_SIZE, T.GLINT_TIME, color, blend=BlendMode.NORMAL))

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    def subscribe(self, listener : Callable[[TigerEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : TigerEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.machine.update(dt)
        super().update(dt, world)

    def _build_attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(
            origin=self.center,
            source=self,
            damage=damage,
            knockback=Vector2(knockback),
            knockback_time=0.22,
            parryable=self._parryable,
            on_parried=self._on_parried,
        )

    def _on_parried(self, defender : Entity) -> None:
        '''Rebatido: el golpe no entra y el tigre queda aturdido, retrocediendo un poco.'''
        if self.body is not None:
            self.body.velocity.x = -self.facing * 180.0
        self.stun(T.PARRY_STUN)

    def _lock(self) -> None:
        if self.health is not None:
            self.health.locked = True
