from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections import deque
from collections.abc import Callable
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
    '''Separa figuras sobre un fondo sólido o con ruido ligero mediante flood-fill desde los bordes.

    Muestrea el color de fondo en las cuatro esquinas, elimina por distancia euclidiana RGB las
    regiones conectadas al contorno exterior, suaviza 1 px del borde resultante y limpia el RGB de
    los píxeles transparentes sin alterar los interiores cerrados por contorno oscuro.
    '''

    DEFAULT_TOLERANCE : ClassVar[float] = 24.0
    DEFAULT_SOFT_MULTIPLIER : ClassVar[float] = 2.5

    tolerance : float
    soft_tolerance : float

    def __init__(
            self,
            tolerance : float = DEFAULT_TOLERANCE,
            soft_tolerance : float | None = None
        ) -> None:
        self.tolerance = float(tolerance)
        self.soft_tolerance = (
            float(soft_tolerance)
            if soft_tolerance is not None
            else max(self.tolerance * self.DEFAULT_SOFT_MULTIPLIER, self.tolerance + 36.0)
        )

    @override
    def _extract(self, image : RgbaImage) -> KeyedImage:
        width, height = image.size
        if width == 0 or height == 0:
            return KeyedImage(image.to_surface())
        r = bytearray(image.r.values)
        g = bytearray(image.g.values)
        b = bytearray(image.b.values)
        a = bytearray(image.a.values)
        bg_r, bg_g, bg_b = self._sample_corners(r, g, b, a, width, height)
        bg_mask = self._flood_background(r, g, b, a, width, height, (bg_r, bg_g, bg_b))
        self._soften_border(r, g, b, a, bg_mask, width, height, (bg_r, bg_g, bg_b))
        for idx, is_bg in enumerate(bg_mask):
            if is_bg or a[idx] == 0:
                r[idx] = 0
                g[idx] = 0
                b[idx] = 0
                a[idx] = 0
        size = (width, height)
        return KeyedImage(
            RgbaImage(Plane(r, size), Plane(g, size), Plane(b, size), Plane(a, size)).to_surface()
        )

    @staticmethod
    def _sample_corners(
            r : bytearray,
            g : bytearray,
            b : bytearray,
            a : bytearray,
            width : int,
            height : int
        ) -> Color:
        corners = (0, width - 1, (height - 1) * width, height * width - 1)
        opaque = [idx for idx in corners if a[idx] > 0]
        sample = opaque if opaque else list(corners)
        return (
            BackdropKeyer._median([r[idx] for idx in sample]),
            BackdropKeyer._median([g[idx] for idx in sample]),
            BackdropKeyer._median([b[idx] for idx in sample]),
        )

    @staticmethod
    def _median(values : list[int]) -> int:
        ordered = sorted(values)
        mid = len(ordered) // 2
        if len(ordered) % 2 == 1:
            return ordered[mid]
        return (ordered[mid - 1] + ordered[mid]) // 2

    def _flood_background(
            self,
            r : bytearray,
            g : bytearray,
            b : bytearray,
            a : bytearray,
            width : int,
            height : int,
            bg_color : Color
        ) -> bytearray:
        bg_r, bg_g, bg_b = bg_color
        tol_sq = self.tolerance * self.tolerance
        bg_mask = bytearray(width * height)
        queue : deque[int] = deque()

        def is_bg(idx : int) -> bool:
            if a[idx] == 0:
                return True
            dr = r[idx] - bg_r
            dg = g[idx] - bg_g
            db = b[idx] - bg_b
            return dr * dr + dg * dg + db * db <= tol_sq

        self._seed_border(width, height, bg_mask, queue, is_bg)
        self._expand_flood(width, height, bg_mask, queue, is_bg)
        return bg_mask

    @staticmethod
    def _seed_border(
            width : int,
            height : int,
            bg_mask : bytearray,
            queue : deque[int],
            is_bg : Callable[[int], bool],
        ) -> None:
        border = [idx for x in range(width) for idx in (x, (height - 1) * width + x)]
        border.extend(idx for y in range(1, height - 1) for idx in (y * width, y * width + width - 1))
        for idx in border:
            if not bg_mask[idx] and is_bg(idx):
                bg_mask[idx] = 1
                queue.append(idx)

    @staticmethod
    def _expand_flood(
            width : int,
            height : int,
            bg_mask : bytearray,
            queue : deque[int],
            is_bg : Callable[[int], bool],
        ) -> None:
        while queue:
            idx = queue.popleft()
            x, y = idx % width, idx // width
            neighbors = []
            if x > 0:
                neighbors.append(idx - 1)
            if x + 1 < width:
                neighbors.append(idx + 1)
            if y > 0:
                neighbors.append(idx - width)
            if y + 1 < height:
                neighbors.append(idx + width)
            for nxt in neighbors:
                if not bg_mask[nxt] and is_bg(nxt):
                    bg_mask[nxt] = 1
                    queue.append(nxt)

    def _soften_border(
            self,
            r : bytearray,
            g : bytearray,
            b : bytearray,
            a : bytearray,
            bg_mask : bytearray,
            width : int,
            height : int,
            bg_color : Color
        ) -> None:
        bg_r, bg_g, bg_b = bg_color
        span = max(1e-6, self.soft_tolerance - self.tolerance)
        for y in range(height):
            row = y * width
            for x in range(width):
                idx = row + x
                if bg_mask[idx] or a[idx] == 0:
                    continue
                neighbors = (
                    (1 if x > 0 and bg_mask[idx - 1] else 0)
                    + (1 if x + 1 < width and bg_mask[idx + 1] else 0)
                    + (1 if y > 0 and bg_mask[idx - width] else 0)
                    + (1 if y + 1 < height and bg_mask[idx + width] else 0)
                )
                if neighbors == 0:
                    continue
                if neighbors == 4:
                    a[idx] = 0
                    continue
                dist = math.sqrt((r[idx] - bg_r) ** 2 + (g[idx] - bg_g) ** 2 + (b[idx] - bg_b) ** 2)
                if dist < self.soft_tolerance:
                    factor = max(0.0, min(1.0, (dist - self.tolerance) / span))
                    if factor <= 0.0:
                        a[idx] = 0
                    else:
                        a[idx] = max(1, round(a[idx] * factor))
                        r[idx] = ChromaKeyer._clamp((r[idx] - (1.0 - factor) * bg_r) / factor)
                        g[idx] = ChromaKeyer._clamp((g[idx] - (1.0 - factor) * bg_g) / factor)
                        b[idx] = ChromaKeyer._clamp((b[idx] - (1.0 - factor) * bg_b) / factor)
                else:
                    a[idx] = max(1, round(a[idx] * (1.0 - 0.12 * neighbors)))


class GlowSplitter:
    '''Separa brillo azulado (``b - max(r, g) > threshold``) hacia una capa aditiva ``_brillo``.'''

    DEFAULT_THRESHOLD : ClassVar[int] = 24
    DEFAULT_FEATHER : ClassVar[int] = 24
    SUFFIX : ClassVar[str] = "_brillo"

    threshold : int
    feather : int

    def __init__(
            self,
            threshold : int = DEFAULT_THRESHOLD,
            feather : int = DEFAULT_FEATHER
        ) -> None:
        self.threshold = int(threshold)
        self.feather = int(feather)

    def split(self, surface : Surface) -> tuple[Surface, Surface]:
        size = surface.get_size()
        raw = pygame.image.tobytes(surface, "RGBA")
        base_buf = bytearray(len(raw))
        glow_buf = bytearray(len(raw))
        threshold = self.threshold
        feather = self.feather

        for i in range(0, len(raw), 4):
            a = raw[i + 3]
            if a == 0:
                continue
            r, g, b = raw[i], raw[i + 1], raw[i + 2]
            neutral = max(g, r)
            excess = b - neutral
            if excess <= threshold:
                base_buf[i] = r
                base_buf[i + 1] = g
                base_buf[i + 2] = b
                base_buf[i + 3] = a
                continue

            weight = 1.0 if feather <= 0 else min(1.0, (excess - threshold) / feather)
            base_level = min(g, r)
            glow_g = max(0, g - base_level)
            glow_b = max(0, b - base_level)
            glow_a = round(a * weight)
            if glow_a > 0:
                glow_buf[i] = 0
                glow_buf[i + 1] = glow_g
                glow_buf[i + 2] = glow_b
                glow_buf[i + 3] = glow_a

            clean_g = max(0, min(255, round(g - weight * glow_g)))
            clean_b = max(0, min(255, round(b - weight * glow_b)))
            if base_level < threshold:
                keep = 1.0 - weight * (1.0 - base_level / max(1, threshold))
                clean_a = max(0, min(255, round(a * keep)))
            else:
                clean_a = a
            if clean_a > 0:
                base_buf[i] = r
                base_buf[i + 1] = clean_g
                base_buf[i + 2] = clean_b
                base_buf[i + 3] = clean_a

        return (
            pygame.image.frombytes(bytes(base_buf), size, "RGBA"),
            pygame.image.frombytes(bytes(glow_buf), size, "RGBA"),
        )
