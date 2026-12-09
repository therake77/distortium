from __future__ import annotations

from distortium.animation.clip import AnimationClip
from distortium.animation.pose import Pose


class Animator:
    '''Reproduce los clips de un esqueleto y funde uno con otro al cambiar.

    Guarda el tiempo del clip actual. ``play`` cambia de clip: la pose que se estaba mostrando se
    congela y se mezcla con el clip nuevo durante su ``blend_in`` (así no hay saltos de pose al pasar,
    por ejemplo, de correr a saltar). El estado vive aquí y no en el ``Skeleton``: un mismo esqueleto
    cargado puede dibujar a varias entidades, cada una con su ``Animator``.
    '''

    clips : dict[str, AnimationClip]
    clip : AnimationClip
    time : float
    _blend_from : Pose | None       # pose congelada al cambiar de clip
    _blend_time : float             # cuánto lleva el fundido actual

    def __init__(self, clips : dict[str, AnimationClip], initial : str) -> None:
        if initial not in clips:
            raise ValueError(f"[Animator]: no hay clip {initial!r}")
        self.clips = clips
        self.clip = clips[initial]
        self.time = 0.0
        self._blend_from = None
        self._blend_time = 0.0

    def play(self, name : str, restart : bool = False) -> None:
        '''Pasa al clip ``name`` desde su inicio. Si ya es el actual no hace nada (salvo ``restart``).'''
        if name == self.clip.name and not restart:
            return
        self._blend_from = self.pose
        self._blend_time = 0.0
        self.clip = self.clips[name]
        self.time = 0.0

    def update(self, dt : float) -> None:
        self.time += dt
        if self._blend_from is not None:
            self._blend_time += dt
            if self._blend_time >= self.clip.blend_in:
                self._blend_from = None

    @property
    def pose(self) -> Pose:
        '''La pose a dibujar ahora (con el fundido aplicado si hay uno en curso).'''
        pose = self.clip.sample(self.time)
        if self._blend_from is None or self.clip.blend_in <= 0:
            return pose
        t = self._blend_time / self.clip.blend_in
        return Pose.lerp(self._blend_from, pose, t * t * (3 - 2 * t))
