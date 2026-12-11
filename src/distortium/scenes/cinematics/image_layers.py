from __future__ import annotations

from dataclasses import dataclass
from typing import override

from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.scenes.cinematics.cinematic_layer import CinematicLayer, GlowSpec, LayerMotion, ShotView


@dataclass(frozen=True)
class ImageLayer(CinematicLayer):
    '''Una imagen puesta en el cuadro: la base de las capas de fondo, personaje, objeto, primer plano y niebla.

    Se escala a ``height`` (fracción del alto del cuadro) y se coloca clavando su punto ``pivot`` (fracción
    de la propia imagen) en el punto ``at`` (fracción del cuadro) más ``offset`` px. Por ejemplo, un
    personaje de pie va con ``pivot=(0, 1)``: el borde de abajo de la imagen es la línea del suelo.
    ``motion`` la mueve y la escala durante el plano; ``tint``, ``alpha`` y ``angle`` (grados, antihorario)
    son los de ``Renderer.draw``.
    '''

    image : str
    height : float
    at : tuple[float, float] = (0.0, 0.0)
    pivot : tuple[float, float] = (0.0, 0.0)
    offset : tuple[float, float] = (0.0, 0.0)
    motion : LayerMotion = LayerMotion()
    tint : Color | None = None
    alpha : int = 255
    angle : float = 0.0

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (self.image,)

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        image = self.sprite(view)
        position = self.origin(view, image) + self.motion.offset(view)
        self.draw_behind(renderer, view, image, position)
        renderer.draw(image, position, angle=self.angle, scale=self.motion.scale(view), tint=self.tint, alpha=self.alpha)

    def sprite(self, view : ShotView) -> Surface:
        return view.stage.scaled(self.image, round(view.box.height * self.height))

    def origin(self, view : ShotView, image : Surface) -> Vector2:
        '''La esquina superior izquierda de la imagen sin mover.'''
        box = view.box
        size = Vector2(image.get_size())
        return (Vector2(box.x + self.at[0] * box.width, box.y + self.at[1] * box.height)
                - Vector2(size.x * self.pivot[0], size.y * self.pivot[1]) + Vector2(self.offset))

    def draw_behind(self, renderer : Renderer, view : ShotView, image : Surface, position : Vector2) -> None:
        '''Gancho para lo que se dibuja detrás de la imagen, ya puesta en ``position`` (ver ``PropLayer``).'''


@dataclass(frozen=True)
class BackgroundLayer(ImageLayer):
    '''El fondo del plano. Suele ser más grande que el cuadro para poder desplazarlo sin mostrar bordes:
    ``pan`` dice qué parte se ve (0: el borde izquierdo de la imagen alineado con el del cuadro; 1: el
    derecho; 0,5: centrada). En vertical se coloca con ``at``, ``pivot`` y ``offset`` como cualquier
    ``ImageLayer``.'''

    pan : float = 0.0

    @override
    def origin(self, view : ShotView, image : Surface) -> Vector2:
        origin = super().origin(view, image)
        origin.x = view.box.x + min(0, int((view.box.width - image.get_width()) * self.pan)) + self.offset[0]
        return origin


@dataclass(frozen=True)
class CharacterLayer(ImageLayer):
    '''Un personaje de pie: por defecto el borde de abajo de la imagen (``pivot`` abajo a la izquierda) es
    la línea del suelo. Es un PNG recortado de la historia (``assets/vignettes/story/``).'''

    pivot : tuple[float, float] = (0.0, 1.0)


@dataclass(frozen=True)
class PropLayer(ImageLayer):
    '''Un objeto del plano (reloj, monitor, diapasón). Puede girar (``angle``) y llevar un resplandor
    (``glow``) sumado detrás, que sigue al objeto: ``glow_at`` es dónde está su centro, en fracciones del
    tamaño de la imagen medidas desde el centro de la imagen (ya girada).'''

    glow : GlowSpec | None = None
    glow_at : tuple[float, float] = (0.0, 0.0)

    @property
    @override
    def images(self) -> tuple[str, ...]:
        return (self.image, GlowSpec.IMAGE) if self.glow is not None else (self.image,)

    @override
    def draw_behind(self, renderer : Renderer, view : ShotView, image : Surface, position : Vector2) -> None:
        if self.glow is not None:
            size = Vector2(image.get_size())
            center = position + size / 2 + Vector2(size.x * self.glow_at[0], size.y * self.glow_at[1])
            self.glow.draw(renderer, view, center)


@dataclass(frozen=True)
class TiledLayer(ImageLayer):
    '''Una imagen que se repite a lo ancho del cuadro y puede deslizarse: el muro del pasillo que pasa, las
    columnas, la niebla. ``speed`` px/s la corre hacia la izquierda; ``period`` es la distancia entre copias
    (0: el ancho de la imagen); con ``mirror`` las copias alternas se espejan, así el empalme no se nota;
    ``flip`` espeja todas.'''

    speed : float = 0.0
    period : float = 0.0
    mirror : bool = False
    flip : bool = False

    @override
    def draw(self, renderer : Renderer, view : ShotView) -> None:
        image = self.sprite(view)
        box = view.box
        step = self.period if self.period > 0 else image.get_width()
        scroll = self.speed * view.elapsed
        index = int(scroll // step)
        origin = self.origin(view, image) + self.motion.offset(view)
        x, y = origin.x - scroll % step, origin.y
        while x > box.x:                    # con el movimiento la primera copia puede quedar a la derecha del borde
            x -= step
            index -= 1
        while x < box.right:
            renderer.draw(image, Vector2(x, y), tint=self.tint, alpha=self.alpha, flip_x=self.flip ^ (self.mirror and index % 2 == 1))
            x += step
            index += 1


@dataclass(frozen=True)
class ForegroundLayer(TiledLayer):
    '''El primer plano: lo que pasa más cerca de la cámara (las columnas del pasillo), oscurecido y con
    separación fija entre copias. Es el que más se mueve en el parallax.'''


@dataclass(frozen=True)
class MistLayer(TiledLayer):
    '''Una banda de niebla (``intro_05_niebla_layer.png``) que se desliza y se ve a medias (``alpha``); las
    copias alternas van espejadas. Un plano suele tener una detrás del personaje y otra delante.'''

    mirror : bool = True
