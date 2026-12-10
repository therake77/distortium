from __future__ import annotations

from abc import ABC, abstractmethod
from typing import override

from pygame import Vector2

from distortium.animation.animator import Animator
from distortium.animation.bone import Point
from distortium.animation.clip import AnimationClip
from distortium.animation.rig import RigSpec
from distortium.animation.skeleton import Skeleton
from distortium.entities.skeleton_visual import SkeletonVisual
from distortium.entities.visual import StateResolver, StateVisual, Visual
from distortium.shared.asset_manager import AssetManager
from distortium.shared.graphics import Graphic


class Appearance(ABC):
    '''Cómo se ve un personaje con estados (patrón Strategy).

    La entidad no sabe si se dibuja con una hoja de frames o con un esqueleto: solo pide a su
    ``Appearance`` qué estados cubre y que le arme un ``Visual`` alineado a su hitbox (centrado en
    ella y apoyado en su borde inferior, mirando a la derecha).
    '''

    @property
    @abstractmethod
    def states(self) -> frozenset[str]:
        '''Estados que tienen dibujo propio.'''

    @property
    def weapon_part(self) -> str | None:
        '''Nombre de la pieza que dibuja el arma, para esconderla mientras se ataca (``None``: no hay pieza
        propia del arma; por ejemplo, una hoja de frames donde el arma va dentro del dibujo).'''
        return None

    @property
    def guard_part(self) -> str | None:
        '''Nombre de la pieza que dibuja el arma EN LA MANO mientras rebate (``None``: no hay).'''
        return None

    @property
    def guard_ends(self) -> tuple[Point, Point] | None:
        '''Pomo y púas del arma en la mano, medidos en el PNG de ``guard_part`` (para que los efectos la sigan).'''
        return None

    @abstractmethod
    def build(self, hitbox : Vector2, resolver : StateResolver) -> Visual:
        '''Un ``Visual`` nuevo para una entidad con una hitbox de tamaño ``hitbox``.'''


class SheetAppearance(Appearance):
    '''Un ``Graphic`` (cuadros sueltos o animación de una hoja) por estado.'''

    graphics : dict[str, Graphic]

    def __init__(self, graphics : dict[str, Graphic]) -> None:
        self.graphics = graphics

    @property
    @override
    def states(self) -> frozenset[str]:
        return frozenset(self.graphics)

    @override
    def build(self, hitbox : Vector2, resolver : StateResolver) -> Visual:
        # Alinea el dibujo con el centro y el borde inferior de la hitbox
        first = self.graphics[resolver.default].frame_at(0.0)
        offset = Vector2((hitbox.x - first.get_width()) / 2, hitbox.y - first.get_height())
        return StateVisual(self.graphics, resolver, offset)


class SkeletonAppearance(Appearance):
    '''Un esqueleto por piezas con un clip de animación por estado.

    El alto en pantalla sale de la hitbox: la silueta de reposo (del pelo a la suela) mide
    ``hitbox.y * height_ratio``. Las piezas se escalan una sola vez, al armar el visual.

    ``weapon`` es el nombre del hueso que dibuja el arma (``None`` si el esqueleto no lleva una): el
    ``Player`` lo oculta mientras ataca (``weapon_part``). ``guard`` es el del arma en la mano, que solo
    se ve mientras rebate (``guard_part``).
    '''

    rig : RigSpec
    clips : dict[str, AnimationClip]
    assets : AssetManager
    height_ratio : float
    weapon : str | None
    guard : str | None
    ends : tuple[Point, Point] | None

    def __init__(
            self,
            rig : RigSpec,
            clips : dict[str, AnimationClip],
            assets : AssetManager,
            height_ratio : float = 1.0,
            weapon : str | None = None,
            guard : str | None = None,
            guard_ends : tuple[Point, Point] | None = None
        ) -> None:
        self.rig = rig
        self.clips = clips
        self.assets = assets
        self.height_ratio = height_ratio
        self.weapon = weapon
        self.guard = guard
        self.ends = guard_ends

    @property
    @override
    def weapon_part(self) -> str | None:
        return self.weapon

    @property
    @override
    def guard_part(self) -> str | None:
        return self.guard

    @property
    @override
    def guard_ends(self) -> tuple[Point, Point] | None:
        return self.ends

    @property
    @override
    def states(self) -> frozenset[str]:
        return frozenset(self.clips)

    @override
    def build(self, hitbox : Vector2, resolver : StateResolver) -> Visual:
        skeleton = Skeleton.load(self.rig, self.assets, hitbox.y * self.height_ratio)
        animator = Animator(self.clips, resolver.default)
        return SkeletonVisual(skeleton, animator, resolver, Vector2(hitbox.x / 2, hitbox.y))
