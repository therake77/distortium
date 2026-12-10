from __future__ import annotations

from abc import ABC, abstractmethod
from typing import override

from pygame import Vector2

from distortium.animation.animator import Animator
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
        '''Nombre de la pieza que dibuja el arma a la espalda (``None`` si no tiene).'''
        return None

    @property
    def weapon_hand_part(self) -> str | None:
        '''Nombre de la pieza que dibuja el arma en la mano (``None`` si no tiene).'''
        return None

    @property
    def weapon_glow_part(self) -> str | None:
        '''Nombre de la pieza que dibuja el brillo del arma afinada (``None`` si no tiene).'''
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
    ``Player`` lo oculta mientras ataca (``weapon_part``).
    '''

    rig : RigSpec
    clips : dict[str, AnimationClip]
    assets : AssetManager
    height_ratio : float
    weapon : str | None
    weapon_hand : str | None
    weapon_glow : str | None

    def __init__(
            self,
            rig : RigSpec,
            clips : dict[str, AnimationClip],
            assets : AssetManager,
            height_ratio : float = 1.0,
            weapon : str | None = None,
            weapon_hand : str | None = None,
            weapon_glow : str | None = None
        ) -> None:
        self.rig = rig
        self.clips = clips
        self.assets = assets
        self.height_ratio = height_ratio
        self.weapon = weapon
        self.weapon_hand = weapon_hand
        self.weapon_glow = weapon_glow

    @property
    @override
    def weapon_part(self) -> str | None:
        return self.weapon

    @property
    @override
    def weapon_hand_part(self) -> str | None:
        return self.weapon_hand

    @property
    @override
    def weapon_glow_part(self) -> str | None:
        return self.weapon_glow

    @property
    @override
    def states(self) -> frozenset[str]:
        return frozenset(self.clips)

    @override
    def build(self, hitbox : Vector2, resolver : StateResolver) -> Visual:
        skeleton = Skeleton.load(self.rig, self.assets, hitbox.y * self.height_ratio)
        animator = Animator(self.clips, resolver.default)
        return SkeletonVisual(skeleton, animator, resolver, Vector2(hitbox.x / 2, hitbox.y))
