import pygame
from pygame import Rect, Surface

from distortium.art.colors import Color


class SpriteCutter:
    '''Recorta sprites sueltos de una hoja irregular (``AssetManager.load_sheet`` solo sirve para rejillas).'''

    @staticmethod
    def cut(sheet : Surface, rect : Rect, scale : int = 1, key : Color | None = None) -> Surface:
        '''Copia ``rect`` de ``sheet`` y lo amplía ``scale`` veces con vecino más cercano.

        ``key``: color de fondo opaco que se vuelve transparente (algunas hojas dibujan sus
        objetos sobre un muro liso en vez de sobre transparencia).
        La hoja original no se modifica: puede estar en la caché del ``AssetManager``.
        '''
        sprite = sheet.subsurface(rect).copy()
        if key is not None:
            for y in range(sprite.get_height()):
                for x in range(sprite.get_width()):
                    if tuple(sprite.get_at((x, y)))[:3] == key:
                        sprite.set_at((x, y), (0, 0, 0, 0))
        if scale != 1:
            sprite = pygame.transform.scale(sprite, (rect.width * scale, rect.height * scale))
        return sprite
