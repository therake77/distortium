from __future__ import annotations

from enum import StrEnum
from weakref import WeakKeyDictionary

import pygame
from pygame import Rect, Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.nine_slice import NineSlice


class Icon(StrEnum):
    '''Los iconos del HUD y de las ayudas (máscaras blancas en ``assets/ui/iconos/``: se tiñen al dibujar).'''
    LIFE = "vida"
    LIFE_LOST = "vida_rota"
    DASH = "dash"
    WAVE = "onda"
    CHORD = "acorde"
    NOTE = "nota"


class MouseButton(StrEnum):
    '''Un botón del mouse para las ayudas: ``raton_<botón>.png`` y su acento ``raton_<botón>_accent.png``.'''
    LEFT = "izq"
    RIGHT = "der"
    MIDDLE = "med"


class UiSkin:
    '''El arte de la interfaz, cargado una vez de ``assets/ui/`` (patrón Facade): marcos, ornamentos, iconos,
    teclas y mouse. Las pantallas y el HUD piden las piezas por nombre y dibujan con sus ayudas
    (``panel``, ``divider``, ``pointer``); no saben de rutas ni de bordes.

    Las piezas salen del catálogo de ``temp/contexto_gemini.md`` (sección 7.4), importadas y escaladas con
    ``temp/arte_scripts/scale_ui.py``; las geométricas, de ``temp/arte_scripts/bake_ui.py``. Si cambia el
    grosor del marco o de la tecla, se ajusta ``FRAME_BORDER`` / ``FRAME_OUTSET`` / ``KEY_BORDER``.

    ``shared`` da una sola por ``AssetManager``: los marcos armados (``NineSlice``) se reutilizan entre
    pantallas.
    '''

    DIR : str = "ui/"
    FRAME_BORDER : int = 16         # px del borde de ``marco.png`` (UI-03, 160x162): la cuerda y las U de las esquinas
    KEY_BORDER : int = 8            # px del borde de ``tecla.png`` (UI-06, 40x40)
    FRAME_OUTSET : int = 8          # px del borde de la imagen al centro de la cuerda: la cuerda cae sobre el borde del panel

    _shared : WeakKeyDictionary[AssetManager, UiSkin] = WeakKeyDictionary()

    frame : NineSlice
    key : NineSlice
    logo : Surface
    separator : Surface
    focus : Surface
    bar_cap : Surface
    pommel : Surface
    staff : Surface
    dot : Surface
    hurt_vignette : Surface
    hud_backdrop : Surface
    text_shade : Surface           # la sombra bajo el texto de las viñetas, una columna que se estira
    icons : dict[Icon, Surface]
    mice : dict[MouseButton, tuple[Surface, Surface]]
    _scaled : dict[tuple[int, int, int], Surface]

    def __init__(self, assets : AssetManager) -> None:
        def load(name : str) -> Surface:
            return assets.load_image(self.DIR + name)

        self.frame = NineSlice(load("marco.png"), self.FRAME_BORDER, tile=True)     # la trenza se repite, no se estira
        self.key = NineSlice(load("tecla.png"), self.KEY_BORDER)
        self.logo = load("logo.png")
        self.separator = load("separador.png")
        self.focus = load("foco.png")
        self.bar_cap = load("remate.png")
        self.pommel = load("pomo.png")
        self.staff = load("pentagrama.png")
        self.dot = load("punto.png")
        self.hurt_vignette = load("vineta_dano.png")
        self.hud_backdrop = load("hud_fondo.png")
        self.text_shade = load("sombra_texto.png")
        self.icons = {icon: load(f"iconos/{icon}.png") for icon in Icon}
        self.mice = {}
        for button in MouseButton:
            self.mice[button] = (load(f"raton_{button}.png"), load(f"raton_{button}_accent.png"))
        self._scaled = {}

    @classmethod
    def shared(cls, assets : AssetManager) -> UiSkin:
        skin = cls._shared.get(assets)
        if skin is None:
            skin = cls(assets)
            cls._shared[assets] = skin
        return skin

    # ------------------------------------------------------------------ ayudas de dibujo

    def panel(self, renderer : Renderer, rect : Rect, fill : Color = Config.UI_CARD, alpha : int = 255) -> None:
        '''Un panel: el fondo translúcido en ``rect`` y el marco alrededor (sus esquinas sobresalen).
        ``alpha`` (0 a 255) lo desvanece entero, fondo y marco.'''
        fill = (*fill[:3], (fill[3] if len(fill) > 3 else 255) * alpha // 255)
        renderer.fill_rect(rect, fill)
        self.frame.draw(renderer, rect.inflate(2 * self.FRAME_OUTSET, 2 * self.FRAME_OUTSET), alpha=alpha)

    def divider(self, renderer : Renderer, center : Vector2, width : int, alpha : int = 255) -> None:
        '''El separador (UI-04) centrado en ``center``, estirado a ``width`` px.'''
        image = self.scaled(self.separator, width)
        renderer.draw(image, Vector2(round(center.x - width / 2), round(center.y - image.get_height() / 2)), alpha=alpha)

    def pointer(self, renderer : Renderer, tip : Vector2, alpha : int = 255) -> None:
        '''El diapasón que señala (UI-04): las púas terminan en ``tip`` (a la izquierda de lo señalado).'''
        image = self.focus
        renderer.draw(image, Vector2(round(tip.x - image.get_width()), round(tip.y - image.get_height() / 2)), alpha=alpha)

    def scaled(self, image : Surface, width : int) -> Surface:
        '''``image`` estirada a ``width`` px de ancho (mismo alto), guardada para no rehacerla cada frame.'''
        width = max(1, width)
        if width == image.get_width():
            return image
        key = (id(image), width, image.get_height())
        scaled = self._scaled.get(key)
        if scaled is None:
            scaled = pygame.transform.smoothscale(image, (width, image.get_height()))
            self._scaled[key] = scaled
        return scaled
