from typing import ClassVar

from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.bosses.tiger.tiger_rig import TigerRig as R
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T


class TigerClips:
    '''Animaciones del tigre de 19 huesos construidas desde las poses de referencia del rig pack.'''

    IDLE : str = "idle"
    WALK : str = "walk"
    SWIPE : str = "swipe"
    CHARGE_WINDUP : str = "charge_windup"
    CHARGE : str = "charge"
    POUNCE_WINDUP : str = "pounce_windup"
    POUNCE_AIR : str = "pounce_air"
    LAND : str = "land"
    STUNNED : str = "stunned"
    COLLAPSE : str = "collapse"
    ROAR : str = "roar"
    LYING : str = "lying"
    LYING_SWIPE : str = "lying_swipe"
    RISE : str = "rise"
    DISSOLVE : str = "dissolve"

    IDLE_PERIOD : float = 2.08
    WALK_PERIOD : float = 0.88
    CHARGE_PERIOD : float = 0.42
    STUN_PERIOD : float = 0.9
    LYING_PERIOD : float = 3.0

    FAR_STAND : ClassVar[dict[str, float]] = {
        R.FRONT_THIGH_FAR: -10.0,
        R.FRONT_SHIN_FAR: 8.0,
        R.FRONT_PAW_FAR: 2.0,
        R.HIND_THIGH_FAR: 4.0,
        R.HIND_SHIN_FAR: -4.0,
        R.HIND_PAW_FAR: 0.0,
    }

    LIE_SPINE : ClassVar[dict[str, float]] = {
        R.HIP: -6.0,
        R.CHEST: -4.0,
        R.NECK: 6.0,
        R.HEAD: 0.0,
        R.JAW: -4.0,
        R.TAIL_BASE: -32.0,
        R.TAIL_TIP: 18.0,
        R.FRONT_THIGH_NEAR: -68.0,
        R.FRONT_SHIN_NEAR: 152.0,
        R.FRONT_PAW_NEAR: -10.0,
        R.FRONT_THIGH_FAR: -70.0,
        R.FRONT_SHIN_FAR: 154.0,
        R.FRONT_PAW_FAR: -10.0,
        R.HIND_THIGH_NEAR: 82.0,
        R.HIND_SHIN_NEAR: -152.0,
        R.HIND_PAW_NEAR: -15.0,
        R.HIND_THIGH_FAR: 78.0,
        R.HIND_SHIN_FAR: -148.0,
        R.HIND_PAW_FAR: -15.0,
    }

    _lib : PoseLibrary | None = None

    @classmethod
    def library(cls) -> PoseLibrary:
        if cls._lib is None:
            cls._lib = PoseLibrary(R.pack())
        return cls._lib

    @classmethod
    def _stand(cls, grounded : float = 1.0, **angles : float) -> Pose:
        base = cls.library().pose("idle", grounded=grounded)
        return base.with_angles(**{**cls.FAR_STAND, **angles})

    @classmethod
    def _from_ref(cls, name : str, grounded : float = 1.0, **overrides : float) -> Pose:
        stand = cls._stand(grounded=grounded)
        ref = cls.library().pose(name, grounded=grounded)
        return Pose({**stand.angles, **ref.angles, **overrides}, grounded=grounded)

    @classmethod
    def _lie(cls, **overrides : float) -> Pose:
        return cls._from_ref("tendido_fase2", grounded=1.0, **{**cls.LIE_SPINE, **overrides})

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [
            cls.idle(),
            cls.walk(),
            cls.swipe(),
            cls.charge_windup(),
            cls.charge(),
            cls.pounce_windup(),
            cls.pounce_air(),
            cls.land(),
            cls.stunned(),
            cls.collapse(),
            cls.roar(),
            cls.lying(),
            cls.lying_swipe(),
            cls.rise(),
            cls.dissolve(),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def idle(cls) -> AnimationClip:
        a = cls._stand(**{R.TAIL_BASE: -22.0, R.TAIL_TIP: 18.0})
        b = cls._stand(**{R.CHEST: 4.0, R.HEAD: 7.0, R.JAW: -4.0, R.TAIL_BASE: -12.0, R.TAIL_TIP: 26.0})
        half = cls.IDLE_PERIOD / 2
        return AnimationClip(cls.IDLE, [Keyframe(0.0, a), Keyframe(half, b)], cls.IDLE_PERIOD, blend_in=0.2)

    @classmethod
    def walk(cls) -> AnimationClip:
        head = {R.NECK: -10.0, R.HEAD: 2.0, R.TAIL_BASE: -14.0, R.TAIL_TIP: 12.0}
        a = cls._stand(**head, **{
            R.HIP: -1.0,
            R.FRONT_THIGH_NEAR: 16.0, R.FRONT_SHIN_NEAR: 6.0, R.FRONT_PAW_NEAR: -12.0,
            R.FRONT_THIGH_FAR: -20.0, R.FRONT_SHIN_FAR: 20.0, R.FRONT_PAW_FAR: 6.0,
            R.HIND_THIGH_NEAR: 16.0, R.HIND_SHIN_NEAR: -4.0, R.HIND_PAW_NEAR: -8.0,
            R.HIND_THIGH_FAR: -18.0, R.HIND_SHIN_FAR: 16.0, R.HIND_PAW_FAR: 6.0,
        })
        b = cls._stand(**head, **{
            R.HIP: 1.0,
            R.FRONT_THIGH_NEAR: 0.0, R.FRONT_SHIN_NEAR: 28.0, R.FRONT_PAW_NEAR: -14.0,
            R.FRONT_THIGH_FAR: 2.0, R.FRONT_SHIN_FAR: -2.0, R.FRONT_PAW_FAR: 0.0,
            R.HIND_THIGH_NEAR: 0.0, R.HIND_SHIN_NEAR: 24.0, R.HIND_PAW_NEAR: -12.0,
            R.HIND_THIGH_FAR: 2.0, R.HIND_SHIN_FAR: -6.0, R.HIND_PAW_FAR: 0.0,
        })
        c = cls._stand(**head, **{
            R.HIP: -1.0,
            R.FRONT_THIGH_NEAR: -20.0, R.FRONT_SHIN_NEAR: 20.0, R.FRONT_PAW_NEAR: 6.0,
            R.FRONT_THIGH_FAR: 16.0, R.FRONT_SHIN_FAR: 6.0, R.FRONT_PAW_FAR: -12.0,
            R.HIND_THIGH_NEAR: -18.0, R.HIND_SHIN_NEAR: 16.0, R.HIND_PAW_NEAR: 6.0,
            R.HIND_THIGH_FAR: 16.0, R.HIND_SHIN_FAR: -4.0, R.HIND_PAW_FAR: -8.0,
        })
        d = cls._stand(**head, **{
            R.HIP: 1.0,
            R.FRONT_THIGH_NEAR: 2.0, R.FRONT_SHIN_NEAR: -2.0, R.FRONT_PAW_NEAR: 0.0,
            R.FRONT_THIGH_FAR: 0.0, R.FRONT_SHIN_FAR: 28.0, R.FRONT_PAW_FAR: -14.0,
            R.HIND_THIGH_NEAR: 2.0, R.HIND_SHIN_NEAR: -6.0, R.HIND_PAW_NEAR: 0.0,
            R.HIND_THIGH_FAR: 0.0, R.HIND_SHIN_FAR: 24.0, R.HIND_PAW_FAR: -12.0,
        })
        q = cls.WALK_PERIOD / 4
        return AnimationClip(
            cls.WALK,
            [Keyframe(0.0, a), Keyframe(q, b), Keyframe(2 * q, c), Keyframe(3 * q, d)],
            cls.WALK_PERIOD,
            blend_in=0.15,
        )

    @classmethod
    def swipe(cls) -> AnimationClip:
        windup = T.SWIPE_WINDUP
        raised = cls._from_ref("zarpazo_anticipa", **{
            R.HIP: 6.0, R.CHEST: 10.0, R.NECK: -6.0, R.HEAD: 8.0, R.JAW: -26.0,
            R.FRONT_THIGH_FAR: 16.0, R.FRONT_SHIN_FAR: 20.0,
            R.HIND_THIGH_NEAR: -14.0, R.HIND_SHIN_NEAR: 10.0,
            R.HIND_THIGH_FAR: -10.0, R.HIND_SHIN_FAR: 6.0,
        })
        hold = raised.with_angles(**{R.CHEST: 12.0, R.FRONT_THIGH_NEAR: -84.0, R.JAW: -30.0})
        strike = cls._from_ref("zarpazo_golpe", **{
            R.HIP: -4.0, R.CHEST: -6.0, R.NECK: -4.0, R.HEAD: -4.0, R.JAW: -22.0,
            R.FRONT_THIGH_FAR: 12.0, R.FRONT_SHIN_FAR: 8.0,
            R.HIND_THIGH_NEAR: 10.0, R.HIND_SHIN_NEAR: -6.0,
            R.HIND_THIGH_FAR: 14.0, R.HIND_SHIN_FAR: -8.0,
        })
        follow = strike.with_angles(**{R.FRONT_THIGH_NEAR: 24.0, R.FRONT_SHIN_NEAR: -10.0, R.JAW: -6.0})
        end = windup + T.SWIPE_ACTIVE + T.SWIPE_RECOVER
        return AnimationClip(
            cls.SWIPE,
            [
                Keyframe(0.0, cls._stand()),
                Keyframe(windup * 0.6, raised),
                Keyframe(windup, hold),
                Keyframe(windup + T.SWIPE_ACTIVE * 0.6, strike),
                Keyframe(windup + T.SWIPE_ACTIVE + T.SWIPE_RECOVER * 0.6, follow),
                Keyframe(end, cls._stand()),
            ],
            end,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def charge_windup(cls) -> AnimationClip:
        low = cls._from_ref("embestida_baja", **{
            R.HIP: -4.0, R.CHEST: -6.0, R.NECK: -6.0, R.HEAD: 4.0, R.JAW: -14.0,
            R.FRONT_THIGH_NEAR: -24.0, R.FRONT_SHIN_NEAR: 40.0,
            R.FRONT_THIGH_FAR: -28.0, R.FRONT_SHIN_FAR: 44.0,
            R.HIND_THIGH_NEAR: 32.0, R.HIND_SHIN_NEAR: -44.0,
            R.HIND_THIGH_FAR: 28.0, R.HIND_SHIN_FAR: -40.0,
        })
        shake = low.with_angles(**{R.CHEST: -8.0, R.HEAD: 8.0, R.TAIL_BASE: -60.0, R.JAW: -18.0})
        w = T.CHARGE_WINDUP
        return AnimationClip(
            cls.CHARGE_WINDUP,
            [
                Keyframe(0.0, cls._stand()),
                Keyframe(w * 0.35, low),
                Keyframe(w * 0.55, shake),
                Keyframe(w * 0.7, low),
                Keyframe(w * 0.85, shake),
                Keyframe(w, low),
            ],
            w,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def charge(cls) -> AnimationClip:
        gather = cls._from_ref("embestida_baja", **{
            R.HIP: 2.0, R.CHEST: -4.0, R.NECK: -6.0, R.HEAD: -4.0, R.JAW: -14.0,
            R.FRONT_THIGH_NEAR: -28.0, R.FRONT_SHIN_NEAR: 38.0,
            R.FRONT_THIGH_FAR: -22.0, R.FRONT_SHIN_FAR: 30.0,
            R.HIND_THIGH_NEAR: 38.0, R.HIND_SHIN_NEAR: -28.0,
            R.HIND_THIGH_FAR: 32.0, R.HIND_SHIN_FAR: -22.0,
        })
        stretch = cls._from_ref("embestida_baja", **{
            R.HIP: -4.0, R.CHEST: -2.0, R.NECK: -4.0, R.HEAD: 2.0, R.JAW: -18.0,
            R.FRONT_THIGH_NEAR: 46.0, R.FRONT_SHIN_NEAR: -8.0,
            R.FRONT_THIGH_FAR: 38.0, R.FRONT_SHIN_FAR: 0.0,
            R.HIND_THIGH_NEAR: -38.0, R.HIND_SHIN_NEAR: 6.0,
            R.HIND_THIGH_FAR: -32.0, R.HIND_SHIN_FAR: 2.0,
        })
        half = cls.CHARGE_PERIOD / 2
        return AnimationClip(cls.CHARGE, [Keyframe(0.0, gather), Keyframe(half, stretch)], cls.CHARGE_PERIOD, blend_in=0.08)

    @classmethod
    def pounce_windup(cls) -> AnimationClip:
        coil = cls._from_ref("salto_impulso", **{
            R.HIP: 4.0, R.CHEST: 4.0, R.NECK: -6.0, R.HEAD: 6.0, R.JAW: -12.0,
            R.FRONT_THIGH_NEAR: -18.0, R.FRONT_SHIN_NEAR: 30.0,
            R.FRONT_THIGH_FAR: -22.0, R.FRONT_SHIN_FAR: 34.0,
            R.HIND_THIGH_NEAR: 48.0, R.HIND_SHIN_NEAR: -66.0,
            R.HIND_THIGH_FAR: 44.0, R.HIND_SHIN_FAR: -62.0,
        })
        deeper = coil.with_angles(**{R.CHEST: 6.0, R.HIND_THIGH_NEAR: 54.0, R.HIND_SHIN_NEAR: -74.0})
        w = T.POUNCE_WINDUP
        return AnimationClip(
            cls.POUNCE_WINDUP,
            [Keyframe(0.0, cls._stand()), Keyframe(w * 0.5, coil), Keyframe(w, deeper)],
            w,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def pounce_air(cls) -> AnimationClip:
        up = cls._from_ref("salto_impulso", grounded=0.0, **{
            R.HIP: 8.0, R.CHEST: 6.0, R.NECK: -4.0, R.HEAD: 4.0, R.JAW: -28.0,
            R.TAIL_BASE: -20.0,
            R.FRONT_THIGH_NEAR: 74.0, R.FRONT_SHIN_NEAR: 10.0,
            R.FRONT_THIGH_FAR: 64.0, R.FRONT_SHIN_FAR: 14.0,
            R.HIND_THIGH_NEAR: -46.0, R.HIND_SHIN_NEAR: 18.0,
            R.HIND_THIGH_FAR: -40.0, R.HIND_SHIN_FAR: 14.0,
        })
        down = up.with_angles(**{
            R.HIP: -6.0, R.CHEST: -4.0, R.HEAD: -6.0,
            R.FRONT_THIGH_NEAR: 38.0, R.FRONT_THIGH_FAR: 32.0,
            R.HIND_THIGH_NEAR: -18.0, R.HIND_THIGH_FAR: -14.0,
        })
        return AnimationClip(cls.POUNCE_AIR, [Keyframe(0.0, up), Keyframe(0.55, down)], 0.55, loop=False, blend_in=0.08)

    @classmethod
    def land(cls) -> AnimationClip:
        crouch = cls._from_ref("embestida_baja", **{
            R.HIP: -4.0, R.CHEST: -4.0, R.NECK: -8.0, R.HEAD: 2.0, R.JAW: -8.0,
            R.FRONT_THIGH_NEAR: -20.0, R.FRONT_SHIN_NEAR: 38.0,
            R.FRONT_THIGH_FAR: -24.0, R.FRONT_SHIN_FAR: 42.0,
            R.HIND_THIGH_NEAR: 34.0, R.HIND_SHIN_NEAR: -46.0,
            R.HIND_THIGH_FAR: 30.0, R.HIND_SHIN_FAR: -42.0,
        })
        r = T.POUNCE_RECOVER
        return AnimationClip(cls.LAND, [Keyframe(0.0, crouch), Keyframe(r * 0.6, crouch), Keyframe(r, cls._stand())], r, loop=False, blend_in=0.05)

    @classmethod
    def stunned(cls) -> AnimationClip:
        a = cls._stand(**{
            R.HIP: -4.0, R.CHEST: -6.0, R.NECK: -16.0, R.HEAD: -12.0, R.JAW: -16.0,
            R.TAIL_BASE: 10.0,
            R.FRONT_THIGH_NEAR: -10.0, R.FRONT_SHIN_NEAR: 22.0,
            R.FRONT_THIGH_FAR: 8.0, R.FRONT_SHIN_FAR: 10.0,
            R.HIND_THIGH_NEAR: 18.0, R.HIND_SHIN_NEAR: -22.0,
            R.HIND_THIGH_FAR: 10.0, R.HIND_SHIN_FAR: -14.0,
        })
        b = a.with_angles(**{R.CHEST: -3.0, R.HEAD: -6.0, R.JAW: -10.0, R.TAIL_BASE: 16.0})
        half = cls.STUN_PERIOD / 2
        return AnimationClip(cls.STUNNED, [Keyframe(0.0, a), Keyframe(half, b)], cls.STUN_PERIOD, blend_in=0.1)

    @classmethod
    def collapse(cls) -> AnimationClip:
        buckle = cls._stand(**{
            R.HIP: -8.0, R.CHEST: -10.0, R.NECK: -12.0, R.HEAD: -10.0, R.JAW: -12.0,
            R.FRONT_THIGH_NEAR: -28.0, R.FRONT_SHIN_NEAR: 74.0,
            R.FRONT_THIGH_FAR: -32.0, R.FRONT_SHIN_FAR: 78.0,
            R.HIND_THIGH_NEAR: 20.0, R.HIND_SHIN_NEAR: -28.0,
            R.HIND_THIGH_FAR: 16.0, R.HIND_SHIN_FAR: -24.0,
        })
        d = T.COLLAPSE_TIME
        return AnimationClip(
            cls.COLLAPSE,
            [Keyframe(0.0, cls._stand()), Keyframe(d * 0.4, buckle), Keyframe(d, cls._lie(**{R.HEAD: -8.0}))],
            d,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def roar(cls) -> AnimationClip:
        roar_ref = cls.library().pose("rugido_transicion").angles
        up = cls._lie(**{
            R.HIP: 0.0,
            R.CHEST: 4.0,
            R.NECK: 10.0,
            R.HEAD: 12.0,
            R.JAW: -abs(roar_ref.get(R.JAW, 36.0)),
            R.TAIL_BASE: roar_ref.get(R.TAIL_BASE, -40.0),
            R.TAIL_TIP: roar_ref.get(R.TAIL_TIP, 15.0),
        })
        hold = up.with_angles(**{R.HEAD: 16.0, R.JAW: -40.0})
        d = T.ROAR_DELAY + T.ROAR_TIME
        return AnimationClip(
            cls.ROAR,
            [
                Keyframe(0.0, cls._lie()),
                Keyframe(T.ROAR_DELAY, up),
                Keyframe(d - 0.3, hold),
                Keyframe(d, cls._lie()),
            ],
            d,
            loop=False,
            blend_in=0.1,
        )

    @classmethod
    def lying(cls) -> AnimationClip:
        a = cls._lie()
        b = cls._lie(**{R.CHEST: -2.0, R.HEAD: 4.0, R.TAIL_BASE: -26.0, R.JAW: -2.0})
        half = cls.LYING_PERIOD / 2
        return AnimationClip(cls.LYING, [Keyframe(0.0, a), Keyframe(half, b)], cls.LYING_PERIOD, blend_in=0.3)

    @classmethod
    def lying_swipe(cls) -> AnimationClip:
        raised = cls._lie(**{
            R.CHEST: 4.0, R.HEAD: 8.0, R.JAW: -26.0,
            R.FRONT_THIGH_NEAR: -58.0, R.FRONT_SHIN_NEAR: -40.0, R.FRONT_PAW_NEAR: -18.0,
        })
        strike = cls._lie(**{
            R.CHEST: -6.0, R.HEAD: -4.0, R.JAW: -16.0,
            R.FRONT_THIGH_NEAR: 44.0, R.FRONT_SHIN_NEAR: -14.0, R.FRONT_PAW_NEAR: 18.0,
        })
        w = T.LYING_SWIPE_WINDUP
        end = w + T.LYING_SWIPE_ACTIVE + T.LYING_SWIPE_RECOVER
        return AnimationClip(
            cls.LYING_SWIPE,
            [
                Keyframe(0.0, cls._lie()),
                Keyframe(w, raised),
                Keyframe(w + T.LYING_SWIPE_ACTIVE * 0.7, strike),
                Keyframe(end, cls._lie()),
            ],
            end,
            loop=False,
            blend_in=0.08,
        )

    @classmethod
    def rise(cls) -> AnimationClip:
        half_up = cls._stand(**{
            R.CHEST: 8.0, R.HEAD: 6.0, R.JAW: -12.0,
            R.FRONT_THIGH_NEAR: 0.0, R.FRONT_SHIN_NEAR: 6.0,
            R.FRONT_THIGH_FAR: -6.0, R.FRONT_SHIN_FAR: 8.0,
            R.HIND_THIGH_NEAR: 46.0, R.HIND_SHIN_NEAR: -90.0,
            R.HIND_THIGH_FAR: 42.0, R.HIND_SHIN_FAR: -86.0,
        })
        d = T.RISE_TIME
        return AnimationClip(
            cls.RISE,
            [Keyframe(0.0, cls._lie()), Keyframe(d * 0.5, half_up), Keyframe(d, cls._stand(**{R.HEAD: 6.0, R.JAW: -20.0}))],
            d,
            loop=False,
            blend_in=0.1,
        )

    @classmethod
    def dissolve(cls) -> AnimationClip:
        d = T.DISSOLVE_TIME
        return AnimationClip(
            cls.DISSOLVE,
            [Keyframe(0.0, cls._lie()), Keyframe(d, cls._lie(**{R.HEAD: -14.0, R.CHEST: -8.0, R.JAW: -8.0}))],
            d,
            loop=False,
            blend_in=0.2,
        )
