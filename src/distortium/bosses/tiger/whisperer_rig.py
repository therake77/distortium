from distortium.animation.bone import BoneSpec
from distortium.animation.rig import RigSpec
from distortium.render.renderer import Color


class WhispererRig:
    '''Esqueleto de la figura que susurra: piezas de ``assets/sprites/susurrante/``.

    Humanoide como el profesor (ver ``ProfessorRig``): torso (raíz, pivote en la cadera) -> cabeza;
    torso -> brazo -> antebrazo (cercano y lejano); torso -> muslo -> pierna (cercana y lejana). Las
    extremidades lejanas reutilizan las imágenes, van detrás del torso y se oscurecen con
    ``FAR_TINT``. Los muslos no heredan el giro del torso, para que inclinarlo no mueva las piernas.

    La pose de reposo es la figura erguida; agachada (``WhispererClips``) mide bastante menos.
    '''

    DIR : str = "sprites/susurrante/"

    TORSO : str = "torso"
    HEAD : str = "cabeza"
    ARM_NEAR : str = "brazo_cerca"
    FOREARM_NEAR : str = "antebrazo_cerca"
    ARM_FAR : str = "brazo_lejos"
    FOREARM_FAR : str = "antebrazo_lejos"
    THIGH_NEAR : str = "muslo_cerca"
    SHIN_NEAR : str = "pierna_cerca"
    THIGH_FAR : str = "muslo_lejos"
    SHIN_FAR : str = "pierna_lejos"

    FAR_TINT : Color = (128, 118, 126)
    HEAD_SCALE : float = 0.62
    LIMB_SCALE : float = 1.0

    TORSO_HIP : tuple[float, float] = (128, 468)
    TORSO_NECK : tuple[float, float] = (256, 48)
    TORSO_SHOULDER : tuple[float, float] = (196, 150)
    TORSO_SHOULDER_FAR : tuple[float, float] = (214, 136)
    TORSO_HIP_NEAR : tuple[float, float] = (122, 462)
    TORSO_HIP_FAR : tuple[float, float] = (140, 458)
    HEAD_NECK : tuple[float, float] = (74, 336)
    ARM_SHOULDER : tuple[float, float] = (76, 62)
    ARM_ELBOW : tuple[float, float] = (60, 410)
    FOREARM_ELBOW : tuple[float, float] = (50, 44)
    THIGH_HIP : tuple[float, float] = (76, 60)
    THIGH_KNEE : tuple[float, float] = (132, 440)
    SHIN_KNEE : tuple[float, float] = (126, 50)
    FOOT_CONTACTS : tuple[tuple[float, float], ...] = ((44, 486), (266, 474))   # talón y dedos

    @classmethod
    def spec(cls) -> RigSpec:
        d = cls.DIR
        tint = cls.FAR_TINT
        s = cls.LIMB_SCALE
        return RigSpec("susurrante", (
            BoneSpec(cls.TORSO, d + "torso.png", cls.TORSO_HIP, z=5),
            BoneSpec(cls.HEAD, d + "cabeza.png", cls.HEAD_NECK, cls.TORSO, cls.TORSO_NECK, scale=cls.HEAD_SCALE, z=6),
            BoneSpec(cls.ARM_FAR, d + "brazo.png", cls.ARM_SHOULDER, cls.TORSO, cls.TORSO_SHOULDER_FAR, scale=s, z=0, tint=tint),
            BoneSpec(cls.FOREARM_FAR, d + "antebrazo.png", cls.FOREARM_ELBOW, cls.ARM_FAR, cls.ARM_ELBOW, scale=s, z=1, tint=tint),
            BoneSpec(cls.THIGH_FAR, d + "muslo.png", cls.THIGH_HIP, cls.TORSO, cls.TORSO_HIP_FAR, scale=s, z=2, tint=tint,
                     inherit_rotation=False),
            BoneSpec(cls.SHIN_FAR, d + "pierna.png", cls.SHIN_KNEE, cls.THIGH_FAR, cls.THIGH_KNEE, scale=s, z=1, tint=tint,
                     contacts=cls.FOOT_CONTACTS),
            BoneSpec(cls.THIGH_NEAR, d + "muslo.png", cls.THIGH_HIP, cls.TORSO, cls.TORSO_HIP_NEAR, scale=s, z=4,
                     inherit_rotation=False),
            BoneSpec(cls.SHIN_NEAR, d + "pierna.png", cls.SHIN_KNEE, cls.THIGH_NEAR, cls.THIGH_KNEE, scale=s, z=3,
                     contacts=cls.FOOT_CONTACTS),
            BoneSpec(cls.ARM_NEAR, d + "brazo.png", cls.ARM_SHOULDER, cls.TORSO, cls.TORSO_SHOULDER, scale=s, z=7),
            BoneSpec(cls.FOREARM_NEAR, d + "antebrazo.png", cls.FOREARM_ELBOW, cls.ARM_NEAR, cls.ARM_ELBOW, scale=s, z=8),
        ))
