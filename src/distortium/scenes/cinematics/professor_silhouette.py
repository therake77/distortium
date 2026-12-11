from __future__ import annotations

from dataclasses import replace

from distortium.animation.rig import RigSpec
from distortium.levels.professor_rig import ProfessorRig
from distortium.render.renderer import Color


class ProfessorSilhouette:
    '''El profesor en silueta: su propio rig (``ProfessorRig.spec()``) con todas las piezas teñidas de
    negro, y sin el diapasón (en la historia todavía no lo tiene: esos huesos no se dibujan). Lo usan las
    viñetas de ``VignetteScene`` y el pasillo de las cinemáticas, así la silueta es la misma en las dos.'''

    TINT : Color = (0, 0, 0)
    HIDDEN_PARTS : frozenset[str] = frozenset({ProfessorRig.WEAPON, ProfessorRig.WEAPON_HAND})

    @classmethod
    def rig(cls) -> RigSpec:
        '''El rig del profesor con todas las piezas teñidas de negro.'''
        rig = ProfessorRig.spec()
        return RigSpec(rig.name, tuple(replace(bone, tint=cls.TINT) for bone in rig.bones))
