from __future__ import annotations

import math
from array import array
from typing import ClassVar, NamedTuple


class _Matrix3Fields(NamedTuple):
    '''Los seis coeficientes libres de una matriz afín (base inmutable de ``Matrix3``).'''
    a : float
    b : float
    c : float
    d : float
    tx : float
    ty : float


class Decomposition(NamedTuple):
    '''Una matriz afín escrita como ``T(x, y) · R(rotation) · S(scale_x, scale_y) · R(pre_rotation)``.

    Toda matriz afín invertible se puede escribir así (descomposición en valores singulares).
    Ángulos en grados con la convención de ``Matrix3.rotation``. ``scale_y`` negativa = espejo.
    '''
    x : float
    y : float
    rotation : float
    scale_x : float
    scale_y : float
    pre_rotation : float


class Matrix3(_Matrix3Fields):
    '''Matriz afín 2D de 3x3. Objeto valor (patrón Value Object): inmutable, comparable y hashable.

    Solo se guardan los coeficientes que pueden variar; la última fila es siempre ``0 0 1``::

        | a  c  tx |      x' = a·x + c·y + tx
        | b  d  ty |      y' = b·x + d·y + ty
        | 0  0  1  |

    Convenciones (las mismas que ``Renderer.draw``):
    - coordenadas de pantalla en píxeles, y hacia ABAJO;
    - ángulos en grados, positivos = antihorario tal como se ve en pantalla (igual que
      ``pygame.transform.rotate``);
    - ``m1 @ m2`` aplica primero ``m2`` y después ``m1`` (como en matemática y en GLSL).

    Rendimiento (se calculan matrices por cada sprite dibujado):
    - es una tupla (subclase de ``NamedTuple``): leerla es desempaquetarla, y los métodos internos
      la construyen con ``tuple.__new__`` directo (``_new``), sin pasar por el ``__new__`` en Python;
    - hay operaciones "fusionadas" (``trs``, ``pivoted``, ``transform_rect_around``) que dan lo
      mismo que componer las básicas, sin crear matrices intermedias;
    - ``linear`` cachea las partes lineales (rotación·escala) ya calculadas (patrón Flyweight:
      son inmutables, así que todos los sprites con el mismo ángulo y escala comparten una).
    '''

    __slots__ = ()

    IDENTITY : ClassVar[Matrix3]
    # (cos, sin) exactos para cuartos de vuelta: evitan restos como cos(90°) = 6e-17
    QUARTER_TURNS : ClassVar[tuple[tuple[float, float], ...]] = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))
    EPSILON : ClassVar[float] = 1e-9
    LINEAR_CACHE_SIZE : ClassVar[int] = 1024
    _linear_cache : ClassVar[dict[tuple[float, float, float], Matrix3]] = {}

    # ------------------------------------------------------------------ constructores

    @classmethod
    def identity(cls) -> Matrix3:
        return cls.IDENTITY

    @classmethod
    def translation(cls, x : float, y : float) -> Matrix3:
        return cls(1.0, 0.0, 0.0, 1.0, x, y)

    @classmethod
    def rotation(cls, degrees : float) -> Matrix3:
        '''Rotación alrededor del origen, antihoraria en pantalla.'''
        cos, sin = cls.cos_sin(degrees)
        return cls(cos, -sin, sin, cos, 0.0, 0.0)

    @classmethod
    def scale(cls, x : float, y : float | None = None) -> Matrix3:
        '''Escala alrededor del origen (``y`` por defecto igual a ``x``). Negativa = espejo.'''
        return cls(x, 0.0, 0.0, x if y is None else y, 0.0, 0.0)

    @classmethod
    def orthographic(cls, width : float, height : float) -> Matrix3:
        '''Píxeles (origen arriba a la izquierda, y hacia abajo) -> coordenadas normalizadas de
        OpenGL (-1..1, y hacia arriba).'''
        return cls(2.0 / width, 0.0, 0.0, -2.0 / height, -1.0, 1.0)

    @classmethod
    def trs(
            cls,
            x : float,
            y : float,
            degrees : float = 0.0,
            scale_x : float = 1.0,
            scale_y : float = 1.0,
            origin_x : float = 0.0,
            origin_y : float = 0.0
        ) -> Matrix3:
        '''``T(x, y) · R(degrees) · S(scale_x, scale_y) · T(-origin)`` en un solo paso.

        Lleva el punto ``origin`` (pivote, en coordenadas locales) a ``(x, y)`` después de escalar
        y rotar alrededor de él: la matriz de modelo típica de un sprite.
        '''
        cos, sin = cls.cos_sin(degrees)
        a, b = cos * scale_x, -sin * scale_x
        c, d = sin * scale_y, cos * scale_y
        return cls._new((a, b, c, d, x - (a * origin_x + c * origin_y), y - (b * origin_x + d * origin_y)))

    @classmethod
    def linear(cls, degrees : float, scale_x : float = 1.0, scale_y : float = 1.0) -> Matrix3:
        '''``R(degrees) · S(scale_x, scale_y)`` (sin traslación), compartida desde una caché.'''
        key = (degrees, scale_x, scale_y)
        matrix = cls._linear_cache.get(key)
        if matrix is None:
            if len(cls._linear_cache) >= cls.LINEAR_CACHE_SIZE:
                cls._linear_cache.clear()       # caso raro: ángulos o escalas animados sin repetir
            matrix = cls._linear_cache[key] = cls.trs(0.0, 0.0, degrees, scale_x, scale_y)
        return matrix

    # ------------------------------------------------------------------ composición

    def __matmul__(self, other : Matrix3) -> Matrix3:
        '''``self @ other``: primero ``other``, después ``self``.'''
        a, b, c, d, tx, ty = self
        oa, ob, oc, od, otx, oty = other
        return Matrix3._new((
            a * oa + c * ob,
            b * oa + d * ob,
            a * oc + c * od,
            b * oc + d * od,
            a * otx + c * oty + tx,
            b * otx + d * oty + ty,
        ))

    def compose(self, other : Matrix3) -> Matrix3:
        '''Igual que ``self @ other``.'''
        return self @ other

    def pivoted(self, origin_x : float, origin_y : float, x : float, y : float) -> Matrix3:
        '''``T(x, y) · self · T(-origin)`` sin matrices intermedias: aplica ``self`` alrededor del
        pivote ``origin`` y deja ese pivote en ``(x, y)``.'''
        a, b, c, d, tx, ty = self
        return Matrix3._new((
            a, b, c, d,
            x + tx - (a * origin_x + c * origin_y),
            y + ty - (b * origin_x + d * origin_y),
        ))

    # ------------------------------------------------------------------ aplicar

    def transform_point(self, x : float, y : float) -> tuple[float, float]:
        a, b, c, d, tx, ty = self
        return a * x + c * y + tx, b * x + d * y + ty

    def transform_rect(self, left : float, top : float, right : float, bottom : float) -> tuple[float, ...]:
        '''Las 4 esquinas transformadas de un rectángulo, en orden arriba-izq, arriba-der,
        abajo-der, abajo-izq: ``(x0, y0, x1, y1, x2, y2, x3, y3)``.'''
        return self.transform_rect_around(0.0, 0.0, 0.0, 0.0, left, top, right, bottom)

    def transform_rect_around(
            self,
            origin_x : float, origin_y : float, x : float, y : float,
            left : float, top : float, right : float, bottom : float
        ) -> tuple[float, ...]:
        '''Igual que ``self.pivoted(origin_x, origin_y, x, y).transform_rect(...)`` sin crear la
        matriz intermedia: el caso de cada sprite (parte lineal + pivote + posición).'''
        a, b, c, d, tx, ty = self
        tx += x - (a * origin_x + c * origin_y)
        ty += y - (b * origin_x + d * origin_y)
        left_x, left_y = a * left + tx, b * left + ty
        right_x, right_y = a * right + tx, b * right + ty
        top_x, top_y = c * top, d * top
        bottom_x, bottom_y = c * bottom, d * bottom
        return (
            left_x + top_x, left_y + top_y,
            right_x + top_x, right_y + top_y,
            right_x + bottom_x, right_y + bottom_y,
            left_x + bottom_x, left_y + bottom_y,
        )

    def half_extents(self, width : float, height : float) -> tuple[float, float]:
        '''Mitad del ancho y alto de la caja alineada a los ejes que ocupa un rectángulo de
        ``width x height`` tras la parte lineal (rotación, escala) de la matriz.'''
        a, b, c, d, _, _ = self
        return (abs(a) * width + abs(c) * height) / 2, (abs(b) * width + abs(d) * height) / 2

    # ------------------------------------------------------------------ propiedades

    @property
    def determinant(self) -> float:
        return self.a * self.d - self.b * self.c

    @property
    def is_identity(self) -> bool:
        return self == Matrix3.IDENTITY

    def inverse(self) -> Matrix3:
        a, b, c, d, tx, ty = self
        det = a * d - b * c
        if abs(det) < self.EPSILON:
            raise ValueError(f"[Matrix3]: la matriz no es invertible (determinante {det})")
        ia, ib, ic, id_ = d / det, -b / det, -c / det, a / det
        return Matrix3._new((ia, ib, ic, id_, -(ia * tx + ic * ty), -(ib * tx + id_ * ty)))

    def to_array(self) -> array:
        '''Los 9 valores en orden por columnas (column-major), listos para ``glUniformMatrix3fv``.'''
        a, b, c, d, tx, ty = self
        return array("f", (a, b, 0.0, c, d, 0.0, tx, ty, 1.0))

    def decompose(self) -> Decomposition:
        '''Traslación, rotación, escala y pre-rotación (ver ``Decomposition``).

        SVD cerrada de la parte lineal 2x2. Si la escala es uniforme la pre-rotación sobra y se
        deja en 0, así una rotación pura (o con zoom) queda en un solo ángulo.
        '''
        a, b, c, d, tx, ty = self
        e, f = (a + d) / 2, (a - d) / 2
        g, h = (b + c) / 2, (b - c) / 2
        q, r = math.hypot(e, h), math.hypot(f, g)
        angle_a, angle_b = math.atan2(g, f), math.atan2(h, e)
        if r < self.EPSILON:            # rotación + escala uniforme
            theta, phi = 0.0, angle_b
        elif q < self.EPSILON:          # espejo + escala uniforme
            theta, phi = 0.0, angle_a
        else:
            theta, phi = (angle_b - angle_a) / 2, (angle_b + angle_a) / 2
        # La rotación "matemática" de ángulo t equivale a rotation(-t) con y hacia abajo
        return Decomposition(tx, ty, -math.degrees(phi), q + r, q - r, -math.degrees(theta))

    # ------------------------------------------------------------------ auxiliares

    @classmethod
    def _new(cls, values : tuple[float, float, float, float, float, float]) -> Matrix3:
        '''Construcción rápida desde los 6 coeficientes ya calculados (sin validar).'''
        return tuple.__new__(cls, values)

    @staticmethod
    def cos_sin(degrees : float) -> tuple[float, float]:
        '''Coseno y seno de ``degrees``, exactos en múltiplos de 90°.'''
        if degrees % 90 == 0:
            return Matrix3.QUARTER_TURNS[int(degrees // 90) % 4]
        radians = math.radians(degrees)
        return math.cos(radians), math.sin(radians)


Matrix3.IDENTITY = Matrix3(1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
