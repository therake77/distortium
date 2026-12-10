from distortium.animation.bone import BoneSpec
from distortium.animation.rig import RigSpec
from distortium.render.renderer import Color


class ProfessorRig:
    '''Esqueleto del profesor: qué pieza de ``assets/sprites/profesor/`` va en cada hueso y cómo se unen.

    Todos los números están en píxeles de los PNG originales de cada pieza (medidos sobre el arte, ver
    ``BoneSpec``). Para ajustar proporciones o uniones se tocan solo estos datos:

    - ``pivot``: centro del extremo redondeado de la pieza (hombro, codo, cadera, rodilla, cuello).
    - ``anchor``: dónde se clava ese pivote en la pieza del padre.
    - ``scale``: corrección de proporción por pieza (la cabeza del arte salió ~30% grande).

    El arte tiene un solo brazo y una sola pierna: las del fondo ("lejos") usan las mismas imágenes,
    van detrás del torso y se oscurecen con ``FAR_TINT``.

    Orden de dibujo (``z``), de atrás hacia adelante: diapasón, brazo lejano, pierna lejana, pierna
    cercana, cabeza (detrás del torso: el cuello nace dentro del cuello de la bata), torso, faldón (tapa
    los muslos), brazo cercano, antebrazo cercano.

    Los muslos no heredan el giro del torso (``inherit_rotation=False``): inclinar el tronco no
    mueve las piernas.

    El diapasón (``WEAPON``, ``assets/sprites/diapason.png``) es un hueso más, pero cuelga del TORSO: va
    a la espalda, en diagonal con la punta arriba y atrás, detrás del torso (``z`` más bajo que todo),
    siempre con el mismo ángulo respecto del tronco (``WEAPON_REST_ANGLE``). Las animaciones no lo tocan:
    mientras el arma ataca el ``Player`` oculta este hueso (solo se ve la estela del golpe). El punto
    de sujeción está en el asta, al ~40 % del largo desde el pomo. No cuenta para la silueta de reposo
    (``measured=False``): el alto y el centrado del profesor no cambian por llevarlo.

    ``WEAPON_HAND`` es el mismo diapasón en la mano, para el parry: cuelga de la mano cercana, tomado
    del centro del asta, y no hereda el giro del brazo (``inherit_rotation=False``): su ángulo es
    absoluto, ``GUARD_ANGLE`` (cruzado en diagonal delante del cuerpo: púas arriba y atrás, pomo
    abajo y adelante) más lo que diga la pose. Solo se
    ve mientras el profesor rebate; mientras tanto se oculta el de la espalda.
    '''

    DIR : str = "sprites/profesor/"

    # Nombres de los huesos: las animaciones (``ProfessorClips``) los usan como claves
    TORSO : str = "torso"
    HEAD : str = "cabeza"
    SKIRT : str = "faldon"
    ARM_NEAR : str = "brazo_cerca"
    FOREARM_NEAR : str = "antebrazo_cerca"
    WEAPON : str = "diapason"
    WEAPON_HAND : str = "diapason_mano"
    ARM_FAR : str = "brazo_lejos"
    FOREARM_FAR : str = "antebrazo_lejos"
    THIGH_NEAR : str = "muslo_cerca"
    SHIN_NEAR : str = "pierna_cerca"
    THIGH_FAR : str = "muslo_lejos"
    SHIN_FAR : str = "pierna_lejos"

    FAR_TINT : Color = (112, 110, 120)     # oscurece la extremidad del fondo
    HEAD_SCALE : float = 0.78              # la cabeza del arte es ~30% más grande que en el concepto
    TORSO_SCALE : float = 1.1              # el concepto tiene el tronco más largo que la pieza
    SKIRT_SCALE : float = 1.0
    LEG_SCALE : float = 0.93
    ARM_SCALE : float = 0.97
    WEAPON_IMAGE : str = "sprites/diapason.png"
    WEAPON_SCALE : float = 0.61            # ~57 px en pantalla: más o menos la altura del profesor
    WEAPON_REST_ANGLE : float = 110.0      # la imagen apunta a la derecha (0): 90 la sube vertical, más la inclina hacia atrás (20 grados)
    GUARD_ANGLE : float = 124.0            # diapasón en la mano (parry): cruzado, púas arriba y atrás, pomo abajo y adelante

    # Uniones (píxeles de cada PNG). Pivote = centro del extremo redondeado de la pieza.
    TORSO_HIP : tuple[float, float] = (118, 440)          # pivote del torso (raíz): la cadera
    TORSO_NECK : tuple[float, float] = (138, 70)
    TORSO_SHOULDER : tuple[float, float] = (61, 122)
    TORSO_SHOULDER_FAR : tuple[float, float] = (70, 120)
    TORSO_WAIST : tuple[float, float] = (118, 385)
    TORSO_HIP_NEAR : tuple[float, float] = (112, 440)
    TORSO_HIP_FAR : tuple[float, float] = (124, 440)
    HEAD_NECK : tuple[float, float] = (116, 255)
    SKIRT_WAIST : tuple[float, float] = (182, 40)
    ARM_SHOULDER : tuple[float, float] = (75, 55)
    ARM_ELBOW : tuple[float, float] = (62, 342)
    FOREARM_ELBOW : tuple[float, float] = (55, 42)
    TORSO_BACK : tuple[float, float] = (30, 180)          # en la espalda: donde se cuelga el diapasón
    WEAPON_GRIP : tuple[float, float] = (846, 95)          # en el asta, al 40 % desde el pomo
    WEAPON_CENTER : tuple[float, float] = (1058, 95)       # centro del asta: de ahí lo toma para rebatir
    WEAPON_TINES : tuple[float, float] = (1990, 95)        # entre las dos púas, cerca de la punta
    WEAPON_POMMEL : tuple[float, float] = (40, 95)         # la esfera del pomo
    FOREARM_HAND : tuple[float, float] = (72, 268)         # la palma de la mano
    THIGH_HIP : tuple[float, float] = (72, 55)
    THIGH_KNEE : tuple[float, float] = (60, 440)
    SHIN_KNEE : tuple[float, float] = (80, 52)
    SHOE_CONTACTS : tuple[tuple[float, float], ...] = ((28, 443), (200, 442))   # talón y punta de la suela

    @classmethod
    def spec(cls) -> RigSpec:
        d = cls.DIR
        tint = cls.FAR_TINT
        return RigSpec("profesor", (
            BoneSpec(cls.WEAPON, cls.WEAPON_IMAGE, cls.WEAPON_GRIP, cls.TORSO, cls.TORSO_BACK,
                     scale=cls.WEAPON_SCALE, z=-1, rest_angle=cls.WEAPON_REST_ANGLE, measured=False),
            BoneSpec(cls.TORSO, d + "torso.png", cls.TORSO_HIP, scale=cls.TORSO_SCALE, z=7),
            BoneSpec(cls.HEAD, d + "cabeza.png", cls.HEAD_NECK, cls.TORSO, cls.TORSO_NECK, scale=cls.HEAD_SCALE, z=6),
            BoneSpec(cls.SKIRT, d + "faldon.png", cls.SKIRT_WAIST, cls.TORSO, cls.TORSO_WAIST, scale=cls.SKIRT_SCALE, z=8),
            BoneSpec(cls.ARM_FAR, d + "brazo.png", cls.ARM_SHOULDER, cls.TORSO, cls.TORSO_SHOULDER_FAR, scale=cls.ARM_SCALE, z=0, tint=tint),
            BoneSpec(cls.FOREARM_FAR, d + "antebrazo.png", cls.FOREARM_ELBOW, cls.ARM_FAR, cls.ARM_ELBOW, scale=cls.ARM_SCALE, z=1, tint=tint),
            BoneSpec(cls.THIGH_FAR, d + "muslo.png", cls.THIGH_HIP, cls.TORSO, cls.TORSO_HIP_FAR, scale=cls.LEG_SCALE, z=2, tint=tint,
                     inherit_rotation=False),
            BoneSpec(cls.SHIN_FAR, d + "pierna.png", cls.SHIN_KNEE, cls.THIGH_FAR, cls.THIGH_KNEE, scale=cls.LEG_SCALE, z=3, tint=tint,
                     contacts=cls.SHOE_CONTACTS),
            BoneSpec(cls.THIGH_NEAR, d + "muslo.png", cls.THIGH_HIP, cls.TORSO, cls.TORSO_HIP_NEAR, scale=cls.LEG_SCALE, z=4,
                     inherit_rotation=False),
            BoneSpec(cls.SHIN_NEAR, d + "pierna.png", cls.SHIN_KNEE, cls.THIGH_NEAR, cls.THIGH_KNEE, scale=cls.LEG_SCALE, z=5,
                     contacts=cls.SHOE_CONTACTS),
            BoneSpec(cls.ARM_NEAR, d + "brazo.png", cls.ARM_SHOULDER, cls.TORSO, cls.TORSO_SHOULDER, scale=cls.ARM_SCALE, z=9),
            BoneSpec(cls.FOREARM_NEAR, d + "antebrazo.png", cls.FOREARM_ELBOW, cls.ARM_NEAR, cls.ARM_ELBOW, scale=cls.ARM_SCALE, z=11),
            BoneSpec(cls.WEAPON_HAND, cls.WEAPON_IMAGE, cls.WEAPON_CENTER, cls.FOREARM_NEAR, cls.FOREARM_HAND,
                     scale=cls.WEAPON_SCALE, z=10, rest_angle=cls.GUARD_ANGLE,
                     inherit_rotation=False, measured=False),
        ))
