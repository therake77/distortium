from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Surface, Vector2

from distortium.entities.base import Entity
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary
    from distortium.world.base import World


class RingEffect(Entity):
    '''Efecto que se expande y se desvanece: anillos de vibración del diapasón, destellos de golpe.

    Los radios se cuantizan a ``frames`` anillos tomados de la ``VfxLibrary`` (PNG blancos de
    ``assets/vfx/anillos.png``), así no se crea ni se escala una imagen por frame. El ``color`` es el
    tinte con el que se dibujan (su alfa multiplica la opacidad). No colisiona ni se puede golpear.
    '''

    DRAW_LAYER : int = 40
    ALPHA_STEP : int = 15           # opacidad cuantizada: el backend pygame guarda una versión por valor

    center_point : Vector2
    rings : list[Surface]
    color : Color
    lifetime : float
    time : float

    def __init__(
            self,
            vfx : VfxLibrary,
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
            vfx.ring(round(start_radius + (end_radius - start_radius) * i / (steps - 1)), width)
            for i in range(steps)
        ]
        self.color = color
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
        alpha = round(255 * (1 - k * k) / self.ALPHA_STEP) * self.ALPHA_STEP
        position = self.center_point - camera_offset - Vector2(ring.get_size()) / 2
        renderer.draw(ring, Vector2(round(position.x), round(position.y)), alpha=alpha, tint=self.color)

    @classmethod
    def impact(cls, vfx : VfxLibrary, center : Vector2, color : Color) -> list[RingEffect]:
        '''Anillos de vibración del diapasón al impactar: uno pálido y uno del color de acento del piso.'''
        return [
            cls(vfx, center, 4, 22, 0.28, (236, 230, 222, 230), width=2, frames=7),
            cls(vfx, center, 2, 13, 0.18, color, width=3, frames=5),
        ]


class MistEffect(Entity):
    '''Una bocanada de niebla que crece, se mueve despacio y se desvanece: polvo al pisar fuerte, el
    humo de un cuerpo que se deshace. Las manchas salen de la ``VfxLibrary`` (``assets/vfx/niebla.png``).'''

    DRAW_LAYER : int = 40
    ALPHA_STEP : int = 15

    velocity : Vector2
    blobs : list[Surface]
    color : Color
    lifetime : float
    time : float

    def __init__(
            self,
            vfx : VfxLibrary,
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
            vfx.blob(round(start_radius + (end_radius - start_radius) * i / (steps - 1)), squash)
            for i in range(steps)
        ]
        self.color = color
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
        alpha = round(255 * (1 - k) / self.ALPHA_STEP) * self.ALPHA_STEP
        corner = self.position - camera_offset - Vector2(blob.get_size()) / 2
        renderer.draw(blob, Vector2(round(corner.x), round(corner.y)), alpha=alpha, tint=self.color)


class ShockwaveEffect(Entity):
    '''Onda de choque vista de costado: dos frentes curvos que salen hacia los lados desde ``origin``.

    Es solo visual; el empuje lo aplica quien la crea (el rugido del tigre). Cada frente es el arco
    grande de la ``VfxLibrary`` (``assets/vfx/onda_choque.png``) que se traslada (no se escala), así
    es barato en ambos backends.
    '''

    DRAW_LAYER : int = 40
    ALPHA_STEP : int = 15
    ARC_MARGIN : int = 2            # px del borde de la imagen al arco más externo

    origin : Vector2
    speed : float
    lifetime : float
    time : float
    color : Color
    front : Surface

    def __init__(self, vfx : VfxLibrary, origin : Vector2, speed : float, lifetime : float, height : int, color : Color) -> None:
        super().__init__(Vector2(origin))
        self.origin = Vector2(origin)
        self.speed = speed
        self.lifetime = lifetime
        self.time = 0.0
        self.color = color
        self.front = vfx.shockwave(height)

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
        alpha = round(255 * (1 - k) / self.ALPHA_STEP) * self.ALPHA_STEP
        size = Vector2(self.front.get_size())
        # El arco tiene su centro de curvatura en el centro de la imagen y el frente a la derecha:
        # se desplaza para que el frente (el arco más externo) quede a ``reach`` del origen
        radius = size.x / 2 - self.ARC_MARGIN
        for side in (1, -1):
            center = self.origin + Vector2(side * (self.reach - radius), 0) - camera_offset
            corner = center - size / 2
            renderer.draw(self.front, Vector2(round(corner.x), round(corner.y)), flip_x=side < 0, alpha=alpha, tint=self.color)


class FlareEffect(Entity):
    '''Un destello en estrella (``assets/vfx/destello.png``) que crece de golpe, se sostiene y se apaga.

    ``anchor`` se pide a cada paso: el destello sigue lo que lo emite (los ojos del tigre, la punta del
    diapasón). Se dibuja con el color ``color``, por defecto sumando luz (``BlendMode.ADD``, para fondos
    oscuros); sobre algo claro conviene ``BlendMode.NORMAL``. ``spin`` lo gira apenas mientras dura.
    '''

    DRAW_LAYER : int = 45
    ALPHA_STEP : int = 15
    GROW : float = 0.12             # fracción de la vida en que llega al tamaño máximo

    vfx : VfxLibrary
    anchor : Callable[[], Vector2]
    size : float
    lifetime : float
    color : Color
    spin : float
    blend : BlendMode
    time : float

    def __init__(
            self,
            vfx : VfxLibrary,
            anchor : Callable[[], Vector2],
            size : float,
            lifetime : float,
            color : Color,
            spin : float = 20.0,
            blend : BlendMode = BlendMode.ADD
        ) -> None:
        super().__init__(Vector2(anchor()))
        self.vfx = vfx
        self.anchor = anchor
        self.size = size
        self.lifetime = lifetime
        self.color = color
        self.spin = spin
        self.blend = blend
        self.time = 0.0

    @override
    def update(self, dt : float, world : World) -> None:
        self.time += dt
        self.position = Vector2(self.anchor())
        if self.time >= self.lifetime:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        k = min(self.time / self.lifetime, 1.0)
        grow = min(1.0, k / self.GROW)
        scale = grow * (1.0 - 0.5 * max(0.0, k - self.GROW) / (1.0 - self.GROW))
        if scale <= 0.05:
            return
        image = self.vfx.flare(self.size * scale)
        alpha = round(255 * (1.0 - max(0.0, k - 0.5) * 2) / self.ALPHA_STEP) * self.ALPHA_STEP
        corner = self.position - camera_offset - Vector2(image.get_size()) / 2
        renderer.draw(image, Vector2(round(corner.x), round(corner.y)), angle=round(self.spin * k / 2) * 2,
                      alpha=alpha, blend=self.blend, tint=self.color)
