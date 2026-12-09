from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.bosses.tiger.whisperer_rig import WhispererRig as R


class WhispererClips:
    '''Animaciones de la figura que susurra (ver convenciones de ángulos en ``ProfessorClips``).

    Postura base: agachada sobre las rodillas, inclinada hacia adelante, con la mano cercana junto a la
    boca (como en el concepto ``art_source/piso1/n1_susurrante.png``) y el otro brazo colgando.
    '''

    WHISPER : str = "whisper"
    HURT : str = "hurt"
    DIE : str = "die"

    CROUCH : dict[str, float] = {
        R.TORSO: -28, R.HEAD: -6,
        R.ARM_NEAR: 52, R.FOREARM_NEAR: 132, R.ARM_FAR: 26, R.FOREARM_FAR: 12,
        R.THIGH_NEAR: 62, R.SHIN_NEAR: -88, R.THIGH_FAR: 52, R.SHIN_FAR: -80,
    }

    WHISPER_PERIOD : float = 1.4
    HURT_TIME : float = 0.35
    DIE_TIME : float = 1.0

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [cls.whisper(), cls.hurt(), cls.die()]
        return {clip.name: clip for clip in clips}

    @classmethod
    def _pose(cls, **angles : float) -> Pose:
        return Pose({**cls.CROUCH, **angles})

    @classmethod
    def whisper(cls) -> AnimationClip:
        '''Susurra en bucle: la cabeza se adelanta hacia la mano y vuelve, el torso acompaña apenas.'''
        a = cls._pose()
        b = cls._pose(**{R.TORSO: -32, R.HEAD: -14, R.ARM_NEAR: 56, R.FOREARM_NEAR: 128, R.ARM_FAR: 30})
        half = cls.WHISPER_PERIOD / 2
        return AnimationClip(cls.WHISPER, [Keyframe(0.0, a), Keyframe(half, b)], cls.WHISPER_PERIOD, blend_in=0.15)

    @classmethod
    def hurt(cls) -> AnimationClip:
        '''Recibe un golpe: se echa atrás y la mano se aparta de la boca (el susurro se corta).'''
        hit = cls._pose(**{R.TORSO: -6, R.HEAD: 18, R.ARM_NEAR: 70, R.FOREARM_NEAR: 60, R.ARM_FAR: -10})
        return AnimationClip(cls.HURT, [Keyframe(0.0, cls._pose()), Keyframe(0.08, hit), Keyframe(cls.HURT_TIME, cls._pose())],
                             cls.HURT_TIME, loop=False, blend_in=0.03)

    @classmethod
    def die(cls) -> AnimationClip:
        '''Muere: se encoge sobre sí misma y se dobla hacia adelante hasta quedar hecha un ovillo
        (la transparencia la pone el código).'''
        recoil = cls._pose(**{R.TORSO: -4, R.HEAD: 24, R.ARM_NEAR: 40, R.FOREARM_NEAR: 40, R.ARM_FAR: -16})
        fold = cls._pose(**{
            R.TORSO: -70, R.HEAD: -30, R.ARM_NEAR: 60, R.FOREARM_NEAR: 40, R.ARM_FAR: 50, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 78, R.SHIN_NEAR: -116, R.THIGH_FAR: 72, R.SHIN_FAR: -110,
        })
        d = cls.DIE_TIME
        return AnimationClip(cls.DIE, [Keyframe(0.0, cls._pose()), Keyframe(0.12, recoil), Keyframe(d, fold)],
                             d, loop=False, blend_in=0.03)
