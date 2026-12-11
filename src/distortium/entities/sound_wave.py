from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Strike, Team, WaveReaction
from distortium.entities.effects import RingEffect
from distortium.render.renderer import Color, Renderer
from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


@dataclass(frozen=True)
class WaveTier:
    '''Cómo sale una onda según la carga: corta, completa o afinada (por la resonancia).'''

    name : str
    damage : int
    range : float               # px de alcance (radio al que tienden los frentes)
    fronts : int                # cuántos frentes salen
    stagger : float             # s que aturde a un jefe al dañarlo (0: no aturde)
    color : Color

    @classmethod
    def all(cls) -> tuple[WaveTier, WaveTier, WaveTier]:
        d, r, f, s = Config.WAVE_DAMAGE, Config.WAVE_RANGE, Config.WAVE_FRONTS, Config.WAVE_STAGGER
        return (
            cls("corta", d[0], r[0], f[0], s[0], (224, 218, 210)),
            cls("completa", d[1], r[1], f[1], s[1], (246, 242, 234)),
            cls("afinada", d[2], r[2], f[2], s[2], (255, 228, 214)),
        )


class SoundWave(Entity):
    '''La onda sonora del diapasón: un cono de ``WAVE_CONE`` grados de frentes que se expanden.

    Del punto donde el pomo golpeó salen ``tier.fronts`` frentes, uno cada ``WAVE_FRONT_GAP`` s. Cada uno
    es un arco centrado en ese punto cuyo radio crece como una onda que se dispersa: rápido al nacer y
    cada vez más lento (``radius``), mientras se vuelve más ancho, más borroso y más tenue (los trazos
    pasan de nítidos a difusos) hasta apagarse cerca de ``tier.range``. Cerca del origen los frentes
    están separados (longitud de onda larga); lejos se apiñan.

    Daña una vez a cada objetivo que el frente delantero cruce dentro del cono, con un ``Attack`` a
    distancia (``ranged``): las figuras que susurran lo ignoran (los rumores no se desmienten de lejos).
    Antes de golpear le pregunta a cada entidad de otro bando que el frente cruza cómo reacciona a la onda
    (``Entity.react_to_wave``): un susurro se deshace, una moneda rebota; las que reaccionan no reciben el
    golpe y no se les vuelve a preguntar. La afinada sacude un instante a lo que daña (``Entity.stagger``).
    En el suelo, lo que quedaría por debajo del piso no se dibuja (``floor_y``).

    Se dibuja con el trazo de ``assets/vfx/onda_trazo.png`` repetido a lo largo de cada arco (``draw_arc``):
    así un frente de cualquier radio no necesita su propia imagen.
    '''

    DRAW_LAYER : int = 40
    ALPHA_STEP : int = 15
    DASH_STEP : float = 11.0        # px de arco entre un trazo y el siguiente (el trazo mide 24: se solapan)
    FRONT_FADE : float = 0.86       # cada frente es algo más tenue que el anterior
    BAND : float = 6.0              # px de margen del frente al buscar a quién golpea
    ACCENT : Color = (200, 40, 40, 230)

    vfx : VfxLibrary
    origin : Vector2
    heading : float                 # radianes (en pantalla, y hacia abajo)
    half : float                    # media abertura del cono (radianes)
    tier : WaveTier
    accent : Color
    floor_y : float | None
    time : float
    reached : float                 # radio del frente delantero en el paso anterior
    strike : Strike
    reacted : set[int]              # ids de las entidades que ya reaccionaron a esta onda

    def __init__(
            self,
            vfx : VfxLibrary,
            origin : Vector2,
            direction : Vector2,
            tier : WaveTier,
            accent : Color | None = None,
            floor_y : float | None = None
        ) -> None:
        super().__init__(Vector2(origin), team=Team.PLAYER)
        aim = Vector2(direction) if direction.length_squared() > 0 else Vector2(1, 0)
        self.vfx = vfx
        self.origin = Vector2(origin)
        self.heading = math.atan2(aim.y, aim.x)
        self.half = math.radians(Config.WAVE_CONE / 2)
        self.tier = tier
        self.accent = accent if accent is not None else self.ACCENT
        self.floor_y = floor_y
        self.time = 0.0
        self.reached = 0.0
        self.strike = Strike(Team.PLAYER, self._attack)
        self.reacted = set()

    # ------------------------------------------------------------------ forma

    def radius(self, age : float) -> float:
        '''Radio de un frente de ``age`` s: rápido al nacer, cada vez más lento.'''
        if age <= 0:
            return 0.0
        return self.tier.range * (1.0 - math.exp(-age / Config.WAVE_SPREAD))

    @property
    def duration(self) -> float:
        return (self.tier.fronts - 1) * Config.WAVE_FRONT_GAP + 3 * Config.WAVE_SPREAD

    def inside(self, point : Vector2, near : float, far : float) -> bool:
        '''¿``point`` está dentro del cono, entre los radios ``near`` y ``far``?'''
        offset = point - self.origin
        distance = offset.length()
        if distance < near or distance > far:
            return False
        if distance < 1e-6:
            return True
        delta = (math.atan2(offset.y, offset.x) - self.heading + math.pi) % (2 * math.pi) - math.pi
        return abs(delta) <= self.half + math.radians(4)

    # ------------------------------------------------------------------ paso

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        now = self.radius(self.time)
        near, far = self.reached - self.BAND, now + self.BAND
        self.reached = now
        self._react(near, far, world)
        for target in self._crossed(near, far, world):
            result = self.strike.hit(target)
            if result is HitResult.IGNORED:
                continue
            self._impact(target, world)
            if result.landed and self.tier.stagger > 0:
                target.stagger(self.tier.stagger)
        if self.time >= self.duration:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        for index in range(self.tier.fronts):
            age = self.time - index * Config.WAVE_FRONT_GAP
            if age <= 0:
                continue
            r = self.radius(age)
            k = min(1.0, r / self.tier.range)
            strength = (self.FRONT_FADE ** index) * min(1.0, age / 0.04) * (1.0 - k) ** 1.3
            variant = 0 if k < 0.35 else (1 if k < 0.7 else 2)
            SoundWave.draw_arc(renderer, self.vfx, self.origin - camera_offset, self.heading, self.half, r,
                               strength, self.tier.color, variant,
                               None if self.floor_y is None else self.floor_y - camera_offset.y)

    @classmethod
    def draw_arc(
            cls,
            renderer : Renderer,
            vfx : VfxLibrary,
            center : Vector2,
            heading : float,
            half : float,
            radius : float,
            strength : float,
            color : Color,
            variant : int,
            floor_y : float | None = None
        ) -> None:
        '''Un frente: trazos tangentes a lo largo del arco de ``radius`` px (en pantalla), más tenues en las
        puntas. ``floor_y``: lo que queda por debajo no se dibuja.'''
        if radius < 2 or strength <= 0.02:
            return
        image = vfx.wave_dash(variant)
        size = Vector2(image.get_size())
        count = max(3, math.ceil(2 * half * radius / cls.DASH_STEP))
        for i in range(count + 1):
            u = i / count * 2 - 1                           # -1 .. 1 a lo ancho del cono
            angle = heading + u * half
            point = center + Vector2(math.cos(angle), math.sin(angle)) * radius
            if floor_y is not None and point.y > floor_y:
                continue
            edge = min(1.0, (1.0 - abs(u)) / 0.3)          # las puntas del arco se desvanecen
            alpha = round(255 * strength * edge / cls.ALPHA_STEP) * cls.ALPHA_STEP
            if alpha <= 0:
                continue
            tangent = round(-math.degrees(angle + math.pi / 2) / 2) * 2
            corner = point - size / 2
            renderer.draw(image, Vector2(round(corner.x), round(corner.y)), angle=tangent, alpha=alpha, tint=color)

    # ------------------------------------------------------------------ ayudas

    def _attack(self) -> Attack:
        return Attack(origin=Vector2(self.origin), source=self, damage=self.tier.damage, ranged=True)

    def _crossed(self, near : float, far : float, world : World) -> list[Entity]:
        '''Las entidades de otro bando con alguna parte de su hurtbox en la franja que barrió el frente.'''
        found : list[Entity] = []
        for entity in list(world.entities):
            if not entity.alive or entity.team == self.team or id(entity) in self.reacted:
                continue
            box = entity.hurtbox
            if box is not None and any(self.inside(point, near, far) for point in self._samples(box)):
                found.append(entity)
        return found

    def _react(self, near : float, far : float, world : World) -> None:
        '''Las entidades de otro bando cuyo centro cruza el frente reaccionan a la onda (``react_to_wave``).'''
        for entity in list(world.entities):
            if not entity.alive or entity.team == self.team or id(entity) in self.reacted:
                continue
            if not self.inside(Vector2(entity.center), near, far):
                continue
            if entity.react_to_wave(self._attack(), world) is not WaveReaction.NONE:
                self.reacted.add(id(entity))

    @staticmethod
    def _samples(box : Rect) -> list[Vector2]:
        '''Una grilla de 5x5 puntos sobre la caja (alcanza para cajas grandes como la del tigre).'''
        return [Vector2(box.left + box.width * i / 4, box.top + box.height * j / 4) for i in range(5) for j in range(5)]

    def _impact(self, target : Entity, world : World) -> None:
        box = target.hurtbox or target.rect
        points = [p for p in self._samples(box) if self.inside(p, 0, self.reached + self.BAND)]
        point = min(points, key=lambda p: (p - self.origin).length()) if points else Vector2(box.center)
        world.add(RingEffect(world.vfx, point, 4, 26, 0.26, self.tier.color, width=2, frames=6))
        world.add(RingEffect(world.vfx, point, 2, 14, 0.18, self.accent, width=3, frames=5))
        world.shake(Config.HIT_SHAKE)
