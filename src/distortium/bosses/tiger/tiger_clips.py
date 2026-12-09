from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.bosses.tiger.tiger_rig import TigerRig as R
from distortium.bosses.tiger.tiger_tuning import TigerTuning as T


class TigerClips:
    '''Animaciones del tigre: un clip por estado (los nombres son las constantes de esta clase).

    Ángulos en grados por hueso (ver ``TigerRig``), sumados al reposo (la pose del arte), mirando a la
    derecha:

    - patas y cola (cuelgan): positivo = hacia adelante. En la pata inferior, relativo a la superior.
    - cuerpo, cabeza: positivo = la parte delantera sube (hocico arriba).
    - mandíbula: negativo = abre la boca.

    Los tiempos de los ataques salen de ``TigerTuning``, así la anticipación dibujada coincide con la
    del comportamiento.
    '''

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

    # Postura base de pie
    STAND : dict[str, float] = {
        R.BODY: 0, R.HEAD: -2, R.JAW: 0, R.TAIL: 0,
        R.FRONT_UPPER_NEAR: 0, R.FRONT_LOWER_NEAR: 0, R.FRONT_UPPER_FAR: -6, R.FRONT_LOWER_FAR: 4,
        R.HIND_UPPER_NEAR: 0, R.HIND_LOWER_NEAR: 0, R.HIND_UPPER_FAR: 6, R.HIND_LOWER_FAR: -4,
    }
    # Tendido como esfinge: patas delanteras estiradas hacia adelante, traseras recogidas
    LIE : dict[str, float] = {
        R.BODY: 0, R.HEAD: -6, R.JAW: 0, R.TAIL: -50,
        R.FRONT_UPPER_NEAR: -38, R.FRONT_LOWER_NEAR: 118, R.FRONT_UPPER_FAR: -44, R.FRONT_LOWER_FAR: 120,
        R.HIND_UPPER_NEAR: 80, R.HIND_LOWER_NEAR: -165, R.HIND_UPPER_FAR: 74, R.HIND_LOWER_FAR: -158,
    }

    IDLE_PERIOD : float = 2.6
    WALK_PERIOD : float = 1.1
    CHARGE_PERIOD : float = 0.42
    STUN_PERIOD : float = 0.9
    LYING_PERIOD : float = 3.0

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [
            cls.idle(), cls.walk(), cls.swipe(), cls.charge_windup(), cls.charge(), cls.pounce_windup(),
            cls.pounce_air(), cls.land(), cls.stunned(), cls.collapse(), cls.roar(), cls.lying(),
            cls.lying_swipe(), cls.rise(), cls.dissolve(),
        ]
        return {clip.name: clip for clip in clips}

    @classmethod
    def _pose(cls, grounded : float = 1.0, offset : tuple[float, float] = (0.0, 0.0), **angles : float) -> Pose:
        '''La postura de pie con algunos ángulos cambiados.'''
        return Pose({**cls.STAND, **angles}, offset, grounded)

    @classmethod
    def _lie(cls, **angles : float) -> Pose:
        '''La postura tendida con algunos ángulos cambiados.'''
        return Pose({**cls.LIE, **angles})

    # ------------------------------------------------------------------ de pie

    @classmethod
    def idle(cls) -> AnimationClip:
        '''Respira: el pecho sube, la cabeza acompaña y la cola se mece.'''
        a = cls._pose(**{R.TAIL: -4})
        b = cls._pose(**{R.BODY: 1.5, R.HEAD: 2, R.TAIL: 6, R.JAW: 2})
        half = cls.IDLE_PERIOD / 2
        return AnimationClip(cls.IDLE, [Keyframe(0.0, a), Keyframe(half, b)], cls.IDLE_PERIOD, blend_in=0.2)

    @classmethod
    def walk(cls) -> AnimationClip:
        '''Acecho: paso lateral (las dos patas de un lado juntas), cabeza baja y cola horizontal.'''
        head = {R.HEAD: -8, R.TAIL: -10}
        a = cls._pose(**head, **{
            R.BODY: -1, R.FRONT_UPPER_NEAR: 18, R.FRONT_LOWER_NEAR: 6, R.FRONT_UPPER_FAR: -20, R.FRONT_LOWER_FAR: 22,
            R.HIND_UPPER_NEAR: 16, R.HIND_LOWER_NEAR: -4, R.HIND_UPPER_FAR: -18, R.HIND_LOWER_FAR: 16,
        })
        b = cls._pose(**head, **{
            R.FRONT_UPPER_NEAR: 0, R.FRONT_LOWER_NEAR: 34, R.FRONT_UPPER_FAR: 2, R.FRONT_LOWER_FAR: -2,
            R.HIND_UPPER_NEAR: 0, R.HIND_LOWER_NEAR: 28, R.HIND_UPPER_FAR: 2, R.HIND_LOWER_FAR: -6,
            R.BODY: 0.5,
        })
        c = cls._pose(**head, **{
            R.BODY: -1, R.FRONT_UPPER_NEAR: -20, R.FRONT_LOWER_NEAR: 22, R.FRONT_UPPER_FAR: 18, R.FRONT_LOWER_FAR: 6,
            R.HIND_UPPER_NEAR: -18, R.HIND_LOWER_NEAR: 16, R.HIND_UPPER_FAR: 16, R.HIND_LOWER_FAR: -4,
        })
        d = cls._pose(**head, **{
            R.FRONT_UPPER_NEAR: 2, R.FRONT_LOWER_NEAR: -2, R.FRONT_UPPER_FAR: 0, R.FRONT_LOWER_FAR: 34,
            R.HIND_UPPER_NEAR: 2, R.HIND_LOWER_NEAR: -6, R.HIND_UPPER_FAR: 0, R.HIND_LOWER_FAR: 28,
            R.BODY: 0.5,
        })
        q = cls.WALK_PERIOD / 4
        return AnimationClip(cls.WALK, [Keyframe(0.0, a), Keyframe(q, b), Keyframe(2 * q, c), Keyframe(3 * q, d)],
                             cls.WALK_PERIOD, blend_in=0.15)

    @classmethod
    def swipe(cls) -> AnimationClip:
        '''Zarpazo: se alza sobre las patas traseras con la garra arriba y la boca abierta (anticipación),
        baja la garra en un arco y se queda un momento estirado (ventana para castigar).'''
        windup = T.SWIPE_WINDUP
        raised = cls._pose(**{
            R.BODY: 14, R.HEAD: 10, R.JAW: -26, R.TAIL: -18,
            R.FRONT_UPPER_NEAR: 95, R.FRONT_LOWER_NEAR: 18, R.FRONT_UPPER_FAR: 30, R.FRONT_LOWER_FAR: 40,
            R.HIND_UPPER_NEAR: -16, R.HIND_LOWER_NEAR: 10, R.HIND_UPPER_FAR: -10, R.HIND_LOWER_FAR: 6,
        })
        hold = raised.with_angles(**{R.BODY: 16, R.FRONT_UPPER_NEAR: 102, R.JAW: -30})
        strike = cls._pose(**{
            R.BODY: -10, R.HEAD: -12, R.JAW: -20, R.TAIL: 4,
            R.FRONT_UPPER_NEAR: 30, R.FRONT_LOWER_NEAR: -24, R.FRONT_UPPER_FAR: 10, R.FRONT_LOWER_FAR: 10,
            R.HIND_UPPER_NEAR: 10, R.HIND_LOWER_NEAR: -6, R.HIND_UPPER_FAR: 14, R.HIND_LOWER_FAR: -8,
        })
        follow = strike.with_angles(**{R.FRONT_UPPER_NEAR: 18, R.FRONT_LOWER_NEAR: -10, R.BODY: -8, R.JAW: -4})
        end = windup + T.SWIPE_ACTIVE + T.SWIPE_RECOVER
        return AnimationClip(cls.SWIPE, [
            Keyframe(0.0, cls._pose()),
            Keyframe(windup * 0.6, raised),
            Keyframe(windup, hold),
            Keyframe(windup + T.SWIPE_ACTIVE * 0.6, strike),
            Keyframe(windup + T.SWIPE_ACTIVE + T.SWIPE_RECOVER * 0.6, follow),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.08)

    @classmethod
    def charge_windup(cls) -> AnimationClip:
        '''Anticipación de la embestida: se agacha con la cabeza baja y la cola en alto, temblando.'''
        low = cls._pose(**{
            R.BODY: -4, R.HEAD: -14, R.JAW: -10, R.TAIL: -38,
            R.FRONT_UPPER_NEAR: -24, R.FRONT_LOWER_NEAR: 42, R.FRONT_UPPER_FAR: -30, R.FRONT_LOWER_FAR: 46,
            R.HIND_UPPER_NEAR: 34, R.HIND_LOWER_NEAR: -48, R.HIND_UPPER_FAR: 30, R.HIND_LOWER_FAR: -44,
        })
        shake = low.with_angles(**{R.BODY: -6, R.HEAD: -10, R.TAIL: -44, R.JAW: -16})
        w = T.CHARGE_WINDUP
        return AnimationClip(cls.CHARGE_WINDUP, [
            Keyframe(0.0, cls._pose()),
            Keyframe(w * 0.35, low),
            Keyframe(w * 0.55, shake),
            Keyframe(w * 0.7, low),
            Keyframe(w * 0.85, shake),
            Keyframe(w, low),
        ], w, loop=False, blend_in=0.08)

    @classmethod
    def charge(cls) -> AnimationClip:
        '''Galope bajo: patas delanteras y traseras se juntan y se estiran, la cabeza va baja.'''
        gather = cls._pose(**{
            R.BODY: 4, R.HEAD: -16, R.JAW: -12, R.TAIL: -40,
            R.FRONT_UPPER_NEAR: -30, R.FRONT_LOWER_NEAR: 40, R.FRONT_UPPER_FAR: -22, R.FRONT_LOWER_FAR: 30,
            R.HIND_UPPER_NEAR: 40, R.HIND_LOWER_NEAR: -30, R.HIND_UPPER_FAR: 34, R.HIND_LOWER_FAR: -24,
        })
        stretch = cls._pose(**{
            R.BODY: -5, R.HEAD: -10, R.JAW: -16, R.TAIL: -30,
            R.FRONT_UPPER_NEAR: 48, R.FRONT_LOWER_NEAR: -6, R.FRONT_UPPER_FAR: 40, R.FRONT_LOWER_FAR: 0,
            R.HIND_UPPER_NEAR: -40, R.HIND_LOWER_NEAR: 6, R.HIND_UPPER_FAR: -34, R.HIND_LOWER_FAR: 2,
        })
        half = cls.CHARGE_PERIOD / 2
        return AnimationClip(cls.CHARGE, [Keyframe(0.0, gather), Keyframe(half, stretch)],
                             cls.CHARGE_PERIOD, blend_in=0.08)

    @classmethod
    def pounce_windup(cls) -> AnimationClip:
        '''Anticipación del salto: se recoge sobre las patas traseras, el pecho bajo y la cola atrás.'''
        coil = cls._pose(**{
            R.BODY: 8, R.HEAD: 4, R.JAW: -8, R.TAIL: -24,
            R.FRONT_UPPER_NEAR: -16, R.FRONT_LOWER_NEAR: 30, R.FRONT_UPPER_FAR: -20, R.FRONT_LOWER_FAR: 34,
            R.HIND_UPPER_NEAR: 52, R.HIND_LOWER_NEAR: -70, R.HIND_UPPER_FAR: 48, R.HIND_LOWER_FAR: -66,
        })
        deeper = coil.with_angles(**{R.BODY: 10, R.HIND_UPPER_NEAR: 58, R.HIND_LOWER_NEAR: -78, R.TAIL: -30})
        w = T.POUNCE_WINDUP
        return AnimationClip(cls.POUNCE_WINDUP, [Keyframe(0.0, cls._pose()), Keyframe(w * 0.5, coil), Keyframe(w, deeper)],
                             w, loop=False, blend_in=0.08)

    @classmethod
    def pounce_air(cls) -> AnimationClip:
        '''En el aire: patas delanteras estiradas hacia adelante con las garras, traseras atrás.'''
        up = cls._pose(grounded=0.0, **{
            R.BODY: 12, R.HEAD: 4, R.JAW: -28, R.TAIL: -20,
            R.FRONT_UPPER_NEAR: 80, R.FRONT_LOWER_NEAR: 10, R.FRONT_UPPER_FAR: 70, R.FRONT_LOWER_FAR: 14,
            R.HIND_UPPER_NEAR: -50, R.HIND_LOWER_NEAR: 20, R.HIND_UPPER_FAR: -44, R.HIND_LOWER_FAR: 16,
        })
        down = up.with_angles(**{R.BODY: -10, R.HEAD: -6, R.FRONT_UPPER_NEAR: 40, R.FRONT_UPPER_FAR: 34,
                                 R.HIND_UPPER_NEAR: -20, R.HIND_UPPER_FAR: -16, R.TAIL: -6})
        return AnimationClip(cls.POUNCE_AIR, [Keyframe(0.0, up), Keyframe(0.55, down)], 0.55, loop=False, blend_in=0.08)

    @classmethod
    def land(cls) -> AnimationClip:
        '''Aterriza agachado y se endereza (la recuperación del salto).'''
        crouch = cls._pose(**{
            R.BODY: -6, R.HEAD: -12, R.JAW: -6, R.TAIL: -10,
            R.FRONT_UPPER_NEAR: -20, R.FRONT_LOWER_NEAR: 40, R.FRONT_UPPER_FAR: -24, R.FRONT_LOWER_FAR: 44,
            R.HIND_UPPER_NEAR: 36, R.HIND_LOWER_NEAR: -50, R.HIND_UPPER_FAR: 32, R.HIND_LOWER_FAR: -46,
        })
        r = T.POUNCE_RECOVER
        return AnimationClip(cls.LAND, [Keyframe(0.0, crouch), Keyframe(r * 0.6, crouch), Keyframe(r, cls._pose())],
                             r, loop=False, blend_in=0.05)

    @classmethod
    def stunned(cls) -> AnimationClip:
        '''Aturdido (tras ser rebatido o chocar): cabeza gacha que se bambolea, boca floja.'''
        a = cls._pose(**{
            R.BODY: -6, R.HEAD: -26, R.JAW: -14, R.TAIL: 14,
            R.FRONT_UPPER_NEAR: -10, R.FRONT_LOWER_NEAR: 24, R.FRONT_UPPER_FAR: 8, R.FRONT_LOWER_FAR: 10,
            R.HIND_UPPER_NEAR: 18, R.HIND_LOWER_NEAR: -24, R.HIND_UPPER_FAR: 10, R.HIND_LOWER_FAR: -14,
        })
        b = a.with_angles(**{R.BODY: -3, R.HEAD: -16, R.JAW: -8, R.TAIL: 20})
        half = cls.STUN_PERIOD / 2
        return AnimationClip(cls.STUNNED, [Keyframe(0.0, a), Keyframe(half, b)], cls.STUN_PERIOD, blend_in=0.1)

    # ------------------------------------------------------------------ transición y fase 2

    @classmethod
    def collapse(cls) -> AnimationClip:
        '''Cae derrotado: se le doblan las patas delanteras, después las traseras, y queda tendido.'''
        buckle = cls._pose(**{
            R.BODY: -12, R.HEAD: -22, R.JAW: -10, R.TAIL: 20,
            R.FRONT_UPPER_NEAR: -30, R.FRONT_LOWER_NEAR: 80, R.FRONT_UPPER_FAR: -34, R.FRONT_LOWER_FAR: 84,
            R.HIND_UPPER_NEAR: 20, R.HIND_LOWER_NEAR: -30, R.HIND_UPPER_FAR: 16, R.HIND_LOWER_FAR: -26,
        })
        d = T.COLLAPSE_TIME
        return AnimationClip(cls.COLLAPSE, [
            Keyframe(0.0, cls._pose()),
            Keyframe(d * 0.4, buckle),
            Keyframe(d, cls._lie(**{R.HEAD: -14})),
        ], d, loop=False, blend_in=0.08)

    @classmethod
    def roar(cls) -> AnimationClip:
        '''Ruge tendido: levanta la cabeza con la boca muy abierta y la sostiene mientras dura la onda.'''
        up = cls._lie(**{R.BODY: 6, R.HEAD: 22, R.JAW: -40, R.TAIL: -64})
        hold = up.with_angles(**{R.HEAD: 26, R.JAW: -44})
        d = T.ROAR_DELAY + T.ROAR_TIME
        return AnimationClip(cls.ROAR, [
            Keyframe(0.0, cls._lie()),
            Keyframe(T.ROAR_DELAY, up),
            Keyframe(d - 0.3, hold),
            Keyframe(d, cls._lie()),
        ], d, loop=False, blend_in=0.1)

    @classmethod
    def lying(cls) -> AnimationClip:
        '''Tendido entre los pilares, respirando despacio; la cola se mueve apenas.'''
        a = cls._lie()
        b = cls._lie(**{R.BODY: 2, R.HEAD: -3, R.TAIL: -44, R.JAW: 2})
        half = cls.LYING_PERIOD / 2
        return AnimationClip(cls.LYING, [Keyframe(0.0, a), Keyframe(half, b)], cls.LYING_PERIOD, blend_in=0.3)

    @classmethod
    def lying_swipe(cls) -> AnimationClip:
        '''Zarpazo tendido: levanta la cabeza y la garra cercana (anticipación) y barre el suelo.'''
        raised = cls._lie(**{R.BODY: 6, R.HEAD: 10, R.JAW: -28, R.FRONT_UPPER_NEAR: 60, R.FRONT_LOWER_NEAR: 60})
        strike = cls._lie(**{R.BODY: -2, R.HEAD: -8, R.JAW: -16, R.FRONT_UPPER_NEAR: 10, R.FRONT_LOWER_NEAR: 70})
        w = T.LYING_SWIPE_WINDUP
        end = w + T.LYING_SWIPE_ACTIVE + T.LYING_SWIPE_RECOVER
        return AnimationClip(cls.LYING_SWIPE, [
            Keyframe(0.0, cls._lie()),
            Keyframe(w, raised),
            Keyframe(w + T.LYING_SWIPE_ACTIVE * 0.7, strike),
            Keyframe(end, cls._lie()),
        ], end, loop=False, blend_in=0.08)

    @classmethod
    def rise(cls) -> AnimationClip:
        '''Se levanta, regenerado: primero el pecho, después las patas traseras.'''
        half_up = cls._pose(**{
            R.BODY: 10, R.HEAD: 6, R.JAW: -12,
            R.FRONT_UPPER_NEAR: 0, R.FRONT_LOWER_NEAR: 6, R.FRONT_UPPER_FAR: -6, R.FRONT_LOWER_FAR: 8,
            R.HIND_UPPER_NEAR: 50, R.HIND_LOWER_NEAR: -100, R.HIND_UPPER_FAR: 46, R.HIND_LOWER_FAR: -96,
        })
        d = T.RISE_TIME
        return AnimationClip(cls.RISE, [
            Keyframe(0.0, cls._lie()),
            Keyframe(d * 0.5, half_up),
            Keyframe(d, cls._pose(**{R.HEAD: 4, R.JAW: -20})),
        ], d, loop=False, blend_in=0.1)

    @classmethod
    def dissolve(cls) -> AnimationClip:
        '''Se deshace en niebla: la cabeza se hunde y el cuerpo se afloja (la transparencia la pone el código).'''
        d = T.DISSOLVE_TIME
        return AnimationClip(cls.DISSOLVE, [
            Keyframe(0.0, cls._lie()),
            Keyframe(d, cls._lie(**{R.HEAD: -20, R.BODY: -3, R.TAIL: -40, R.JAW: -6})),
        ], d, loop=False, blend_in=0.2)
