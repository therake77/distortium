from __future__ import annotations

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.frog.frog_rig import FrogRig as R
from distortium.bosses.frog.frog_tuning import FrogTuning as T


class FrogClips:
    '''Clips de animación de la rana construidos desde ``PoseLibrary`` de ``rig_rana.json``.'''

    IDLE : str = "idle"
    JUMP_LOAD : str = "jump_load"
    JUMP_AIR : str = "jump_air"
    TONGUE_WINDUP : str = "tongue_windup"
    TONGUE_STRIKE : str = "tongue_strike"
    CROAK : str = "croak"
    COVER_SKY : str = "cover_sky"
    ON_BACK : str = "on_back"
    DISSOLVE : str = "dissolve"

    IDLE_PERIOD : float = 1.76
    CROAK_PULSE_PERIOD : float = 0.45
    ON_BACK_PERIOD : float = 0.9

    @classmethod
    def all(cls, library : PoseLibrary | None = None) -> dict[str, AnimationClip]:
        lib = library if library is not None else R.poses()
        clips = [
            cls.idle(lib),
            cls.jump_load(lib),
            cls.jump_air(lib),
            cls.tongue_windup(lib),
            cls.tongue_strike(lib),
            cls.croak(lib),
            cls.cover_sky(lib),
            cls.on_back(lib),
            cls.dissolve(lib),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def idle(cls, lib : PoseLibrary) -> AnimationClip:
        base = lib.pose("idle", grounded=1.0)
        inhale = base.with_angles(**{
            R.BODY: base.angle(R.BODY) + 2.0,
            R.HEAD: base.angle(R.HEAD) + 2.0,
            R.VOCAL_SAC: base.angle(R.VOCAL_SAC) + 8.0,
        })
        half = cls.IDLE_PERIOD / 2.0
        return AnimationClip(cls.IDLE, [Keyframe(0.0, base), Keyframe(half, inhale)], cls.IDLE_PERIOD, blend_in=0.16)

    @classmethod
    def jump_load(cls, lib : PoseLibrary) -> AnimationClip:
        start = lib.pose("idle", grounded=1.0)
        coil = lib.pose("salto_carga", grounded=1.0)
        w = T.SLAM_WINDUP
        return AnimationClip(
            cls.JUMP_LOAD,
            [Keyframe(0.0, start), Keyframe(w * 0.65, coil), Keyframe(w, coil)],
            w,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def jump_air(cls, lib : PoseLibrary) -> AnimationClip:
        up = lib.pose("salto_aire", grounded=0.0)
        drop = up.with_angles(**{
            R.BODY: up.angle(R.BODY) - 14.0,
            R.HEAD: up.angle(R.HEAD) - 8.0,
        })
        return AnimationClip(
            cls.JUMP_AIR,
            [Keyframe(0.0, up), Keyframe(0.55, drop)],
            0.55,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def tongue_windup(cls, lib : PoseLibrary) -> AnimationClip:
        start = lib.pose("idle", grounded=1.0)
        windup = lib.pose("lengua_anticipa", grounded=1.0)
        hold = windup.with_angles(**{R.HEAD: windup.angle(R.HEAD) + 4.0, R.JAW: windup.angle(R.JAW) - 6.0})
        w = T.TONGUE_WINDUP
        return AnimationClip(
            cls.TONGUE_WINDUP,
            [Keyframe(0.0, start), Keyframe(w * 0.7, windup), Keyframe(w, hold)],
            w,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def tongue_strike(cls, lib : PoseLibrary) -> AnimationClip:
        windup = lib.pose("lengua_anticipa", grounded=1.0)
        strike = lib.pose("lengua_golpe", grounded=1.0)
        d = T.TONGUE_STRIKE_TIME + T.TONGUE_RETRACT_TIME
        return AnimationClip(
            cls.TONGUE_STRIKE,
            [Keyframe(0.0, windup), Keyframe(T.TONGUE_STRIKE_TIME * 0.6, strike), Keyframe(d, strike)],
            d,
            loop=False,
            blend_in=0.05,
        )

    @classmethod
    def croak(cls, lib : PoseLibrary) -> AnimationClip:
        pose = lib.pose("croar", grounded=1.0)
        swollen = pose.with_angles(**{
            R.VOCAL_SAC: pose.angle(R.VOCAL_SAC) + 28.0,
            R.HEAD: pose.angle(R.HEAD) + 6.0,
            R.JAW: pose.angle(R.JAW) - 10.0,
        })
        half = cls.CROAK_PULSE_PERIOD / 2.0
        return AnimationClip(
            cls.CROAK,
            [Keyframe(0.0, pose), Keyframe(half, swollen)],
            cls.CROAK_PULSE_PERIOD,
            blend_in=0.1,
        )

    @classmethod
    def cover_sky(cls, lib : PoseLibrary) -> AnimationClip:
        air = lib.pose("salto_aire", grounded=0.0)
        cover = lib.pose("tapar_cielo", grounded=0.0)
        spread = cover.with_angles(**{
            R.ARM_UPPER_NEAR: cover.angle(R.ARM_UPPER_NEAR) + 8.0,
            R.ARM_UPPER_FAR: cover.angle(R.ARM_UPPER_FAR) + 8.0,
        })
        return AnimationClip(
            cls.COVER_SKY,
            [Keyframe(0.0, air), Keyframe(0.25, cover), Keyframe(0.85, spread)],
            0.85,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def on_back(cls, lib : PoseLibrary) -> AnimationClip:
        base = lib.pose("de_espaldas", grounded=1.0)
        flipped = base.with_angles(**{
            R.BODY: base.angle(R.BODY) + 160.0,
            R.ARM_UPPER_NEAR: base.angle(R.ARM_UPPER_NEAR) + 20.0,
            R.THIGH_NEAR: base.angle(R.THIGH_NEAR) - 16.0,
        })
        wiggle = flipped.with_angles(**{
            R.ARM_UPPER_NEAR: flipped.angle(R.ARM_UPPER_NEAR) - 18.0,
            R.THIGH_NEAR: flipped.angle(R.THIGH_NEAR) + 14.0,
        })
        half = cls.ON_BACK_PERIOD / 2.0
        return AnimationClip(
            cls.ON_BACK,
            [Keyframe(0.0, flipped), Keyframe(half, wiggle)],
            cls.ON_BACK_PERIOD,
            blend_in=0.1,
        )

    @classmethod
    def dissolve(cls, lib : PoseLibrary) -> AnimationClip:
        base = lib.pose("de_espaldas", grounded=1.0)
        start = base.with_angles(**{R.BODY: base.angle(R.BODY) + 160.0})
        end = start.with_angles(**{R.HEAD: base.angle(R.HEAD) - 12.0, R.JAW: 0.0})
        return AnimationClip(
            cls.DISSOLVE,
            [Keyframe(0.0, start), Keyframe(T.DISSOLVE_TIME, end)],
            T.DISSOLVE_TIME,
            loop=False,
            blend_in=0.15,
        )
