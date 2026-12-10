from __future__ import annotations

from collections.abc import Callable

import pygame
from pygame import Surface

Color = tuple[int, int, int]


class LookupTable:
    '''Tablas de 256 bytes para ``Plane.lookup`` (``bytes.translate``: valor -> valor nuevo).'''

    @staticmethod
    def ramp(low : int, high : int) -> bytes:
        '''0 hasta ``low``, 255 desde ``high`` y una recta entre medio (niveles de una foto).'''
        if not 0 <= low < high <= 255:
            raise ValueError(f"[LookupTable]: niveles inválidos ({low}, {high})")
        return bytes(
            0 if value <= low else 255 if value >= high else round((value - low) * 255 / (high - low))
            for value in range(256)
        )

    @staticmethod
    def inverse_ramp(low : int, high : int) -> bytes:
        '''Como ``ramp`` pero al revés: 255 hasta ``low``, 0 desde ``high``.'''
        return bytes(255 - value for value in LookupTable.ramp(low, high))

    @staticmethod
    def step(threshold : int) -> bytes:
        '''0 por debajo de ``threshold``, 255 desde ``threshold``.'''
        return bytes(255 if value >= threshold else 0 for value in range(256))


class Plane:
    '''Un canal de 8 bits de una imagen: un byte por píxel, fila de arriba primero.

    Sin numpy, recorrer píxeles en Python es lento. Las operaciones de esta clase trabajan en
    bloque en C: ``lookup`` usa ``bytes.translate`` y las operaciones entre dos planos se hacen
    con un blit de pygame con su ``special_flags`` (MAX, MIN, SUB y MULT, todas saturadas a 0-255).
    Es inmutable: cada operación devuelve un plano nuevo.
    '''

    __slots__ = ("size", "values")

    values : bytes
    size : tuple[int, int]

    def __init__(self, values : bytes, size : tuple[int, int]) -> None:
        if len(values) != size[0] * size[1]:
            raise ValueError("[Plane]: la cantidad de valores no coincide con el tamaño")
        self.values = bytes(values)
        self.size = size

    @classmethod
    def filled(cls, value : int, size : tuple[int, int]) -> Plane:
        return cls(bytes([value]) * (size[0] * size[1]), size)

    def lookup(self, table : bytes) -> Plane:
        '''Cada valor ``v`` pasa a ser ``table[v]`` (ver ``LookupTable``).'''
        return Plane(self.values.translate(table), self.size)

    def maximum(self, other : Plane) -> Plane:
        return self._combine(other, pygame.BLEND_RGB_MAX)

    def minimum(self, other : Plane) -> Plane:
        return self._combine(other, pygame.BLEND_RGB_MIN)

    def subtract(self, other : Plane) -> Plane:
        '''``self - other``, saturado en 0.'''
        return self._combine(other, pygame.BLEND_RGB_SUB)

    def multiply(self, other : Plane) -> Plane:
        '''``self * other / 255`` (con 255 como neutro exacto).'''
        return self._combine(other, pygame.BLEND_RGB_MULT)

    def _combine(self, other : Plane, flag : int) -> Plane:
        if other.size != self.size:
            raise ValueError("[Plane]: los planos tienen tamaños distintos")
        target = self._to_surface()
        target.blit(other._to_surface(), (0, 0), special_flags=flag)
        return Plane(pygame.image.tobytes(target, "RGB")[0::3], self.size)

    def _to_surface(self) -> Surface:
        '''Superficie RGB con este plano en el rojo (los otros dos canales en 0).'''
        rgb = bytearray(len(self.values) * 3)
        rgb[0::3] = self.values
        return pygame.image.frombytes(bytes(rgb), self.size, "RGB")


class RgbaImage:
    '''Imagen separada en sus cuatro planos (R, G, B, A), alfa sin premultiplicar.

    Es el formato de trabajo de los keyers: se arma desde una ``Surface`` (opcionalmente
    aplanada sobre un color de fondo) y se vuelve a ``Surface`` al final. ``remap_partial``
    es la única operación píxel a píxel en Python, y solo recorre los píxeles semitransparentes
    (los bordes), que son pocos.
    '''

    __slots__ = ("a", "b", "g", "r")

    r : Plane
    g : Plane
    b : Plane
    a : Plane

    def __init__(self, r : Plane, g : Plane, b : Plane, a : Plane) -> None:
        self.r, self.g, self.b, self.a = r, g, b, a

    @classmethod
    def from_surface(cls, surface : Surface, background : Color | None = None) -> RgbaImage:
        '''Planos de ``surface``. Con ``background`` primero se compone sobre ese color liso,
        así un PNG con transparencia queda igual que el mismo dibujo sobre el fondo plano.'''
        size = surface.get_size()
        if background is not None:
            flat = Surface(size)
            flat.fill(background)
            flat.blit(surface, (0, 0))
            surface = flat
        data = pygame.image.tobytes(surface, "RGBA")
        return cls(*(Plane(data[channel::4], size) for channel in range(4)))

    @property
    def size(self) -> tuple[int, int]:
        return self.a.size

    @property
    def channels(self) -> tuple[Plane, Plane, Plane]:
        return self.r, self.g, self.b

    def to_surface(self) -> Surface:
        '''``Surface`` RGBA de 32 bits (no necesita una ventana abierta, a diferencia de ``convert_alpha``).'''
        data = bytearray(len(self.a.values) * 4)
        for channel, plane in enumerate((self.r, self.g, self.b, self.a)):
            data[channel::4] = plane.values
        return pygame.image.frombytes(bytes(data), self.size, "RGBA")

    def remap_partial(self, remap : Callable[[int, int, int, int], tuple[int, int, int]]) -> RgbaImage:
        '''Imagen con ``(r, g, b) = remap(r, g, b, a)`` en los píxeles con 0 < a < 255.'''
        alpha = self.a.values
        r, g, b = (bytearray(plane.values) for plane in self.channels)
        for index, a in enumerate(alpha):
            if 0 < a < 255:
                r[index], g[index], b[index] = remap(r[index], g[index], b[index], a)
        size = self.size
        return RgbaImage(Plane(r, size), Plane(g, size), Plane(b, size), self.a)

    @staticmethod
    def from_premultiplied(surface : Surface) -> Surface:
        '''Inversa de ``Surface.premul_alpha``: divide el color por el alfa (solo cambian los bordes).'''
        image = RgbaImage.from_surface(surface)
        straight = image.remap_partial(
            lambda r, g, b, a: tuple(min(255, (value * 255 + a // 2) // a) for value in (r, g, b))
        )
        return straight.to_surface()
