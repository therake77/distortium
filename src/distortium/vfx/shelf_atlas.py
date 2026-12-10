from __future__ import annotations

from pygame import Rect


class ShelfAtlas:
    '''Distribución de celdas de tamaños distintos en una sola hoja, en estantes (filas) de izquierda a derecha.

    Sirve para las hojas de efectos con muchas variantes de tamaño (anillos de cada radio, manchas de
    niebla...). Es solo la geometría: el mismo cálculo lo usa el juego para recortar las celdas de la
    hoja y el script que la genera para pintarlas, así nunca se desfasan. Con una sola hoja, ambos
    backends comparten una única textura (ver ``GLTextureCache``).

    Las celdas se acomodan en el orden dado: si una no cabe en lo que queda del estante, pasa al
    siguiente. ``GAP`` px de separación entre celdas.
    '''

    WIDTH : int = 1024
    GAP : int = 1

    sizes : list[tuple[int, int]]
    cells : list[Rect]
    size : tuple[int, int]          # tamaño de la hoja entera

    def __init__(self, sizes : list[tuple[int, int]], width : int = WIDTH) -> None:
        self.sizes = list(sizes)
        self.cells = []
        x = y = shelf = 0
        for w, h in self.sizes:
            if x > 0 and x + w > width:
                x, y, shelf = 0, y + shelf + self.GAP, 0
            self.cells.append(Rect(x, y, w, h))
            x += w + self.GAP
            shelf = max(shelf, h)
        self.size = (width, y + shelf)
