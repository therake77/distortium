from collections.abc import Callable

from distortium.entities.appearance import Appearance, SheetAppearance, SkeletonAppearance
from distortium.levels.professor_clips import ProfessorClips
from distortium.levels.professor_rig import ProfessorRig
from distortium.levels.professor_sprites import ProfessorSprites
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class ProfessorAppearance:
    '''El aspecto del profesor, compartido por todas las escenas. ``Config.PLAYER_VISUAL`` elige cuál:

    - ``"skeleton"``: las piezas de ``assets/sprites/profesor/`` animadas con un esqueleto
      (``ProfessorRig`` + ``ProfessorClips``).
    - ``"pixel_art"``: la hoja provisional de pixel art (``ProfessorSprites``).
    '''

    # Alto de la silueta de reposo (del pelo a la suela) respecto del alto de la hitbox del jugador:
    # el pelo asoma un poco por encima de la hitbox, los pies apoyan en su base.
    HEIGHT_RATIO : float = 1.08

    @classmethod
    def load(cls, assets : AssetManager, kind : str | None = None) -> Appearance:
        '''El aspecto ``kind`` (por defecto ``Config.PLAYER_VISUAL``).'''
        factories : dict[str, Callable[[AssetManager], Appearance]] = {
            "skeleton": cls.skeleton,
            "pixel_art": cls.pixel_art,
        }
        kind = kind if kind is not None else Config.PLAYER_VISUAL
        factory = factories.get(kind)
        if factory is None:
            raise ValueError(f"Aspecto del profesor desconocido: {kind!r}. Opciones: {', '.join(sorted(factories))}")
        return factory(assets)

    @classmethod
    def skeleton(cls, assets : AssetManager) -> Appearance:
        return SkeletonAppearance(ProfessorRig.spec(), ProfessorClips.all(), assets, cls.HEIGHT_RATIO,
                                  weapon=ProfessorRig.WEAPON, guard=ProfessorRig.WEAPON_HAND,
                                  guard_ends=(ProfessorRig.WEAPON_POMMEL, ProfessorRig.WEAPON_TINES))

    @classmethod
    def pixel_art(cls, assets : AssetManager) -> Appearance:
        return SheetAppearance(ProfessorSprites.load(assets))
