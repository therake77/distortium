from typing import ClassVar

from distortium.shared.asset_manager import AssetManager
from distortium.shared.graphics import Graphic


class ProfessorSprites:
    '''Gráficos del profesor (provisionales, hoja de pixel art), compartidos por todas las escenas.'''

    SHEET : str = "sprites/professor.png"
    FRAME : tuple[int, int] = (48, 60)
    # Una fila por estado en la hoja -> (fila, cantidad de frames, fps)
    ANIMATIONS : ClassVar[dict[str, tuple[int, int, float]]] = {
        "idle": (0, 2, 2.0),
        "run": (1, 4, 9.0),
        "jump": (2, 1, 0.0),
        "fall": (3, 1, 0.0),
    }

    @classmethod
    def load(cls, assets : AssetManager) -> dict[str, Graphic]:
        '''Un ``Graphic`` por estado, a partir de la hoja del profesor.'''
        width, height = cls.FRAME
        sheet = assets.load_sheet(cls.SHEET, width, height)
        return {
            state: Graphic.from_frames(sheet[row][:count], fps)
            for state, (row, count, fps) in cls.ANIMATIONS.items()
        }
