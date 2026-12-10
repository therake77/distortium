from __future__ import annotations

from pygame import Surface

from distortium.shared.asset_manager import AssetManager


class HudSprites:
    '''Las imágenes del HUD, cargadas una vez con ``AssetManager`` (``assets/ui/``).

    - ``pip_full`` / ``pip_empty``: un cuadro de vida lleno y vacío, con su contorno (18x18 px).
    - ``boss_frame``: el marco de la barra del jefe, con contorno y fondo (566x14 px).
    - ``boss_fill``: el relleno de la barra, blanco y de ancho completo (560x8 px): se tiñe según la fase
      y se recorta al ancho de la vida que queda (``fill``).
    - ``boss_marker``: la marca vertical de la barra (2x18 px), blanca.

    Los recortes del relleno son ``subsurface`` (no copian píxeles) y se guardan por ancho: el backend
    pygame y el de OpenGL reutilizan las mismas imágenes en vez de crear una nueva por frame.
    '''

    DIR : str = "ui/"
    PIP_FULL : str = DIR + "vida_llena.png"
    PIP_EMPTY : str = DIR + "vida_vacia.png"
    BOSS_FRAME : str = DIR + "jefe_marco.png"
    BOSS_FILL : str = DIR + "jefe_relleno.png"
    BOSS_MARKER : str = DIR + "jefe_marca.png"

    pip_full : Surface
    pip_empty : Surface
    boss_frame : Surface
    boss_fill : Surface
    boss_marker : Surface
    _fills : dict[int, Surface]

    def __init__(self, pip_full : Surface, pip_empty : Surface, boss_frame : Surface, boss_fill : Surface, boss_marker : Surface) -> None:
        self.pip_full = pip_full
        self.pip_empty = pip_empty
        self.boss_frame = boss_frame
        self.boss_fill = boss_fill
        self.boss_marker = boss_marker
        self._fills = {}

    @classmethod
    def load(cls, assets : AssetManager) -> HudSprites:
        return cls(
            assets.load_image(cls.PIP_FULL), assets.load_image(cls.PIP_EMPTY), assets.load_image(cls.BOSS_FRAME),
            assets.load_image(cls.BOSS_FILL), assets.load_image(cls.BOSS_MARKER),
        )

    def fill(self, width : int) -> Surface | None:
        '''El relleno de la barra recortado a ``width`` px desde la izquierda (``None`` si no queda nada).'''
        width = max(0, min(width, self.boss_fill.get_width()))
        if width == 0:
            return None
        if width not in self._fills:
            self._fills[width] = self.boss_fill.subsurface((0, 0, width, self.boss_fill.get_height()))
        return self._fills[width]
