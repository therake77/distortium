from typing import ClassVar, Protocol

from distortium.input.input_state import InputState
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.floor_two import FloorTwoLevel
from distortium.levels.hallway import HallwayLevel
from distortium.levels.level import Level
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager


class LevelFactory(Protocol):
    '''Cómo se construye un nivel. ``session`` es opcional: sin ella (pruebas sueltas) el nivel
    arranca desde su inicio; con ella, el jugador aparece en ``session.checkpoint`` si hay uno.'''

    def __call__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> Level: ...


class LevelRegistry:
    '''Catálogo de escenas por nombre (patrón Registry + Factory).

    El juego pide una escena por su nombre (``Config.START_LEVEL``, ``Config.LEVEL_ORDER``) sin
    conocer las clases. Para sumar una escena nueva basta con registrarla aquí.
    '''

    LEVELS : ClassVar[dict[str, LevelFactory]] = {
        "pasillo": HallwayLevel,        # el pasillo real, antes de la niebla
        "piso1": FloorOneLevel,         # piso 1 del mundo distorsionado, con la arena del tigre al final
        "piso2": FloorTwoLevel,
        "piso3": FloorThreeLevel,
        "jefe1": BossOneArenaLevel,     # arena del jefe 1 sola (pruebas): el tigre y los tres que susurran
    }

    @classmethod
    def create(
            cls,
            name : str,
            assets : AssetManager,
            input_state : InputState,
            session : GameSession | None = None
        ) -> Level:
        factory = cls.LEVELS.get(name)
        if factory is None:
            options = ", ".join(sorted(cls.LEVELS))
            raise ValueError(f"Escena desconocida: {name!r}. Opciones: {options}")
        return factory(assets, input_state, session)

    @classmethod
    def names(cls) -> list[str]:
        return sorted(cls.LEVELS)
