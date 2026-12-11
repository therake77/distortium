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

    Lectura para el HUD (``Hud``, protocolo ``BossReadout``): además de ``info``, ``boss_fraction`` y
    ``phase``, ``pending_fraction`` (vida que el jefe recuperaría si nadie lo impide: el tramo que late en
    la barra) y ``timer_fraction`` (lo que queda de una fase con tiempo). Por defecto 0: no se muestran.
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
    def clear_pause(self) -> float | None:
        '''Cuántos segundos espera ``BossEncounter`` después de despejada la arena para completar el nivel.
        ``None``: la pausa corta de siempre (``BossEncounter.CLEAR_PAUSE``). Un jefe cuyo final ya tuvo su
        propio remate (la rana: la luz que cubre la pantalla) la pone en 0.'''
        return None

    @property
    def phase(self) -> str:
        return "pelea"

    @property
    def boss_fraction(self) -> float:
        return 0.0 if self.cleared else 1.0

    @property
    def finished(self) -> bool:
        return self.cleared

    @property
    def pending_fraction(self) -> float:
        return 0.0

    @property
    def timer_fraction(self) -> float:
        return 0.0
