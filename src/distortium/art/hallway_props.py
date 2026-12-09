import math
import random

import pygame
from pygame import Rect, Surface

from distortium.art.colors import Color, Colors


class HallwayProps:
    '''Objetos del pasillo de la facultad dibujados en código (los que no existen como asset gratuito).

    Mismo criterio que ``HallwayTiles``: se dibuja en "píxeles de arte" y se amplía con vecino
    más cercano. Cada método devuelve una ``Surface`` con transparencia lista para usar.
    '''

    ART_SCALE : int = 2

    # Carteles de las vitrinas: (color, x, y, ancho, alto) en píxeles de arte, por variante
    POSTERS : list[list[tuple[Color, int, int, int, int]]] = [
        # "Grupo Astronomía": naranjas, azules y una hoja blanca
        [((232, 128, 36), 5, 4, 10, 18), ((46, 108, 206), 16, 5, 9, 15), ((238, 234, 222), 31, 5, 9, 14), ((236, 148, 40), 42, 4, 9, 19)],
        # Cartelera de avisos: hojas blancas y de colores pálidos
        [((238, 234, 222), 5, 5, 8, 11), ((246, 222, 120), 14, 6, 8, 10), ((238, 234, 222), 31, 4, 9, 13), ((150, 196, 232), 41, 6, 9, 12), ((238, 234, 222), 5, 18, 8, 9), ((232, 150, 150), 43, 20, 7, 8)],
    ]

    @staticmethod
    def display_case(variant : int = 0) -> Surface:
        '''Vitrina de madera oscura, con vidrio, puertas corredizas y carteles de colores.'''
        w, h = 56, 36
        art = Surface((w, h), pygame.SRCALPHA)
        wood, wood_light, wood_dark = (104, 58, 36), (160, 100, 64), (52, 28, 18)
        art.fill(wood_dark, Rect(0, 0, w, h))
        art.fill(wood, Rect(1, 1, w - 2, h - 2))
        art.fill(wood_light, Rect(1, 1, w - 2, 1))
        art.fill(wood_light, Rect(1, 1, 1, h - 2))
        glass = Rect(3, 3, w - 6, h - 6)
        art.fill((26, 30, 40), glass)
        for color, x, y, pw, ph in HallwayProps.POSTERS[variant % len(HallwayProps.POSTERS)]:
            art.fill(color, Rect(x, y, pw, ph))
            art.fill(Colors.shade(color, 36), Rect(x, y, pw, 1))
            for line_y in range(y + 3, y + ph - 2, 3):          # renglones de texto
                art.fill(Colors.shade(color, -58), Rect(x + 1, line_y, pw - 2, 1))
        art.fill(wood, Rect(w // 2 - 1, 2, 2, h - 4))             # montante central
        art.fill(wood_dark, Rect(w // 2 - 1, 2, 1, h - 4))
        glare = Surface((w, h), pygame.SRCALPHA)                  # reflejo diagonal sobre el vidrio
        pygame.draw.polygon(glare, (255, 255, 255, 30), [(9, 3), (17, 3), (8, h - 4), (4, h - 4)])
        pygame.draw.polygon(glare, (255, 255, 255, 18), [(36, 3), (40, 3), (31, h - 4), (28, h - 4)])
        art.set_clip(glass)
        art.blit(glare, (0, 0))
        art.set_clip(None)
        return HallwayProps._upscale(art)

    @staticmethod
    def grille_door() -> Surface:
        '''Puerta con reja negra de metal sobre un vano oscuro.'''
        w, h = 26, 48
        art = Surface((w, h), pygame.SRCALPHA)
        art.fill((18, 18, 22), Rect(0, 0, w, h))                  # marco
        inner = Rect(2, 2, w - 4, h - 2)
        for y in range(inner.height):                              # vano: más oscuro abajo
            art.fill(Colors.mix((46, 36, 34), (14, 12, 14), y / inner.height), Rect(inner.left, inner.top + y, inner.width, 1))
        bar, bar_light = (36, 36, 42), (96, 96, 108)
        for x in range(inner.left + 1, inner.right - 1, 3):        # barrotes verticales
            art.fill(bar, Rect(x, inner.top, 2, inner.height))
            art.fill(bar_light, Rect(x, inner.top, 1, inner.height))
        for y in (inner.top + 10, inner.top + 28):                 # travesaños
            art.fill(bar, Rect(inner.left, y, inner.width, 2))
            art.fill(bar_light, Rect(inner.left, y, inner.width, 1))
        art.fill((214, 176, 64), Rect(w - 8, 26, 3, 3))            # candado
        art.fill((120, 96, 30), Rect(w - 8, 28, 3, 1))
        return HallwayProps._upscale(art)

    @staticmethod
    def galaxy_poster() -> Surface:
        '''Afiche enmarcado de una galaxia espiral (guiño al cielo de estrellas del final).'''
        w, h = 40, 56
        art = Surface((w, h), pygame.SRCALPHA)
        art.fill((34, 20, 14), Rect(0, 0, w, h))
        art.fill((78, 46, 34), Rect(1, 1, w - 2, h - 2))
        art.fill((124, 82, 58), Rect(1, 1, w - 2, 1))
        sky = Rect(3, 3, w - 6, h - 9)
        for y in range(sky.height):                                # cielo: degradado azul noche
            art.fill(Colors.mix((8, 10, 30), (30, 22, 62), y / sky.height), Rect(sky.left, sky.top + y, sky.width, 1))
        rng = random.Random(21)
        for _ in range(60):                                        # estrellas
            star = (rng.randrange(sky.left, sky.right), rng.randrange(sky.top, sky.bottom))
            art.set_at(star, rng.choice(((255, 255, 255), (196, 212, 255), (255, 232, 196), (140, 160, 224))))
        cx, cy, tilt = 22, 23, math.radians(-25)
        for arm in (0.0, math.pi):                                 # dos brazos espirales, inclinados
            for i in range(110):
                theta = arm + i * 0.07
                radius = 2 + i * 0.14
                x, y = radius * math.cos(theta), radius * math.sin(theta) * 0.5
                px = cx + x * math.cos(tilt) - y * math.sin(tilt) + rng.uniform(-0.9, 0.9)
                py = cy + x * math.sin(tilt) + y * math.cos(tilt) + rng.uniform(-0.9, 0.9)
                art.set_at((round(px), round(py)), Colors.mix((255, 226, 180), (96, 128, 226), i / 110))
        for radius, color in ((5, (104, 76, 96)), (4, (186, 128, 108)), (3, (236, 188, 138)), (2, (255, 236, 190)), (1, (255, 255, 244))):
            pygame.draw.circle(art, color, (cx, cy), radius)       # núcleo cálido
        art.fill((196, 196, 208), Rect(6, h - 5, 28, 1))           # pie de foto
        art.fill((150, 150, 164), Rect(6, h - 3, 20, 1))
        glare = Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(glare, (255, 255, 255, 14), [(5, 3), (14, 3), (5, 30)])
        art.set_clip(sky)
        art.blit(glare, (0, 0))
        art.set_clip(None)
        return HallwayProps._upscale(art)

    @staticmethod
    def exit_sign() -> Surface:
        '''Cartel verde de salida con la figura corriendo y una flecha.'''
        w, h = 24, 10
        art = Surface((w, h), pygame.SRCALPHA)
        art.fill((10, 54, 32), Rect(0, 0, w, h))
        art.fill((20, 140, 78), Rect(1, 1, w - 2, h - 2))
        white = (244, 250, 244)
        pygame.draw.circle(art, white, (6, 3), 1)                  # cabeza
        pygame.draw.line(art, white, (6, 4), (5, 6))               # tronco
        pygame.draw.line(art, white, (6, 5), (9, 4))               # brazo adelante
        pygame.draw.line(art, white, (5, 6), (8, 8))               # pierna adelante
        pygame.draw.line(art, white, (5, 6), (3, 8))               # pierna atrás
        pygame.draw.polygon(art, white, [(14, 5), (18, 5), (18, 3), (21, 5), (18, 7), (18, 5)])
        return HallwayProps._upscale(art)

    @staticmethod
    def fire_extinguisher() -> Surface:
        '''Extintor rojo con su cartel cuadrado en la pared.'''
        w, h = 12, 32
        art = Surface((w, h), pygame.SRCALPHA)
        art.fill((120, 16, 16), Rect(1, 0, 10, 10))                # cartel
        art.fill((206, 34, 34), Rect(2, 1, 8, 8))
        art.fill((250, 240, 230), Rect(5, 2, 2, 5))
        art.fill((250, 240, 230), Rect(4, 5, 4, 1))
        red, red_light, red_dark = (200, 30, 30), (240, 96, 90), (120, 14, 14)
        art.fill(red_dark, Rect(3, 14, 6, 17))                     # cilindro
        art.fill(red, Rect(4, 14, 4, 17))
        art.fill(red_light, Rect(4, 15, 1, 14))
        art.fill((30, 30, 34), Rect(4, 11, 4, 3))                  # válvula
        art.fill((30, 30, 34), Rect(8, 11, 3, 1))
        pygame.draw.line(art, (24, 24, 28), (10, 12), (10, 20))    # manguera
        art.fill((236, 230, 214), Rect(4, 21, 4, 4))               # etiqueta
        return HallwayProps._upscale(art)

    @staticmethod
    def fluorescent_tube() -> Surface:
        '''Tubo fluorescente de techo con su soporte.'''
        w, h = 48, 6
        art = Surface((w, h), pygame.SRCALPHA)
        art.fill((70, 74, 84), Rect(0, 0, w, 2))                   # soporte metálico
        art.fill((108, 112, 124), Rect(0, 0, w, 1))
        art.fill((226, 236, 250), Rect(1, 2, w - 2, 4))            # tubo
        art.fill((255, 255, 255), Rect(3, 3, w - 6, 2))            # núcleo brillante
        art.fill((150, 158, 176), Rect(0, 2, 1, 4))                # casquillos
        art.fill((150, 158, 176), Rect(w - 1, 2, 1, 4))
        return HallwayProps._upscale(art)

    @staticmethod
    def light_glow(width : int = 360, height : int = 300) -> Surface:
        '''Halo frío que cae desde un tubo fluorescente (degradado de elipses, tamaño final).

        Se pinta con el centro en el borde superior: la mitad de arriba queda recortada.
        '''
        small = Surface((width // 2, height // 2), pygame.SRCALPHA)
        steps = 18
        for i in range(steps):
            k = i / (steps - 1)                                     # 0 = elipse más grande, 1 = la más chica
            rx = small.get_width() * (1 - 0.88 * k)
            ry = small.get_height() * (1 - 0.88 * k)
            rect = Rect(0, 0, round(rx), round(ry * 2))
            rect.center = (small.get_width() // 2, 0)
            pygame.draw.ellipse(small, (190, 216, 255, 6 + round(4.4 * i)), rect)
        return pygame.transform.smoothscale(small, (width, height))

    @staticmethod
    def _upscale(surface : Surface) -> Surface:
        scale = HallwayProps.ART_SCALE
        return pygame.transform.scale(surface, (surface.get_width() * scale, surface.get_height() * scale))
