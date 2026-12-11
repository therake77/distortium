from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.bosses.chest.chest_feedback import ChestFeedback
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team, WaveReaction
from distortium.entities.effects import MistEffect, RingEffect
from distortium.physics.body import Body

if TYPE_CHECKING:
    from distortium.render.renderer import Renderer
    from distortium.world.base import World


class CoinProjectile(Entity):
    '''Moneda dorada que el cofre escupe: vuela girando y rebota contra el suelo, el techo y los bordes de
    la arena hasta ``COIN_MAX_BOUNCES`` rebotes o ``COIN_LIFETIME`` s.

    Daña al jugador al tocarlo. Es falsa: golpearla no hace nada (``IGNORED``: el golpe suena opaco, ver
    ``CombatAudio``). Se puede rebatir (dorada): el parry la devuelve, y las ondas del diapasón la desvían
    (``react_to_wave`` -> ``DEFLECTED``). Desviada ya no daña a nadie, tampoco al cofre.

    Se dibuja con ``ChestSprites.coin`` girando, sin escalar: el PNG mide lo mismo que la hitbox.
    '''

    DRAW_LAYER : int = 29

    arena : ArenaBounds
    target : Entity
    image : Surface
    strike : Strike
    time : float
    bounces : int
    deflected : bool
    on_bounce : Callable[[], None] | None       # avisa en cada rebote (``ChestEvent.COIN_BOUNCED``)
    _world : World | None

    def __init__(
            self,
            image : Surface,
            origin : Vector2,
            velocity : Vector2,
            arena : ArenaBounds,
            target : Entity,
            on_bounce : Callable[[], None] | None = None
        ) -> None:
        size = Vector2(T.COIN_SIZE)
        body = Body(size=size, velocity=Vector2(velocity), gravity_scale=T.COIN_GRAVITY_SCALE, max_fall=T.COIN_MAX_FALL)
        super().__init__(Vector2(origin) - size / 2, body=body, team=Team.ENEMY)
        self.arena = arena
        self.target = target
        self.image = image
        self.strike = Strike(Team.ENEMY, self._attack)
        self.time = 0.0
        self.bounces = 0
        self.deflected = False
        self.on_bounce = on_bounce
        self._world = None

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.alive else None

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Lo falso no resuena: golpearla no le hace nada.'''
        return HitResult.IGNORED

    @override
    def react_to_wave(self, attack : Attack, world : World) -> WaveReaction:
        '''Una onda del diapasón la alcanzó: sale rebotada hacia atrás y deja de dañar.'''
        if self.deflected:
            return WaveReaction.DEFLECTED
        if self.body is not None:
            self.body.velocity = Vector2(-self.body.velocity.x, -T.COIN_BOUNCE_Y * 0.65)
        self._deflect(world)
        return WaveReaction.DEFLECTED

    @override
    def update(self, dt : float, world : World) -> None:
        self._world = world
        assert self.body is not None
        previous = Vector2(self.body.velocity)
        super().update(dt, world)
        self.time += dt
        self._bounce(previous)
        if not self.deflected and self.target.alive and self.rect.colliderect(self.target.rect):
            self.strike.hit(self.target)
        if self.time >= T.COIN_LIFETIME or self.bounces >= T.COIN_MAX_BOUNCES:
            world.add(MistEffect(world.vfx, self.center, 4, 16, 0.22, T.TELEGRAPH_GOLD, frames=4))
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        position = self.position - camera_offset
        step = T.COIN_SPIN_STEP
        angle = round(self.time * T.COIN_SPIN / step) * step
        renderer.draw(self.image, Vector2(round(position.x), round(position.y)), angle=angle)

    def _bounce(self, previous : Vector2) -> None:
        '''Rebota contra el suelo, el techo y los bordes de la arena, perdiendo un poco de velocidad.'''
        assert self.body is not None
        contacts = self.body.contacts
        bounced = False
        if contacts.down:
            self.body.velocity.y = -max(T.COIN_BOUNCE_Y * 0.75, abs(previous.y) * T.COIN_RESTITUTION)
            bounced = True
        elif contacts.up:
            self.body.velocity.y = abs(previous.y) * T.COIN_RESTITUTION
            bounced = True
        if contacts.left or self.position.x <= self.arena.left:
            self.position.x = max(self.position.x, self.arena.left)
            self.body.velocity.x = max(T.COIN_WALL_SPEED, abs(previous.x) * T.COIN_RESTITUTION)
            bounced = True
        elif contacts.right or self.position.x + self.body.size.x >= self.arena.right:
            self.position.x = min(self.position.x, self.arena.right - self.body.size.x)
            self.body.velocity.x = -max(T.COIN_WALL_SPEED, abs(previous.x) * T.COIN_RESTITUTION)
            bounced = True
        if bounced:
            self.bounces += 1
            if self.on_bounce is not None:
                self.on_bounce()
            if self._world is not None:
                self._world.impact(ChestFeedback.COIN_HIT, self.center)

    def _attack(self) -> Attack:
        return Attack(origin=Vector2(self.center), source=self, damage=T.COIN_DAMAGE,
                      knockback=Vector2(T.COIN_KNOCKBACK), on_parried=self._on_parried)

    def _on_parried(self, defender : Entity) -> None:
        '''Rebatida: sale despedida alejándose de quien la rebatió.'''
        if self.body is not None:
            away = 1 if self.center.x >= defender.center.x else -1
            self.body.velocity = Vector2(away * T.COIN_DEFLECT_SPEED, -T.COIN_BOUNCE_Y * 0.65)
        self._deflect(self._world)

    def _deflect(self, world : World | None) -> None:
        '''Ya no daña a nadie: pasa a ser neutral y suelta un anillo dorado.'''
        self.deflected = True
        self.team = Team.NEUTRAL
        if world is not None:
            world.add(RingEffect(world.vfx, self.center, 4, 24, 0.22, T.TELEGRAPH_GOLD, width=2, frames=5))
