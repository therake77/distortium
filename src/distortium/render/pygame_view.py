from __future__ import annotations

import math

import pygame
from pygame import Rect, Surface

from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.renderer import Color


class SurfaceWarper:
    '''Dibuja una ``Surface`` sobre otra a través de una ``Matrix3`` cualquiera, con las
    herramientas de pygame (vecino más cercano, sin suavizado).

    pygame solo sabe rotar, escalar y espejar alrededor del centro de una imagen. Por eso la
    matriz se descompone (``Matrix3.decompose``) en rotación · escala/espejo · rotación, más
    una traslación que se resuelve colocando el centro de la imagen donde cae el centro
    transformado. Así se cubre cualquier transformación afín invertible, incluso con cizalla.

    Solo se transforma la parte de la imagen que termina dentro del destino: con zoom, el costo
    depende de lo visible y no del tamaño de la imagen original.
    '''

    ANGLE_DECIMALS : int = 6     # ángulos casi múltiplos de 90° se redondean: pygame los rota exacto

    @staticmethod
    def blit_transformed(target : Surface, source : Surface, matrix : Matrix3) -> None:
        region = SurfaceWarper._visible_region(source.get_rect(), target.get_rect(), matrix.inverse())
        if region is None:
            return
        image = source.subsurface(region)
        parts = matrix.decompose()
        pre_rotation = SurfaceWarper._snap(parts.pre_rotation)
        rotation = SurfaceWarper._snap(parts.rotation)

        # Rotar fuera de los múltiplos de 90° agranda la imagen: el relleno debe ser transparente
        if (pre_rotation % 90 or rotation % 90) and not image.get_flags() & pygame.SRCALPHA:
            image = image.convert_alpha()
        if pre_rotation:
            image = pygame.transform.rotate(image, pre_rotation)
        width, height = image.get_size()
        size = (max(1, round(width * abs(parts.scale_x))), max(1, round(height * abs(parts.scale_y))))
        if size != (width, height):
            image = pygame.transform.scale(image, size)
        if parts.scale_x < 0 or parts.scale_y < 0:
            image = pygame.transform.flip(image, parts.scale_x < 0, parts.scale_y < 0)
        if rotation:
            image = pygame.transform.rotate(image, rotation)

        # Rotar y escalar mantienen centrado el contenido: el centro va donde cae el de la región
        center_x, center_y = matrix.transform_point(region.x + region.width / 2, region.y + region.height / 2)
        target.blit(image, (
            math.floor(center_x - image.get_width() / 2 + 0.5),
            math.floor(center_y - image.get_height() / 2 + 0.5),
        ))

    @staticmethod
    def _visible_region(source_rect : Rect, target_rect : Rect, inverse : Matrix3) -> Rect | None:
        '''Parte de la fuente (con un píxel de margen) que la matriz lleva dentro del destino.'''
        corners = inverse.transform_rect(target_rect.left, target_rect.top, target_rect.right, target_rect.bottom)
        xs, ys = corners[0::2], corners[1::2]
        left, top = math.floor(min(xs)) - 1, math.floor(min(ys)) - 1
        right, bottom = math.ceil(max(xs)) + 1, math.ceil(max(ys)) + 1
        region = Rect(left, top, right - left, bottom - top).clip(source_rect)
        return region if region.width > 0 and region.height > 0 else None

    @staticmethod
    def _snap(degrees : float) -> float:
        '''Ángulo en (-360, 360) sin restos numéricos; 0 si es una vuelta completa.'''
        return round(degrees, SurfaceWarper.ANGLE_DECIMALS) % 360


class ViewCanvas:
    '''Superficie intermedia con la que ``PygameRenderer`` soporta vistas que no son identidad.

    Mientras la vista no es la identidad, los dibujos van a este lienzo en coordenadas de la
    escena; al cerrar el tramo (fin de frame o cambio de vista) el lienzo se pasa a la pantalla
    a través de la vista con ``SurfaceWarper``. El lienzo tiene el formato de la pantalla, así
    que las mezclas dan exactamente lo mismo que dibujando directo.

    Si la vista cambia a mitad de frame y el tramo nuevo tampoco es identidad, el lienzo arranca
    con lo que ya hay en pantalla llevado a la escena por la vista inversa (dos remuestreos: con
    rotaciones puede correr algún píxel de lo dibujado antes en ese mismo frame).

    Costo por tramo con vista: llenar el lienzo + transformar la parte visible + un blit
    (unos milisegundos a 800x600; con vista identidad no se usa y no cuesta nada).
    '''

    surface : Surface
    view : Matrix3 | None        # vista del tramo abierto; None si no hay tramo abierto

    def __init__(self, screen : Surface) -> None:
        self.surface = Surface(screen.get_size(), 0, screen)
        self.view = None

    @property
    def active(self) -> bool:
        return self.view is not None

    def open(self, view : Matrix3, screen : Surface, clear_color : Color, blank : bool) -> Surface:
        '''Empieza un tramo con ``view`` y devuelve la superficie donde dibujar.

        ``blank``: la pantalla solo tiene el color de fondo (inicio del frame), no hace falta
        traer su contenido al lienzo.
        '''
        self.surface.fill(clear_color[:3])
        if not blank:
            SurfaceWarper.blit_transformed(self.surface, screen, view.inverse())
        self.view = view
        return self.surface

    def composite(self, target : Surface) -> None:
        '''Pasa el lienzo a ``target`` a través de la vista (sin cerrar el tramo).'''
        if self.view is not None:
            SurfaceWarper.blit_transformed(target, self.surface, self.view)

    def close(self, screen : Surface) -> None:
        self.composite(screen)
        self.view = None
