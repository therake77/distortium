from distortium.animation.bone import Point
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay
from distortium.animation.rig_pack_adapter import RigPackAdapter


class ChestRig:
    '''El esqueleto del cofre (jefe 2): sale del pack ``assets/sprites/cofre`` (``rig_cofre.json``).

    A diferencia del tigre, que escribe su ``RigSpec`` a mano, el cofre lo lee del pack del pipeline de
    arte con ``RigPackAdapter`` (patrón Adapter). Lo propio del juego va en el ``RigOverlay``: los puntos
    de apoyo de las garras (para que pisen el suelo) y la corona de la fase 2, que no cuenta para medir
    el alto. Los nombres de los huesos son los del pack.

    ``PEARL_LOCAL``: el centro de la perla, medido en su PNG (``06_perla_opaca.png``); con
    ``RiggedCreature.part_point`` da dónde está en el mundo.
    '''

    FOLDER : str = "sprites/cofre"

    BOX_ROOT : str = "box_root"
    LID : str = "lid"
    CROWN_F2 : str = "crown_f2"
    TEETH_UPPER : str = "teeth_upper"
    TEETH_LOWER : str = "teeth_lower"
    CUSHION : str = "cushion"
    PEARL_WEAKPOINT : str = "pearl_weakpoint"
    FRONT_PAW_FAR : str = "front_paw_far"
    FRONT_PAW_NEAR : str = "front_paw_near"
    REAR_PAW_FAR : str = "rear_paw_far"
    REAR_PAW_NEAR : str = "rear_paw_near"

    PEARL_LOCAL : Point = (36.0, 36.0)
    PAW_FRONT_CONTACTS : tuple[Point, ...] = ((28.0, 78.0), (92.0, 78.0))
    PAW_REAR_CONTACTS : tuple[Point, ...] = ((28.0, 78.0), (94.0, 78.0))

    GEMS : tuple[str, ...] = ("14_gema_rubi.png", "15_gema_esmeralda.png", "16_gema_zafiro.png")
    GLINT : str = "17_destello_senuelo.png"
    COIN : str = "sprites/cofre/efectos/moneda.png"

    @classmethod
    def adapter(cls) -> RigPackAdapter:
        return RigPackAdapter.load(cls.FOLDER)

    @classmethod
    def spec(cls) -> RigSpec:
        overlay = RigOverlay(
            contacts={
                cls.FRONT_PAW_NEAR: cls.PAW_FRONT_CONTACTS,
                cls.FRONT_PAW_FAR: cls.PAW_FRONT_CONTACTS,
                cls.REAR_PAW_NEAR: cls.PAW_REAR_CONTACTS,
                cls.REAR_PAW_FAR: cls.PAW_REAR_CONTACTS,
            },
            measured={cls.CROWN_F2: False},
        )
        return cls.adapter().spec(overlay)

    @classmethod
    def poses(cls) -> PoseLibrary:
        return cls.adapter().poses()

    @classmethod
    def part_image(cls, part : str) -> str:
        '''Ruta (relativa a ``assets/``) de una pieza suelta del pack: las gemas y el destello.'''
        return cls.adapter().image(part)
