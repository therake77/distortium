from __future__ import annotations

from dataclasses import dataclass

from distortium.render.renderer import Color
from distortium.shared.config import Config
from distortium.ui.key_hint import KeyHint


@dataclass(frozen=True)
class SignLine:
    '''Una línea de un cartel: una ayuda (teclas y texto, o solo texto) y su color.'''

    hint : KeyHint
    color : Color = Config.UI_TEXT


@dataclass(frozen=True)
class TutorialSign:
    '''Un cartel del tutorial: flota en el mundo, centrado en ``x``, con el borde de abajo en ``bottom`` (px del
    mundo). ``title`` va arriba en dorado y las ``lines`` debajo, en orden.'''

    x : float
    bottom : float
    title : str
    lines : tuple[SignLine, ...]
