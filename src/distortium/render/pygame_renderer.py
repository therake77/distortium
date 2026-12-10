from __future__ import annotations

import math
import weakref
from typing import ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.render.blend_mode import BlendMode
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.pygame_view import ViewCanvas
from distortium.render.renderer import Color, Renderer
from distortium.render.texture import Texture

RGB = tuple[int, int, int]


class TransformCache:
    '''Versiones preparadas (teñidas, espejadas, rotadas, escaladas, listas para ADD/MULTIPLY) de una imagen.

    Teñir, rotar y escalar con pygame cuesta CPU, así que cada combinación se calcula una sola
    vez. El ángulo se redondea a ``ANGLE_STEP`` grados para que una rotación continua reutilice
    resultados.

    Límite: se descartan primero las versiones usadas hace más tiempo (LRU) cuando hay más de
    ``MAX_ENTRIES`` o cuando entre todas suman más de ``MAX_PIXELS`` píxeles (una tira de fondo
    teñida de 1500x640 ya ocupa ~3.8 MB). Pasa con tintes, escalas o alfas animados con muchos
    valores distintos: cada uno genera una versión nueva y no conviene guardarlas todas.

    Tinte: es lo primero que se aplica, multiplicando una copia (``BLEND_RGBA_MULT`` con el
    color y alfa 255, que deja el alfa intacto), igual que el color por vértice de OpenGL. Es
    parte de la clave: cada tinte distinto es una versión más.

    ADD y MULTIPLY: los ``BLEND_RGB_*`` de pygame ignoran el alfa. Para que respeten el alfa por
    píxel y el global (como OpenGL), la imagen se compone antes sobre el color neutro de la
    operación según su alfa: sobre negro para ADD (suma ``rgb * alfa``) y sobre blanco para
    MULTIPLY (multiplica por ``mezcla(blanco, rgb, alfa)``). En esos modos el alfa global es
    parte de la clave.

    Guarda la imagen original con una referencia débil (ver ``Texture``) y nunca la guarda como
    entrada: así la caché no la mantiene viva.
    '''

    ANGLE_STEP : float = 2.0
    ANGLE_STEPS : int = round(360 / ANGLE_STEP)
    MAX_ENTRIES : int = 512
    MAX_PIXELS : int = 16_000_000       # ~64 MB por imagen original
    NEUTRAL_COLORS : ClassVar[dict[BlendMode, tuple[int, int, int]]] = {
        BlendMode.ADD: (0, 0, 0),
        BlendMode.MULTIPLY: (255, 255, 255),
    }

    _source : weakref.ref[Surface]
    entries : dict[tuple[bool, bool, int, float, BlendMode, int, RGB | None], Surface]   # de la más vieja a la más reciente
    _pixels : int                   # píxeles sumados de todas las entradas

    def __init__(self, source : Surface) -> None:
        self._source = weakref.ref(source)
        self.entries = {}
        self._pixels = 0

    def get(
            self,
            flip_x : bool,
            flip_y : bool,
            angle : float,
            scale : float,
            blend : BlendMode = BlendMode.NORMAL,
            alpha : int = 255,
            tint : RGB | None = None
        ) -> Surface:
        steps = round(angle / self.ANGLE_STEP) % self.ANGLE_STEPS if angle else 0
        key = (flip_x, flip_y, steps, round(scale, 3) if scale != 1 else 1, blend, 255 if blend is BlendMode.NORMAL else alpha, tint)
        image = self.entries.pop(key, None)
        if image is None:
            source = self._source()
            if source is None:
                raise ReferenceError("[TransformCache]: la imagen original ya no existe")
            image = self._build(source, flip_x, flip_y, steps * self.ANGLE_STEP, scale, blend, alpha, tint)
            if image is source:
                return image            # nada que preparar: no se cachea (la mantendría viva)
            self._pixels += TransformCache._area(image)
        self.entries[key] = image       # al final del dict: es la más reciente
        self._evict()
        return image

    def _evict(self) -> None:
        '''Descarta las entradas más viejas hasta respetar los límites (la última siempre queda).'''
        while len(self.entries) > 1 and (len(self.entries) > self.MAX_ENTRIES or self._pixels > self.MAX_PIXELS):
            oldest = next(iter(self.entries))
            self._pixels -= TransformCache._area(self.entries.pop(oldest))

    @staticmethod
    def _area(image : Surface) -> int:
        return image.get_width() * image.get_height()

    def _build(
            self,
            source : Surface,
            flip_x : bool,
            flip_y : bool,
            angle : float,
            scale : float,
            blend : BlendMode,
            alpha : int,
            tint : RGB | None
        ) -> Surface:
        '''Vecino más cercano (sin suavizado): conserva los píxeles nítidos del pixel art.'''
        image = source
        if tint is not None:
            image = source.copy()
            image.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
        if flip_x or flip_y:
            image = pygame.transform.flip(image, flip_x, flip_y)
        if scale != 1:
            image = pygame.transform.scale_by(image, scale)
        if angle != 0:
            image = pygame.transform.rotate(image, angle)
        if blend is not BlendMode.NORMAL:
            image = TransformCache._over_neutral(image, self.NEUTRAL_COLORS[blend], alpha)
        return image

    @staticmethod
    def _over_neutral(image : Surface, neutral : tuple[int, int, int], alpha : int) -> Surface:
        '''``image`` mezclada por su alfa (por el global ``alpha``) sobre un fondo liso ``neutral``.'''
        base = Surface(image.get_size())
        base.fill(neutral)
        previous = image.get_alpha()
        image.set_alpha(alpha)
        base.blit(image, (0, 0))
        image.set_alpha(previous)
        return base


class PygameRenderer(Renderer):
    '''Backend por software: ``Surface.blit`` sobre la ventana de pygame.

    Vista (``Renderer.view``): con la identidad se dibuja directo en la ventana (sin costo
    extra). Con otra vista se dibuja en un lienzo intermedio (``ViewCanvas``) que se pasa a la
    ventana transformado al cerrar el tramo; ver ahí el costo.
    '''

    BACKEND : str = "pygame"

    BLEND_FLAGS : ClassVar[dict[BlendMode, int]] = {
        BlendMode.NORMAL: 0,
        BlendMode.ADD: pygame.BLEND_RGB_ADD,
        BlendMode.MULTIPLY: pygame.BLEND_RGB_MULT,
    }

    screen : Surface
    _target : Surface               # donde caen los dibujos: la ventana, o el lienzo si hay vista
    _canvas : ViewCanvas
    _clear_color : Color
    _in_frame : bool

    def __init__(self, width : int, height : int, caption : str = "") -> None:
        super().__init__()
        self.screen = pygame.display.set_mode((width, height))
        pygame.display.set_caption(caption)
        self._target = self.screen
        self._canvas = ViewCanvas(self.screen)
        self._clear_color = (0, 0, 0)
        self._in_frame = False

    @property
    @override
    def size(self) -> Vector2:
        return Vector2(self.screen.get_size())

    @override
    def _apply_view(self, matrix : Matrix3) -> None:
        if not self._in_frame:
            return                      # se aplica en begin_frame
        if self._canvas.active:
            self._canvas.close(self.screen)
        self._target = self._open_target(matrix, blank=False)

    @override
    def begin_frame(self, clear_color : Color) -> None:
        self._clear_color = clear_color
        self.screen.fill(clear_color)
        self._in_frame = True
        self._target = self._open_target(self.view, blank=True)

    @override
    def draw(
            self,
            image : Surface | Texture,
            position : Vector2,
            *,
            angle : float = 0.0,
            scale : float = 1.0,
            flip_x : bool = False,
            flip_y : bool = False,
            alpha : int = 255,
            blend : BlendMode = BlendMode.NORMAL,
            tint : Color | None = None
        ) -> None:
        rgb, alpha = Renderer._resolve_tint(tint, alpha)
        if alpha <= 0:
            return
        texture = Texture.of(image)
        surface = texture.surface
        x, y = position.x, position.y

        if flip_x or flip_y or angle != 0 or scale != 1 or blend is not BlendMode.NORMAL or rgb is not None:
            cache : TransformCache = texture.handle(self.BACKEND, TransformCache)
            prepared = cache.get(flip_x, flip_y, angle, scale, blend, alpha, rgb)
            # Rotar o escalar cambia el tamaño: se recoloca para mantener el mismo centro
            x += (surface.get_width() - prepared.get_width()) / 2
            y += (surface.get_height() - prepared.get_height()) / 2
            surface = prepared

        dest = (PygameRenderer._round(x), PygameRenderer._round(y))
        flags = self.BLEND_FLAGS[blend]
        # En ADD/MULTIPLY la imagen preparada ya incluye el alfa global
        if alpha >= 255 or blend is not BlendMode.NORMAL:
            self._target.blit(surface, dest, special_flags=flags)
            return
        # Alfa global temporal: se restaura para no afectar a otros usos de la misma imagen
        previous = surface.get_alpha()
        surface.set_alpha(alpha)
        self._target.blit(surface, dest, special_flags=flags)
        surface.set_alpha(previous)

    @override
    def fill_rect(self, rect : Rect, color : Color) -> None:
        if len(color) == 4 and color[3] < 255:
            overlay = Surface(Rect(rect).size, pygame.SRCALPHA)
            overlay.fill(color)
            self._target.blit(overlay, Rect(rect).topleft)
        else:
            self._target.fill(color[:3], Rect(rect))

    @override
    def end_frame(self) -> None:
        if self._canvas.active:
            self._canvas.close(self.screen)
        self._target = self.screen
        self._in_frame = False
        pygame.display.flip()

    @override
    def screenshot(self) -> Surface:
        shot = self.screen.copy()
        self._canvas.composite(shot)        # tramo con vista todavía abierto: se incluye
        return shot

    @override
    def close(self) -> None:
        self.clear_text_cache()

    def _open_target(self, view : Matrix3, blank : bool) -> Surface:
        if view.is_identity:
            return self.screen
        return self._canvas.open(view, self.screen, self._clear_color, blank)

    @staticmethod
    def _round(value : float) -> int:
        '''Redondeo al píxel más cercano (``round`` de Python redondea al par en los .5).'''
        return math.floor(value + 0.5)
