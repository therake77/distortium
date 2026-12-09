from __future__ import annotations

import math

from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.gl.gl_texture import TextureRegion

Tint = tuple[float, float, float, float]


class SpriteQuad:
    '''Calcula los 4 vértices de un sprite ya transformado (posición, UV y tinte por vértice).

    La geometría sale de la matriz de modelo del sprite::

        modelo = T(centro) · R(angle) · S(±scale, ±scale) · T(-tamaño / 2)

    es decir: llevar el centro de la imagen al origen, escalar/espejar (escala negativa),
    rotar y trasladar al centro en pantalla. Espejo, rotación y escala se resuelven en los
    vértices: la textura nunca se recrea. La vista de cámara (``Renderer.view``) y la
    proyección se aplican después, en el vertex shader.

    Cada vértice es ``(x, y, u, v, r, g, b, a)`` y el orden es: arriba-izq, arriba-der,
    abajo-der, abajo-izq de la imagen original (el que espera el índice de ``SpriteBatch``).

    Alineación a píxeles, igual que ``PygameRenderer``: la esquina superior izquierda de la caja
    que ocupa la imagen transformada se redondea al píxel más cercano. Sin rotar ni escalar eso
    deja el quad en coordenadas enteras y, con filtro ``nearest``, el resultado es idéntico al
    ``blit`` de pygame.
    '''

    @staticmethod
    def build(
            region : TextureRegion,
            x : float,
            y : float,
            angle : float,
            scale : float,
            flip_x : bool,
            flip_y : bool,
            tint : Tint
        ) -> tuple[float, ...]:
        width, height = region.width, region.height
        half_w, half_h = width / 2, height / 2
        scale_x = -scale if flip_x else scale
        scale_y = -scale if flip_y else scale

        # Parte lineal (rotación y escala/espejo) y la caja que ocupa la imagen transformada
        linear = Matrix3.linear(angle, scale_x, scale_y)
        extent_x, extent_y = linear.half_extents(width, height)
        # Esquina de esa caja alineada a píxel, como en pygame; de ahí sale el centro
        center_x = math.floor(x + half_w - extent_x + 0.5) + extent_x
        center_y = math.floor(y + half_h - extent_y + 0.5) + extent_y

        # modelo = linear.pivoted(centro de la imagen -> center), aplicada sin construirla
        x0, y0, x1, y1, x2, y2, x3, y3 = linear.transform_rect_around(
            half_w, half_h, center_x, center_y, 0.0, 0.0, width, height
        )
        u0, v0, u1, v1 = region.u0, region.v0, region.u1, region.v1
        r, g, b, a = tint
        return (
            x0, y0, u0, v0, r, g, b, a,
            x1, y1, u1, v0, r, g, b, a,
            x2, y2, u1, v1, r, g, b, a,
            x3, y3, u0, v1, r, g, b, a,
        )

    @staticmethod
    def axis_aligned(
            left : float, top : float, right : float, bottom : float,
            u0 : float, v0 : float, u1 : float, v1 : float,
            tint : Tint
        ) -> tuple[float, ...]:
        '''Quad sin rotar entre dos esquinas (lo usa ``fill_rect``; la vista se aplica igual).'''
        r, g, b, a = tint
        return (
            left, top, u0, v0, r, g, b, a,
            right, top, u1, v0, r, g, b, a,
            right, bottom, u1, v1, r, g, b, a,
            left, bottom, u0, v1, r, g, b, a,
        )
