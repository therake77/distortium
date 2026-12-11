from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Surface, Vector2

from distortium.bosses.frog.frog_feedback import FrogFeedback
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.effects import MistEffect
from distortium.entities.health import Health, HealthEvent
from distortium.physics.body import Body
from distortium.render.renderer import Renderer

if TYPE_CHECKING:
    from distortium.world.base import World


class Tadpole(Entity):
    '''Renacuajo que invoca la rana: corre saltando hacia el jugador y lo daña al tocarlo.

    Tiene una sola vida: lo deshace cualquier golpe, la onda o el acorde (no reacciona de forma especial
    a las ondas: la onda lo golpea como a cualquiera). Si se lo rebate, también se deshace.

    Se dibuja con la hoja ``frames`` (``FrogSprites.tadpole``, mirando a la derecha), centrado en x
    sobre la hitbox y apoyado en su borde inferior.
    '''

    DRAW_LAYER : int = 12
    MAX_FALL : float = 1000.0
    TURN_DEADZONE : float = 4.0             # px: más cerca que esto del jugador no se da vuelta

    target : Entity
    frames : tuple[Surface, ...]
    strike : Strike
    hop_timer : float
    anim_time : float
    world : World | None

    def __init__(self, position : Vector2, target : Entity, frames : tuple[Surface, ...], facing : int = -1,
                 hop_delay : float = 0.2) -> None:
        super().__init__(position, body=Body(size=Vector2(T.TADPOLE_SIZE), max_fall=self.MAX_FALL),
                         health=Health(T.TADPOLE_HEALTH), facing=facing, team=Team.ENEMY)
        self.target = target
        self.frames = frames
        self.strike = Strike(Team.ENEMY, self._build_attack)
        self.hop_timer = hop_delay
        self.anim_time = 0.0
        self.world = None
        assert self.health is not None
        self.health.subscribe(self._on_health)

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.anim_time += dt
        assert self.body is not None
        dx = self.target.center.x - self.center.x
        if abs(dx) > self.TURN_DEADZONE:
            self.facing = 1 if dx > 0 else -1
        self.body.velocity.x = self.facing * T.TADPOLE_SPEED
        self.hop_timer -= dt
        if self.body.contacts.down and self.hop_timer <= 0.0:
            self.hop_timer = T.TADPOLE_HOP_INTERVAL
            self.body.velocity.y = -T.TADPOLE_HOP_SPEED
        super().update(dt, world)
        if self.alive:
            self.strike.reset()                 # daña cada vez que toca (el jugador queda invulnerable un rato)
            self.strike.sweep(self.rect, world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        frame = self.frames[int(self.anim_time * T.TADPOLE_FPS) % len(self.frames)]
        box = self.rect
        position = Vector2(round(box.centerx - frame.get_width() / 2 - camera_offset.x),
                           round(box.bottom - frame.get_height() - camera_offset.y))
        renderer.draw(frame, position, flip_x=self.facing < 0)

    def _build_attack(self) -> Attack:
        return Attack(origin=self.center, source=self, damage=T.TADPOLE_DAMAGE,
                      knockback=Vector2(T.TADPOLE_KNOCKBACK), knockback_time=0.16, on_parried=self._on_parried)

    def _on_parried(self, defender : Entity) -> None:
        if self.health is not None and self.health.alive:
            self.health.damage(self.health.current)

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DIED:
            if self.world is not None:
                self.world.add(MistEffect(self.world.vfx, self.center, 6, 22, 0.4, T.FOG, velocity=Vector2(0, -25)))
                self.world.impact(FrogFeedback.TADPOLE_POP, self.center)
            self.kill()
