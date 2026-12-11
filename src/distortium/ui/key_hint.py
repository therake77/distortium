from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar, override

import pygame
from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.ui.ui_skin import MouseButton, UiSkin


class KeyLabels:
    '''El nombre corto de una tecla de pygame, para dibujarlo en una tecla (``KeyCap``).'''

    NAMES : dict[int, str] = {
        pygame.K_LEFT: "←", pygame.K_RIGHT: "→", pygame.K_UP: "↑", pygame.K_DOWN: "↓",
        pygame.K_SPACE: "Espacio", pygame.K_RETURN: "Enter", pygame.K_KP_ENTER: "Enter",
        pygame.K_ESCAPE: "Esc", pygame.K_LSHIFT: "Shift", pygame.K_RSHIFT: "Shift",
        pygame.K_TAB: "Tab", pygame.K_LCTRL: "Ctrl", pygame.K_RCTRL: "Ctrl",
    }

    @classmethod
    def of(cls, key : int) -> str:
        name = cls.NAMES.get(key)
        if name is not None:
            return name
        return pygame.key.name(key).upper() or "?"


class Cap(ABC):
    '''Algo que se aprieta, dibujado en una ayuda: una tecla o un botón del mouse (patrón Composite con
    ``KeyHint``: la ayuda mide y dibuja sus piezas sin saber cuál es cuál).'''

    @abstractmethod
    def width(self, skin : UiSkin, text : TextCache, size : int) -> int:
        '''Ancho en px a ese tamaño de texto.'''

    @abstractmethod
    def draw(self, renderer : Renderer, skin : UiSkin, text : TextCache, size : int, left : Vector2, alpha : int) -> None:
        '''Dibuja con el borde izquierdo en ``left.x``, centrado en ``left.y``.'''


@dataclass(frozen=True)
class KeyCap(Cap):
    '''Una tecla (UI-06) con su nombre escrito encima.'''

    label : str

    PADDING : ClassVar[int] = 9
    HEIGHT : ClassVar[float] = 1.45           # alto de la tecla, en múltiplos del tamaño del texto
    TEXT : ClassVar[Color] = Config.UI_TEXT

    @override
    def width(self, skin : UiSkin, text : TextCache, size : int) -> int:
        height = round(size * self.HEIGHT)
        return max(height, round(text.measure(self.label, size).x) + 2 * self.PADDING)

    @override
    def draw(self, renderer : Renderer, skin : UiSkin, text : TextCache, size : int, left : Vector2, alpha : int) -> None:
        width, height = self.width(skin, text, size), round(size * self.HEIGHT)
        box = Rect(round(left.x), round(left.y - height / 2), width, height)
        skin.key.draw(renderer, box, alpha=alpha)
        label_height = text.measure(self.label, size).y
        text.draw(renderer, self.label, Vector2(box.centerx, box.centery - label_height / 2 - 1), size,
                  (*self.TEXT, alpha), "center")


@dataclass(frozen=True)
class MouseCap(Cap):
    '''Un botón del mouse (UI-07): el ratón apagado con ese botón encendido en dorado.'''

    button : MouseButton

    BODY : ClassVar[Color] = Config.UI_TEXT_DIM
    ACCENT : ClassVar[Color] = Config.UI_HIGHLIGHT

    @override
    def width(self, skin : UiSkin, text : TextCache, size : int) -> int:
        body, _ = skin.mice[self.button]
        return round(body.get_width() * self._scale(body.get_height(), size))

    @override
    def draw(self, renderer : Renderer, skin : UiSkin, text : TextCache, size : int, left : Vector2, alpha : int) -> None:
        body, accent = skin.mice[self.button]
        scale = self._scale(body.get_height(), size)
        # draw escala alrededor del centro: se ubica la imagen sin escalar para que su centro caiga donde va
        center = Vector2(left.x + body.get_width() * scale / 2, left.y)
        corner = center - Vector2(body.get_size()) / 2
        renderer.draw(body, corner, scale=scale, tint=(*self.BODY, alpha))
        renderer.draw(accent, corner, scale=scale, tint=(*self.ACCENT, alpha))

    @staticmethod
    def _scale(height : int, size : int) -> float:
        return size * 1.45 / max(1, height)


@dataclass(frozen=True)
class KeyHint:
    '''Una ayuda: las teclas o botones que hacen algo y qué hacen. ``joiner`` va entre una tecla y la
    siguiente: "/" si son alternativas (Espacio / Z), "+" si van juntas (↑ + X).'''

    caps : tuple[Cap, ...]
    label : str
    joiner : str = "/"

    GAP : ClassVar[int] = 6                   # entre una tecla y la siguiente
    LABEL_GAP : ClassVar[int] = 10            # entre la última tecla y el texto

    @classmethod
    def of(cls, label : str, keys : Iterable[int] = (), mouse : Iterable[int] = ()) -> KeyHint:
        '''La ayuda de las teclas ``keys`` (de pygame) y los botones ``mouse`` (índices de ``Config.MOUSE_*``).'''
        buttons = {Config.MOUSE_LEFT: MouseButton.LEFT, Config.MOUSE_RIGHT: MouseButton.RIGHT,
                   Config.MOUSE_MIDDLE: MouseButton.MIDDLE}
        caps : list[Cap] = []
        for key in keys:
            cap = KeyCap(KeyLabels.of(key))
            if cap not in caps:             # Enter del teclado y del numérico se ven iguales
                caps.append(cap)
        caps += [MouseCap(buttons[button]) for button in mouse]
        return cls(tuple(caps), label)

    @classmethod
    def combo(cls, label : str, *keys : int) -> KeyHint:
        '''Teclas que se aprietan juntas (``↑ + X``): una de cada, en orden.'''
        return cls(tuple(KeyCap(KeyLabels.of(key)) for key in keys), label, "+")

    @classmethod
    def text(cls, label : str) -> KeyHint:
        '''Solo texto, sin teclas.'''
        return cls((), label)

    def width(self, skin : UiSkin, text : TextCache, size : int) -> int:
        caps = sum(cap.width(skin, text, size) for cap in self.caps)
        separators = (len(self.caps) - 1) * (2 * self.GAP + round(text.measure(self.joiner, size).x)) if self.caps else 0
        label = round(text.measure(self.label, size).x) + self._label_gap if self.label else 0
        return caps + separators + label

    def draw(self, renderer : Renderer, skin : UiSkin, text : TextCache, size : int, left : Vector2,
             color : Color = Config.UI_TEXT_DIM, alpha : int = 255) -> None:
        '''Dibuja la ayuda con su borde izquierdo en ``left.x``, centrada en ``left.y``.'''
        x = left.x
        height = text.measure(self.label or self.joiner, size).y
        for index, cap in enumerate(self.caps):
            if index > 0:
                x += self.GAP
                text.draw(renderer, self.joiner, Vector2(x, left.y - height / 2), size, (*color[:3], alpha))
                x += text.measure(self.joiner, size).x + self.GAP
            cap.draw(renderer, skin, text, size, Vector2(x, left.y), alpha)
            x += cap.width(skin, text, size)
        if self.label:
            text.draw(renderer, self.label, Vector2(x + self._label_gap, left.y - height / 2), size, (*color[:3], alpha))

    @property
    def _label_gap(self) -> int:
        return self.LABEL_GAP if self.caps else 0


class HintRow:
    '''Varias ayudas en una fila, centrada (las ayudas de controles al pie de los menús).'''

    SPACING : int = 34

    hints : tuple[KeyHint, ...]
    size : int

    def __init__(self, hints : Sequence[KeyHint], size : int = 18) -> None:
        self.hints = tuple(hints)
        self.size = size

    def width(self, skin : UiSkin, text : TextCache) -> int:
        return sum(hint.width(skin, text, self.size) for hint in self.hints) + self.SPACING * max(0, len(self.hints) - 1)

    def draw(self, renderer : Renderer, skin : UiSkin, text : TextCache, center : Vector2,
             color : Color = Config.UI_TEXT_DIM, alpha : int = 255) -> None:
        x = center.x - self.width(skin, text) / 2
        for hint in self.hints:
            hint.draw(renderer, skin, text, self.size, Vector2(x, center.y), color, alpha)
            x += hint.width(skin, text, self.size) + self.SPACING


class MenuHints:
    '''Las ayudas de siempre en los menús, armadas con las teclas de ``Config``.'''

    @staticmethod
    def choose() -> KeyHint:
        return KeyHint.of("elegir", (pygame.K_UP, pygame.K_DOWN))

    @staticmethod
    def accept() -> KeyHint:
        return KeyHint.of("aceptar", Config.KEYS_CONFIRM[:1])

    @staticmethod
    def back(label : str = "volver") -> KeyHint:
        return KeyHint.of(label, Config.KEYS_BACK)
