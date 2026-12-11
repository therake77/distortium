from __future__ import annotations

from distortium.input.action import Action
from distortium.shared.config import Config
from distortium.shared.timer import Timer


class ActionBuffer:
    '''Recuerda las acciones apretadas que todavía no pudieron salir (componente del controlador).

    Cada acción tiene su ventana (``windows``, en s): ``press`` la anota, ``pending`` dice si sigue
    recordada y ``consume`` la borra cuando por fin sale. Así un toque apretado un instante antes de
    poder (el golpe propio todavía dañando, la recuperación del parry, un dash en curso) no se pierde, y
    uno viejo tampoco sale tarde: pasada su ventana se olvida.

    Reemplaza a los buffers sueltos que tenía cada acción. Los tiempos están en ``Config``
    (``from_config``): atacar ``WEAPON_BUFFER``, rebatir ``PARRY_BUFFER``, dash ``PLAYER_DASH_BUFFER`` y
    acorde ``CHORD_BUFFER`` y lanzar el diapasón ``THROW_BUFFER``. No sabe de teclas: el controlador le avisa qué se apretó.
    '''

    _timers : dict[Action, Timer]

    def __init__(self, windows : dict[Action, float]) -> None:
        self._timers = {action: Timer(window) for action, window in windows.items()}

    @classmethod
    def from_config(cls) -> ActionBuffer:
        return cls({
            Action.ATTACK: Config.WEAPON_BUFFER,
            Action.PARRY: Config.PARRY_BUFFER,
            Action.DASH: Config.PLAYER_DASH_BUFFER,
            Action.CHORD: Config.CHORD_BUFFER,
            Action.THROW: Config.THROW_BUFFER,
        })

    def window(self, action : Action) -> float:
        '''Cuánto se recuerda ``action`` (s).'''
        return self._timers[action].duration

    def press(self, action : Action) -> None:
        '''Se apretó ``action``: queda recordada su ventana entera (un toque nuevo la reinicia).'''
        self._timers[action].start()

    def pending(self, action : Action) -> bool:
        '''¿``action`` sigue esperando a poder salir?'''
        return self._timers[action].active

    def consume(self, action : Action) -> None:
        '''``action`` salió (o ya no debe salir): se olvida.'''
        self._timers[action].stop()

    def update(self, dt : float) -> None:
        for timer in self._timers.values():
            timer.update(dt)

    def clear(self) -> None:
        '''Olvida todo (al reaparecer, al recibir un golpe).'''
        for timer in self._timers.values():
            timer.stop()
