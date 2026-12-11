import math

import pygame
from pygame import Surface, Vector2

from distortium.render.renderer import Color
from distortium.world.background.image_layer import ImageLayer


class StripLayer(ImageLayer):
    '''Suelo dibujado como una tira de imagen que se repite a lo ancho, en lugar de tiles.

    Solo se ve: no colisiona. La colisión sigue saliendo de la ``TileLayer`` del mismo suelo, con
    sus tiles marcados como invisibles (``Material.visible``). La tira está anclada al mundo
    (parallax 1), así que el jugador camina sobre ella.

    ``top`` es la y del mundo donde debe quedar el borde superior visible de la tira (normalmente el
    borde superior de los tiles sólidos). El margen transparente de la imagen se compensa solo.

    ``bottom`` es la y del mundo hasta donde debe llegar la tira (el pie de lo que la cámara puede mostrar,
    ver ``Camera.reach_below``). Si la imagen no alcanza, se apila hacia abajo, a su tamaño, una sola vez al
    construir la capa: así el zoom no estira las baldosas ni deja ver dónde termina el suelo.
    '''

    collidable : bool = False

    def __init__(self, image : Surface, top : float, tint : Color | None = None, bottom : float | None = None) -> None:
        margin = image.get_bounding_rect().top
        if bottom is not None:
            image = StripLayer._stacked(image, math.ceil(bottom - top) + margin)
        super().__init__(
            image,
            parallax=Vector2(1, 1),
            offset=Vector2(0, top - margin),
            repeat_x=True,
            repeat_y=False,
            tint=tint
        )

    @staticmethod
    def _stacked(image : Surface, height : int) -> Surface:
        '''``image`` repetida hacia abajo hasta cubrir ``height`` px (si ya los cubre, la devuelve igual).'''
        if image.get_height() >= height:
            return image
        stacked = Surface((image.get_width(), height), pygame.SRCALPHA)
        for y in range(0, height, image.get_height()):
            stacked.blit(image, (0, y))
        return stacked
