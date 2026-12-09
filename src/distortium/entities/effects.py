from __future__ import annotations

import math
from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.world.base import World


class ShapeCache:
    '''Formas dibujadas por código (anillos, arcos), generadas una sola vez y compartidas.

    Se dibujan con ``pygame.draw`` sobre ``Surface`` con transparencia al cargarse; después se pasan
    al ``Renderer`` como cualquier imagen, así se ven igual en pygame y en OpenGL. La clave incluye
    todos los parámetros: pedir la misma forma dos veces devuelve la misma ``Surface`` (y la misma
    textura de GPU).
    '''

    _cache : ClassVar[dict[tuple[object, ...], Surface]] = {}

    @classmethod
    def ring(cls, radius : int, width : int, color : Color) -> Surface:
        '''Un anillo (circunferencia de ``width`` px de grosor) centrado en su imagen.'''
        key = ("ring", radius, width, color)
        if key not in cls._cache:
            size = 2 * radius + 4
            surface = Surface((size, size), pygame.SRCALPHA)
            pygame.draw.circle(surface, color, (size // 2, size // 2), radius, max(1, min(width, radius)))
            cls._cache[key] = surface
        return cls._cache[key]

    @classmethod
    def arcs(cls, radius : int, count : int, gap : int, width : int, span : float, color : Color) -> Surface:
        '''``count`` arcos concéntricos abiertos hacia la izquierda, como ")))": una onda que viaja a la
        derecha. ``span``: abertura de cada arco en grados. El centro de la imagen es el centro de la onda.'''
        key = ("arcs", radius, count, gap, width, span, color)
        if key not in cls._cache:
            outer = radius + (count - 1) * gap
            size = 2 * outer + 4
            surface = Surface((size, size), pygame.SRCALPHA)
            half = math.radians(span / 2)
            for index in range(count):
                r = radius + index * gap
                box = pygame.Rect(0, 0, 2 * r, 2 * r)
                box.center = (size // 2, size // 2)
                alpha = round(color[3] * (1 - index / (count + 1))) if len(color) == 4 else round(255 * (1 - index / (count + 1)))
                pygame.draw.arc(surface, (color[0], color[1], color[2], alpha), box, -half, half, width)
            cls._cache[key] = surface
        return cls._cache[key]

    @classmethod
    def blob(cls, radius : int, squash : float, color : Color) -> Surface:
        '''Mancha de niebla: un disco (aplastado en vertical por ``squash``) opaco al centro y que se
        desvanece hacia el borde.'''
        key = ("blob", radius, squash, color)
        if key not in cls._cache:
            height = max(2, round(2 * radius * squash))
            surface = Surface((2 * radius + 2, height + 2), pygame.SRCALPHA)
            peak = color[3] if len(color) == 4 else 255
            steps = max(4, radius // 2)
            for index in range(steps):
                k = 1 - index / steps                       # 1 el borde, ~0 el centro
                box = pygame.Rect(0, 0, max(2, round(2 * radius * k)), max(2, round(height * k)))
                box.center = (radius + 1, height // 2 + 1)
                alpha = round(peak * 3 / steps * (1 - k) ** 0.5)
                pygame.draw.ellipse(surface, (color[0], color[1], color[2], min(255, alpha)), box)
            cls._cache[key] = surface
        return cls._cache[key]

    @classmethod
    def ellipse(cls, size : tuple[int, int], width : int, color : Color) -> Surface:
        key = ("ellipse", size, width, color)
        if key not in cls._cache:
            surface = Surface((size[0] + 4, size[1] + 4), pygame.SRCALPHA)
            pygame.draw.ellipse(surface, color, pygame.Rect(2, 2, size[0], size[1]), width)
            cls._cache[key] = surface
        return cls._cache[key]


class RingEffect(Entity):
    '''Efecto que se expande y se desvanece: anillos de vibración del diapasón, destellos de golpe.

    Los radios se cuantizan a ``frames`` anillos generados una vez (``ShapeCache``), así no se crea
    una imagen por frame. No colisiona ni se puede golpear.
    '''

    DRAW_LAYER : int = 40

    center_point : Vector2
    rings : list[Surface]
    lifetime : float
    time : float
    color_alpha : int

    def __init__(
            self,
            center : Vector2,
            start_radius : int,
            end_radius : int,
            lifetime : float,
            color : Color,
            width : int = 2,
            frames : int = 8
        ) -> None:
        super().__init__(Vector2(center))
        self.center_point = Vector2(center)
        steps = max(2, frames)
        self.rings = [
            ShapeCache.ring(round(start_radius + (end_radius - start_radius) * i / (steps - 1)), width, color)
            for i in range(steps)
        ]
        self.lifetime = lifetime
        self.time = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / self.lifetime, 1.0)
        ring = self.rings[min(int(k * len(self.rings)), len(self.rings) - 1)]
        alpha = round(255 * (1 - k * k) / 15) * 15
        position = self.center_point - camera_offset - Vector2(ring.get_size()) / 2
        renderer.draw(ring, Vector2(round(position.x), round(position.y)), alpha=alpha)

    @classmethod
    def impact(cls, center : Vector2, color : Color) -> list[RingEffect]:
        '''Anillos de vibración del diapasón al impactar: uno pálido y uno del color de acento del piso.'''
        return [
            cls(center, 4, 22, 0.28, (236, 230, 222, 230), width=2, frames=7),
            cls(center, 2, 13, 0.18, color, width=3, frames=5),
        ]


class MistEffect(Entity):
    '''Una bocanada de niebla que crece, se mueve despacio y se desvanece: polvo al pisar fuerte, el
    humo de un cuerpo que se deshace. Las manchas se generan una vez por tamaño (``ShapeCache.blob``).'''

    DRAW_LAYER : int = 40

    velocity : Vector2
    blobs : list[Surface]
    lifetime : float
    time : float

    def __init__(
            self,
            center : Vector2,
            start_radius : int,
            end_radius : int,
            lifetime : float,
            color : Color,
            velocity : Vector2 | None = None,
            squash : float = 1.0,
            frames : int = 6
        ) -> None:
        super().__init__(Vector2(center))
        self.velocity = Vector2(velocity) if velocity is not None else Vector2(0, 0)
        steps = max(2, frames)
        self.blobs = [
            ShapeCache.blob(round(start_radius + (end_radius - start_radius) * i / (steps - 1)), squash, color)
            for i in range(steps)
        ]
        self.lifetime = lifetime
        self.time = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        self.position += self.velocity * dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / self.lifetime, 1.0)
        blob = self.blobs[min(int(k * len(self.blobs)), len(self.blobs) - 1)]
        alpha = round(255 * (1 - k) / 15) * 15
        corner = self.position - camera_offset - Vector2(blob.get_size()) / 2
        renderer.draw(blob, Vector2(round(corner.x), round(corner.y)), alpha=alpha)


class ShockwaveEffect(Entity):
    '''Onda de choque vista de costado: dos frentes curvos que salen hacia los lados desde ``origin``.

    Es solo visual; el empuje lo aplica quien la crea (el rugido del tigre). Cada frente es un arco
    grande pregenerado que se traslada (no se escala), así es barato en ambos backends.
    '''

    DRAW_LAYER : int = 40

    origin : Vector2
    speed : float
    lifetime : float
    time : float
    front : Surface

    def __init__(self, origin : Vector2, speed : float, lifetime : float, height : int, color : Color) -> None:
        super().__init__(Vector2(origin))
        self.origin = Vector2(origin)
        self.speed = speed
        self.lifetime = lifetime
        self.time = 0.0
        self.front = ShapeCache.arcs(height, 3, 14, 4, 70.0, color)

    @property
    def reach(self) -> float:
        '''Distancia horizontal recorrida por cada frente.'''
        return self.speed * self.time

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / self.lifetime, 1.0)
        alpha = round(255 * (1 - k) / 15) * 15
        size = Vector2(self.front.get_size())
        # El arco tiene su centro de curvatura en el centro de la imagen y el frente a la derecha:
        # se desplaza para que el frente (el arco más externo) quede a ``reach`` del origen
        radius = size.x / 2 - 2
        for side in (1, -1):
            center = self.origin + Vector2(side * (self.reach - radius), 0) - camera_offset
            corner = center - size / 2
            renderer.draw(self.front, Vector2(round(corner.x), round(corner.y)), flip_x=side < 0, alpha=alpha)
