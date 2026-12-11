from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Team
from distortium.entities.effects import RingEffect
from distortium.physics.body import Body
from distortium.render.renderer import Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.world.base import World


class PracticeDummy(Entity):
    '''El atril de práctica del tutorial: un enemigo (``Team.ENEMY``) que no muere nunca.

    No tiene ``Health``: cada golpe con daño solo lo hace temblar (``wobble``) y se avisa a los
    suscriptores (``subscribe``, patrón Observer), que son quienes cuentan los pasos del tutorial. Así
    recibe cualquier arma del jugador sin que importe cuánto daño haga.

    Con ``pulsing`` suelta cada ``Config.TUTORIAL_PULSE_PERIOD`` s un pulso lento hacia el jugador (el mismo
    ``WhisperWave`` de los tigres que susurran: avisa con el destello dorado y se rebate con el parry),
    siempre que el jugador esté a menos de ``Config.TUTORIAL_PULSE_RANGE`` px. No daña: solo empuja.

    ``foot`` es el punto del suelo donde se apoya (centro del pie). Se dibuja con ``sprites/tutorial/atril.png``.
    '''

    DRAW_LAYER : int = 20
    SPRITE : str = "sprites/tutorial/atril.png"
    WOBBLE_TIME : float = 0.5
    WOBBLE_ANGLE : float = 9.0
    WOBBLE_FREQUENCY : float = 22.0
    MOUTH : float = 0.25
    HIGHLIGHT_PERIOD : float = 0.8

    target : Entity
    image : Surface
    pulsing : bool
    highlighted : bool
    pulse_timer : Timer
    highlight_timer : Timer
    wobble : float
    listeners : list[Callable[[Attack], None]]

    def __init__(self, assets : AssetManager, foot : Vector2, target : Entity) -> None:
        size = Vector2(Config.TUTORIAL_STAND_WIDTH, Config.TUTORIAL_STAND_HEIGHT)
        super().__init__(Vector2(foot.x - size.x / 2, foot.y - size.y), body=Body(size=size), team=Team.ENEMY, facing=-1)
        source = assets.load_image(self.SPRITE)
        scale = size.y / source.get_height()
        self.image = pygame.transform.smoothscale(source, (round(source.get_width() * scale), round(size.y)))
        self.target = target
        self.pulsing = False
        self.highlighted = False
        self.pulse_timer = Timer(Config.TUTORIAL_PULSE_PERIOD)
        self.highlight_timer = Timer(self.HIGHLIGHT_PERIOD)
        self.wobble = 0.0
        self.listeners = []

    def subscribe(self, listener : Callable[[Attack], None]) -> None:
        self.listeners.append(listener)

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect

    @property
    def mouth(self) -> Vector2:
        box = self.rect
        return Vector2(box.centerx, box.top + box.height * self.MOUTH)

    def start_pulsing(self) -> None:
        self.pulsing = True
        self.pulse_timer.start(Config.TUTORIAL_PULSE_DELAY)

    def stop_pulsing(self) -> None:
        self.pulsing = False

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        if attack.damage <= 0:
            return HitResult.IGNORED
        self.wobble = 1.0
        for listener in list(self.listeners):
            listener(attack)
        return HitResult.DAMAGED

    @override
    def update(self, dt : float, world : World) -> None:
        super().update(dt, world)
        self.wobble = max(0.0, self.wobble - dt / self.WOBBLE_TIME)
        self.pulse_timer.update(dt)
        self.highlight_timer.update(dt)
        if self.highlighted and not self.highlight_timer.active:
            self.highlight_timer.start()
            world.add(RingEffect(world.vfx, self.center, 18, 46, 0.75, Config.UI_HIGHLIGHT, width=2, frames=8))
        if self.pulsing and not self.pulse_timer.active and self._in_range():
            self.pulse_timer.start()
            world.add(WhisperWave(world.vfx, self.mouth, self.target))

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        box = self.rect
        corner = Vector2(box.centerx - self.image.get_width() / 2, box.bottom - self.image.get_height()) - camera_offset
        angle = self.WOBBLE_ANGLE * self.wobble * math.sin(self.WOBBLE_FREQUENCY * self.wobble) if self.wobble else 0.0
        renderer.draw(self.image, Vector2(round(corner.x), round(corner.y)), angle=round(angle * 2) / 2)

    def _in_range(self) -> bool:
        return self.target.alive and (self.target.center - self.center).length() <= Config.TUTORIAL_PULSE_RANGE

