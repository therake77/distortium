from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.chest.chest_rig import ChestRig as R
from distortium.bosses.chest.chest_tuning import ChestTuning as T


class ChestClips:
    '''Animaciones del cofre: un clip por estado (los nombres son las constantes de esta clase).

    Se arman sobre las poses de referencia del pack (``ChestRig.poses``: ``idle``, ``boca_abierta``,
    ``mordida_anticipa``, ``mordida_golpe``, ``lluvia_gemas``, ``fase2_corona``) con ajustes de ángulo
    por hueso encima. Los tiempos de los ataques salen de ``ChestTuning``, así la anticipación dibujada
    coincide con la del comportamiento.
    '''

    IDLE : str = "idle"
    OPEN : str = "open"
    BITE_WINDUP : str = "bite_windup"
    BITE : str = "bite"
    GEM_RAIN : str = "gem_rain"
    PHASE2 : str = "phase2"
    STUNNED : str = "stunned"
    DISSOLVE : str = "dissolve"

    IDLE_PERIOD : float = 1.6           # una respiración cerrado
    OPEN_PERIOD : float = 1.2           # el latido de la tapa abierta
    STUN_PERIOD : float = 0.5           # el temblor del aturdido

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        poses = R.poses()
        clips = [
            cls.idle(poses), cls.open_mouth(poses), cls.bite_windup(poses), cls.bite(poses),
            cls.gem_rain(poses), cls.phase2(poses), cls.stunned(poses), cls.dissolve(poses),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def idle(cls, poses : PoseLibrary) -> AnimationClip:
        '''Cerrado, respirando: la tapa y los dientes de arriba se entreabren apenas.'''
        rest = poses.pose("idle")
        breathe = rest.with_angles(**{R.BOX_ROOT: 2.0, R.LID: 7.0, R.TEETH_UPPER: 10.0})
        return AnimationClip(cls.IDLE, [Keyframe(0.0, rest), Keyframe(cls.IDLE_PERIOD / 2, breathe)],
                             cls.IDLE_PERIOD, loop=True, blend_in=0.12)

    @classmethod
    def open_mouth(cls, poses : PoseLibrary) -> AnimationClip:
        '''Abierto, con la perla a la vista: la tapa late.'''
        wide = poses.pose("boca_abierta")
        pulse = wide.with_angles(**{R.LID: 38.0, R.TEETH_UPPER: 16.0})
        return AnimationClip(cls.OPEN, [Keyframe(0.0, wide), Keyframe(cls.OPEN_PERIOD / 2, pulse)],
                             cls.OPEN_PERIOD, loop=True, blend_in=0.10)

    @classmethod
    def bite_windup(cls, poses : PoseLibrary) -> AnimationClip:
        '''Se echa atrás con la tapa alta antes de morder (dura ``BITE_WINDUP``).'''
        rest = poses.pose("idle")
        cocked = poses.pose("mordida_anticipa")
        hold = cocked.with_angles(**{R.LID: 48.0, R.BOX_ROOT: -12.0})
        w = T.BITE_WINDUP
        return AnimationClip(cls.BITE_WINDUP, [Keyframe(0.0, rest), Keyframe(w * 0.65, cocked), Keyframe(w, hold)],
                             w, loop=False, blend_in=0.08)

    @classmethod
    def bite(cls, poses : PoseLibrary) -> AnimationClip:
        '''La tapa se cierra de golpe hacia adelante y vuelve.'''
        cocked = poses.pose("mordida_anticipa")
        snap = poses.pose("mordida_golpe")
        rest = poses.pose("idle")
        end = T.BITE_ACTIVE + T.BITE_RECOVER
        return AnimationClip(cls.BITE, [Keyframe(0.0, cocked), Keyframe(T.BITE_ACTIVE, snap), Keyframe(end, rest)],
                             end, loop=False, blend_in=0.04)

    @classmethod
    def gem_rain(cls, poses : PoseLibrary) -> AnimationClip:
        '''Abre la tapa hacia arriba y escupe gemas (o monedas).'''
        rest = poses.pose("idle")
        summon = poses.pose("lluvia_gemas")
        peak = summon.with_angles(**{R.LID: 32.0, R.CROWN_F2: 8.0})
        d = T.GEM_RAIN_TIME
        return AnimationClip(cls.GEM_RAIN, [Keyframe(0.0, rest), Keyframe(d * 0.4, summon),
                                            Keyframe(d * 0.75, peak), Keyframe(d, rest)],
                             d, loop=False, blend_in=0.08)

    @classmethod
    def phase2(cls, poses : PoseLibrary) -> AnimationClip:
        '''Se corona: se alza con la tapa alta y se asienta con la corona puesta.'''
        rest = poses.pose("idle")
        crown = poses.pose("fase2_corona")
        high = crown.with_angles(**{R.LID: 32.0, R.CROWN_F2: 6.0})
        d = T.PHASE2_TIME
        return AnimationClip(cls.PHASE2, [Keyframe(0.0, rest), Keyframe(d * 0.5, high), Keyframe(d, crown)],
                             d, loop=False, blend_in=0.10)

    @classmethod
    def stunned(cls, poses : PoseLibrary) -> AnimationClip:
        '''Aturdido: abierto y ladeado, temblando.'''
        a = poses.pose("boca_abierta").with_angles(**{R.BOX_ROOT: -6.0, R.LID: 40.0})
        b = a.with_angles(**{R.BOX_ROOT: -2.0, R.LID: 36.0})
        return AnimationClip(cls.STUNNED, [Keyframe(0.0, a), Keyframe(cls.STUN_PERIOD / 2, b)],
                             cls.STUN_PERIOD, loop=True, blend_in=0.06)

    @classmethod
    def dissolve(cls, poses : PoseLibrary) -> AnimationClip:
        '''Se desploma abierto mientras se deshace.'''
        start = poses.pose("boca_abierta")
        slump = start.with_angles(**{R.BOX_ROOT: -8.0, R.LID: 14.0, R.TEETH_UPPER: 4.0})
        d = T.DISSOLVE_TIME
        return AnimationClip(cls.DISSOLVE, [Keyframe(0.0, start), Keyframe(d, slump)], d, loop=False, blend_in=0.15)
