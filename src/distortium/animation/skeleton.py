from __future__ import annotations

import math
from collections.abc import Set
from dataclasses import dataclass

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.bone import BoneSpec, Point
from distortium.animation.pose import Pose
from distortium.animation.rig import RigSpec
from distortium.render.renderer import Renderer
from distortium.shared.asset_manager import AssetManager


class SkeletonBone:
    '''Un hueso ya armado a su tamaño final: su pieza escalada y sus medidas en píxeles de pantalla.

    ``scale_x``/``scale_y`` son la escala REAL de la pieza en cada eje (el tamaño escalado se redondea
    a píxeles enteros, así que puede diferir un poco de la pedida): con ellas se convierten los puntos
    medidos sobre el PNG original (pivote, anclas de los hijos, contactos).
    '''

    spec : BoneSpec
    image : Surface | None          # None mientras solo se mide (ver ``Skeleton.load``)
    size : Vector2
    scale_x : float
    scale_y : float
    pivot : Vector2
    contacts : list[Vector2]
    bounds : Rect                   # parte visible de la pieza (sin el margen transparente), ya escalada
    parent : SkeletonBone | None

    def __init__(
            self,
            spec : BoneSpec,
            original : Surface,
            scale : float,
            parent : SkeletonBone | None,
            image : Surface | None
        ) -> None:
        self.spec = spec
        self.parent = parent
        self.image = image
        width, height = original.get_size()
        if image is not None:
            self.size = Vector2(image.get_size())
        else:
            self.size = Vector2(width * scale, height * scale)
        self.scale_x = self.size.x / width
        self.scale_y = self.size.y / height
        self.pivot = self.scaled(spec.pivot)
        self.contacts = [self.scaled(point) for point in spec.contacts]
        visible = original.get_bounding_rect()
        self.bounds = Rect(
            round(visible.x * self.scale_x), round(visible.y * self.scale_y),
            max(1, round(visible.width * self.scale_x)), max(1, round(visible.height * self.scale_y))
        )

    def scaled(self, point : Point) -> Vector2:
        '''Un punto medido sobre el PNG original de esta pieza, en píxeles de la pieza escalada.'''
        return Vector2(point[0] * self.scale_x, point[1] * self.scale_y)

    @property
    def anchor(self) -> Vector2:
        '''Dónde se clava el pivote en la pieza del padre (píxeles de la pieza escalada del padre).'''
        if self.parent is None:
            return Vector2(0, 0)
        return self.parent.scaled(self.spec.anchor)


@dataclass(frozen=True)
class PiecePlacement:
    '''Dónde queda una pieza al resolver una pose: centro de la imagen y ángulo absoluto, en el
    espacio del modelo (origen en el suelo, debajo del centro del personaje; y hacia abajo).'''

    bone : SkeletonBone
    pivot : Vector2
    center : Vector2
    angle : float


class Skeleton:
    '''Esqueleto 2D por piezas (animación "cutout"), armado a partir de un ``RigSpec``.

    Cinemática directa: cada hueso cuelga de su padre. Su pivote se clava en el ancla del padre y su
    ángulo absoluto es el del padre más el propio (salvo ``inherit_rotation`` False). La pieza se dibuja girada alrededor del pivote:
    como ``Renderer.draw`` gira alrededor del CENTRO de la imagen, aquí se calcula dónde cae ese
    centro y se le pasa la esquina correspondiente.

    Espacio del modelo: origen en el suelo, centrado horizontalmente en la silueta de reposo, con el
    personaje mirando a la derecha. Mirar a la izquierda espeja TODO el esqueleto (posiciones, ángulos
    y cada pieza), no solo cada imagen por separado.

    Ángulos cuantizados a ``ANGLE_STEP``: el backend pygame guarda en caché cada rotación de cada
    pieza, y así una animación continua reutiliza las mismas. Se cuantiza el ángulo ABSOLUTO y con
    ese mismo valor se ubican los hijos, de modo que las uniones no se separan. OpenGL dibuja el mismo
    ángulo exacto, así ambos backends coinciden.

    El esqueleto no guarda estado de animación (ver ``Animator``): se puede compartir entre entidades.
    '''

    ANGLE_STEP : float = 2.0        # grados; múltiplo de TransformCache.ANGLE_STEP (backend pygame)

    rig : RigSpec
    bones : list[SkeletonBone]      # padres antes que hijos
    draw_order : list[int]          # índices de ``bones`` de atrás hacia adelante (por ``z``)
    origin : Vector2                # dónde va el pivote de la raíz en reposo (espacio del modelo)
    height : float                  # alto de la silueta de reposo en píxeles de pantalla

    def __init__(self, rig : RigSpec, bones : list[SkeletonBone]) -> None:
        self.rig = rig
        self.bones = bones
        self.draw_order = sorted(range(len(bones)), key=lambda index: bones[index].spec.z)
        self.origin = Vector2(0, 0)
        # Origen del modelo: en el suelo (el contacto más bajo de la pose de reposo) y centrado en la silueta
        rest = [placement for placement in self.solve(Pose(grounded=0.0)) if placement.bone.spec.measured]
        box = Skeleton._box(rest)
        ground = self._lowest_contact(rest)
        floor = ground if ground is not None else box.bottom
        self.origin = Vector2(-box.centerx, -floor)
        self.height = floor - box.top

    # ------------------------------------------------------------------ armado

    @classmethod
    def load(cls, rig : RigSpec, assets : AssetManager, height : float) -> Skeleton:
        '''Arma el esqueleto para que la silueta de reposo mida ``height`` píxeles (del pelo a la suela).

        Primero lo mide a escala 1 (cada pieza con su ``scale`` propia) y después escala cada pieza UNA
        sola vez con ``smoothscale``. Las piezas que usan la misma imagen a la misma escala (extremidad
        cercana y lejana) comparten la ``Surface``.
        '''
        unit = cls(rig, cls._build_bones(rig, assets, 1.0, None))
        factor = height / unit.height
        cache : dict[tuple[str, int, int], Surface] = {}
        return cls(rig, cls._build_bones(rig, assets, factor, cache))

    @staticmethod
    def _build_bones(
            rig : RigSpec,
            assets : AssetManager,
            factor : float,
            cache : dict[tuple[str, int, int], Surface] | None
        ) -> list[SkeletonBone]:
        '''Los huesos a escala ``factor``; con ``cache`` None no se generan imágenes (solo medidas).'''
        built : dict[str, SkeletonBone] = {}
        result : list[SkeletonBone] = []
        for spec in rig.ordered():
            original = assets.load_image(spec.image)
            scale = factor * spec.scale
            image = None
            if cache is not None:
                size = (max(1, round(original.get_width() * scale)), max(1, round(original.get_height() * scale)))
                key = (spec.image, *size)
                if key not in cache:
                    cache[key] = pygame.transform.smoothscale(original, size)
                image = cache[key]
            parent = built[spec.parent] if spec.parent is not None else None
            bone = SkeletonBone(spec, original, scale, parent, image)
            built[spec.name] = bone
            result.append(bone)
        return result

    # ------------------------------------------------------------------ pose

    def solve(self, pose : Pose) -> list[PiecePlacement]:
        '''Ubica cada pieza para ``pose`` (en el orden de ``bones``), con los pies apoyados según ``pose.grounded``.'''
        placements : dict[str, PiecePlacement] = {}
        result : list[PiecePlacement] = []
        for bone in self.bones:
            local = bone.spec.rest_angle + pose.angle(bone.spec.name)
            if bone.parent is None:
                angle = self._quantize(local)
                pivot = self.origin + bone.scaled(pose.offset)
            else:
                parent = placements[bone.parent.spec.name]
                inherited = parent.angle if bone.spec.inherit_rotation else 0.0
                angle = self._quantize(inherited + local)
                pivot = parent.pivot + Skeleton._rotate(bone.anchor - bone.parent.pivot, parent.angle)
            center = pivot + Skeleton._rotate(bone.size / 2 - bone.pivot, angle)
            placement = PiecePlacement(bone, pivot, center, angle)
            placements[bone.spec.name] = placement
            result.append(placement)

        lowest = self._lowest_contact(result)
        if lowest is None or pose.grounded <= 0:
            return result
        shift = Vector2(0, -lowest * pose.grounded)
        return [PiecePlacement(p.bone, p.pivot + shift, p.center + shift, p.angle) for p in result]

    def locate(self, pose : Pose, part : str, point : Point) -> tuple[Vector2, float] | None:
        '''Dónde cae ``point`` (medido en el PNG original de la pieza ``part``) en el espacio del modelo
        con ``pose``, y el ángulo absoluto de la pieza. ``None`` si no hay una pieza con ese nombre.'''
        for placement in self.solve(pose):
            if placement.bone.spec.name == part:
                return Skeleton._points(placement, [placement.bone.scaled(point)])[0], placement.angle
        return None

    # ------------------------------------------------------------------ dibujo

    def draw(
            self,
            renderer : Renderer,
            ground : Vector2,
            pose : Pose,
            flip_x : bool = False,
            alpha : int = 255,
            hidden : Set[str] = frozenset()
        ) -> None:
        '''Dibuja el esqueleto en ``pose`` con el origen del modelo (el suelo bajo el personaje) en
        ``ground`` (píxeles de pantalla). ``flip_x``: mirando a la izquierda. ``hidden``: nombres de los
        huesos que no se dibujan (se siguen resolviendo: sus hijos no se mueven).'''
        placements = self.solve(pose)
        sign = -1 if flip_x else 1
        for index in self.draw_order:
            placement = placements[index]
            bone = placement.bone
            if bone.image is None or bone.spec.name in hidden:
                continue
            center = Vector2(ground.x + sign * placement.center.x, ground.y + placement.center.y)
            renderer.draw(
                bone.image,
                center - bone.size / 2,
                angle=sign * placement.angle,
                flip_x=flip_x,
                alpha=alpha,
                tint=bone.spec.tint
            )

    # ------------------------------------------------------------------ ayudas

    def _quantize(self, angle : float) -> float:
        return round(angle / self.ANGLE_STEP) * self.ANGLE_STEP

    @staticmethod
    def _rotate(vector : Vector2, angle : float) -> Vector2:
        '''Gira ``vector`` ``angle`` grados en sentido antihorario EN PANTALLA (con y hacia abajo).'''
        return vector.rotate(-angle)

    @staticmethod
    def _points(placement : PiecePlacement, points : list[Vector2]) -> list[Vector2]:
        '''Puntos de la pieza (píxeles de la pieza escalada) llevados al espacio del modelo.'''
        bone = placement.bone
        return [placement.pivot + Skeleton._rotate(point - bone.pivot, placement.angle) for point in points]

    @staticmethod
    def _lowest_contact(placements : list[PiecePlacement]) -> float | None:
        '''La y más baja (mayor) de todos los puntos de contacto, o ``None`` si el esqueleto no tiene.'''
        ys = [point.y for p in placements for point in Skeleton._points(p, p.bone.contacts)]
        return max(ys) if ys else None

    @staticmethod
    def _box(placements : list[PiecePlacement]) -> Rect:
        corners : list[Vector2] = []
        for placement in placements:
            box = placement.bone.bounds
            corners += Skeleton._points(placement, [Vector2(box.topleft), Vector2(box.topright),
                                                    Vector2(box.bottomleft), Vector2(box.bottomright)])
        left = math.floor(min(c.x for c in corners))
        top = math.floor(min(c.y for c in corners))
        right = math.ceil(max(c.x for c in corners))
        bottom = math.ceil(max(c.y for c in corners))
        return Rect(left, top, right - left, bottom - top)
