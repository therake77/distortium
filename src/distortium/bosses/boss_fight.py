from abc import abstractmethod

from distortium.world.base import WorldSystem


class BossFight(WorldSystem):
    '''El director de la pelea de un jefe, tal como lo ve ``BossEncounter``.

    Lo crea el encuentro cuando el jugador queda encerrado en la arena y vive como ``WorldSystem``
    del mundo. Al encuentro solo le importa saber cuándo terminó (``cleared``); el resto (fases,
    ataques, regeneración) es asunto de cada jefe. La muerte del jugador no le corresponde: la
    maneja el jugador (``MistYield``) y la escena (``DeathPolicy``).
    '''

    @property
    @abstractmethod
    def cleared(self) -> bool:
        '''El jefe fue derrotado y terminó de desaparecer: la arena quedó despejada.'''
