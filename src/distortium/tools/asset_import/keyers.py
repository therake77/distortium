from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, override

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
