from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Rect, Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.rigged_creature import RiggedCreature
from distortium.bosses.tiger.pillar import Pillar
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T
from distortium.bosses.tiger.whisperer_clips import WhispererClips as C
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team, WaveReaction
from distortium.entities.effects import FlareEffect, RingEffect
from distortium.entities.health import Health, HealthEvent
from distortium.physics.body import Body
from distortium.render.renderer import Color, Renderer
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class Whisperer(RiggedCreature):
    '''Una de las tres figuras que susurran (fase 2): agachada en la cima de su pilar, sin rostro, solo boca.

    Sube con el pilar (sigue su tabla de arriba) y solo se la puede golpear cuando el pilar terminó de
    subir. Mientras vive "tiene voz" (``voice``): el director cuenta las voces para regenerar al tigre.
    Los ataques de lejos (la onda sonora del diapasón) no le hacen nada: hay que trepar y comprobarlo de
    cerca. Cada ``WAVE_INTERVAL`` s suelta un susurro (``WhisperWave``) hacia el jugador. Al morir se dobla
    sobre sí misma y se desvanece; si el tigre se regenera, ``vanish`` la hace desaparecer sin morir.
    '''

    DRAW_LAYER : int = 25
    FADE_TIME : float = 0.9

    pillar : Pillar
    target : Entity
    on_whisper : Callable[[], None] | None      # avisa cada vez que suelta un susurro (``TigerEvent.WHISPERED``)
    wave_timer : Timer
    hurt_timer : Timer
    dying : bool
    vanishing : bool
    _fade : float

    def __init__(
            self,
            skeleton : Skeleton,
            pillar : Pillar,
            target : Entity,
            facing : int,
            first_wave_delay : float,
            on_whisper : Callable[[], None] | None = None
        ) -> None:
        body = Body(size=Vector2(T.FIGURE_BODY), gravity_scale=0.0)
        super().__init__(Vector2(0, 0), skeleton, C.all(), C.WHISPER, body,
                         health=Health(T.FIGURE_HEALTH, invulnerability=0.25), facing=facing)
        self.pillar = pillar
        self.target = target
        self.on_whisper = on_whisper
        self.wave_timer = Timer(T.WAVE_INTERVAL)
        self.wave_timer.start(first_wave_delay)
        self.hurt_timer = Timer(C.HURT_TIME)
        self.dying = False
        self.vanishing = False
        self._fade = 0.0
        assert self.health is not None
        self.health.subscribe(self._on_damage)
        self._follow_pillar()

    @property
    def voice(self) -> bool:
        '''¿Sigue susurrando? (viva, sin desvanecerse y con su pilar arriba).'''
        return self.alive and not self.dying and not self.vanishing and self.pillar.is_up

    @property
    @override
    def hurtbox(self) -> Rect | None:
        return self.rect if self.voice else None

    def vanish(self) -> None:
        '''El tigre se regeneró: la figura se desvanece (sin morir) mientras su pilar baja.'''
        self.vanishing = True

    @override
    def update(self, dt : float, world : World) -> None:
        self.world = world
        self._follow_pillar()
        if self.dying or self.vanishing:
            self._fade += dt
            self.opacity = max(0.0, 1.0 - self._fade / (C.DIE_TIME if self.dying else self.FADE_TIME))
            if self.opacity <= 0.0:
                self.kill()
        else:
            self._whisper(dt, world)
        # Sin física: la posición la decide el pilar (la RiggedCreature solo anima y parpadea)
        self.flicker.update(dt)
        if self.health is not None:
            self.health.update(dt)
        self.skeleton_visual.update(dt, self)
        self.skeleton_visual.alpha = self._alpha()

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Los ataques de lejos (la onda sonora) no les hacen nada: los rumores no se desmienten de lejos.'''
        if attack.ranged:
            return HitResult.IGNORED
        return super().receive_hit(attack)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.pillar.visible_height <= self.rect.height * 0.5:
            return          # todavía bajo tierra
        super().draw(renderer, camera_offset)

    # ------------------------------------------------------------------ ayudas

    def _follow_pillar(self) -> None:
        assert self.body is not None
        self.position = Vector2(self.pillar.center_x - self.body.size.x / 2, self.pillar.top_y - self.body.size.y)

    def _whisper(self, dt : float, world : World) -> None:
        self.hurt_timer.update(dt)
        if not self.hurt_timer.active and self.state != C.WHISPER:
            self.play(C.WHISPER)
        if not self.voice:
            return
        self.wave_timer.update(dt)
        if not self.wave_timer.active and (self.target.center - self.mouth).length() <= T.WAVE_RANGE:
            self.wave_timer.start()
            world.add(WhisperWave(world.vfx, self.mouth, self.target))
            if self.on_whisper is not None:
                self.on_whisper()

    @property
    def mouth(self) -> Vector2:
        box = self.rect
        return Vector2(box.centerx + self.facing * box.width * 0.45, box.top + box.height * 0.2)

    def _on_damage(self, event : HealthEvent, amount : float) -> None:
        if event == HealthEvent.DAMAGED:
            self.play(C.HURT)
            self.hurt_timer.start()
            self.wave_timer.start()         # el golpe corta el susurro: el siguiente tarda un intervalo entero
        elif event == HealthEvent.DIED:
            self.dying = True
            self.play(C.DIE)


class WhisperWave(Entity):
    '''Un susurro: onda lenta y visible que viaja hacia donde estaba el jugador al soltarla.

    No daña (``WAVE_DAMAGE`` 0 por defecto): empuja, y puede tirar al jugador del pilar. Se puede
    rebatir con el parry (el diapasón "corta" el susurro) y las ondas del diapasón (la onda sonora, el
    acorde perfecto) la deshacen (``react_to_wave``). Como los ataques del tigre que se rebaten, avisa con un destello dorado ``GLINT_LEAD``
    s antes de alcanzar al jugador (calculado con la distancia y su velocidad). Se deshace al tocar al jugador o al
    agotar su vida. Se dibuja con los cuadros de arcos concéntricos de la ``VfxLibrary``
    (``assets/vfx/susurro.png``), girados hacia donde va y teñidos con ``COLOR``.
    '''

    DRAW_LAYER : int = 40
    COLOR : Color = (240, 190, 190, 250)
    PULSE : float = 0.35            # s de un latido de la onda

    velocity : Vector2
    target : Entity
    strike : Strike
    time : float
    arcs : list[Surface]
    angle : float
    warned : bool

    def __init__(self, vfx : VfxLibrary, origin : Vector2, target : Entity) -> None:
        super().__init__(Vector2(origin), team=Team.ENEMY)
        direction = target.center - origin
        if direction.length_squared() == 0:
            direction = Vector2(1, 0)
        self.velocity = direction.normalize() * T.WAVE_SPEED
        self.target = target
        self.strike = Strike(Team.ENEMY, self._attack)
        self.time = 0.0
        self.arcs = vfx.whisper(T.WAVE_RADIUS)
        # Ángulo de dibujo (antihorario en pantalla), cuantizado a 2° como el resto de las rotaciones
        self.angle = round(-math.degrees(math.atan2(self.velocity.y, self.velocity.x)) / 2) * 2
        self.warned = False

    @property
    def area(self) -> Rect:
        r = round(T.WAVE_HIT_RADIUS)
        return Rect(round(self.position.x - r), round(self.position.y - r), 2 * r, 2 * r)

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        self.position += self.velocity * dt
        if self.time >= T.WAVE_LIFETIME:
            self.kill()
            return
        self._warn(world)
        if self.target.alive and self.area.colliderect(self.target.rect):
            # Empujó o fue rebatida (el diapasón corta el susurro): en ambos casos se deshace
            if self.strike.hit(self.target) is not HitResult.IGNORED:
                self._burst(world)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        phase = (self.time % self.PULSE) / self.PULSE
        image = self.arcs[min(int(phase * len(self.arcs)), len(self.arcs) - 1)]
        fade = min(1.0, (T.WAVE_LIFETIME - self.time) / 0.6)
        alpha = round(255 * fade / 15) * 15
        corner = self.position - camera_offset - Vector2(image.get_size()) / 2
        renderer.draw(image, Vector2(round(corner.x), round(corner.y)), angle=self.angle, alpha=alpha, tint=self.COLOR)

    def _attack(self) -> Attack:
        return Attack(
            origin=Vector2(self.position) - self.velocity.normalize() * 40,
            source=self,
            damage=T.WAVE_DAMAGE,
            knockback=Vector2(T.WAVE_PUSH),
            knockback_time=T.WAVE_PUSH_TIME,
        )

    def _warn(self, world : World) -> None:
        '''El destello dorado (se puede rebatir) cuando le faltan ``GLINT_LEAD`` s para tocar al jugador.'''
        if self.warned or not self.target.alive:
            return
        # Se adelanta el susurro en línea recta (con el jugador quieto) y se mira si lo toca a tiempo
        box = self.target.rect
        r = round(T.WAVE_HIT_RADIUS)
        steps = 12
        ahead = (self.position + self.velocity * (T.GLINT_LEAD * i / steps) for i in range(1, steps + 1))
        if not any(Rect(round(p.x - r), round(p.y - r), 2 * r, 2 * r).colliderect(box) for p in ahead):
            return
        self.warned = True
        world.add(FlareEffect(world.vfx, lambda: Vector2(self.position), T.GLINT_SIZE * 0.6, T.GLINT_TIME,
                              T.GLINT_PARRY))

    @override
    def react_to_wave(self, attack : Attack, world : World) -> WaveReaction:
        '''Una onda del diapasón la alcanzó: dos ondas que se encuentran se cancelan.'''
        self._burst(world)
        return WaveReaction.CANCELED

    def _burst(self, world : World) -> None:
        world.add(RingEffect(world.vfx, Vector2(self.position), 6, 30, 0.3, self.COLOR, width=2, frames=6))
        self.kill()
