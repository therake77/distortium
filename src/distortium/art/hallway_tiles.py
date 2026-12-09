import random
from collections.abc import Callable

import pygame
from pygame import Rect, Surface

from distortium.art.brick_painter import BrickPainter, BrickPalette
from distortium.art.colors import Color, Colors


class HallwayTiles:
    '''Texturas del pasillo de la facultad generadas en código: pared, piso, concreto y tablones.

    Todo se dibuja en "píxeles de arte" y se amplía ``ART_SCALE`` veces con vecino más cercano,
    para que combine con los sprites de 16x16 descargados (que también se amplían x2).

    Los tiles salen como celdas para ``Material.load_material``: por cada variante, un bloque de
    4x4 celdas donde la celda (fila, columna) es la pieza de la máscara ``fila * 4 + columna``.
    '''

    ART_SCALE : int = 2
    TILE_ART : int = 16         # lado de un tile en píxeles de arte (16 * 2 = 32 px finales)
    WALL_PERIOD : int = 240     # ancho (px de arte) tras el cual la pared se repite: 10 ladrillos de 24

    # Bits de la máscara de vecinos (ver AutoTilingHelper.get_neighbour_mask)
    UP : int = 1
    RIGHT : int = 2
    DOWN : int = 4
    LEFT : int = 8

    # Piso 1: blanco, ceniza y acento rojo
    WALL_PALETTE : BrickPalette = BrickPalette(
        brick=(178, 84, 72), light=(206, 120, 100), shadow=(128, 56, 50), mortar=(214, 190, 160), variation=9
    )
    FLOOR_PALETTE : BrickPalette = BrickPalette(
        brick=(146, 68, 46), light=(184, 104, 72), shadow=(98, 42, 30), mortar=(62, 30, 24), variation=8
    )
    CREAM : Color = (232, 224, 204)
    CONCRETE : Color = (142, 144, 152)
    WOOD : Color = (122, 76, 46)
    BASEBOARD : Color = (88, 48, 40)

    # ------------------------------------------------------------------ pared de fondo

    @staticmethod
    def wall(height : int, floor_y : int, ceiling_h : int) -> Surface:
        '''Pared repetible en horizontal: ladrillo terracota, franja crema en el tercio superior y zócalo oscuro.

        ``height`` es el alto de la imagen, ``floor_y`` la altura del piso y ``ceiling_h`` el grosor
        del techo, todo en píxeles finales.
        '''
        scale = HallwayTiles.ART_SCALE
        w, h = HallwayTiles.WALL_PERIOD, height // scale
        floor, ceiling = floor_y // scale, ceiling_h // scale
        art = Surface((w, h))
        BrickPainter.paint(art, art.get_rect(), 24, 8, 1, HallwayTiles.WALL_PALETTE, seed=7)

        # Techo de concreto y sombra suave debajo de él
        art.fill(HallwayTiles.CONCRETE, Rect(0, 0, w, ceiling))
        HallwayTiles._fade(art, Rect(0, ceiling, w, 12), 120)

        # Franja crema en el tercio superior de la pared, con un hilo de sombra debajo
        cream = HallwayTiles.CREAM
        band_h = 18
        top = ceiling + (floor - ceiling) // 3 - band_h // 2
        art.fill(cream, Rect(0, top, w, band_h))
        art.fill(Colors.shade(cream, -34), Rect(0, top, w, 1))
        art.fill(Colors.shade(cream, 14), Rect(0, top + 1, w, 1))
        art.fill(Colors.shade(cream, -52), Rect(0, top + band_h - 1, w, 1))
        HallwayTiles._fade(art, Rect(0, top + band_h, w, 4), 90)

        # Zócalo marrón oscuro, con brillo en el filo superior
        base_h = 14
        base = HallwayTiles.BASEBOARD
        art.fill(base, Rect(0, floor - base_h, w, base_h))
        art.fill(Colors.shade(base, 52), Rect(0, floor - base_h, w, 1))
        art.fill(Colors.shade(base, 24), Rect(0, floor - base_h + 1, w, 1))
        art.fill(Colors.shade(base, -30), Rect(0, floor - 1, w, 1))
        rng = random.Random(11)
        for _ in range(w // 6):                         # destellos verticales del barniz
            x = rng.randrange(w)
            art.fill(Colors.shade(base, 18), Rect(x, floor - base_h + 2, 1, rng.randint(2, 6)))

        return HallwayTiles._upscale(art).convert()

    # ------------------------------------------------------------------ tiles (celdas de Material.load_material)

    @staticmethod
    def floor_cells() -> list[list[Surface]]:
        '''Ladrillo largo marrón rojizo y brillante (tres variantes de tono).'''
        return HallwayTiles._cells(HallwayTiles._floor_tile, variants=3)

    @staticmethod
    def concrete_cells() -> list[list[Surface]]:
        '''Concreto gris para vigas, pilares y bloques (dos variantes).'''
        return HallwayTiles._cells(HallwayTiles._concrete_tile, variants=2)

    @staticmethod
    def plank_cells() -> list[list[Surface]]:
        '''Tablón de madera con ménsulas para plataformas one-way. Solo define las máscaras 0, 2, 8, 10 y 15.'''
        return HallwayTiles._cells(HallwayTiles._plank_tile, variants=1)

    @staticmethod
    def _cells(draw : Callable[[int, int], Surface], variants : int) -> list[list[Surface]]:
        '''Rejilla que espera ``Material.load_material``: ``draw(máscara, variante)`` por cada celda.'''
        return [
            [draw(row % 4 * 4 + col, row // 4) for col in range(4)]
            for row in range(4 * variants)
        ]

    @staticmethod
    def _floor_tile(mask : int, variant : int) -> Surface:
        t = HallwayTiles.TILE_ART
        palette = HallwayTiles.FLOOR_PALETTE
        tile = Surface((t, t), pygame.SRCALPHA)
        BrickPainter.paint(tile, tile.get_rect(), t, 8, 1, palette, seed=variant)
        if not mask & HallwayTiles.UP:              # sin vecino arriba: superficie pulida
            tile.fill(Colors.shade(palette.light, 16), Rect(0, 0, t, 2))
            tile.fill((236, 176, 146), Rect(0, 0, t, 1))
        if not mask & HallwayTiles.LEFT:
            tile.fill(palette.light, Rect(0, 0, 1, t))
        if not mask & HallwayTiles.RIGHT:
            tile.fill(palette.shadow, Rect(t - 1, 0, 1, t))
        if not mask & HallwayTiles.DOWN:
            tile.fill(palette.shadow, Rect(0, t - 1, t, 1))
        return HallwayTiles._upscale(tile)

    @staticmethod
    def _concrete_tile(mask : int, variant : int) -> Surface:
        t = HallwayTiles.TILE_ART
        base = HallwayTiles.CONCRETE
        tile = Surface((t, t), pygame.SRCALPHA)
        tile.fill(base)
        rng = random.Random(100 + variant)
        for _ in range(28):                         # moteado del concreto
            tile.set_at((rng.randrange(t), rng.randrange(t)), Colors.shade(base, rng.choice((-9, -6, 6, 9))))
        tile.fill(Colors.shade(base, -9), Rect(0, t - 1, t, 1))     # juntas de encofrado, muy tenues
        tile.fill(Colors.shade(base, -9), Rect(t - 1, 0, 1, t))
        if not mask & HallwayTiles.UP:
            tile.fill(Colors.shade(base, 34), Rect(0, 0, t, 2))
        if not mask & HallwayTiles.LEFT:
            tile.fill(Colors.shade(base, 22), Rect(0, 0, 2, t))
        if not mask & HallwayTiles.RIGHT:
            tile.fill(Colors.shade(base, -36), Rect(t - 2, 0, 2, t))
        if not mask & HallwayTiles.DOWN:
            tile.fill(Colors.shade(base, -46), Rect(0, t - 3, t, 3))
        return HallwayTiles._upscale(tile)

    @staticmethod
    def _plank_tile(mask : int, variant : int) -> Surface:
        t = HallwayTiles.TILE_ART
        tile = Surface((t, t), pygame.SRCALPHA)
        if mask not in (0, 2, 8, 10, 15):
            return HallwayTiles._upscale(tile)      # celda vacía: Material usa la máscara 15 en su lugar
        wood = HallwayTiles.WOOD
        outline = (38, 22, 16)
        left_end = not mask & HallwayTiles.LEFT
        right_end = not mask & HallwayTiles.RIGHT
        tile.fill(outline, Rect(0, 0, t, 5))
        tile.fill(Colors.shade(wood, 44), Rect(0, 1, t, 1))          # filo superior iluminado
        tile.fill(wood, Rect(0, 2, t, 2))
        tile.fill(Colors.shade(wood, -34), Rect(0, 4, t, 1))
        rng = random.Random(5 + mask)
        for _ in range(3):                                           # vetas
            x = rng.randrange(1, t - 5)
            tile.fill(Colors.shade(wood, -28), Rect(x, 2 + rng.randrange(2), rng.randint(3, 5), 1))
        # Los extremos del tablón se cierran con el contorno oscuro
        if left_end:
            tile.fill(outline, Rect(0, 0, 1, 5))
        if right_end:
            tile.fill(outline, Rect(t - 1, 0, 1, 5))
        # Ménsulas metálicas debajo de los extremos
        bracket, bracket_light = (58, 60, 68), (118, 122, 134)
        for x, present in ((2, left_end), (t - 4, right_end)):
            if present:
                tile.fill(bracket, Rect(x, 5, 2, 6))
                tile.fill(bracket_light, Rect(x, 5, 1, 5))
        return HallwayTiles._upscale(tile)

    # ------------------------------------------------------------------ utilidades

    @staticmethod
    def _upscale(surface : Surface) -> Surface:
        scale = HallwayTiles.ART_SCALE
        return pygame.transform.scale(surface, (surface.get_width() * scale, surface.get_height() * scale))

    @staticmethod
    def _fade(surface : Surface, area : Rect, alpha : int) -> None:
        '''Oscurece ``area`` con un degradado vertical: alfa máximo arriba y cero abajo.'''
        for i in range(area.height):
            line = Surface((area.width, 1), pygame.SRCALPHA)
            line.fill((0, 0, 0, round(alpha * (1 - i / area.height))))
            surface.blit(line, (area.left, area.top + i))
