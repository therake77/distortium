from abc import abstractmethod

from distortium.bosses.boss_info import BossInfo
from distortium.world.base import WorldSystem


class BossFight(WorldSystem):
    '''El director de la pelea de un jefe, tal como lo ve ``BossEncounter``.

    Lo crea el encuentro cuando el jugador queda encerrado en la arena y vive como ``WorldSystem``
    del mundo. Al encuentro solo le importa saber cuándo terminó (``cleared``); el resto (fases,
    ataques, regeneración) es asunto de cada jefe. La muerte del jugador no le corresponde: la
    maneja el jugador (``MistYield``) y la escena (``DeathPolicy``).

    Lectura para las estadísticas del modo desafío (``FightRecorder``): ``phase`` (el nombre de la fase
    en curso: el registrador mide cuánto dura cada una), ``boss_fraction`` (la vida que le queda al
    jefe, 0..1) y ``finished`` (el jefe llegó a 0, aunque todavía se esté deshaciendo: ahí se para el
    reloj). Cada jefe los sobrescribe; por defecto, una sola fase y ``finished`` igual a ``cleared``.

    ``info``: quién es el jefe (``BossInfo``: nombre, proverbio y traducción), para el HUD, el cartel de
    victoria y los desafíos.
    '''

    @property
    @abstractmethod
    def info(self) -> BossInfo:
        '''Nombre, proverbio y traducción del jefe.'''

    @property
    @abstractmethod
    def cleared(self) -> bool:
        '''El jefe fue derrotado y terminó de desaparecer: la arena quedó despejada.'''

    @property
    def phase(self) -> str:
        return "pelea"

    @property
    def boss_fraction(self) -> float:
        return 0.0 if self.cleared else 1.0

    @property
    def finished(self) -> bool:
        return self.cleared
