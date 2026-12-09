import pygame
from pygame import Rect, Surface

from distortium.art.colors import Color
from distortium.shared.graphics import Graphic


class ProfessorPainter:
    '''Dibuja en código al profesor (sprite PROVISIONAL): bata blanca, pelo cano y anteojos.

    Sirve para probar el juego sin depender de ningún asset externo. Cuando haya arte real basta
    con armar el mismo ``dict[str, Graphic]`` (``idle``, ``run``, ``jump``, ``fall``) desde una hoja.

    Los cuadros miran a la derecha y su borde inferior coincide con los pies.
    '''

    ART_SCALE : int = 2
    CANVAS : tuple[int, int] = (24, 30)     # px de arte; con la ampliación x2 queda de 48 x 60

    SKIN : Color = (238, 198, 162)
    SKIN_SHADE : Color = (206, 160, 128)
    HAIR : Color = (214, 214, 222)
    HAIR_SHADE : Color = (150, 150, 166)
    COAT : Color = (240, 240, 248)
    COAT_SHADE : Color = (184, 186, 204)
    SHIRT : Color = (70, 86, 140)
    TROUSERS : Color = (54, 58, 88)
    SHOES : Color = (70, 44, 34)
    FRAME : Color = (46, 42, 58)
    LENS : Color = (176, 216, 236)
    OUTLINE : Color = (32, 26, 42)

    @staticmethod
    def graphics() -> dict[str, Graphic]:
        '''Un ``Graphic`` por estado del jugador.'''
        paint = ProfessorPainter._frame
        return {
            "idle": Graphic.from_frames([paint(), paint(bob=1)], 2.0),
            "run": Graphic.from_frames([
                paint(legs=((-2, 0), (2, 1)), arm="back", hem=-1),
                paint(legs=((0, 0), (0, 0)), arm="down"),
                paint(legs=((2, 1), (-2, 0)), arm="front", hem=1),
                paint(legs=((0, 0), (0, 0)), arm="down"),
            ], 9.0),
            "jump": Graphic.from_frames([paint(legs=((-1, 2), (2, 2)), arm="up", hem=-1)]),
            "fall": Graphic.from_frames([paint(legs=((-2, 0), (2, 0)), arm="front", hem=1)]),
        }

    @staticmethod
    def _frame(
            bob : int = 0,
            legs : tuple[tuple[int, int], tuple[int, int]] = ((0, 0), (0, 0)),
            arm : str = "down",
            hem : int = 0
        ) -> Surface:
        '''Un cuadro. ``legs`` son (desplazamiento en x, altura levantada) de la pierna de atrás y de la de adelante.'''
        p = ProfessorPainter
        art = Surface(p.CANVAS, pygame.SRCALPHA)

        # Piernas y zapatos (el borde inferior de los zapatos es el piso)
        for x, (dx, lift) in ((8, legs[0]), (12, legs[1])):
            art.fill(p.TROUSERS, Rect(x + dx, 25 - lift, 3, 2))
            art.fill(p.SHOES, Rect(x + dx, 27 - lift, 4, 2))

        # Bata: torso, falda que se ensancha y sombra del lado de adelante
        art.fill(p.COAT, Rect(7, 13 + bob, 10, 8 - bob))
        art.fill(p.COAT, Rect(6 + hem, 21, 12, 4))
        art.fill(p.COAT_SHADE, Rect(15, 13 + bob, 2, 8 - bob))
        art.fill(p.COAT_SHADE, Rect(16 + hem, 21, 2, 4))
        art.fill(p.COAT_SHADE, Rect(6 + hem, 24, 12, 1))
        art.fill(p.SHIRT, Rect(11, 13 + bob, 3, 4))                   # camisa y corbata
        art.fill(p.FRAME, Rect(12, 14 + bob, 1, 3))
        art.fill(p.COAT_SHADE, Rect(12, 17, 1, 1))                    # botones
        art.fill(p.COAT_SHADE, Rect(12, 20, 1, 1))

        # Brazo de adelante (cambia según la pose)
        arm_rect, hand = {
            "down": (Rect(9, 14 + bob, 4, 7), (10, 21)),
            "front": (Rect(13, 14 + bob, 4, 5), (15, 19)),
            "back": (Rect(7, 14 + bob, 3, 7), (7, 21)),
            "up": (Rect(13, 9, 3, 6), (13, 7)),
        }[arm]
        art.fill(p.COAT, arm_rect)
        art.fill(p.COAT_SHADE, Rect(arm_rect.left, arm_rect.bottom - 1, arm_rect.width, 1))
        art.fill(p.SKIN, Rect(hand[0], hand[1], 3, 2))

        # Cabeza: pelo cano, cara y anteojos
        art.fill(p.SKIN, Rect(10, 12 + bob, 4, 1))                    # cuello
        art.fill(p.SKIN, Rect(8, 4 + bob, 8, 8))
        art.set_at((16, 8 + bob), p.SKIN_SHADE)                       # nariz
        art.fill(p.SKIN_SHADE, Rect(8, 11 + bob, 8, 1))
        art.fill(p.HAIR, Rect(8, 3 + bob, 8, 3))
        art.fill(p.HAIR, Rect(7, 4 + bob, 2, 7))
        art.fill(p.HAIR_SHADE, Rect(7, 10 + bob, 2, 1))
        art.fill(p.FRAME, Rect(11, 7 + bob, 5, 1))                    # anteojos
        art.fill(p.LENS, Rect(12, 8 + bob, 3, 2))
        art.fill(p.FRAME, Rect(11, 8 + bob, 1, 1))

        # Contorno oscuro de 1 px de arte para que se lea sobre la pared roja
        outline = pygame.mask.from_surface(art).to_surface(setcolor=p.OUTLINE + (255,), unsetcolor=(0, 0, 0, 0))
        result = Surface(art.get_size(), pygame.SRCALPHA)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            result.blit(outline, (dx, dy))
        result.blit(art, (0, 0))
        scale = p.ART_SCALE
        return pygame.transform.scale(result, (result.get_width() * scale, result.get_height() * scale))
