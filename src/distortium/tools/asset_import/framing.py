from __future__ import annotations

from dataclasses import dataclass

import pygame
from pygame import Rect, Surface

from distortium.shared.config import Config
from distortium.tools.asset_import.planes import RgbaImage


@dataclass(frozen=True)
class Padding:
    '''Margen transparente por lado, en píxeles.'''
    left : int = 0
    top : int = 0
    right : int = 0
    bottom : int = 0


class ContentCropper:
    '''Recorta una imagen a su contenido (alfa > 0) y decide su margen transparente.

    ``crop_x`` / ``crop_y``: si se recorta en ese eje. Las tiras de fondo repetibles se dejan
    con ``crop_x=False``: el borde izquierdo y el derecho tienen que seguir coincidiendo.

    El margen (``margin``, por defecto ``Config.ASSET_MARGIN``) se agrega después de escalar
    (así mide exactamente eso en el asset final), solo en los lados recortados y donde el
    contenido NO tocaba el borde del original: ahí la forma está cortada por el cuadro y sigue
    más allá (el borde inferior plano de una tira), y un margen la separaría de lo que continúa.
    '''

    crop_x : bool
    crop_y : bool
    margin : int

    def __init__(self, crop_x : bool = True, crop_y : bool = True, margin : int = Config.ASSET_MARGIN) -> None:
        self.crop_x = crop_x
        self.crop_y = crop_y
        self.margin = margin

    def content_rect(self, image : Surface) -> Rect:
        '''Rectángulo a conservar (vacío si la imagen es toda transparente).'''
        frame = image.get_rect()
        content = image.get_bounding_rect(min_alpha=1)
        if content.width == 0 or content.height == 0:
            return Rect(0, 0, 0, 0)
        if not self.crop_x:
            content.x, content.width = frame.x, frame.width
        if not self.crop_y:
            content.y, content.height = frame.y, frame.height
        return content

    def padding(self, frame : Rect, content : Rect) -> Padding:
        '''Margen que le corresponde a ``content`` recortado de una imagen de tamaño ``frame``.'''
        margin = self.margin
        return Padding(
            left=margin if self.crop_x and content.left > frame.left else 0,
            top=margin if self.crop_y and content.top > frame.top else 0,
            right=margin if self.crop_x and content.right < frame.right else 0,
            bottom=margin if self.crop_y and content.bottom < frame.bottom else 0,
        )

    @staticmethod
    def crop(image : Surface, content : Rect) -> Surface:
        return image.subsurface(content).copy()

    @staticmethod
    def pad(image : Surface, padding : Padding) -> Surface:
        width, height = image.get_size()
        padded = Surface(
            (width + padding.left + padding.right, height + padding.top + padding.bottom),
            pygame.SRCALPHA, 32
        )
        padded.fill((0, 0, 0, 0))
        padded.blit(image, (padding.left, padding.top), special_flags=pygame.BLEND_RGBA_ADD)
        return padded


class Resizer:
    '''Escala el contenido a un ancho o a un alto dado, manteniendo la proporción.

    Usa ``smoothscale`` sobre color premultiplicado: el color de los píxeles transparentes no
    se mete en los bordes al promediar (en una ilustración, un halo oscuro o del croma).
    '''

    width : int | None
    height : int | None

    def __init__(self, width : int | None = None, height : int | None = None) -> None:
        if (width is None) == (height is None):
            raise ValueError("[Resizer]: indicar el ancho o el alto (uno solo)")
        if (width or height or 0) <= 0:
            raise ValueError("[Resizer]: el tamaño tiene que ser positivo")
        self.width = width
        self.height = height

    def target_size(self, size : tuple[int, int]) -> tuple[int, int]:
        width, height = size
        if self.width is not None:
            return self.width, max(1, round(height * self.width / width))
        assert self.height is not None
        return max(1, round(width * self.height / height)), self.height

    @staticmethod
    def resize(image : Surface, size : tuple[int, int]) -> Surface:
        if image.get_size() == size:
            return image
        scaled = pygame.transform.smoothscale(image.premul_alpha(), size)
        return RgbaImage.from_premultiplied(scaled)
