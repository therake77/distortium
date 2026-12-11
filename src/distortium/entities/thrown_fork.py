from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, Team
from distortium.entities.movement_state import MovementState
from distortium.entities.state_machine import State, StateMachine
from distortium.entities.weapon import TuningFork, WeaponHit, WeaponMove
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class ForkState(State["ThrownFork"]):
    '''Un tramo del vuelo del diapasón lanzado (patrón State, ver ``ThrownFork``).'''


class Outbound(ForkState):
    '''La ida: sale de la mano en línea recta y frena hasta ``Config.THROW_RANGE`` px en ``Config.THROW_OUT_TIME`` s.'''

    NAME = "outbound"

    @override
    def update(self, owner : ThrownFork, machine : StateMachine[ThrownFork], dt : float) -> State[ThrownFork] | None:
        progress = min(machine.time / Config.THROW_OUT_TIME, 1.0)
        owner.position = owner.origin + owner.direction * Config.THROW_RANGE * (1.0 - (1.0 - progress) ** 2)
        owner.strike_here()
        return Returning() if progress >= 1.0 else None


class Returning(ForkState):
    '''La vuelta: va hacia la mano (que se mueve con el profesor) y llega siempre antes de ``Config.THROW_MAX_FLIGHT`` s.'''

    NAME = "returning"

    @override
    def enter(self, owner : ThrownFork, machine : StateMachine[ThrownFork]) -> None:
        owner.strike.reset()

    @override
    def update(self, owner : ThrownFork, machine : StateMachine[ThrownFork], dt : float) -> State[ThrownFork] | None:
        if owner.age >= Config.THROW_MAX_FLIGHT or owner.at_hand():
            return Caught()
        owner.home_in(dt)
        owner.strike_here()
        return Caught() if owner.at_hand() else None


class Caught(ForkState):
    '''Volvió a la mano: la entidad se retira y el controlador lo nota (``PlayerController`` avisa ``CAUGHT``).'''

    NAME = "caught"

    @override
    def enter(self, owner : ThrownFork, machine : StateMachine[ThrownFork]) -> None:
        owner.kill()


class ThrownFork(Entity):
    '''El diapasón lanzado como boomerang (``Action.THROW``): sale de la mano, gira hacia adelante y vuelve.

    Patrón State (``Outbound`` -> ``Returning`` -> ``Caught``): ida de ``Config.THROW_RANGE`` px en
    ``Config.THROW_OUT_TIME`` s y vuelta guiada hacia la mano del profesor, que se mueve; siempre está de
    vuelta en ``Config.THROW_MAX_FLIGHT`` s. Daña con un ``Strike`` (``Config.THROW_DAMAGE``), una vez a cada
    objetivo en CADA tramo. Su ``Attack`` lleva ``origin`` y ``source`` propios: el cofre, que solo recibe en
    la perla, lo trata como a cualquier golpe.

    Avisa a los oyentes de ``TuningFork`` con un ``WeaponHit`` (``MOVE``): así sube la Resonancia, sube la
    Armonía y reaccionan el sonido y las partículas, igual que con un golpe cuerpo a cuerpo.

    Se dibuja con ``sprites/diapason.png`` girando, su brillo (``VfxLibrary.shaft_glow``) y la estela del giro
    (``VfxLibrary.spin``, si existe su textura).
    '''

    DRAW_LAYER : int = 36
    SPRITE : ClassVar[str] = "sprites/diapason.png"
    LENGTH : ClassVar[int] = 64
    HIT_SIZE : ClassVar[int] = 44
    HAND_REACH : ClassVar[float] = 14.0
    HAND_LIFT : ClassVar[float] = -6.0
    SPIN_RATE : ClassVar[float] = 1440.0
    ANGLE_STEP : ClassVar[float] = 15.0
    TRAIL_WIDTH : ClassVar[float] = 96.0
    TRAIL_FPS : ClassVar[float] = 24.0
    TRAIL_ALPHA : ClassVar[int] = 170
    GLOW : ClassVar[Color] = (255, 236, 200)
    MOVE : ClassVar[WeaponMove] = WeaponMove(
        name="throw", direction=(1, 0), windup=0.0, active=Config.THROW_MAX_FLIGHT, recovery=0.0, reach=0.0,
        width=0, line=0.0, damage=Config.THROW_DAMAGE, knockback=Config.WEAPON_KNOCKBACK, move_factor=1.0,
        state=MovementState.THROW,
    )
    _sprites : ClassVar[dict[int, Surface]] = {}

    owner : Entity
    weapon : TuningFork
    vfx : VfxLibrary
    world : World
    origin : Vector2
    direction : Vector2
    strike : Strike
    machine : StateMachine[ThrownFork]
    image : Surface
    age : float

    def __init__(self, owner : Entity, weapon : TuningFork, world : World, direction : Vector2 | None = None) -> None:
        self.owner = owner
        self.weapon = weapon
        self.world = world
        self.vfx = world.vfx
        self.direction = Vector2(direction) if direction is not None else Vector2(owner.facing, 0)
        self.direction.normalize_ip()
        self.origin = self.hand()
        super().__init__(self.origin, facing=owner.facing, team=Team.PLAYER)
        self.strike = Strike(Team.PLAYER, self._attack)
        self.image = self._sprite(self.vfx)
        self.age = 0.0
        self.machine = StateMachine(self, Outbound())

    @classmethod
    def _sprite(cls, vfx : VfxLibrary) -> Surface:
        '''El diapasón del aspecto del profesor, escalado una sola vez a ``LENGTH`` px de largo.'''
        if cls.LENGTH not in cls._sprites:
            source = vfx.assets.load_image(cls.SPRITE)
            height = max(1, round(cls.LENGTH * source.get_height() / source.get_width()))
            cls._sprites[cls.LENGTH] = pygame.transform.smoothscale(source, (cls.LENGTH, height))
        return cls._sprites[cls.LENGTH]

    @property
    def area(self) -> Rect:
        '''El área que golpea ahora: un cuadrado centrado en el diapasón.'''
        area = Rect(0, 0, self.HIT_SIZE, self.HIT_SIZE)
        area.center = (round(self.position.x), round(self.position.y))
        return area

    def hand(self) -> Vector2:
        '''Dónde está la mano del profesor ahora (a donde vuelve).'''
        return Vector2(self.owner.center) + Vector2(self.owner.facing * self.HAND_REACH, self.HAND_LIFT)

    def at_hand(self) -> bool:
        return self.position.distance_to(self.hand()) <= Config.THROW_CATCH_RADIUS

    def home_in(self, dt : float) -> None:
        '''Avanza hacia la mano a ``Config.THROW_RETURN_SPEED`` px/s o, si no alcanzaría, a la velocidad que
        lo hace llegar justo a tiempo.'''
        to_hand = self.hand() - self.position
        distance = to_hand.length()
        if distance <= 0:
            return
        remaining = max(Config.THROW_MAX_FLIGHT - self.age, dt)
        speed = max(Config.THROW_RETURN_SPEED, distance / remaining)
        self.position += to_hand * (min(speed * dt, distance) / distance)

    def strike_here(self) -> None:
        '''Golpea lo que toca el diapasón ahora y avisa a los oyentes del arma de cada golpe.'''
        area = self.area
        for target, result in self.strike.sweep(area, self.world):
            box = target.hurtbox or target.rect
            hit = WeaponHit(self.MOVE, self.owner, target, result, Vector2(area.clip(box).center), self.world)
            for listener in list(self.weapon.listeners):
                listener(hit)

    def _attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.center),
            source=self,
            damage=Config.THROW_DAMAGE,
            knockback=Vector2(Config.WEAPON_KNOCKBACK, 0),
        )

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self.age += dt
        self.machine.update(dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        center = self.position - camera_offset
        step = self.ANGLE_STEP
        angle = round(-self.direction.x * self.age * self.SPIN_RATE / step) * step % 360
        glow = self.vfx.shaft_glow(self.LENGTH)
        renderer.draw(glow, Vector2(round(center.x - glow.get_width() / 2), round(center.y - glow.get_height() / 2)),
                      angle=angle, alpha=200, blend=BlendMode.ADD, tint=self.GLOW)
        renderer.draw(self.image, Vector2(round(center.x - self.image.get_width() / 2),
                                          round(center.y - self.image.get_height() / 2)), angle=angle)
        frames = self.vfx.spin(self.TRAIL_WIDTH)
        if frames:
            frame = frames[int(self.age * self.TRAIL_FPS) % len(frames)]
            renderer.draw(frame, Vector2(round(center.x - frame.get_width() / 2), round(center.y - frame.get_height() / 2)),
                          alpha=self.TRAIL_ALPHA, blend=BlendMode.ADD, tint=self.GLOW)
