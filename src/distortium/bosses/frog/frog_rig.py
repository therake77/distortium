from distortium.animation.bone import Point
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay
from distortium.animation.rig_pack_adapter import RigPackAdapter


class FrogRig:
    '''Esqueleto de la rana del pozo, leído del pack ``assets/sprites/rana/`` (``rig_rana.json``).

    A diferencia del tigre, que escribe su ``RigSpec`` a mano, la rana sale del pipeline de arte: el pack
    trae piezas, jerarquía y poses de referencia, y ``RigPackAdapter`` lo traduce (patrón Adapter). Aquí
    solo van los ajustes del juego (``RigOverlay``: los puntos de apoyo de los pies) y los nombres de los
    huesos que usan los clips y la pelea.

    El arte mira a la derecha (+X), como el resto de las criaturas.
    '''

    PACK : str = "sprites/rana"

    BODY : str = "cuerpo"
    HEAD : str = "cabeza"
    JAW : str = "mandibula"
    VOCAL_SAC : str = "saco_vocal"
    TONGUE : str = "lengua"
    ARM_UPPER_NEAR : str = "brazo_sup_near"
    FOREARM_NEAR : str = "antebrazo_mano_near"
    ARM_UPPER_FAR : str = "brazo_sup_far"
    FOREARM_FAR : str = "antebrazo_mano_far"
    THIGH_NEAR : str = "muslo_near"
    SHIN_NEAR : str = "espinilla_near"
    FOOT_NEAR : str = "pie_near"
    THIGH_FAR : str = "muslo_far"
    SHIN_FAR : str = "espinilla_far"
    FOOT_FAR : str = "pie_far"

    TONGUE_PART : str = "04_lengua.png"     # pieza del pack que se usa como tramo de la lengua estirada
    MOUTH_BONE : str = HEAD
    MOUTH_LOCAL : Point = (367.0, 257.0)    # la comisura, medida en el PNG de la cabeza
    FOOT_CONTACTS : tuple[Point, ...] = ((200.0, 303.0), (450.0, 437.0), (660.0, 349.0))   # apoyo en el PNG del pie

    @classmethod
    def adapter(cls) -> RigPackAdapter:
        return RigPackAdapter.load(cls.PACK)

    @classmethod
    def spec(cls) -> RigSpec:
        overlay = RigOverlay(contacts={cls.FOOT_NEAR: cls.FOOT_CONTACTS, cls.FOOT_FAR: cls.FOOT_CONTACTS})
        return cls.adapter().spec(overlay)

    @classmethod
    def poses(cls) -> PoseLibrary:
        return cls.adapter().poses()

    @classmethod
    def tongue_image(cls) -> str:
        '''Ruta (relativa a ``assets/``) de la pieza de la lengua del pack.'''
        return cls.adapter().image(cls.TONGUE_PART)
