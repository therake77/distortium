from __future__ import annotations

import random
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.chest.chest_clips import ChestClips
from distortium.bosses.chest.chest_events import ChestEvent
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_sprites import ChestSprites
from distortium.bosses.chest.chest_states import (
    Bite, BiteWindup, ChestDissolve, ChestState, ChestStunned, CoinVolley, GemRain, IdleClosed, LastBreath,
    OpenWindow, PhaseTwoTransform,
)
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.chest.gem_decoy import TelegraphGlint
from distortium.bosses.rigged_creature import ArenaBounds, RiggedCreature
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect
from distortium.entities.health import Health, HealthEvent
from distortium.entities.state_machine import StateMachine
from distortium.physics.body import Body

if TYPE_CHECKING:
    from distortium.world.base import World


class Chest(RiggedCreature):
    '''El jefe 2 (买椟还珠, "comprar el estuche y devolver la perla", temp/jefes.md): un cofre ornamentado
    cuyo único punto débil es la perla opaca de adentro.

    Lo verdadero resuena: solo la perla recibe daño, y solo se ve con la tapa abierta (estados con
    ``EXPOSED``: la ventana después de cada ataque, aturdido, el último aliento). Con la tapa abierta su
    ``hurtbox`` es la perla; cerrado, es la caja entera, pero los golpes no le hacen nada (``IGNORED``:
    suenan opacos, ver ``CombatAudio``). El acorde perfecto (``Attack.resonant``) le llega aunque esté
    cerrado.

    Comportamiento: máquina de estados (``chest_states``, patrón State). Ataca en rueda: mordida de tapa
    (dorada, se rebate: rebatida lo aturde), lluvia de gemas (roja, se esquiva) y monedas (doradas). A la
    mitad de la vida se corona (``PHASE_TWO``: el director convoca al espejo) y al ``LAST_BREATH_AT``
    pierde los ornamentos y queda abierto hasta caer. Al morir se deshace en polvo dorado (``DISSOLVED``).

    Avisa con ``ChestEvent`` (``subscribe``): el director de la pelea (``ChestFight``) y el sonido
    (``ChestAudio``) escuchan; el cofre no sabe de sonidos.
    '''

    DRAW_LAYER : int = 10
    ATTACKS : tuple[Callable[[], ChestState], ...] = (BiteWindup, GemRain, CoinVolley)

    target : Entity
    arena : ArenaBounds
    sprites : ChestSprites
    rng : random.Random
    machine : StateMachine[Chest]
    strike : Strike
    listeners : list[Callable[[ChestEvent], None]]
    in_phase_two : bool
    in_last_breath : bool
    _attack_spec : tuple[int, tuple[float, float]]
    _attack_index : int

    def __init__(
            self,
            position : Vector2,
            skeleton : Skeleton,
            sprites : ChestSprites,
            target : Entity,
            arena : ArenaBounds,
            rng : random.Random | None = None
        ) -> None:
        body = Body(size=Vector2(T.BODY_SIZE))
        super().__init__(position, skeleton, ChestClips.all(), ChestClips.IDLE, body,
                         health=Health(T.MAX_HEALTH), facing=-1)
        self.target = target
        self.arena = arena
        self.sprites = sprites
        self.rng = rng if rng is not None else random.Random()
        self.listeners = []
        self.strike = Strike(Team.ENEMY, self._attack)
        self.in_phase_two = False
        self.in_last_breath = False
        self._attack_spec = (0, (0.0, 0.0))
        self._attack_index = 0
        self.skeleton_visual.set_part_hidden(ChestRig.CROWN_F2, True)   # la corona es de la fase 2
        self.machine = StateMachine(self, IdleClosed())

    # ------------------------------------------------------------------ consultas

    @property
    def pearl_exposed(self) -> bool:
        '''¿La tapa está abierta y la perla a la vista?'''
        state = self.machine.state
        return isinstance(state, ChestState) and state.EXPOSED

    @property
    def can_swap(self) -> bool:
        '''¿Puede cambiar de lugar con el espejo? No mientras muerde, en el último aliento ni al deshacerse.'''
        return (self.alive and not self.in_last_breath
                and not self.machine.is_in(Bite) and not self.machine.is_in(ChestDissolve))

    @property
    def mouth(self) -> Vector2:
        '''Más o menos dónde está la boca (de ahí salen los destellos y las monedas).'''
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.45, box.top + box.height * 0.28)

    def pearl_point(self) -> Vector2:
        '''El centro de la perla en el mundo (sigue al esqueleto).'''
        return self.part_point(ChestRig.PEARL_WEAKPOINT, ChestRig.PEARL_LOCAL)

    def pearl_rect(self) -> Rect:
        center = self.pearl_point()
        r = round(T.PEARL_HIT_RADIUS)
        return Rect(round(center.x) - r, round(center.y) - r, 2 * r, 2 * r)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        '''Abierto, solo la perla; cerrado, la caja (que no se deja dañar).'''
        if not self.alive:
            return None
        return self.pearl_rect() if self.pearl_exposed else self.rect

    # ------------------------------------------------------------------ órdenes (estados, director, pruebas)

    def next_attack(self) -> ChestState:
        '''El siguiente ataque de la rueda: mordida, lluvia de gemas, monedas.'''
        factory = self.ATTACKS[self._attack_index % len(self.ATTACKS)]
        self._attack_index += 1
        return factory()

    def open_window(self, duration : float | None = None) -> None:
        self.machine.change(OpenWindow(duration))

    def start_bite(self) -> None:
        self.machine.change(BiteWindup())

    def start_gem_rain(self) -> None:
        self.machine.change(GemRain())

    def start_coin_volley(self) -> None:
        self.machine.change(CoinVolley())

    @override
    def stun(self, duration : float) -> None:
        '''Aturdido (rebatido, el acorde perfecto): abierto ``duration`` s. En el último aliento o al
        deshacerse ya no hace falta.'''
        if not self.in_last_breath and not self.machine.is_in(ChestDissolve):
            self.machine.change(ChestStunned(duration))

    def warn(self, parryable : bool, duration : float) -> None:
        '''El aviso de un ataque: un destello sobre la boca, dorado si se puede rebatir y rojo si no.'''
        self.emit(ChestEvent.WARNED_PARRY if parryable else ChestEvent.WARNED_DANGER)
        if self.world is not None:
            color = T.TELEGRAPH_GOLD if parryable else T.TELEGRAPH_RED
            self.world.add(TelegraphGlint(self.sprites.telegraph, self.mouth, color, duration))

    def front_area(self, width : float, height : float, overlap : float) -> Rect:
        '''Rectángulo delante del cofre, apoyado en el suelo, que se mete ``overlap`` px en su cuerpo.'''
        box = self.rect
        x = box.right - overlap if self.facing > 0 else box.left + overlap - width
        return Rect(round(x), round(box.bottom - height), round(width), round(height))

    def begin_attack(self, damage : int, knockback : tuple[float, float]) -> None:
        self._attack_spec = (damage, knockback)
        self.strike.reset()

    def hit_area(self, area : Rect, world : World) -> None:
        self.strike.sweep(area, world)

    def subscribe(self, listener : Callable[[ChestEvent], None]) -> None:
        self.listeners.append(listener)

    def emit(self, event : ChestEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    # ------------------------------------------------------------------ ciclo

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Cerrado, los golpes no le hacen nada (salvo el acorde, que resuena); abierto, la perla recibe.'''
        if not self.pearl_exposed and not attack.resonant:
            return HitResult.IGNORED
        return super().receive_hit(attack)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.machine.update(dt)
        super().update(dt, world)
        if self.body is not None:
            half = self.body.size.x / 2
            self.position.x = self.arena.clamp_x(self.center.x, half) - half

    @override
    def _on_health(self, event : HealthEvent, amount : float) -> None:
        '''Cambia de fase al cruzar ``PHASE_TWO_AT`` y ``LAST_BREATH_AT``; al llegar a 0, se deshace.'''
        super()._on_health(event, amount)
        health = self.health
        if health is None:
            return
        if event == HealthEvent.DIED:
            health.locked = True
            self.machine.change(ChestDissolve())
        elif event == HealthEvent.DAMAGED and health.alive:
            if not self.in_last_breath and health.fraction <= T.LAST_BREATH_AT:
                self.machine.change(LastBreath())
            elif not self.in_phase_two and health.fraction <= T.PHASE_TWO_AT:
                self.machine.change(PhaseTwoTransform())

    def _attack(self) -> Attack:
        damage, knockback = self._attack_spec
        return Attack(origin=Vector2(self.center), source=self, damage=damage, knockback=Vector2(knockback),
                      knockback_time=0.22, on_parried=self._on_parried)

    def _on_parried(self, defender : Entity) -> None:
        '''Le rebatieron la mordida: retrocede y queda aturdido, abierto.'''
        if self.body is not None:
            self.body.velocity.x = -self.facing * T.BITE_PARRY_RECOIL
        self.stun(T.PARRY_STUN)


class MirrorChest(RiggedCreature):
    '''El reflejo del cofre en la fase 2: el mismo cofre coronado, enfrentado y algo translúcido, del otro
    lado de la arena. Es un señuelo: copia la animación del verdadero, se puede golpear pero nunca se
    daña (suena opaco) y cambia de lado con él cada ``MIRROR_SWAP_TIME`` s (lo ordena ``ChestFight``).'''

    DRAW_LAYER : int = 9

    arena : ArenaBounds
    vanishing : bool
    _fade : float

    def __init__(self, position : Vector2, skeleton : Skeleton, arena : ArenaBounds, facing : int = 1) -> None:
        super().__init__(position, skeleton, ChestClips.all(), ChestClips.IDLE, Body(size=Vector2(T.BODY_SIZE)),
                         facing=facing)
        self.arena = arena
        self.opacity = T.MIRROR_OPACITY
        self.vanishing = False
        self._fade = 0.0

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive and not self.vanishing else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Es falso: golpearlo no le hace nada.'''
        return HitResult.IGNORED

    def mirror(self, real : Chest) -> None:
        '''Copia al verdadero: mira hacia el otro lado y hace lo mismo.'''
        if self.vanishing:
            return
        self.facing = -real.facing
        self.play(real.state, restart=False)

    def vanish(self) -> None:
        '''Se desvanece en ``MIRROR_VANISH_TIME`` s y se deshace en niebla.'''
        self.vanishing = True

    @override
    def update(self, dt : float, world : World) -> None:
        if self.vanishing:
            self._fade += dt
            self.opacity = max(0.0, T.MIRROR_OPACITY * (1.0 - self._fade / T.MIRROR_VANISH_TIME))
            if self._fade >= T.MIRROR_VANISH_TIME:
                world.add(MistEffect(world.vfx, self.center, 8, 34, 0.45, T.PEARL_ACCENT, frames=5))
                self.kill()
                return
        super().update(dt, world)
        if self.body is not None:
            half = self.body.size.x / 2
            self.position.x = self.arena.clamp_x(self.center.x, half) - half
