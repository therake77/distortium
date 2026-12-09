import math
import random
from dataclasses import dataclass

from pygame import Rect, Surface

from distortium.art.colors import Color, Colors


@dataclass(frozen=True)
class BrickPalette:
    '''Colores de un muro de ladrillo. Cambiarlos da otro piso/otra pared con el mismo dibujo.'''
    brick : Color           # cara del ladrillo
    light : Color           # arista superior (recibe luz)
    shadow : Color          # arista inferior (en sombra)
    mortar : Color          # junta
    variation : int = 10    # cuánto varía el tono entre ladrillos (+/-)


class BrickPainter:
    '''Dibuja muros de ladrillo en hilada trabada (cada hilada desplazada medio ladrillo).

    Trabaja con "píxeles de arte": quien lo usa puede escalar el resultado (vecino más cercano)
    para obtener un aspecto pixelado. Si ``area.width`` es múltiplo de ``brick_w``, el dibujo
    se repite sin costuras en horizontal. Es determinista: la misma ``seed`` da el mismo muro.
    '''

    @staticmethod
    def paint(
            surface : Surface,
            area : Rect,
            brick_w : int,
            brick_h : int,
            joint : int,
            palette : BrickPalette,
            seed : int = 0
        ) -> None:
        '''Rellena ``area`` de ``surface`` con ladrillos de ``brick_w`` x ``brick_h`` (junta incluida).'''
        surface.fill(palette.mortar, area)
        columns = max(1, area.width // brick_w)        # ladrillos por hilada = periodo horizontal
        rows = math.ceil(area.height / brick_h)
        previous_clip = surface.get_clip()
        surface.set_clip(area)
        for row in range(rows):
            shift = (brick_w // 2) if row % 2 else 0
            for col in range(-1, columns + 1):
                # col % columns: el ladrillo que sale por la derecha y el que entra por la
                # izquierda son el mismo (mismo tono), así el patrón no tiene costura
                rng = random.Random(BrickPainter._brick_seed(seed, row, col % columns))
                brick = Rect(
                    area.left + col * brick_w + shift,
                    area.top + row * brick_h,
                    brick_w - joint,
                    brick_h - joint
                )
                BrickPainter._paint_brick(surface, brick, palette, rng)
        surface.set_clip(previous_clip)

    @staticmethod
    def _brick_seed(seed : int, row : int, col : int) -> int:
        '''Semilla estable para un ladrillo concreto: mismo ladrillo, mismo aspecto.'''
        return ((row * 73856093) ^ (col * 19349663) ^ (seed * 83492791)) & 0x7FFFFFFF

    @staticmethod
    def _paint_brick(surface : Surface, brick : Rect, palette : BrickPalette, rng : random.Random) -> None:
        tone = rng.randint(-palette.variation, palette.variation)
        if rng.random() < 0.12:
            tone -= 14                                   # ladrillo más quemado, de vez en cuando
        base = Colors.shade(palette.brick, tone)
        surface.fill(base, brick)
        # Bisel: arista superior clara e inferior oscura dan relieve
        surface.fill(Colors.shade(palette.light, tone // 2), Rect(brick.left, brick.top, brick.width, 1))
        surface.fill(Colors.shade(palette.shadow, tone // 2), Rect(brick.left, brick.bottom - 1, brick.width, 1))
        # Granulado: unos pocos píxeles sueltos más claros u oscuros
        for _ in range(max(1, brick.width * brick.height // 36)):
            x = rng.randrange(brick.left, brick.right)
            y = rng.randrange(brick.top, brick.bottom)
            surface.set_at((x, y), Colors.shade(base, rng.choice((-12, -8, 8, 12))))
