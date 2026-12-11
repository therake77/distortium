from typing import Protocol

from distortium.input.input_state import InputState
from distortium.levels.boss_one_arena import BossOneArenaLevel
from distortium.levels.boss_three_arena import BossThreeArenaLevel
from distortium.levels.boss_two_arena import BossTwoArenaLevel
from distortium.levels.floor_one import FloorOneLevel
from distortium.levels.floor_three import FloorThreeLevel
from distortium.levels.floor_two import FloorTwoLevel
from distortium.levels.level import Level
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager


class LevelFactory(Protocol):
    '''Cómo se construye un nivel. ``session`` es opcional: sin ella (pruebas sueltas) el nivel
    arranca desde su inicio; con ella, el jugador aparece en ``session.checkpoint`` si hay uno.'''

    def __call__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> Level: ...


class LevelRegistry:
    '''Catálogo de escenas por nombre (patrón Registry + Factory).

    El juego pide una escena por su nombre (``Config.START_SCENE``, ``Config.LEVEL_ORDER``, ``ChallengeCatalog``) sin
    conocer las clases. Para sumar una escena nueva basta con registrarla aquí.
    '''

    LEVELS : dict[str, LevelFactory] = {
        "piso1": FloorOneLevel,         # piso 1 del mundo distorsionado, con la arena del tigre al final
        "jefe1": BossOneArenaLevel,     # arena del jefe 1 sola (pruebas): el tigre y los tres que susurran
        "piso2": FloorTwoLevel,         # piso 2: el pasillo de jade y oro, con la arena del cofre al final
        "jefe2": BossTwoArenaLevel,     # arena del jefe 2 sola (desafío): el cofre y su espejo
        "piso3": FloorThreeLevel,       # piso 3, el pozo: el descenso y, al fondo, la arena de la rana
        "jefe3": BossThreeArenaLevel,   # arena del jefe 3 sola (desafío): la rana en el pozo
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
