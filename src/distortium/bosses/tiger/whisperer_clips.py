from typing import ClassVar

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.tiger.whisperer_rig import WhispererRig as R


class WhispererClips:
    '''Animaciones de la figura que susurra construidas desde las poses de referencia del rig pack.'''

    WHISPER : str = "whisper"
    HURT : str = "hurt"
    DIE : str = "die"

    WHISPER_PERIOD : float = 1.4
    HURT_TIME : float = 0.35
    DIE_TIME : float = 1.0

    FAR_CROUCH : ClassVar[dict[str, float]] = {
        R.LEG_UPPER_FAR: 108.0,
        R.LEG_LOWER_FAR: -118.0,
        R.FOOT_FAR: 10.0,
        R.ARM_UPPER_FAR: 22.0,
        R.ARM_LOWER_FAR: 18.0,
        R.HAND_FAR: 8.0,
    }

    _lib : PoseLibrary | None = None

    @classmethod
    def library(cls) -> PoseLibrary:
        if cls._lib is None:
            cls._lib = PoseLibrary(R.pack(), angle_sign=-1.0)
        return cls._lib

    @classmethod
    def _crouch(cls, **overrides : float) -> Pose:
        base = cls.library().pose("agachado_idle")
        return base.with_angles(**{**cls.FAR_CROUCH, **overrides})

    @classmethod
    def _from_ref(cls, name : str, **overrides : float) -> Pose:
        crouch = cls._crouch()
        ref = cls.library().pose(name)
        return Pose({**crouch.angles, **ref.angles, **overrides})

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [cls.whisper(), cls.hurt(), cls.die()]
        return {clip.name: clip for clip in clips}

    @classmethod
    def whisper(cls) -> AnimationClip:
        idle = cls._crouch()
        anticipa = cls._from_ref("susurro_anticipa")
        emision = cls._from_ref("susurro_emision")
        p = cls.WHISPER_PERIOD
        return AnimationClip(
            cls.WHISPER,
            [
                Keyframe(0.0, idle),
                Keyframe(p * 0.35, anticipa),
                Keyframe(p * 0.68, emision),
            ],
            p,
            blend_in=0.15,
        )

    @classmethod
    def hurt(cls) -> AnimationClip:
        idle = cls._crouch()
        hit = cls._from_ref("retroceso_golpe")
        return AnimationClip(
            cls.HURT,
            [Keyframe(0.0, idle), Keyframe(0.08, hit), Keyframe(cls.HURT_TIME, idle)],
            cls.HURT_TIME,
            loop=False,
            blend_in=0.03,
        )

    @classmethod
    def die(cls) -> AnimationClip:
        idle = cls._crouch()
        recoil = cls._from_ref("retroceso_golpe")
        fold = cls._from_ref(
            "desvanecer_niebla",
            **{
                R.LEG_UPPER_NEAR: 124.0,
                R.LEG_LOWER_NEAR: -134.0,
                R.LEG_UPPER_FAR: 118.0,
                R.LEG_LOWER_FAR: -128.0,
            },
        )
        return AnimationClip(
            cls.DIE,
            [Keyframe(0.0, idle), Keyframe(0.12, recoil), Keyframe(cls.DIE_TIME, fold)],
            cls.DIE_TIME,
            loop=False,
            blend_in=0.03,
        )
