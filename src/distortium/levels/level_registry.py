from collections.abc import Callable

from distortium.input.input_state import InputState
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.hallway import HallwayLevel
from distortium.levels.level import Level
from distortium.shared.asset_manager import AssetManager

LevelFactory = Callable[[AssetManager, InputState], Level]


class LevelRegistry:
    '''Catálogo de escenas por nombre (patrón Registry + Factory).

    El juego pide una escena por su nombre (``Config.START_LEVEL``) sin conocer las clases. Para
    sumar una escena nueva basta con registrarla aquí.
    '''

    LEVELS : dict[str, LevelFactory] = {
        "pasillo": HallwayLevel,        # el pasillo real, antes de la niebla
        "piso1": FloorOneLevel,         # piso 1 del mundo distorsionado
        "jefe1": BossOneArenaLevel,     # arena del jefe 1: el tigre y los tres que susurran
    }

    @classmethod
    def create(cls, name : str, assets : AssetManager, input_state : InputState) -> Level:
        factory = cls.LEVELS.get(name)
        if factory is None:
            options = ", ".join(sorted(cls.LEVELS))
            raise ValueError(f"Escena desconocida: {name!r}. Opciones: {options}")
        return factory(assets, input_state)

    @classmethod
    def names(cls) -> list[str]:
        return sorted(cls.LEVELS)
