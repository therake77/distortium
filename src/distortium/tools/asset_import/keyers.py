from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import deque
from dataclasses import dataclass
from typing import ClassVar, override

import pygame
from pygame import Surface

from distortium.tools.asset_import.planes import Color, LookupTable, Plane, RgbaImage


@dataclass(frozen=True)
class KeyedImage:
    '''Resultado de un keyer: imagen RGBA sobre transparencia y, si la hay, su máscara de acento.

    ``accent`` tiene el mismo tamaño que ``base`` (convención ``_accent`` de las máscaras).
    La base incluye también las partes de acento: el acento se dibuja encima, teñido con su
    color, y así no quedan costuras entre los dos.
    '''
    base : Surface
    accent : Surface | None = None


class Keyer(ABC):
    '''Estrategia que separa la figura del fondo de un original (patrón Strategy).

    ``key`` es una plantilla (patrón Template Method): si el original trae transparencia
    (un PNG exportado de Inkscape) primero se compone sobre ``BACKGROUND``, el color de fondo
    que espera el keyer. Así cada keyer acepta tanto el original sobre el fondo plano como la
    misma figura sobre transparencia, y solo implementa ``_extract``.
    '''

    BACKGROUND : ClassVar[Color | None] = None      # None: no se aplana (se respeta el alfa)

    def key(self, source : Surface) -> KeyedImage:
        return self._extract(RgbaImage.from_surface(source, self._background()))

    def _background(self) -> Color | None:
        return self.BACKGROUND

    @abstractmethod
    def _extract(self, image : RgbaImage) -> KeyedImage:
        '''Separa la figura de ``image`` (ya aplanada si corresponde).'''


class PassthroughKeyer(Keyer):
    '''Para originales que ya vienen sobre transparencia y deben quedar tal cual (a color).

    ``levels`` (opcional) es una rampa sobre el alfa: las IA suelen dejar píxeles sueltos casi
    invisibles (alfa 1-10) lejos de la figura, que agrandan el recorte. Subir el primer nivel
    los elimina. Sin ``levels`` el alfa queda intacto.
    '''

    _alpha_table : bytes | None

    def __init__(self, levels : tuple[int, int] | None = None) -> None:
        self._alpha_table = LookupTable.ramp(*levels) if levels is not None else None

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        if self._alpha_table is None:
            return KeyedImage(image.to_surface())
        return KeyedImage(RgbaImage(image.r, image.g, image.b, image.a.lookup(self._alpha_table)).to_surface())


class MaskKeyer(Keyer):
    '''Máscaras de Gemini: silueta blanca ``#FFFFFF`` sobre magenta ``#FF00FF``, acentos en cian ``#00FFFF``.

    Cada píxel es una mezcla de los tres colores, y los tres tienen R y B iguales a 255 salvo
    el cian (R = 0). Por eso:
    - El VERDE va de 0 (fondo) a 255 (silueta o acento): es directamente el alfa de la base.
      Conserva el antialiasing de los bordes y deja el humo semitransparente como tal, sin
      halo rosa (el color de la máscara es siempre blanco).
    - El ROJO baja de 255 a 0 solo donde hay cian: ``255 - R`` es el alfa del acento.

    ``levels`` y ``accent_levels`` recortan el ruido del JPEG (el fondo trae verde 0-11 y el
    blanco 245-255) con una rampa de niveles (ver ``LookupTable.ramp``). Para un PNG limpio
    (Inkscape) se puede usar ``(0, 255)``. El JPEG también baja el rojo de detalles finos
    magenta sobre blanco (hasta ~130): por eso el acento solo existe si hay al menos
    ``ACCENT_MIN_PIXELS`` píxeles de cian pleno; si no, no se genera ``_accent``.
    '''

    BACKGROUND : ClassVar[Color | None] = (255, 0, 255)
    LEVELS : ClassVar[tuple[int, int]] = (12, 243)          # sobre el verde
    ACCENT_LEVELS : ClassVar[tuple[int, int]] = (40, 112)   # sobre el rojo (invertido: menos rojo, más acento)
    ACCENT_MIN_PIXELS : ClassVar[int] = 16

    _alpha_table : bytes
    _accent_table : bytes

    def __init__(
            self,
            levels : tuple[int, int] | None = None,
            accent_levels : tuple[int, int] | None = None
        ) -> None:
        self._alpha_table = LookupTable.ramp(*(levels or self.LEVELS))
        self._accent_table = LookupTable.inverse_ramp(*(accent_levels or self.ACCENT_LEVELS))

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        alpha = image.g.lookup(self._alpha_table)
        accent = image.r.lookup(self._accent_table).minimum(alpha)
        has_accent = accent.values.count(255) >= self.ACCENT_MIN_PIXELS
        return KeyedImage(MaskKeyer._white(alpha), MaskKeyer._white(accent) if has_accent else None)

    @staticmethod
    def _white(alpha : Plane) -> Surface:
        white = Plane.filled(255, alpha.size)
        return RgbaImage(white, white, white, alpha).to_surface()


class LumaKeyer(Keyer):
    '''Efectos y UI en blanco sobre negro: el alfa sale de la luminancia y el color queda blanco.

    El alfa es el canal más claro de cada píxel, con una rampa de ``levels`` que recorta el ruido del JPEG
    del fondo negro (y, subiendo el nivel alto, vuelve casi opaco un gris). El juego tiñe el resultado
    al dibujarlo, como el resto de los PNG blancos de ``assets/vfx/``.
    '''

    BACKGROUND : ClassVar[Color | None] = (0, 0, 0)
    LEVELS : ClassVar[tuple[int, int]] = (12, 243)

    _alpha_table : bytes

    def __init__(self, levels : tuple[int, int] | None = None) -> None:
        self._alpha_table = LookupTable.ramp(*(levels or self.LEVELS))

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        alpha = image.r.maximum(image.g).maximum(image.b).lookup(self._alpha_table)
        return KeyedImage(MaskKeyer._white(alpha))


class ChromaKeyer(Keyer):
    '''Ilustraciones a color sobre un croma plano (verde ``#00FF00`` o magenta ``#FF00FF``).

    El croma tiene canales "altos" (255) y "bajos" (0). La distancia de un píxel al croma es
    ``d = min(altos) - max(bajos)``: ~255 en el fondo y <= 0 en la figura (que no usa ese color).
    1. Alfa: rampa invertida de ``d`` con ``levels``.
    2. Bordes (alfa parcial): se des-mezcla el croma, ``color = (píxel - (1 - a) * croma) / a``,
       para que el borde conserve el color de la figura y no quede ni verde ni oscuro.
    3. Despill: a los canales altos se les resta lo que sobra de ``d`` (en verde equivale al
       clásico ``G = min(G, max(R, B))``); quita el reflejo del croma en la figura.
    4. Los píxeles totalmente transparentes quedan negros (no arrastran croma al escalar).

    ``levels`` es el rango de ``d`` entre opaco y transparente: subir el primero si partes
    oscuras de la figura quedan semitransparentes.
    '''

    GREEN : ClassVar[Color] = (0, 255, 0)
    MAGENTA : ClassVar[Color] = (255, 0, 255)
    LEVELS : ClassVar[tuple[int, int]] = (48, 192)

    key_color : Color
    _high : tuple[int, ...]         # índices de los canales altos del croma
    _low : tuple[int, ...]
    _alpha_table : bytes

    def __init__(self, key_color : Color, levels : tuple[int, int] | None = None) -> None:
        self.key_color = key_color
        self._high = tuple(index for index, value in enumerate(key_color) if value >= 128)
        self._low = tuple(index for index, value in enumerate(key_color) if value < 128)
        if not self._high or not self._low:
            raise ValueError(f"[ChromaKeyer]: {key_color} no es un croma (necesita canales altos y bajos)")
        self._alpha_table = LookupTable.inverse_ramp(*(levels or self.LEVELS))

    @override
    def _background(self) -> Color | None:
        return self.key_color

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        alpha = self._distance(image).lookup(self._alpha_table)
        image = RgbaImage(image.r, image.g, image.b, alpha).remap_partial(self._unmix)
        image = self._despill(image)
        visible = alpha.lookup(LookupTable.step(1))
        r, g, b = (channel.multiply(visible) for channel in image.channels)
        return KeyedImage(RgbaImage(r, g, b, alpha).to_surface())

    def _distance(self, image : RgbaImage) -> Plane:
        channels = image.channels
        high = channels[self._high[0]]
        for index in self._high[1:]:
            high = high.minimum(channels[index])
        low = channels[self._low[0]]
        for index in self._low[1:]:
            low = low.maximum(channels[index])
        return high.subtract(low)

    def _unmix(self, r : int, g : int, b : int, a : int) -> tuple[int, int, int]:
        '''Color de la figura en un borde: quita la parte de croma de la mezcla.'''
        coverage = a / 255
        key_r, key_g, key_b = self.key_color
        return (
            ChromaKeyer._clamp((r - (1 - coverage) * key_r) / coverage),
            ChromaKeyer._clamp((g - (1 - coverage) * key_g) / coverage),
            ChromaKeyer._clamp((b - (1 - coverage) * key_b) / coverage),
        )

    def _despill(self, image : RgbaImage) -> RgbaImage:
        spill = self._distance(image)
        channels = list(image.channels)
        for index in self._high:
            channels[index] = channels[index].subtract(spill)
        return RgbaImage(*channels, image.a)

    @staticmethod
    def _clamp(value : float) -> int:
        return max(0, min(255, round(value)))


class BackdropKeyer(Keyer):
    '''Para ilustraciones sobre un fondo liso o con ruido leve (el fondo claro de una IA, sin croma).

    Muestrea el color del fondo en las cuatro esquinas (la mediana) y borra con un relleno por
    inundación desde el contorno todo lo conectado al borde que esté a menos de ``tolerance`` de ese
    color (distancia RGB). Lo que el contorno oscuro de la figura encierra queda, aunque sea del mismo
    color que el fondo (el gris dentro de una caja). El borde de 1 px se suaviza entre ``tolerance`` y
    ``soft_tolerance``, quitando la mezcla con el fondo (sin halo claro alrededor).
    '''

    DEFAULT_TOLERANCE : ClassVar[float] = 24.0
    SOFT_MULTIPLIER : ClassVar[float] = 2.5     # el suavizado llega hasta tolerance * esto
    SOFT_MIN_GAP : ClassVar[float] = 36.0       # ... y como mínimo hasta tolerance + esto
    EDGE_FADE : ClassVar[float] = 0.12          # alfa que pierde un píxel lejano al fondo por vecino borrado

    tolerance : float
    soft_tolerance : float

    def __init__(self, tolerance : float = DEFAULT_TOLERANCE, soft_tolerance : float | None = None) -> None:
        self.tolerance = float(tolerance)
        self.soft_tolerance = float(soft_tolerance) if soft_tolerance is not None else max(
            self.tolerance * self.SOFT_MULTIPLIER, self.tolerance + self.SOFT_MIN_GAP)

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        width, height = image.size
        if width == 0 or height == 0:
            return KeyedImage(image.to_surface())
        r, g, b, a = (bytearray(plane.values) for plane in (image.r, image.g, image.b, image.a))
        background = self._sample_corners(r, g, b, a, width, height)
        mask = self._flood(r, g, b, a, width, height, background)
        self._soften(r, g, b, a, mask, width, height, background)
        for index, is_background in enumerate(mask):
            if is_background or a[index] == 0:
                r[index] = g[index] = b[index] = a[index] = 0
        size = (width, height)
        return KeyedImage(RgbaImage(Plane(r, size), Plane(g, size), Plane(b, size), Plane(a, size)).to_surface())

    @staticmethod
    def _sample_corners(r : bytearray, g : bytearray, b : bytearray, a : bytearray, width : int, height : int) -> Color:
        '''El color del fondo: la mediana de las esquinas opacas (o de las cuatro, si no hay).'''
        corners = (0, width - 1, (height - 1) * width, height * width - 1)
        sample = [index for index in corners if a[index] > 0] or list(corners)
        return (BackdropKeyer._median([r[i] for i in sample]),
                BackdropKeyer._median([g[i] for i in sample]),
                BackdropKeyer._median([b[i] for i in sample]))

    @staticmethod
    def _median(values : list[int]) -> int:
        ordered = sorted(values)
        middle = len(ordered) // 2
        return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) // 2

    def _flood(
            self,
            r : bytearray,
            g : bytearray,
            b : bytearray,
            a : bytearray,
            width : int,
            height : int,
            background : Color
        ) -> bytearray:
        '''Máscara (1 = fondo) de lo parecido al fondo conectado con el contorno de la imagen.'''
        bg_r, bg_g, bg_b = background
        limit = self.tolerance * self.tolerance

        def like_background(index : int) -> bool:
            if a[index] == 0:
                return True
            dr, dg, db = r[index] - bg_r, g[index] - bg_g, b[index] - bg_b
            return dr * dr + dg * dg + db * db <= limit

        mask = bytearray(width * height)
        queue : deque[int] = deque()
        border = [index for x in range(width) for index in (x, (height - 1) * width + x)]
        border += [index for y in range(1, height - 1) for index in (y * width, y * width + width - 1)]
        for index in border:
            if not mask[index] and like_background(index):
                mask[index] = 1
                queue.append(index)
        while queue:
            index = queue.popleft()
            x, y = index % width, index // width
            for neighbor, inside in ((index - 1, x > 0), (index + 1, x + 1 < width),
                                     (index - width, y > 0), (index + width, y + 1 < height)):
                if inside and not mask[neighbor] and like_background(neighbor):
                    mask[neighbor] = 1
                    queue.append(neighbor)
        return mask

    def _soften(
            self,
            r : bytearray,
            g : bytearray,
            b : bytearray,
            a : bytearray,
            mask : bytearray,
            width : int,
            height : int,
            background : Color
        ) -> None:
        '''Suaviza los píxeles de la figura que tocan el fondo borrado: los parecidos al fondo pierden
        alfa y se les quita la mezcla con él; los demás solo se afinan un poco.'''
        bg_r, bg_g, bg_b = background
        span = max(1e-6, self.soft_tolerance - self.tolerance)
        for y in range(height):
            for x in range(width):
                index = y * width + x
                if mask[index] or a[index] == 0:
                    continue
                touching = (int(x > 0 and mask[index - 1] == 1) + int(x + 1 < width and mask[index + 1] == 1)
                            + int(y > 0 and mask[index - width] == 1) + int(y + 1 < height and mask[index + width] == 1))
                if touching == 0:
                    continue
                if touching == 4:
                    a[index] = 0
                    continue
                distance = math.sqrt((r[index] - bg_r) ** 2 + (g[index] - bg_g) ** 2 + (b[index] - bg_b) ** 2)
                if distance >= self.soft_tolerance:
                    a[index] = max(1, round(a[index] * (1.0 - self.EDGE_FADE * touching)))
                    continue
                factor = max(0.0, min(1.0, (distance - self.tolerance) / span))
                if factor <= 0.0:
                    a[index] = 0
                    continue
                a[index] = max(1, round(a[index] * factor))
                r[index] = ChromaKeyer._clamp((r[index] - (1.0 - factor) * bg_r) / factor)
                g[index] = ChromaKeyer._clamp((g[index] - (1.0 - factor) * bg_g) / factor)
                b[index] = ChromaKeyer._clamp((b[index] - (1.0 - factor) * bg_b) / factor)


class GlowSplitter:
    '''Separa el brillo azulado de una pieza en una capa aparte, para dibujarla con mezcla aditiva.

    Un píxel brilla si su azul supera al mayor de rojo y verde en más de ``threshold``; entre
    ``threshold`` y ``threshold + feather`` pasa a la capa de brillo gradualmente (sin cortes). Devuelve
    ``(base, brillo)`` del mismo tamaño que el original: la base sin el brillo y el brillo solo. Por
    convención la capa se guarda con el sufijo ``SUFFIX``.
    '''

    DEFAULT_THRESHOLD : ClassVar[int] = 24
    DEFAULT_FEATHER : ClassVar[int] = 24
    SUFFIX : ClassVar[str] = "_brillo"

    threshold : int
    feather : int

    def __init__(self, threshold : int = DEFAULT_THRESHOLD, feather : int = DEFAULT_FEATHER) -> None:
        self.threshold = int(threshold)
        self.feather = int(feather)

    def split(self, surface : Surface) -> tuple[Surface, Surface]:
        size = surface.get_size()
        raw = pygame.image.tobytes(surface, "RGBA")
        base = bytearray(len(raw))
        glow = bytearray(len(raw))
        for i in range(0, len(raw), 4):
            r, g, b, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
            if a == 0:
                continue
            excess = b - max(r, g)
            if excess <= self.threshold:
                base[i:i + 4] = raw[i:i + 4]
                continue
            weight = 1.0 if self.feather <= 0 else min(1.0, (excess - self.threshold) / self.feather)
            floor = min(r, g)                       # lo que el píxel tiene de gris: eso queda en la base
            glow_g, glow_b = max(0, g - floor), max(0, b - floor)
            glow_a = round(a * weight)
            if glow_a > 0:
                glow[i:i + 4] = bytes((0, glow_g, glow_b, glow_a))
            clean_a = a
            if floor < self.threshold:              # casi todo brillo: la base se desvanece
                clean_a = max(0, min(255, round(a * (1.0 - weight * (1.0 - floor / max(1, self.threshold))))))
            if clean_a > 0:
                base[i:i + 4] = bytes((r, max(0, min(255, round(g - weight * glow_g))),
                                       max(0, min(255, round(b - weight * glow_b))), clean_a))
        return pygame.image.frombytes(bytes(base), size, "RGBA"), pygame.image.frombytes(bytes(glow), size, "RGBA")
