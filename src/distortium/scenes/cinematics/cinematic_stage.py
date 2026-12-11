from __future__ import annotations

import pygame
from pygame import Surface

from distortium.animation.clip import AnimationClip
from distortium.animation.pose import Pose
from distortium.animation.skeleton import Skeleton
from distortium.levels.professor_clips import ProfessorClips
from distortium.scenes.cinematics.professor_silhouette import ProfessorSilhouette
from distortium.shared.asset_manager import AssetManager


class CinematicStage:
    '''Lo que comparten los planos de una escena mientras se dibujan: los PNG ya escalados, el esqueleto
    del profesor y sus clips. Lo crea cada escena una vez (los planos y las capas no guardan nada: son
    datos), así dos escenas no se pisan las cachés y los ``Surface`` viven mientras la escena exista.

    Escalar con ``smoothscale`` cuesta CPU: cada imagen se escala una sola vez por tamaño. El esqueleto
    se arma una vez por altura, con la silueta negra de ``ProfessorSilhouette``.
    '''

    assets : AssetManager
    _scaled : dict[tuple[str, int, int], Surface]
    _skeletons : dict[int, Skeleton]
    _clips : dict[str, AnimationClip] | None

    def __init__(self, assets : AssetManager) -> None:
        self.assets = assets
        self._scaled = {}
        self._skeletons = {}
        self._clips = None

    def has(self, name : str) -> bool:
        '''¿Existe ``name`` (un archivo o una carpeta) en la carpeta de assets?'''
        return (self.assets.root / name).exists()

    def scaled(self, name : str, height : int) -> Surface:
        '''La imagen a ``height`` px de alto, con el ancho proporcional.'''
        raw = self.assets.load_image(name)
        return self.scaled_to(name, max(1, round(raw.get_width() * height / raw.get_height())), height)

    def scaled_to(self, name : str, width : int, height : int) -> Surface:
        '''La imagen estirada a ``width`` x ``height`` px.'''
        key = (name, width, height)
        image = self._scaled.get(key)
        if image is None:
            raw = self.assets.load_image(name)
            size = (max(1, width), max(1, height))
            image = raw if raw.get_size() == size else pygame.transform.smoothscale(raw, size)
            self._scaled[key] = image
        return image

    def skeleton(self, height : float) -> Skeleton:
        '''El profesor en silueta, con ``height`` px de alto.'''
        key = round(height)
        skeleton = self._skeletons.get(key)
        if skeleton is None:
            skeleton = Skeleton.load(ProfessorSilhouette.rig(), self.assets, key)
            self._skeletons[key] = skeleton
        return skeleton

    @property
    def clips(self) -> dict[str, AnimationClip]:
        '''Los clips de ``ProfessorClips`` por nombre (se arman la primera vez que se piden).'''
        if self._clips is None:
            self._clips = ProfessorClips.all()
        return self._clips

    def pose(self, clip : str, time : float) -> Pose:
        return self.clips[clip].sample(time)
