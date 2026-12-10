from __future__ import annotations

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose_library import PoseLibrary
from distortium.entities.movement_state import MovementState
from distortium.levels.professor_rig import ProfessorRig as R
from distortium.shared.config import Config


class ProfessorClips:
    '''Animaciones del profesor adaptadas al rig de 15 huesos mediante ``PoseLibrary``.'''

    IDLE_PERIOD : float = 3.2
    RUN_PERIOD : float = 0.56
    PARRY_HIT : float = 0.05
    PARRY_HOLD : float = 0.18
    PARRY_END : float = 0.58

    @classmethod
    def library(cls) -> PoseLibrary:
        return PoseLibrary(R.pack())

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        lib = cls.library()
        clips = [
            cls.idle(lib),
            cls.run(lib),
            cls.jump(lib),
            cls.fall(lib),
            cls.wall_slide(lib),
            cls.parry(lib),
            cls.attack(lib),
            cls.attack_up(lib),
            cls.attack_down(lib),
            cls.hurt(lib),
            cls.dodge(lib),
            cls.combo_1(lib),
            cls.combo_2(lib),
            cls.combo_3(lib),
            cls.combo_4(lib),
            cls.carga_onda(lib),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def idle(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        exhale = poses.pose("idle")
        inhale = exhale.with_angles(**{
            R.TORSO: 1.0,
            R.HEAD: -1.0,
            R.ARM_NEAR: 11.0,
            R.FOREARM_NEAR: -12.0,
            R.ARM_FAR: 21.0,
            R.THIGH_NEAR: 10.0,
            R.SHIN_NEAR: -7.0,
            R.SKIRT: 5.0,
        })
        return AnimationClip(
            MovementState.IDLE,
            [Keyframe(0.0, exhale), Keyframe(cls.IDLE_PERIOD / 2, inhale)],
            cls.IDLE_PERIOD,
            loop=True,
            blend_in=0.15,
        )

    @classmethod
    def run(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        contact_a = poses.pose("correr_a")
        passing_a = contact_a.with_angles(**{
            R.TORSO: -14.0,
            R.THIGH_NEAR: -8.0,
            R.SHIN_NEAR: -14.0,
            R.THIGH_FAR: 10.0,
            R.SHIN_FAR: -78.0,
            R.ARM_NEAR: 14.0,
            R.FOREARM_NEAR: 46.0,
            R.ARM_FAR: 16.0,
            R.FOREARM_FAR: 44.0,
            R.SKIRT: -24.0,
        })
        contact_b = poses.pose("correr_b")
        passing_b = contact_b.with_angles(**{
            R.TORSO: -14.0,
            R.THIGH_FAR: -8.0,
            R.SHIN_FAR: -14.0,
            R.THIGH_NEAR: 10.0,
            R.SHIN_NEAR: -78.0,
            R.ARM_FAR: 14.0,
            R.FOREARM_FAR: 46.0,
            R.ARM_NEAR: 16.0,
            R.FOREARM_NEAR: 44.0,
            R.SKIRT: -26.0,
        })
        quarter = cls.RUN_PERIOD / 4
        return AnimationClip(
            MovementState.RUN,
            [
                Keyframe(0.0, contact_a),
                Keyframe(quarter, passing_a),
                Keyframe(2 * quarter, contact_b),
                Keyframe(3 * quarter, passing_b),
            ],
            cls.RUN_PERIOD,
            loop=True,
            blend_in=0.08,
        )

    @classmethod
    def jump(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rising = poses.pose("salto", grounded=0.0)
        takeoff = rising.with_angles(**{
            R.TORSO: -8.0,
            R.THIGH_NEAR: 28.0,
            R.SHIN_NEAR: -44.0,
            R.ARM_NEAR: 58.0,
            R.SKIRT: -8.0,
        })
        crest = rising.with_angles(**{R.SKIRT: -18.0})
        return AnimationClip(
            MovementState.JUMP,
            [Keyframe(0.0, takeoff), Keyframe(0.14, rising), Keyframe(0.22, crest)],
            0.22,
            loop=False,
            blend_in=0.06,
        )

    @classmethod
    def fall(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        base = poses.pose("caida", grounded=0.0)
        flutter = base.with_angles(**{
            R.ARM_NEAR: 100.0,
            R.FOREARM_NEAR: 26.0,
            R.ARM_FAR: -22.0,
            R.FOREARM_FAR: 26.0,
            R.THIGH_NEAR: 16.0,
            R.SHIN_NEAR: -22.0,
            R.SKIRT: -32.0,
        })
        return AnimationClip(
            MovementState.FALL,
            [Keyframe(0.0, base), Keyframe(0.3, flutter)],
            0.6,
            loop=True,
            blend_in=0.15,
        )

    @classmethod
    def wall_slide(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        a = poses.pose("caida", grounded=0.0).with_angles(**{
            R.TORSO: 8.0,
            R.HEAD: -6.0,
            R.ARM_NEAR: 84.0,
            R.FOREARM_NEAR: 22.0,
            R.ARM_FAR: 50.0,
            R.FOREARM_FAR: 50.0,
            R.THIGH_NEAR: 48.0,
            R.SHIN_NEAR: -40.0,
            R.THIGH_FAR: 6.0,
            R.SHIN_FAR: -30.0,
            R.SKIRT: -22.0,
        })
        b = a.with_angles(**{R.ARM_NEAR: 88.0, R.FOREARM_NEAR: 18.0, R.SKIRT: -28.0})
        return AnimationClip(
            MovementState.WALL_SLIDE,
            [Keyframe(0.0, a), Keyframe(0.2, b)],
            0.4,
            loop=True,
            blend_in=0.08,
        )

    @classmethod
    def parry(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        guard = rest.with_angles(**{
            R.TORSO: -4.0,
            R.ARM_NEAR: 28.0,
            R.FOREARM_NEAR: 40.0,
            R.WEAPON_HAND: -25.0,
            R.SKIRT: 4.0,
        })
        strike = poses.pose("parry").with_angles(**{
            R.WEAPON_HAND: -35.0,
            R.SKIRT: 12.0,
        })
        held = strike.with_angles(**{
            R.ARM_NEAR: 90.0,
            R.FOREARM_NEAR: 42.0,
            R.SKIRT: 6.0,
        })
        return AnimationClip(
            MovementState.PARRY,
            [
                Keyframe(0.0, guard),
                Keyframe(cls.PARRY_HIT, strike),
                Keyframe(cls.PARRY_HOLD, held),
                Keyframe(cls.PARRY_END, rest),
            ],
            cls.PARRY_END,
            loop=False,
            blend_in=0.04,
        )

    @classmethod
    def attack(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        rest = poses.pose("idle")
        drawn = poses.pose("combo_2").with_angles(**{R.WEAPON_HAND: -20.0, R.SKIRT: 14.0})
        lunge = poses.pose("combo_1").with_angles(**{R.WEAPON_HAND: -72.0, R.SKIRT: -16.0})
        held = lunge.with_angles(**{R.TORSO: -10.0, R.ARM_NEAR: 92.0, R.SKIRT: -10.0})
        return AnimationClip(
            MovementState.ATTACK,
            [
                Keyframe(0.0, rest),
                Keyframe(windup, drawn),
                Keyframe(windup + active * 0.4, lunge),
                Keyframe(windup + active, held),
                Keyframe(end, rest),
            ],
            end,
            loop=False,
            blend_in=0.03,
        )

    @classmethod
    def attack_up(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        rest = poses.pose("idle")
        drawn = poses.pose("combo_2").with_angles(**{R.WEAPON_HAND: 10.0, R.SKIRT: 12.0})
        thrust = poses.pose("combo_3").with_angles(**{R.WEAPON_HAND: -20.0, R.SKIRT: -18.0})
        return AnimationClip(
            MovementState.ATTACK_UP,
            [
                Keyframe(0.0, rest),
                Keyframe(windup, drawn),
                Keyframe(windup + active * 0.4, thrust),
                Keyframe(windup + active, thrust.with_angles(**{R.SKIRT: -12.0})),
                Keyframe(end, rest),
            ],
            end,
            loop=False,
            blend_in=0.03,
        )

    @classmethod
    def attack_down(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = poses.pose("salto", grounded=0.0).with_angles(**{
            R.ARM_NEAR: 56.0,
            R.FOREARM_NEAR: 64.0,
            R.HAND_NEAR: -10.0,
            R.WEAPON_HAND: -120.0,
            R.SKIRT: -14.0,
        })
        thrust = poses.pose("combo_4", grounded=0.0).with_angles(**{
            R.TORSO: -12.0,
            R.ARM_NEAR: 18.0,
            R.FOREARM_NEAR: -10.0,
            R.HAND_NEAR: -20.0,
            R.WEAPON_HAND: -78.0,
            R.THIGH_NEAR: 54.0,
            R.SHIN_NEAR: -84.0,
            R.THIGH_FAR: 42.0,
            R.SHIN_FAR: -72.0,
            R.SKIRT: -22.0,
        })
        return AnimationClip(
            MovementState.ATTACK_DOWN,
            [
                Keyframe(0.0, drawn),
                Keyframe(windup, drawn),
                Keyframe(windup + active * 0.4, thrust),
                Keyframe(end, thrust.with_angles(**{R.SKIRT: -16.0})),
            ],
            end,
            loop=False,
            blend_in=0.03,
        )

    @classmethod
    def hurt(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        hit = poses.pose("carga_onda", grounded=0.0).with_angles(**{
            R.TORSO: 14.0,
            R.HEAD: 10.0,
            R.ARM_NEAR: 60.0,
            R.FOREARM_NEAR: 30.0,
            R.ARM_FAR: -40.0,
            R.FOREARM_FAR: 40.0,
            R.THIGH_NEAR: 24.0,
            R.SHIN_NEAR: -40.0,
            R.THIGH_FAR: 10.0,
            R.SHIN_FAR: -30.0,
            R.SKIRT: 16.0,
        })
        shaken = hit.with_angles(**{R.TORSO: 10.0, R.ARM_NEAR: 70.0, R.ARM_FAR: -30.0, R.SKIRT: 22.0})
        return AnimationClip(
            MovementState.HURT,
            [Keyframe(0.0, hit), Keyframe(0.12, shaken)],
            0.24,
            loop=True,
            blend_in=0.04,
        )

    @classmethod
    def dodge(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        lunge = poses.pose("correr_a").with_angles(**{
            R.TORSO: -22.0,
            R.HEAD: -8.0,
            R.ARM_NEAR: 40.0,
            R.FOREARM_NEAR: 30.0,
            R.ARM_FAR: 30.0,
            R.THIGH_NEAR: -30.0,
            R.SHIN_NEAR: -20.0,
            R.THIGH_FAR: 34.0,
            R.SHIN_FAR: -60.0,
            R.SKIRT: -30.0,
        })
        return AnimationClip(
            MovementState.DODGE,
            [Keyframe(0.0, lunge), Keyframe(Config.DODGE_TIME / 2, lunge)],
            Config.DODGE_TIME,
            loop=True,
            blend_in=0.03,
        )

    @classmethod
    def combo_1(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        return cls._pose_clip("combo_1", lib, duration=sum(Config.COMBO_TIMINGS[0]), weapon_angle=-72.0, skirt_overshoot=-14.0)

    @classmethod
    def combo_2(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        return cls._pose_clip("combo_2", lib, duration=sum(Config.COMBO_TIMINGS[1]), weapon_angle=-40.0, skirt_overshoot=16.0)

    @classmethod
    def combo_3(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        return cls._pose_clip("combo_3", lib, duration=sum(Config.COMBO_TIMINGS[2]), weapon_angle=-20.0, skirt_overshoot=-20.0)

    @classmethod
    def combo_4(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        return cls._pose_clip("combo_4", lib, duration=sum(Config.COMBO_TIMINGS[3]), weapon_angle=-50.0, skirt_overshoot=-24.0)

    @classmethod
    def carga_onda(cls, lib : PoseLibrary | None = None) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        charge = poses.pose("carga_onda").with_angles(**{R.WEAPON_HAND: -52.0})
        pulse = charge.with_angles(**{R.TORSO: 12.0, R.SKIRT: 14.0})
        return AnimationClip(
            "carga_onda",
            [Keyframe(0.0, charge), Keyframe(0.18, pulse)],
            0.36,
            loop=True,
            blend_in=0.06,
        )

    @classmethod
    def _pose_clip(
            cls,
            name : str,
            lib : PoseLibrary | None,
            *,
            duration : float,
            weapon_angle : float,
            skirt_overshoot : float,
        ) -> AnimationClip:
        poses = lib if lib is not None else cls.library()
        rest = poses.pose("idle")
        target = poses.pose(name).with_angles(**{R.WEAPON_HAND: weapon_angle})
        follow = target.with_angles(**{R.SKIRT: skirt_overshoot})
        return AnimationClip(
            name,
            [
                Keyframe(0.0, rest),
                Keyframe(duration * 0.35, target),
                Keyframe(duration * 0.65, follow),
                Keyframe(duration, rest),
            ],
            duration,
            loop=False,
            blend_in=0.04,
        )
