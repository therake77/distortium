from __future__ import annotations

from pygame import Surface

from distortium.vfx.shelf_atlas import ShelfAtlas


class BlobSheet:
    '''Hoja de manchas de niebla: un disco blanco difuso por cada radio y aplastamiento vertical.

    Cada mancha es opaca al centro y se desvanece hacia el borde. Se pide por ``radio`` y ``squash`` (1:
    redonda; menos: más chata) y se devuelve la celda más cercana; el color y la opacidad máxima salen
    del tinte con el que se dibuja. Son ``subsurface`` de una sola hoja.

    El alto de la celda es ``max(2, round(2 * radio * squash)) + MARGIN`` y el ancho ``2 * radio + MARGIN``.
    '''

    SQUASHES : tuple[float, ...] = (0.4, 0.45, 0.8, 1.0)
    MIN_RADIUS : int = 6
    MAX_RADIUS : int = 48
    RADIUS_STEP : int = 2
    MARGIN : int = 2

    sheet : Surface
    atlas : ShelfAtlas
    cells : dict[tuple[float, int], Surface]

    def __init__(self, sheet : Surface) -> None:
        self.sheet = sheet
        self.atlas = BlobSheet.layout()
        keys = BlobSheet.keys()
        self.cells = {key: sheet.subsurface(self.atlas.cells[index]) for index, key in enumerate(keys)}

    @staticmethod
    def radii() -> tuple[int, ...]:
        return tuple(range(BlobSheet.MIN_RADIUS, BlobSheet.MAX_RADIUS + 1, BlobSheet.RADIUS_STEP))

    @staticmethod
    def keys() -> list[tuple[float, int]]:
        '''``(aplastamiento, radio)`` de cada celda, en el orden de la hoja.'''
        return [(squash, radius) for squash in BlobSheet.SQUASHES for radius in BlobSheet.radii()]

    @staticmethod
    def cell_size(squash : float, radius : int) -> tuple[int, int]:
        return (2 * radius + BlobSheet.MARGIN, max(2, round(2 * radius * squash)) + BlobSheet.MARGIN)

    @staticmethod
    def layout() -> ShelfAtlas:
        return ShelfAtlas([BlobSheet.cell_size(squash, radius) for squash, radius in tuple(BlobSheet.keys())])

    def frame(self, radius : float, squash : float) -> Surface:
        '''La mancha más cercana a ``radius`` y ``squash``.'''
        flat = min(self.SQUASHES, key=lambda s: abs(s - squash))
        nearest = min(self.radii(), key=lambda r: abs(r - radius))
        return self.cells[(flat, nearest)]
