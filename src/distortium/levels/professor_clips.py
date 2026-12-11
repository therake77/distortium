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
    IDLE_PERIOD : float = 3.2           # una respiración
    RUN_PERIOD : float = 0.56           # dos pasos (con PLAYER_RUN_SPEED = 240 px/s, ~67 px por paso)
    PARRY_WINDUP : float = 0.03         # s de la anticipación del parry (solo se ve: la ventana ya está activa)
    PARRY_HIT : float = 0.06            # s hasta la guardia (bien dentro de PARRY_WINDOW)
    PARRY_SETTLE : float = 0.11         # s en que la guardia se asienta tras pasarse un poco
    PARRY_HOLD : float = Config.PARRY_WINDOW    # s que se sostiene la guardia
    RIPOSTE_END : float = 0.22          # s del contragolpe tras rebatir (= PlayerController.RIPOSTE_POSE)
    THROW_END : float = 0.25            # s del lanzamiento del diapasón (= PlayerController.THROW_POSE)

    @classmethod
    def all(cls) -> dict[str, AnimationClip]:
        clips = [cls.idle(), cls.run(), cls.dash(), cls.jump(), cls.fall(), cls.wall_slide(), cls.parry(),
                 cls.parry_riposte(), cls.parry_recover(), cls.wave_charge(), cls.wave_release(), cls.sweep(),
                 cls.counter_sweep(), cls.slam(), cls.attack(), cls.attack_up(), cls.attack_down(), cls.throw(), cls.hurt()]
        return {clip.name: clip for clip in clips}

    @classmethod
    def _pose(
            cls,
            grounded : float = 1.0,
            offset : tuple[float, float] = (0.0, 0.0),
            **angles : float
        ) -> Pose:
        '''La postura base con algunos ángulos cambiados. Las claves son los nombres de los huesos.'''
        return Pose({**cls.STAND, **angles}, offset, grounded)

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
        contact_near = cls._pose(**{
            R.TORSO: -10, R.HEAD: 8,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -10, R.THIGH_FAR: -34, R.SHIN_FAR: -30,
            R.ARM_NEAR: -32, R.FOREARM_NEAR: 70, R.ARM_FAR: 38, R.FOREARM_FAR: 75,
            R.SKIRT: -4,
        })
        passing_near = cls._pose(**{
            R.TORSO: -12, R.HEAD: 8,
            R.THIGH_NEAR: -10, R.SHIN_NEAR: -12, R.THIGH_FAR: 6, R.SHIN_FAR: -85,
            R.ARM_NEAR: 2, R.FOREARM_NEAR: 80, R.ARM_FAR: 4, R.FOREARM_FAR: 80,
            R.SKIRT: -11,
        })
        contact_far = cls._pose(**{
            R.TORSO: -10, R.HEAD: 8,
            R.THIGH_FAR: 24, R.SHIN_FAR: -10, R.THIGH_NEAR: -34, R.SHIN_NEAR: -30,
            R.ARM_FAR: -32, R.FOREARM_FAR: 70, R.ARM_NEAR: 38, R.FOREARM_NEAR: 75,
            R.SKIRT: -4,
        })
        passing_far = cls._pose(**{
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
    def dash(cls) -> AnimationClip:
        '''Dash (casi siempre un paso atrás, mirando al frente): agachado, el torso echado atrás, la
        pierna cercana adelante y la lejana estirada hacia donde va, brazos abiertos para equilibrarse y
        el faldón que se queda adelante por la inercia. Dura lo que el dash (``PLAYER_DASH_TIME``).'''
        launch = cls._pose(**{
            R.TORSO: 10, R.HEAD: -8,
            R.THIGH_NEAR: 34, R.SHIN_NEAR: -46, R.THIGH_FAR: -30, R.SHIN_FAR: -12,
            R.ARM_NEAR: 40, R.FOREARM_NEAR: 30, R.ARM_FAR: -36, R.FOREARM_FAR: 40,
            R.SKIRT: 16,
        })
        glide = launch.with_angles(**{R.TORSO: 8, R.ARM_NEAR: 48, R.ARM_FAR: -42, R.SKIRT: 24})
        return AnimationClip(MovementState.DASH, [Keyframe(0.0, launch), Keyframe(Config.PLAYER_DASH_TIME, glide)],
                             Config.PLAYER_DASH_TIME, loop=False, blend_in=0.03)

    @classmethod
    def _guard(cls) -> Pose:
        '''Guardia del parry: el diapasón cruzado en diagonal delante del cuerpo (púas arriba y atrás,
        pomo abajo y adelante),
        tomado del centro con la mano cercana; la lejana lo sujeta más abajo. Rodillas flexionadas.'''
        return cls._pose(**{
            R.TORSO: -4, R.HEAD: 2,
            R.ARM_NEAR: 64, R.FOREARM_NEAR: 64, R.ARM_FAR: 36, R.FOREARM_FAR: 62,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -28, R.THIGH_FAR: -18, R.SHIN_FAR: -8,
            R.SKIRT: 6, R.WEAPON_HAND: 0,
        })

    @classmethod
    def parry(cls) -> AnimationClip:
        '''Rebatir: se carga un instante hacia atrás (el diapasón bajo, el torso atrás, las rodillas
        ceden), lo sube de golpe cruzándolo en diagonal pasándose un poco (más agachado, brazos más
        adelante) y se asienta en la guardia (``_guard``); mientras dura la ventana las púas tiemblan
        apenas, como un diapasón listo para sonar. La anticipación es solo visual: la ventana de ``Parry``
        empieza al apretar.'''
        guard = cls._guard()
        windup = cls._pose(**{
            R.TORSO: 6, R.HEAD: -4,
            R.ARM_NEAR: 8, R.FOREARM_NEAR: 72, R.ARM_FAR: -6, R.FOREARM_FAR: 58,
            R.THIGH_NEAR: 16, R.SHIN_NEAR: -18, R.THIGH_FAR: -14, R.SHIN_FAR: -6,
            R.SKIRT: -4, R.WEAPON_HAND: 18,
        })
        snap = guard.with_angles(**{
            R.TORSO: -9, R.HEAD: 5, R.ARM_NEAR: 72, R.FOREARM_NEAR: 56, R.ARM_FAR: 42,
            R.THIGH_NEAR: 30, R.SHIN_NEAR: -36, R.THIGH_FAR: -22, R.SHIN_FAR: -12,
            R.SKIRT: 10, R.WEAPON_HAND: -5,
        })
        quiver = guard.with_angles(**{R.WEAPON_HAND: -2, R.FOREARM_NEAR: 66})
        return AnimationClip(MovementState.PARRY, [
            Keyframe(0.0, cls._pose(**{R.ARM_NEAR: 20, R.FOREARM_NEAR: 50})),
            Keyframe(cls.PARRY_WINDUP, windup),
            Keyframe(cls.PARRY_HIT, snap),
            Keyframe(cls.PARRY_SETTLE, guard),
            Keyframe(cls.PARRY_SETTLE + 0.04, quiver),
            Keyframe(cls.PARRY_SETTLE + 0.08, guard),
            Keyframe(cls.PARRY_HOLD, quiver),
        ], cls.PARRY_HOLD, loop=False, blend_in=0.02)

    @classmethod
    def parry_riposte(cls) -> AnimationClip:
        '''Rebatió: primero el impacto lo hace ceder (el torso va atrás, las rodillas se comprimen, los
        brazos se recogen contra el pecho y las púas se van atrás; el faldón sigue adelante por la inercia),
        después empuja el asta hacia adelante pasándose un poco (un contragolpe corto, la punta se acuesta)
        y vuelve a la guardia, más suelta. Acompaña al retroceso (``PARRY_RECOIL_*``).'''
        give = cls._pose(**{
            R.TORSO: 7, R.HEAD: -6,
            R.ARM_NEAR: 46, R.FOREARM_NEAR: 82, R.ARM_FAR: 22, R.FOREARM_FAR: 74,
            R.THIGH_NEAR: 36, R.SHIN_NEAR: -46, R.THIGH_FAR: -28, R.SHIN_FAR: -16,
            R.SKIRT: 14, R.WEAPON_HAND: 10,
        })
        push = cls._pose(**{
            R.TORSO: -12, R.HEAD: 8,
            R.ARM_NEAR: 92, R.FOREARM_NEAR: 22, R.ARM_FAR: 64, R.FOREARM_FAR: 36,
            R.THIGH_NEAR: 32, R.SHIN_NEAR: -22, R.THIGH_FAR: -22, R.SHIN_FAR: -6,
            R.SKIRT: -6, R.WEAPON_HAND: -12,
        })
        overshoot = push.with_angles(**{R.TORSO: -16, R.ARM_NEAR: 98, R.FOREARM_NEAR: 16, R.WEAPON_HAND: -16,
                                        R.THIGH_NEAR: 34, R.SKIRT: -10})
        settle = cls._guard().with_angles(**{R.ARM_NEAR: 56, R.FOREARM_NEAR: 58, R.WEAPON_HAND: -4})
        return AnimationClip(MovementState.PARRY_RIPOSTE, [
            Keyframe(0.0, cls._guard()),
            Keyframe(0.035, give),
            Keyframe(0.07, give.with_angles(**{R.TORSO: 5, R.SHIN_NEAR: -44})),
            Keyframe(0.11, overshoot),
            Keyframe(0.15, push),
            Keyframe(cls.RIPOSTE_END, settle),
        ], cls.RIPOSTE_END, loop=False, blend_in=0.01)

    @classmethod
    def parry_recover(cls) -> AnimationClip:
        '''La ventana pasó sin rebatir nada: la punta cae, los brazos bajan y el cuerpo se afloja. Se ve
        expuesto toda la recuperación.'''
        droop = cls._pose(**{
            R.TORSO: -8, R.HEAD: 8,
            R.ARM_NEAR: 30, R.FOREARM_NEAR: 44, R.ARM_FAR: 14, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 12, R.SHIN_NEAR: -12, R.THIGH_FAR: -10, R.SHIN_FAR: -4,
            R.SKIRT: 2, R.WEAPON_HAND: 40,
        })
        return AnimationClip(MovementState.PARRY_RECOVER, [
            Keyframe(0.0, cls._guard()),
            Keyframe(Config.PARRY_RECOVERY_FAIL * 0.6, droop),
            Keyframe(Config.PARRY_RECOVERY_FAIL, droop.with_angles(**{R.WEAPON_HAND: 46, R.ARM_NEAR: 26})),
        ], Config.PARRY_RECOVERY_FAIL, loop=False, blend_in=0.03)

    # ------------------------------------------------------------------ onda sonora

    @classmethod
    def wave_charge(cls) -> AnimationClip:
        '''Carga la onda: sostiene el diapasón vertical en alto con las dos manos (púas arriba, pomo a la
        altura del pecho), el tronco apenas atrás y las rodillas firmes. Las púas vibran (bucle corto).'''
        raised = cls._pose(**{
            R.TORSO: 6, R.HEAD: -2,
            R.ARM_NEAR: 112, R.FOREARM_NEAR: 46, R.ARM_FAR: 96, R.FOREARM_FAR: 56,
            R.THIGH_NEAR: 18, R.SHIN_NEAR: -20, R.THIGH_FAR: -16, R.SHIN_FAR: -8,
            R.SKIRT: 4, R.WEAPON_HAND: -36,
        })
        shiver = raised.with_angles(**{R.WEAPON_HAND: -32, R.FOREARM_NEAR: 48})
        return AnimationClip(MovementState.WAVE_CHARGE, [
            Keyframe(0.0, raised),
            Keyframe(0.05, shiver),
        ], 0.1, loop=True, blend_in=0.08)

    @classmethod
    def wave_release(cls) -> AnimationClip:
        '''Clava el pomo contra el suelo delante suyo: baja el diapasón vertical de golpe con el cuerpo
        encima (``WAVE_STAMP_TIME``), lo sostiene apoyado un instante y se endereza.'''
        stamp = cls._pose(**{
            R.TORSO: -16, R.HEAD: 10,
            R.ARM_NEAR: 46, R.FOREARM_NEAR: 8, R.ARM_FAR: 34, R.FOREARM_FAR: 18,
            R.THIGH_NEAR: 30, R.SHIN_NEAR: -34, R.THIGH_FAR: -18, R.SHIN_FAR: -10,
            R.SKIRT: -8, R.WEAPON_HAND: -34,
        })
        return AnimationClip(MovementState.WAVE_RELEASE, [
            Keyframe(0.0, cls.wave_charge().sample(0.0)),
            Keyframe(Config.WAVE_STAMP_TIME, stamp),
            Keyframe(Config.WAVE_RELEASE_TIME * 0.7, stamp.with_angles(**{R.TORSO: -12, R.ARM_NEAR: 42})),
            Keyframe(Config.WAVE_RELEASE_TIME, cls._pose(**{R.ARM_NEAR: 40, R.FOREARM_NEAR: 20, R.WEAPON_HAND: -34})),
        ], Config.WAVE_RELEASE_TIME, loop=False, blend_in=0.02)

    # ------------------------------------------------------------------ combo horizontal
    # Los tiempos de cada clip son los de su golpe en ``Config.WEAPON_*``: el brazo llega a la pose del
    # golpe cuando empieza a dañar. Cada golpe arranca donde terminó el anterior (el barrido termina
    # abajo, el contrabarrido arriba, el golpe descendente en el suelo) para que la cadena fluya.
    # El arma no se dibuja al atacar: se ve su estela (``SweepTrail`` o ``StabTrail``).

    @classmethod
    def sweep(cls) -> AnimationClip:
        '''Combo 1, barrido: el brazo sube por detrás de la cabeza y baja en arco hasta adelante-abajo,
        con el tronco que acompaña hacia adelante.'''
        windup = Config.WEAPON_SWEEP_WINDUP
        active = Config.WEAPON_SWEEP_ACTIVE
        end = windup + active + Config.WEAPON_SWEEP_RECOVERY
        drawn = cls._pose(**{
            R.TORSO: 6, R.HEAD: -2,
            R.ARM_NEAR: 165, R.FOREARM_NEAR: 50, R.ARM_FAR: -20, R.FOREARM_FAR: 30,
            R.THIGH_NEAR: 14, R.SHIN_NEAR: -10, R.THIGH_FAR: -12, R.SHIN_FAR: -4,
        })
        cut = cls._pose(**{
            R.TORSO: -14, R.HEAD: 8,
            R.ARM_NEAR: 50, R.FOREARM_NEAR: 6, R.ARM_FAR: -30, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 26, R.SHIN_NEAR: -20, R.THIGH_FAR: -22, R.SHIN_FAR: -6,
            R.SKIRT: -8,
        })
        follow = cut.with_angles(**{R.ARM_NEAR: 38, R.FOREARM_NEAR: 10, R.TORSO: -12})
        return AnimationClip(MovementState.SWEEP, [
            Keyframe(0.0, cls._pose()),
            Keyframe(windup, drawn),
            Keyframe(windup + active * 0.6, cut),
            Keyframe(windup + active, follow),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def counter_sweep(cls) -> AnimationClip:
        '''Combo 2, contrabarrido: desde abajo, el brazo vuelve en arco hacia arriba y atrás; el tronco
        se endereza.'''
        windup = Config.WEAPON_SWEEP_WINDUP
        active = Config.WEAPON_SWEEP_ACTIVE
        end = windup + active + Config.WEAPON_SWEEP_RECOVERY
        low = cls._pose(**{
            R.TORSO: -12, R.HEAD: 8,
            R.ARM_NEAR: 20, R.FOREARM_NEAR: 20, R.ARM_FAR: -30, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -20, R.THIGH_FAR: -20, R.SHIN_FAR: -6,
            R.SKIRT: -8,
        })
        rise = cls._pose(**{
            R.TORSO: 4, R.HEAD: 0,
            R.ARM_NEAR: 140, R.FOREARM_NEAR: 10, R.ARM_FAR: -12, R.FOREARM_FAR: 24,
            R.THIGH_NEAR: 18, R.SHIN_NEAR: -10, R.THIGH_FAR: -16, R.SHIN_FAR: -4,
            R.SKIRT: 4,
        })
        follow = rise.with_angles(**{R.ARM_NEAR: 152, R.FOREARM_NEAR: 16, R.TORSO: 6})
        return AnimationClip(MovementState.COUNTER_SWEEP, [
            Keyframe(0.0, low),
            Keyframe(windup, low.with_angles(**{R.ARM_NEAR: 4, R.TORSO: -14})),
            Keyframe(windup + active * 0.6, rise),
            Keyframe(windup + active, follow),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def slam(cls) -> AnimationClip:
        '''Combo 3, golpe descendente: los dos brazos suben el asta por detrás de la cabeza con el tronco
        echado atrás (anticipación larga) y la dejan caer al frente: el tronco se dobla, las rodillas ceden
        y el profesor queda inclinado sobre el golpe un momento antes de recuperarse.'''
        windup = Config.WEAPON_SLAM_WINDUP
        active = Config.WEAPON_SLAM_ACTIVE
        end = windup + active + Config.WEAPON_SLAM_RECOVERY
        raised = cls._pose(**{
            R.TORSO: 12, R.HEAD: -4,
            R.ARM_NEAR: 195, R.FOREARM_NEAR: 40, R.ARM_FAR: 175, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 18, R.SHIN_NEAR: -22, R.THIGH_FAR: -14, R.SHIN_FAR: -10,
            R.SKIRT: 6,
        })
        impact = cls._pose(**{
            R.TORSO: -26, R.HEAD: 14,
            R.ARM_NEAR: 60, R.FOREARM_NEAR: 0, R.ARM_FAR: 50, R.FOREARM_FAR: 10,
            R.THIGH_NEAR: 40, R.SHIN_NEAR: -42, R.THIGH_FAR: -26, R.SHIN_FAR: -14,
            R.SKIRT: -14,
        })
        settled = impact.with_angles(**{R.TORSO: -24, R.ARM_NEAR: 54, R.ARM_FAR: 46, R.SHIN_NEAR: -38})
        return AnimationClip(MovementState.SLAM, [
            Keyframe(0.0, cls._pose(**{R.ARM_NEAR: 150, R.FOREARM_NEAR: 20})),
            Keyframe(windup, raised),
            Keyframe(windup + active * 0.5, impact),
            Keyframe(windup + active + Config.WEAPON_SLAM_RECOVERY * 0.6, settled),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.04)

    @classmethod
    def attack(cls) -> AnimationClip:
        '''Combo 4, estocada final: recoge el brazo cercano (anticipación) y lo dispara recto hacia adelante
        a la altura del pecho, con el cuerpo en estocada (pierna cercana adelante, lejana atrás).'''
        windup = Config.WEAPON_FINISH_WINDUP
        active = Config.WEAPON_FINISH_ACTIVE
        end = windup + active + Config.WEAPON_FINISH_RECOVERY
        drawn = cls._pose(**{
            R.TORSO: 2, R.HEAD: -2,
            R.ARM_NEAR: 30, R.FOREARM_NEAR: 100, R.ARM_FAR: -10, R.FOREARM_FAR: 30,
            R.THIGH_NEAR: 10, R.SHIN_NEAR: -10, R.THIGH_FAR: -8, R.SHIN_FAR: -4,
        })
        lunge = cls._pose(**{
            R.TORSO: -12, R.HEAD: 8,
            R.ARM_NEAR: 88, R.FOREARM_NEAR: 4, R.ARM_FAR: -34, R.FOREARM_FAR: 36,
            R.THIGH_NEAR: 30, R.SHIN_NEAR: -16, R.THIGH_FAR: -26, R.SHIN_FAR: -6,
            R.SKIRT: -8,
        })
        held = lunge.with_angles(**{R.ARM_NEAR: 86, R.FOREARM_NEAR: 8, R.TORSO: -10})
        return AnimationClip(MovementState.ATTACK, [
            Keyframe(0.0, cls._pose()),
            Keyframe(windup, drawn),
            Keyframe(windup + active * 0.4, lunge),
            Keyframe(windup + active, held),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def throw(cls) -> AnimationClip:
        '''Lanza el diapasón: el brazo cercano sube atrás con el codo doblado (anticipación breve), lo dispara
        hacia adelante con el tronco inclinado y se endereza mientras el diapasón vuela.'''
        cocked = cls._pose(**{
            R.TORSO: 4, R.HEAD: -2,
            R.ARM_NEAR: 150, R.FOREARM_NEAR: 70, R.ARM_FAR: -10, R.FOREARM_FAR: 24,
            R.THIGH_NEAR: 12, R.SHIN_NEAR: -10, R.THIGH_FAR: -10, R.SHIN_FAR: -4,
        })
        released = cls._pose(**{
            R.TORSO: -14, R.HEAD: 8,
            R.ARM_NEAR: 92, R.FOREARM_NEAR: 2, R.ARM_FAR: -30, R.FOREARM_FAR: 30,
            R.THIGH_NEAR: 28, R.SHIN_NEAR: -16, R.THIGH_FAR: -24, R.SHIN_FAR: -6,
            R.SKIRT: -8,
        })
        end = cls.THROW_END
        return AnimationClip(MovementState.THROW, [
            Keyframe(0.0, cls._pose()),
            Keyframe(end * 0.25, cocked),
            Keyframe(end * 0.5, released),
            Keyframe(end * 0.8, released.with_angles(**{R.TORSO: -8, R.ARM_NEAR: 70})),
            Keyframe(end, cls._pose()),
        ], end, loop=False, blend_in=0.03)

    @classmethod
    def attack_up(cls) -> AnimationClip:
        '''Estocada hacia arriba: baja el brazo contra el pecho y lo dispara vertical sobre la cabeza.'''
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = cls._pose(**{
            R.TORSO: 2, R.HEAD: 4, R.ARM_NEAR: 30, R.FOREARM_NEAR: 110, R.ARM_FAR: -6, R.FOREARM_FAR: 20,
            R.THIGH_NEAR: 8, R.SHIN_NEAR: -14, R.THIGH_FAR: -6, R.SHIN_FAR: -6,
        })
        thrust = cls._pose(**{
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
        '''Estocada hacia abajo en el aire: recoge las rodillas y estira el brazo vertical hacia abajo.'''
        windup = Config.WEAPON_THRUST_WINDUP
        active = Config.WEAPON_THRUST_ACTIVE
        end = windup + active + Config.WEAPON_THRUST_RECOVERY
        drawn = cls._pose(grounded=0.0, **{
            R.TORSO: -6, R.HEAD: -6, R.ARM_NEAR: 60, R.FOREARM_NEAR: 70, R.ARM_FAR: -30, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 40, R.SHIN_NEAR: -60, R.THIGH_FAR: 30, R.SHIN_FAR: -50, R.SKIRT: -10,
        })
        thrust = cls._pose(grounded=0.0, **{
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
        hit = cls._pose(grounded=0.0, **{
            R.TORSO: 14, R.HEAD: 10,
            R.ARM_NEAR: 60, R.FOREARM_NEAR: 30, R.ARM_FAR: -40, R.FOREARM_FAR: 40,
            R.THIGH_NEAR: 24, R.SHIN_NEAR: -40, R.THIGH_FAR: 10, R.SHIN_FAR: -30,
            R.SKIRT: 14,
        })
        shaken = hit.with_angles(**{R.TORSO: 10, R.ARM_NEAR: 70, R.ARM_FAR: -30, R.SKIRT: 18})
        return AnimationClip(MovementState.HURT, [Keyframe(0.0, hit), Keyframe(0.12, shaken)],
                             0.24, loop=True, blend_in=0.04)

    # ------------------------------------------------------------------ en el aire

    @classmethod
    def jump(cls) -> AnimationClip:
        '''Subida: rodilla cercana arriba, la otra pierna estirada atrás, brazo cercano hacia arriba.
        El faldón queda abajo y atrás (inercia).'''
        takeoff = cls._pose(grounded=0.0, **{
            R.TORSO: -8, R.HEAD: 4,
            R.THIGH_NEAR: 26, R.SHIN_NEAR: -40, R.THIGH_FAR: -14, R.SHIN_FAR: -16,
            R.ARM_NEAR: 60, R.FOREARM_NEAR: 40, R.ARM_FAR: -20, R.FOREARM_FAR: 30,
            R.SKIRT: -6,
        })
        rising = cls._pose(grounded=0.0, **{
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
        a = cls._pose(grounded=0.0, **{
            R.TORSO: 2, R.HEAD: -8,
            R.THIGH_NEAR: 18, R.SHIN_NEAR: -26, R.THIGH_FAR: -10, R.SHIN_FAR: -14,
            R.ARM_NEAR: 100, R.FOREARM_NEAR: 34, R.ARM_FAR: -44, R.FOREARM_FAR: 46,
            R.SKIRT: -18,
        })
        b = a.with_angles(**{R.ARM_NEAR: 88, R.FOREARM_NEAR: 44, R.ARM_FAR: -34, R.FOREARM_FAR: 36,
                             R.THIGH_NEAR: 14, R.SHIN_NEAR: -20, R.SKIRT: -26})
        return AnimationClip(MovementState.FALL, [Keyframe(0.0, a), Keyframe(0.3, b)],
                             0.6, loop=True, blend_in=0.15)

    @classmethod
    def wall_slide(cls) -> AnimationClip:
        '''Deslizando por una pared (mira hacia ella): mano y pie contra la pared, cuerpo apartado y el
        faldón que sube por el roce del aire.'''
        a = cls._pose(grounded=0.0, **{
            R.TORSO: 8, R.HEAD: -6,
            R.ARM_NEAR: 84, R.FOREARM_NEAR: 22, R.ARM_FAR: 50, R.FOREARM_FAR: 50,
            R.THIGH_NEAR: 48, R.SHIN_NEAR: -40, R.THIGH_FAR: 6, R.SHIN_FAR: -30,
            R.SKIRT: -20,
        })
        b = a.with_angles(**{R.ARM_NEAR: 88, R.FOREARM_NEAR: 18, R.SKIRT: -26})
        return AnimationClip(MovementState.WALL_SLIDE, [Keyframe(0.0, a), Keyframe(0.2, b)],
                             0.4, loop=True, blend_in=0.08)
