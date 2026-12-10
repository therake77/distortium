from __future__ import annotations

from pygame import Surface

from distortium.vfx.shelf_atlas import ShelfAtlas


class RingSheet:
    '''Hoja de anillos: una circunferencia blanca por cada grosor y radio, centrada en su celda.

    El radio se cuantiza: de 1 en 1 hasta ``FINE_UNTIL`` y de 2 en 2 hasta ``MAX_RADIUS`` (el error es
    de a lo sumo 1 px en radios grandes, donde no se nota). ``frame`` devuelve la celda más cercana a lo
    pedido; son ``subsurface`` de la hoja (no copian píxeles). Los anillos son blancos: el color sale del
    tinte con el que se dibujan.

    Cada celda mide ``2 * radio + MARGIN`` px de lado y el anillo queda en su centro.
    '''

    WIDTHS : tuple[int, ...] = (2, 3, 4)
    FINE_UNTIL : int = 32
    MAX_RADIUS : int = 90
    MIN_RADIUS : int = 2
    MARGIN : int = 4

    sheet : Surface
    atlas : ShelfAtlas
    cells : dict[tuple[int, int], Surface]

    def __init__(self, sheet : Surface) -> None:
        self.sheet = sheet
        self.atlas = RingSheet.layout()
        keys = RingSheet.keys()
        self.cells = {key: sheet.subsurface(self.atlas.cells[index]) for index, key in enumerate(keys)}

    @staticmethod
    def radii() -> tuple[int, ...]:
        return (*range(RingSheet.MIN_RADIUS, RingSheet.FINE_UNTIL + 1),
                *range(RingSheet.FINE_UNTIL + 2, RingSheet.MAX_RADIUS + 1, 2))

    @staticmethod
    def keys() -> list[tuple[int, int]]:
        '''``(grosor, radio)`` de cada celda, en el orden de la hoja.'''
        return [(width, radius) for width in RingSheet.WIDTHS for radius in RingSheet.radii()]

    @staticmethod
    def layout() -> ShelfAtlas:
        return ShelfAtlas([(2 * radius + RingSheet.MARGIN,) * 2 for _, radius in tuple(RingSheet.keys())])

    def frame(self, radius : float, width : int) -> Surface:
        '''El anillo de grosor ``width`` (el más cercano disponible) y radio ``radius`` (cuantizado).'''
        thickness = min(self.WIDTHS, key=lambda w: abs(w - width))
        nearest = min(self.radii(), key=lambda r: abs(r - radius))
        return self.cells[(thickness, nearest)]
