from __future__ import annotations

import pygame
from pygame import Rect, Surface
from pygame.mask import Mask


class SheetSplitter:
    '''Separa una lámina con varios elementos (tigres, partículas, partes...) en uno por archivo.

    Los elementos son las zonas conexas del alfa (``pygame.mask``), con dos ajustes:
    - Fragmentos cercanos se unen: el mechón de humo suelto pertenece a su tigre. Para eso la
      máscara se dilata ``merge_distance / 2`` px antes de buscar zonas conexas, así dos
      fragmentos a ``merge_distance`` px o menos (en horizontal/vertical) quedan juntos.
    - Las motas de menos de ``min_area`` px (ruido del JPEG) se descartan.

    ``alpha_threshold``: alfa mínimo para que un píxel cuente al buscar elementos. Bajo, para
    no perder el humo tenue. Los píxeles más tenues dentro de la zona dilatada del elemento
    también se conservan (ver ``isolate``).
    '''

    MERGE_DISTANCE : int = 16
    MIN_AREA : int = 64
    ALPHA_THRESHOLD : int = 8

    merge_distance : int
    min_area : int
    alpha_threshold : int

    def __init__(
            self,
            merge_distance : int = MERGE_DISTANCE,
            min_area : int = MIN_AREA,
            alpha_threshold : int = ALPHA_THRESHOLD
        ) -> None:
        self.merge_distance = merge_distance
        self.min_area = min_area
        self.alpha_threshold = alpha_threshold

    def split(self, image : Surface) -> list[Mask]:
        '''Una máscara del tamaño de ``image`` por elemento, en orden de lectura (filas, y de
        izquierda a derecha dentro de cada fila). Cada máscara es la zona del elemento.'''
        content = pygame.mask.from_surface(image, self.alpha_threshold)
        regions = SheetSplitter._dilate(content, (self.merge_distance + 1) // 2)
        elements : list[tuple[Rect, Mask]] = []
        for region in regions.connected_components():
            pixels = region.overlap_mask(content, (0, 0))
            if pixels.count() >= self.min_area:
                bounds = pixels.get_bounding_rects()
                elements.append((bounds[0].unionall(bounds[1:]), region))
        return [region for _, region in SheetSplitter._reading_order(elements)]

    @staticmethod
    def isolate(image : Surface, region : Mask) -> Surface:
        '''Copia de ``image`` con todo lo que está fuera de ``region`` transparente.'''
        isolated = image.copy()
        # Fuera de la zona solo se anula el alfa: el color se conserva (blanco en las máscaras)
        stencil = region.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(255, 255, 255, 0))
        isolated.blit(stencil, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return isolated

    @staticmethod
    def _dilate(mask : Mask, radius : int) -> Mask:
        '''Engrosa la máscara ``radius`` px en cada dirección (núcleo cuadrado, separado en una
        pasada horizontal y una vertical: mucho más rápido que un cuadrado de una vez).'''
        if radius <= 0:
            return mask
        size = mask.get_size()
        row = Mask((2 * radius + 1, 1), fill=True)
        column = Mask((1, 2 * radius + 1), fill=True)
        horizontal = mask.convolve(row, Mask(size), (-radius, 0))
        return horizontal.convolve(column, Mask(size), (0, -radius))

    @staticmethod
    def _reading_order(elements : list[tuple[Rect, Mask]]) -> list[tuple[Rect, Mask]]:
        '''Agrupa en filas (elementos cuyo centro cae dentro de la altura de la fila) y ordena
        cada fila de izquierda a derecha.'''
        rows : list[list[tuple[Rect, Mask]]] = []
        for element in sorted(elements, key=lambda item: item[0].centery):
            rect = element[0]
            if rows and rows[-1][0][0].top <= rect.centery <= rows[-1][0][0].bottom:
                rows[-1].append(element)
            else:
                rows.append([element])
        return [element for row in rows for element in sorted(row, key=lambda item: item[0].x)]
