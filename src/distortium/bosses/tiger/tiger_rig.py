from distortium.animation.bone import BoneSpec
from distortium.animation.rig import RigSpec
from distortium.render.renderer import Color


class TigerRig:
    '''Esqueleto del tigre (cuadrúpedo): qué pieza de ``assets/sprites/tigre/`` va en cada hueso y cómo se unen.

    Jerarquía: cuerpo (raíz) -> cabeza -> mandíbula; cuerpo -> pata delantera superior -> inferior
    (cercana y lejana); cuerpo -> pata trasera superior -> inferior (cercana y lejana); cuerpo -> cola.

    Igual que en ``ProfessorRig``, todos los números están en píxeles de los PNG originales (ver
    ``BoneSpec``): ``pivot`` es el centro del extremo redondeado de la pieza y ``anchor`` dónde se
    clava en su padre. El arte tiene una sola pata de cada tipo: las lejanas reutilizan las mismas
    imágenes, van detrás del cuerpo y se oscurecen con ``FAR_TINT``.

    Contactos: las almohadillas de las cuatro patas y dos puntos de la panza. De pie apoyan las
    patas; tendido (patas recogidas) apoya la panza.

    Orden de dibujo (``z``), de atrás hacia adelante: patas lejanas, cola, mandíbula, cuerpo, patas
    cercanas, cabeza.
    '''

    DIR : str = "sprites/tigre/"

    # Nombres de los huesos: las animaciones (``TigerClips``) los usan como claves
    BODY : str = "cuerpo"
    HEAD : str = "cabeza"
    JAW : str = "mandibula"
    TAIL : str = "cola"
    FRONT_UPPER_NEAR : str = "delantera_sup_cerca"
    FRONT_LOWER_NEAR : str = "delantera_inf_cerca"
    FRONT_UPPER_FAR : str = "delantera_sup_lejos"
    FRONT_LOWER_FAR : str = "delantera_inf_lejos"
    HIND_UPPER_NEAR : str = "trasera_sup_cerca"
    HIND_LOWER_NEAR : str = "trasera_inf_cerca"
    HIND_UPPER_FAR : str = "trasera_sup_lejos"
    HIND_LOWER_FAR : str = "trasera_inf_lejos"

    FAR_TINT : Color = (150, 144, 150)     # oscurece las patas del fondo
    HEAD_SCALE : float = 0.9
    LEG_SCALE : float = 1.0
    TAIL_SCALE : float = 0.95

    # Uniones (píxeles de cada PNG)
    BODY_PIVOT : tuple[float, float] = (420, 260)          # centro del cuerpo: la raíz gira alrededor de aquí
    BODY_NECK : tuple[float, float] = (690, 175)
    BODY_SHOULDER_NEAR : tuple[float, float] = (640, 245)
    BODY_SHOULDER_FAR : tuple[float, float] = (610, 230)
    BODY_HIP_NEAR : tuple[float, float] = (225, 225)
    BODY_HIP_FAR : tuple[float, float] = (255, 215)
    BODY_TAIL : tuple[float, float] = (120, 175)
    BODY_BELLY : tuple[tuple[float, float], ...] = ((300, 395), (560, 385))   # apoyan cuando está tendido
    HEAD_NECK : tuple[float, float] = (165, 215)
    HEAD_JAW : tuple[float, float] = (330, 268)
    JAW_HINGE : tuple[float, float] = (42, 62)
    FRONT_UPPER_TOP : tuple[float, float] = (195, 75)
    FRONT_UPPER_ELBOW : tuple[float, float] = (100, 300)
    FRONT_LOWER_TOP : tuple[float, float] = (122, 45)
    FRONT_PAW : tuple[tuple[float, float], ...] = ((105, 366), (210, 368))
    HIND_UPPER_TOP : tuple[float, float] = (210, 80)
    HIND_UPPER_KNEE : tuple[float, float] = (125, 312)
    HIND_LOWER_TOP : tuple[float, float] = (145, 45)
    HIND_PAW : tuple[tuple[float, float], ...] = ((100, 356), (212, 360))
    TAIL_BASE : tuple[float, float] = (405, 78)

    @classmethod
    def spec(cls) -> RigSpec:
        d = cls.DIR
        tint = cls.FAR_TINT
        leg = cls.LEG_SCALE
        return RigSpec("tigre", (
            BoneSpec(cls.BODY, d + "cuerpo.png", cls.BODY_PIVOT, z=6, contacts=cls.BODY_BELLY),
            BoneSpec(cls.HEAD, d + "cabeza.png", cls.HEAD_NECK, cls.BODY, cls.BODY_NECK, scale=cls.HEAD_SCALE, z=10),
            BoneSpec(cls.JAW, d + "mandibula.png", cls.JAW_HINGE, cls.HEAD, cls.HEAD_JAW, z=5),
            BoneSpec(cls.TAIL, d + "cola.png", cls.TAIL_BASE, cls.BODY, cls.BODY_TAIL, scale=cls.TAIL_SCALE, z=4),
            # Patas lejanas: detrás del cuerpo y oscurecidas
            BoneSpec(cls.FRONT_UPPER_FAR, d + "pata_delantera_sup.png", cls.FRONT_UPPER_TOP, cls.BODY, cls.BODY_SHOULDER_FAR,
                     scale=leg, z=1, tint=tint),
            BoneSpec(cls.FRONT_LOWER_FAR, d + "pata_delantera_inf.png", cls.FRONT_LOWER_TOP, cls.FRONT_UPPER_FAR, cls.FRONT_UPPER_ELBOW,
                     scale=leg, z=0, tint=tint, contacts=cls.FRONT_PAW),
            BoneSpec(cls.HIND_UPPER_FAR, d + "pata_trasera_sup.png", cls.HIND_UPPER_TOP, cls.BODY, cls.BODY_HIP_FAR,
                     scale=leg, z=3, tint=tint),
            BoneSpec(cls.HIND_LOWER_FAR, d + "pata_trasera_inf.png", cls.HIND_LOWER_TOP, cls.HIND_UPPER_FAR, cls.HIND_UPPER_KNEE,
                     scale=leg, z=2, tint=tint, contacts=cls.HIND_PAW),
            # Patas cercanas: delante del cuerpo
            BoneSpec(cls.HIND_LOWER_NEAR, d + "pata_trasera_inf.png", cls.HIND_LOWER_TOP, cls.HIND_UPPER_NEAR, cls.HIND_UPPER_KNEE,
                     scale=leg, z=7, contacts=cls.HIND_PAW),
            BoneSpec(cls.HIND_UPPER_NEAR, d + "pata_trasera_sup.png", cls.HIND_UPPER_TOP, cls.BODY, cls.BODY_HIP_NEAR,
                     scale=leg, z=8),
            BoneSpec(cls.FRONT_LOWER_NEAR, d + "pata_delantera_inf.png", cls.FRONT_LOWER_TOP, cls.FRONT_UPPER_NEAR, cls.FRONT_UPPER_ELBOW,
                     scale=leg, z=7, contacts=cls.FRONT_PAW),
            BoneSpec(cls.FRONT_UPPER_NEAR, d + "pata_delantera_sup.png", cls.FRONT_UPPER_TOP, cls.BODY, cls.BODY_SHOULDER_NEAR,
                     scale=leg, z=9),
        ))
