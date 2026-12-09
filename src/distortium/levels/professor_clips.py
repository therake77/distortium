from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose import Pose
from distortium.entities.movement_state import MovementState
from distortium.levels.professor_rig import ProfessorRig as R
from distortium.shared.config import Config


class ProfessorClips:
    '''Animaciones del profesor: un clip por cada estado visual del ``Player``.

    Cada pose son ángulos en grados por hueso (ver nombres en ``ProfessorRig``) sumados al reposo
    (de pie, brazos y piernas rectos). Con el personaje mirando a la derecha:

    - brazo, antebrazo, muslo, pierna, faldón (cuelgan): positivo = hacia adelante.
      Codo: antebrazo positivo = se dobla bien. Rodilla: pierna NEGATIVO = se dobla bien.
    - torso, cabeza (suben desde su pivote): positivo = hacia atrás; negativo = se inclina adelante.

    ``grounded`` 1 apoya las suelas en la base de la hitbox (en el suelo); 0 deja el cuerpo donde lo
    pone la pose (en el aire, con las piernas recogidas los pies suben).

    Para retocar una animación se cambian estos números; los tiempos están en segundos.
    '''

    # Postura base de pie: un poco encorvado, brazos apenas adelante, piernas levemente abiertas
    STAND : dict[str, float] = {
        R.TORSO: -2, R.HEAD: -2,
        R.ARM_NEAR: 4, R.FOREARM_NEAR: 8, R.ARM_FAR: 12, R.FOREARM_FAR: 10,
        R.THIGH_NEAR: 5, R.SHIN_NEAR: -2, R.THIGH_FAR: -5, R.SHIN_FAR: -1,
        R.SKIRT: 1,
    }
    # Hacia dónde apunta el diapasón (ángulo absoluto en pantalla: 0 abajo, 90 adelante, 180 arriba)
    WEAPON_REST : float = 160.0         # de pie: casi vertical, la punta arriba y un poco adelante
    WEAPON_CARRY : float = 125.0        # corriendo o en el aire: en diagonal, la punta adelante y arriba

    IDLE_PERIOD : float = 3.2           # una respiración
    RUN_PERIOD : float = 0.56           # dos pasos (con PLAYER_RUN_SPEED = 240 px/s, ~67 px por paso)
    PARRY_HIT : float = 0.05            # s hasta la pose de rebatir (bien dentro de PARRY_WINDOW)
    PARRY_HOLD : float = 0.18           # s que se sostiene (= PARRY_WINDOW)
    PARRY_END : float = 0.58            # s hasta volver a la guardia (= ventana + recuperación por fallo)

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [cls.idle(), cls.run(), cls.jump(), cls.fall(), cls.wall_slide(), cls.parry(), cls.attack(),
                 cls.attack_up(), cls.attack_down(), cls.hurt()]
        return {clip.name: clip for clip in clips}

    @classmethod
    def _pose(
            cls,
            grounded : float = 1.0,
            offset : tuple[float, float] = (0.0, 0.0),
            weapon : float | None = None,
            **angles : float
        ) -> Pose:
        '''La postura base con algunos ángulos cambiados. Las claves son los nombres de los huesos.'''
        return cls._aim(Pose({**cls.STAND, **angles}, offset, grounded), cls.WEAPON_REST if weapon is None else weapon)

    @classmethod
    def _aim(cls, pose : Pose, weapon : float) -> Pose:
        '''La pose con el diapasón apuntando a ``weapon`` (absoluto, ver ``WEAPON_REST``): como cuelga de la
        mano, su ángulo propio es el buscado menos el giro acumulado de torso, brazo y antebrazo.'''
        chain = pose.angle(R.TORSO) + pose.angle(R.ARM_NEAR) + pose.angle(R.FOREARM_NEAR)
        return pose.with_angles(**{R.WEAPON: weapon - chain})

    # ------------------------------------------------------------------ en el suelo

    @classmethod
    def idle(cls) -> AnimationClip:
        '''Respiración: el torso se endereza al inhalar y los brazos acompañan; las rodillas apenas ceden.'''
        exhale = cls._pose()
        inhale = cls._pose(**{R.TORSO: 1, R.HEAD: -4, R.ARM_NEAR: 2, R.ARM_FAR: 10, R.FOREARM_NEAR: 10,
                              R.THIGH_NEAR: 7, R.SHIN_NEAR: -5, R.THIGH_FAR: -3, R.SHIN_FAR: -4})
        half = cls.IDLE_PERIOD / 2
        return AnimationClip(MovementState.IDLE, [Keyframe(0.0, exhale), Keyframe(half, inhale)],
                             cls.IDLE_PERIOD, loop=True, blend_in=0.15)

    @classmethod
    def run(cls) -> AnimationClip:
        '''Ciclo de carrera: contacto, paso, contacto con la otra pierna, paso. Brazos opuestos a las
        piernas, codos doblados, el torso inclinado hacia adelante y el faldón que se balancea atrás.'''
        contact_near = cls._pose(weapon=cls.WEAPON_CARRY, **{
            R.TORSO: -10, R.HEAD: 8,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -10, R.THIGH_FAR: -34, R.SHIN_FAR: -30,
            R.ARM_NEAR: -32, R.FOREARM_NEAR: 70, R.ARM_FAR: 38, R.FOREARM_FAR: 75,
            R.SKIRT: -4,
        })
        passing_near = cls._pose(weapon=cls.WEAPON_CARRY, **{
            R.TORSO: -12, R.HEAD: 8,
            R.THIGH_NEAR: -10, R.SHIN_NEAR: -12, R.THIGH_FAR: 6, R.SHIN_FAR: -85,
            R.ARM_NEAR: 2, R.FOREARM_NEAR: 80, R.ARM_FAR: 4, R.FOREARM_FAR: 80,
            R.SKIRT: -11,
        })
        contact_far = cls._pose(weapon=cls.WEAPON_CARRY, **{
            R.TORSO: -10, R.HEAD: 8,
            R.THIGH_FAR: 24, R.SHIN_FAR: -10, R.THIGH_NEAR: -34, R.SHIN_NEAR: -30,
            R.ARM_FAR: -32, R.FOREARM_FAR: 70, R.ARM_NEAR: 38, R.FOREARM_NEAR: 75,
            R.SKIRT: -4,
        })
        passing_far = cls._pose(weapon=cls.WEAPON_CARRY, **{
            R.TORSO: -12, R.HEAD: 8,
            R.THIGH_FAR: -10, R.SHIN_FAR: -12, R.THIGH_NEAR: 6, R.SHIN_NEAR: -85,
            R.ARM_FAR: 2, R.FOREARM_FAR: 80, R.ARM_NEAR: 4, R.FOREARM_NEAR: 80,
            R.SKIRT: -11,
        })
        quarter = cls.RUN_PERIOD / 4
        return AnimationClip(MovementState.RUN, [
            Keyframe(0.0, contact_near),
            Keyframe(quarter, passing_near),
            Keyframe(2 * quarter, contact_far),
            Keyframe(3 * quarter, passing_far),
        ], cls.RUN_PERIOD, loop=True, blend_in=0.08)

    @classmethod
    def parry(cls) -> AnimationClip:
        '''Rebatir: el brazo cercano sale hacia adelante y arriba (donde irá el diapasón), el cuerpo se
        afirma; se sostiene mientras dura la ventana y después baja despacio (la recuperación).'''
        guard = cls._pose(weapon=135, **{R.TORSO: -4, R.ARM_NEAR: 20, R.FOREARM_NEAR: 40})
        strike = cls._pose(weapon=150, **{
            R.TORSO: -8, R.HEAD: 2,
            R.ARM_NEAR: 96, R.FOREARM_NEAR: 46, R.ARM_FAR: -26, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 28, R.SHIN_NEAR: -28, R.THIGH_FAR: -18, R.SHIN_FAR: 0,
            R.SKIRT: 8,
        })
        held = cls._aim(strike.with_angles(**{R.ARM_NEAR: 90, R.FOREARM_NEAR: 50, R.SKIRT: 4}), 150)
        return AnimationClip(MovementState.PARRY, [
            Keyframe(0.0, guard),
            Keyframe(cls.PARRY_HIT, strike),
            Keyframe(cls.PARRY_HOLD, held),
            Keyframe(cls.PARRY_END, cls._pose()),
        ], cls.PARRY_END, loop=False, blend_in=0.04)

    @classmethod
    def attack(cls) -> AnimationClip:
        '''Estocada del diapasón: recoge el brazo cercano (anticipación) y lo dispara recto hacia adelante a
        la altura del pecho, con el cuerpo en estocada (pierna cercana adelante, lejana atrás). Los tiempos
        son los de ``Config.WEAPON_THRUST_*``, así la punta sale cuando el golpe empieza a dañar.'''
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = cls._pose(weapon=100, **{
            R.TORSO: 2, R.HEAD: -2,
            R.ARM_NEAR: 30, R.FOREARM_NEAR: 100, R.ARM_FAR: -10, R.FOREARM_FAR: 30,
            R.THIGH_NEAR: 10, R.SHIN_NEAR: -10, R.THIGH_FAR: -8, R.SHIN_FAR: -4,
        })
        lunge = cls._pose(weapon=90, **{
            R.TORSO: -12, R.HEAD: 8,
            R.ARM_NEAR: 88, R.FOREARM_NEAR: 4, R.ARM_FAR: -34, R.FOREARM_FAR: 36,
            R.THIGH_NEAR: 30, R.SHIN_NEAR: -16, R.THIGH_FAR: -26, R.SHIN_FAR: -6,
            R.SKIRT: -8,
        })
        held = cls._aim(lunge.with_angles(**{R.ARM_NEAR: 86, R.FOREARM_NEAR: 8, R.TORSO: -10}), 90)
        return AnimationClip(MovementState.ATTACK, [
            Keyframe(0.0, cls._pose()),
            Keyframe(windup, drawn),
            Keyframe(windup + active * 0.4, lunge),
            Keyframe(windup + active, held),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def attack_up(cls) -> AnimationClip:
        '''Estocada hacia arriba: baja el diapasón contra el pecho y lo dispara vertical sobre la cabeza.'''
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = cls._pose(weapon=175, **{
            R.TORSO: 2, R.HEAD: 4, R.ARM_NEAR: 30, R.FOREARM_NEAR: 110, R.ARM_FAR: -6, R.FOREARM_FAR: 20,
            R.THIGH_NEAR: 8, R.SHIN_NEAR: -14, R.THIGH_FAR: -6, R.SHIN_FAR: -6,
        })
        thrust = cls._pose(weapon=180, **{
            R.TORSO: 4, R.HEAD: 14, R.ARM_NEAR: 168, R.FOREARM_NEAR: 6, R.ARM_FAR: -20, R.FOREARM_FAR: 30,
            R.THIGH_NEAR: 4, R.SHIN_NEAR: -2, R.THIGH_FAR: -4, R.SHIN_FAR: 0, R.SKIRT: -4,
        })
        return AnimationClip(MovementState.ATTACK_UP, [
            Keyframe(0.0, cls._pose()),
            Keyframe(windup, drawn),
            Keyframe(windup + active * 0.4, thrust),
            Keyframe(windup + active, thrust),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def attack_down(cls) -> AnimationClip:
        '''Estocada hacia abajo en el aire: recoge las rodillas y clava el diapasón vertical bajo los pies.'''
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = cls._pose(grounded=0.0, weapon=10, **{
            R.TORSO: -6, R.HEAD: -6, R.ARM_NEAR: 60, R.FOREARM_NEAR: 70, R.ARM_FAR: -30, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 40, R.SHIN_NEAR: -60, R.THIGH_FAR: 30, R.SHIN_FAR: -50, R.SKIRT: -10,
        })
        thrust = cls._pose(grounded=0.0, weapon=0, **{
            R.TORSO: -10, R.HEAD: -10, R.ARM_NEAR: 16, R.FOREARM_NEAR: -6, R.ARM_FAR: -40, R.FOREARM_FAR: 50,
            R.THIGH_NEAR: 56, R.SHIN_NEAR: -86, R.THIGH_FAR: 44, R.SHIN_FAR: -76, R.SKIRT: -16,
        })
        return AnimationClip(MovementState.ATTACK_DOWN, [
            Keyframe(0.0, drawn),
            Keyframe(windup, drawn),
            Keyframe(windup + active * 0.4, thrust),
            Keyframe(end, thrust),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def hurt(cls) -> AnimationClip:
        '''Golpeado o empujado: el tronco se echa atrás, los brazos se abren y las piernas se recogen.'''
        hit = cls._pose(grounded=0.0, weapon=150, **{
            R.TORSO: 14, R.HEAD: 10,
            R.ARM_NEAR: 60, R.FOREARM_NEAR: 30, R.ARM_FAR: -40, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -40, R.THIGH_FAR: 10, R.SHIN_FAR: -30,
            R.SKIRT: 14,
        })
        shaken = cls._aim(hit.with_angles(**{R.TORSO: 10, R.ARM_NEAR: 70, R.ARM_FAR: -30, R.SKIRT: 18}), 155)
        return AnimationClip(MovementState.HURT, [Keyframe(0.0, hit), Keyframe(0.12, shaken)],
                             0.24, loop=True, blend_in=0.04)

    # ------------------------------------------------------------------ en el aire

    @classmethod
    def jump(cls) -> AnimationClip:
        '''Subida: rodilla cercana arriba, la otra pierna estirada atrás, brazo cercano hacia arriba.
        El faldón queda abajo y atrás (inercia).'''
        takeoff = cls._pose(grounded=0.0, weapon=cls.WEAPON_CARRY, **{
            R.TORSO: -8, R.HEAD: 4,
            R.THIGH_NEAR: 26, R.SHIN_NEAR: -40, R.THIGH_FAR: -14, R.SHIN_FAR: -16,
            R.ARM_NEAR: 60, R.FOREARM_NEAR: 40, R.ARM_FAR: -20, R.FOREARM_FAR: 30,
            R.SKIRT: -6,
        })
        rising = cls._pose(grounded=0.0, weapon=cls.WEAPON_CARRY + 15, **{
            R.TORSO: -6, R.HEAD: 6,
            R.THIGH_NEAR: 52, R.SHIN_NEAR: -74, R.THIGH_FAR: -12, R.SHIN_FAR: -30,
            R.ARM_NEAR: 122, R.FOREARM_NEAR: 34, R.ARM_FAR: -36, R.FOREARM_FAR: 36,
            R.SKIRT: -12,
        })
        return AnimationClip(MovementState.JUMP, [Keyframe(0.0, takeoff), Keyframe(0.22, rising)],
                             0.22, loop=False, blend_in=0.06)

    @classmethod
    def fall(cls) -> AnimationClip:
        '''Caída: brazos abiertos que se agitan, piernas que buscan el suelo y el faldón levantado por el aire.'''
        a = cls._pose(grounded=0.0, weapon=cls.WEAPON_CARRY, **{
            R.TORSO: 2, R.HEAD: -8,
            R.THIGH_NEAR: 18, R.SHIN_NEAR: -26, R.THIGH_FAR: -10, R.SHIN_FAR: -14,
            R.ARM_NEAR: 100, R.FOREARM_NEAR: 34, R.ARM_FAR: -44, R.FOREARM_FAR: 46,
            R.SKIRT: -18,
        })
        b = cls._aim(a.with_angles(**{R.ARM_NEAR: 88, R.FOREARM_NEAR: 44, R.ARM_FAR: -34, R.FOREARM_FAR: 36,
                             R.THIGH_NEAR: 14, R.SHIN_NEAR: -20, R.SKIRT: -26}), cls.WEAPON_CARRY + 8)
        return AnimationClip(MovementState.FALL, [Keyframe(0.0, a), Keyframe(0.3, b)],
                             0.6, loop=True, blend_in=0.15)

    @classmethod
    def wall_slide(cls) -> AnimationClip:
        '''Deslizando por una pared (mira hacia ella): mano y pie contra la pared, cuerpo apartado y el
        faldón que sube por el roce del aire.'''
        a = cls._pose(grounded=0.0, weapon=cls.WEAPON_CARRY, **{
            R.TORSO: 8, R.HEAD: -6,
            R.ARM_NEAR: 84, R.FOREARM_NEAR: 22, R.ARM_FAR: 50, R.FOREARM_FAR: 50,
            R.THIGH_NEAR: 48, R.SHIN_NEAR: -40, R.THIGH_FAR: 6, R.SHIN_FAR: -30,
            R.SKIRT: -20,
        })
        b = cls._aim(a.with_angles(**{R.ARM_NEAR: 88, R.FOREARM_NEAR: 18, R.SKIRT: -26}), cls.WEAPON_CARRY)
        return AnimationClip(MovementState.WALL_SLIDE, [Keyframe(0.0, a), Keyframe(0.2, b)],
                             0.4, loop=True, blend_in=0.08)
