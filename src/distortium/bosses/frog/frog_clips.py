from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.frog.frog_rig import FrogRig as R
from distortium.bosses.frog.frog_tuning import FrogTuning as T


class FrogClips:
    '''Animaciones de la rana: un clip por estado (los nombres son las constantes de esta clase).

    Se arman con las poses de referencia del pack (``PoseLibrary``: ``idle``, ``salto_carga``,
    ``salto_aire``, ``lengua_anticipa``, ``lengua_golpe``, ``croar``, ``tapar_cielo``, ``de_espaldas``) y
    variantes con ``with_angles`` (respirar, el saco que se infla, el pataleo de espaldas), en lugar de
    escribir todos los ángulos a mano como el tigre.

    Los tiempos de los ataques salen de ``FrogTuning``, así la anticipación dibujada coincide con la del
    comportamiento.
    '''

    IDLE : str = "idle"
    JUMP_LOAD : str = "jump_load"
    JUMP_AIR : str = "jump_air"
    TONGUE_WINDUP : str = "tongue_windup"
    TONGUE_STRIKE : str = "tongue_strike"
    CROAK : str = "croak"
    COVER_SKY : str = "cover_sky"
    ON_BACK : str = "on_back"
    DISSOLVE : str = "dissolve"

    IDLE_PERIOD : float = 1.76              # una respiración
    CROAK_PULSE_PERIOD : float = 0.45       # el saco se infla y se desinfla
    ON_BACK_PERIOD : float = 0.9            # pataleo de espaldas
    ON_BACK_TURN : float = 160.0            # grados que gira el cuerpo para quedar panza arriba

    @classmethod
    def all(cls, library : PoseLibrary | None = None) -> dict[str, AnimationClip]:
        lib = library if library is not None else R.poses()
        clips = [
            cls.idle(lib), cls.jump_load(lib), cls.jump_air(lib), cls.tongue_windup(lib), cls.tongue_strike(lib),
            cls.croak(lib), cls.cover_sky(lib), cls.on_back(lib), cls.dissolve(lib),
        ]
        return {clip.name: clip for clip in clips}

    @staticmethod
    def _shifted(pose : Pose, **deltas : float) -> Pose:
        '''``pose`` con ``deltas`` grados sumados a los huesos dados.'''
        return pose.with_angles(**{bone: pose.angle(bone) + delta for bone, delta in deltas.items()})

    @classmethod
    def idle(cls, lib : PoseLibrary) -> AnimationClip:
        '''Respira: el cuerpo y la cabeza suben apenas y el saco vocal se llena.'''
        base = lib.pose("idle")
        inhale = cls._shifted(base, **{R.BODY: 2.0, R.HEAD: 2.0, R.VOCAL_SAC: 8.0})
        return AnimationClip(cls.IDLE, [Keyframe(0.0, base), Keyframe(cls.IDLE_PERIOD / 2, inhale)],
                             cls.IDLE_PERIOD, blend_in=0.16)

    @classmethod
    def jump_load(cls, lib : PoseLibrary) -> AnimationClip:
        '''Se carga en las patas antes del salto aplastante (dura lo que la anticipación).'''
        coil = lib.pose("salto_carga")
        w = T.SLAM_WINDUP
        return AnimationClip(cls.JUMP_LOAD, [Keyframe(0.0, lib.pose("idle")), Keyframe(w * 0.65, coil), Keyframe(w, coil)],
                             w, loop=False, blend_in=0.08)

    @classmethod
    def jump_air(cls, lib : PoseLibrary) -> AnimationClip:
        '''En el aire: sube estirada y baja con la cabeza hacia el suelo.'''
        up = lib.pose("salto_aire", grounded=0.0)
        drop = cls._shifted(up, **{R.BODY: -14.0, R.HEAD: -8.0})
        return AnimationClip(cls.JUMP_AIR, [Keyframe(0.0, up), Keyframe(0.55, drop)], 0.55, loop=False, blend_in=0.08)

    @classmethod
    def tongue_windup(cls, lib : PoseLibrary) -> AnimationClip:
        '''Echa la cabeza atrás y abre la boca antes de la lengua.'''
        windup = lib.pose("lengua_anticipa")
        hold = cls._shifted(windup, **{R.HEAD: 4.0, R.JAW: -6.0})
        w = T.TONGUE_WINDUP
        return AnimationClip(cls.TONGUE_WINDUP,
                             [Keyframe(0.0, lib.pose("idle")), Keyframe(w * 0.7, windup), Keyframe(w, hold)],
                             w, loop=False, blend_in=0.08)

    @classmethod
    def tongue_strike(cls, lib : PoseLibrary) -> AnimationClip:
        '''Dispara la lengua y la recoge.'''
        strike = lib.pose("lengua_golpe")
        d = T.TONGUE_STRIKE_TIME + T.TONGUE_RETRACT_TIME
        return AnimationClip(cls.TONGUE_STRIKE,
                             [Keyframe(0.0, lib.pose("lengua_anticipa")), Keyframe(T.TONGUE_STRIKE_TIME * 0.6, strike),
                              Keyframe(d, strike)],
                             d, loop=False, blend_in=0.05)

    @classmethod
    def croak(cls, lib : PoseLibrary) -> AnimationClip:
        '''Croa: el saco vocal late inflándose.'''
        pose = lib.pose("croar")
        swollen = cls._shifted(pose, **{R.VOCAL_SAC: 28.0, R.HEAD: 6.0, R.JAW: -10.0})
        return AnimationClip(cls.CROAK, [Keyframe(0.0, pose), Keyframe(cls.CROAK_PULSE_PERIOD / 2, swollen)],
                             cls.CROAK_PULSE_PERIOD, blend_in=0.1)

    @classmethod
    def cover_sky(cls, lib : PoseLibrary) -> AnimationClip:
        '''Fase 2: sube y abre los brazos para tapar el círculo de cielo.'''
        cover = lib.pose("tapar_cielo", grounded=0.0)
        spread = cls._shifted(cover, **{R.ARM_UPPER_NEAR: 8.0, R.ARM_UPPER_FAR: 8.0})
        return AnimationClip(cls.COVER_SKY,
                             [Keyframe(0.0, lib.pose("salto_aire", grounded=0.0)), Keyframe(0.25, cover), Keyframe(0.85, spread)],
                             0.85, loop=False, blend_in=0.08)

    @classmethod
    def _belly_up(cls, lib : PoseLibrary) -> Pose:
        return cls._shifted(lib.pose("de_espaldas"), **{R.BODY: cls.ON_BACK_TURN})

    @classmethod
    def on_back(cls, lib : PoseLibrary) -> AnimationClip:
        '''De espaldas, pataleando: la ventana para castigar.'''
        flipped = cls._shifted(cls._belly_up(lib), **{R.ARM_UPPER_NEAR: 20.0, R.THIGH_NEAR: -16.0})
        wiggle = cls._shifted(flipped, **{R.ARM_UPPER_NEAR: -18.0, R.THIGH_NEAR: 14.0})
        return AnimationClip(cls.ON_BACK, [Keyframe(0.0, flipped), Keyframe(cls.ON_BACK_PERIOD / 2, wiggle)],
                             cls.ON_BACK_PERIOD, blend_in=0.1)

    @classmethod
    def dissolve(cls, lib : PoseLibrary) -> AnimationClip:
        '''Panza arriba, la cabeza cae y la boca se cierra mientras se deshace en niebla.'''
        start = cls._belly_up(lib)
        end = start.with_angles(**{R.HEAD: lib.pose("de_espaldas").angle(R.HEAD) - 12.0, R.JAW: 0.0})
        return AnimationClip(cls.DISSOLVE, [Keyframe(0.0, start), Keyframe(T.DISSOLVE_TIME, end)],
                             T.DISSOLVE_TIME, loop=False, blend_in=0.15)
