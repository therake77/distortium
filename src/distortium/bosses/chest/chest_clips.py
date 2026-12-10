from __future__ import annotations

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.chest.chest_rig import ChestRig as R
from distortium.bosses.chest.chest_tuning import ChestTuning as T


class ChestClips:
    '''Clips de animación de El Cofre construidos sobre ``PoseLibrary`` desde ``rig_cofre.json``.'''

    IDLE : str = "idle"
    OPEN : str = "open"
    BITE_WINDUP : str = "bite_windup"
    BITE : str = "bite"
    GEM_RAIN : str = "gem_rain"
    PHASE2 : str = "phase2"
    STUNNED : str = "stunned"
    DISSOLVE : str = "dissolve"

    IDLE_PERIOD : float = 2.0
    OPEN_PERIOD : float = 1.2
    STUN_PERIOD : float = 0.5

    @classmethod
    def library(cls) -> PoseLibrary:
        return PoseLibrary(R.pack())

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        lib = cls.library()
        clips = [
            cls.idle(lib),
            cls.open_mouth(lib),
            cls.bite_windup(lib),
            cls.bite(lib),
            cls.gem_rain(lib),
            cls.phase2(lib),
            cls.stunned(lib),
            cls.dissolve(lib),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def idle(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        breathe = rest.with_angles(**{R.BOX_ROOT: 2.0, R.LID: 7.0, R.TEETH_UPPER: 10.0})
        return AnimationClip(
            cls.IDLE,
            [Keyframe(0.0, rest), Keyframe(cls.IDLE_PERIOD / 2, breathe)],
            cls.IDLE_PERIOD,
            loop=True,
            blend_in=0.12,
        )

    @classmethod
    def open_mouth(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        wide = poses.pose("boca_abierta")
        pulse = wide.with_angles(**{R.LID: 38.0, R.TEETH_UPPER: 16.0})
        return AnimationClip(
            cls.OPEN,
            [Keyframe(0.0, wide), Keyframe(cls.OPEN_PERIOD / 2, pulse)],
            cls.OPEN_PERIOD,
            loop=True,
            blend_in=0.10,
        )

    @classmethod
    def bite_windup(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        anticipa = poses.pose("mordida_anticipa")
        hold = anticipa.with_angles(**{R.LID: 48.0, R.BOX_ROOT: -12.0})
        w = T.BITE_WINDUP
        return AnimationClip(
            cls.BITE_WINDUP,
            [Keyframe(0.0, rest), Keyframe(w * 0.65, anticipa), Keyframe(w, hold)],
            w,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def bite(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        anticipa = poses.pose("mordida_anticipa")
        snap = poses.pose("mordida_golpe")
        rest = poses.pose("idle")
        end = T.BITE_ACTIVE + T.BITE_RECOVER
        return AnimationClip(
            cls.BITE,
            [Keyframe(0.0, anticipa), Keyframe(T.BITE_ACTIVE, snap), Keyframe(end, rest)],
            end,
            loop=False,
            blend_in=0.04,
        )

    @classmethod
    def gem_rain(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        summon = poses.pose("lluvia_gemas")
        peak = summon.with_angles(**{R.LID: 32.0, R.CROWN_F2: 8.0})
        d = T.GEM_RAIN_TIME
        return AnimationClip(
            cls.GEM_RAIN,
            [Keyframe(0.0, rest), Keyframe(d * 0.4, summon), Keyframe(d * 0.75, peak), Keyframe(d, rest)],
            d,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def phase2(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        crown = poses.pose("fase2_corona")
        high = crown.with_angles(**{R.LID: 32.0, R.CROWN_F2: 6.0})
        d = T.PHASE2_TIME
        return AnimationClip(
            cls.PHASE2,
            [Keyframe(0.0, rest), Keyframe(d * 0.5, high), Keyframe(d, crown)],
            d,
            loop=False,
            blend_in=0.10,
        )

    @classmethod
    def stunned(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        a = poses.pose("boca_abierta").with_angles(**{R.BOX_ROOT: -6.0, R.LID: 40.0})
        b = a.with_angles(**{R.BOX_ROOT: -2.0, R.LID: 36.0})
        return AnimationClip(
            cls.STUNNED,
            [Keyframe(0.0, a), Keyframe(cls.STUN_PERIOD / 2, b)],
            cls.STUN_PERIOD,
            loop=True,
            blend_in=0.06,
        )

    @classmethod
    def dissolve(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        start = poses.pose("boca_abierta")
        slump = start.with_angles(**{R.BOX_ROOT: -8.0, R.LID: 14.0, R.TEETH_UPPER: 4.0})
        d = T.DISSOLVE_TIME
        return AnimationClip(
            cls.DISSOLVE,
            [Keyframe(0.0, start), Keyframe(d, slump)],
            d,
            loop=False,
            blend_in=0.15,
        )
