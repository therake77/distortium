from __future__ import annotations

from distortium.entities.weapon import TuningFork
from distortium.shared.config import Config
from distortium.shared.timer import Timer


class WeaponCombo:
    '''La cadena de golpes horizontales del diapasón: qué movimiento sigue a cada toque.

    ``sequence`` (por defecto ``Config.WEAPON_COMBO``: barrido, contrabarrido, golpe descendente y
    estocada final) se recorre en orden. El combo avanza con cada golpe que sale, acierte o no:

    - Si después de un golpe pasan más de ``window`` s sin otro, el combo vuelve al primero.
    - Después del último golpe vuelve a empezar.

    No sabe de teclas ni recuerda toques: el controlador guarda el toque en su ``ActionBuffer`` y, cuando
    se puede atacar, pide el siguiente golpe con ``advance``. ``update`` avanza el tiempo en cada paso y
    ``reset`` corta la cadena (empujado, otro ataque, reaparecer).
    '''

    sequence : tuple[str, ...]
    step : int                  # índice del próximo golpe de ``sequence``
    window : Timer              # tiempo para seguir la cadena tras terminar un golpe
    running : bool              # hay un golpe del combo en curso

    def __init__(self, sequence : tuple[str, ...] = Config.WEAPON_COMBO, window : float = Config.WEAPON_COMBO_WINDOW) -> None:
        self.sequence = tuple(sequence)
        self.step = 0
        self.window = Timer(window)
        self.running = False

    def reset(self) -> None:
        self.step = 0
        self.window.stop()
        self.running = False

    def update(self, dt : float, weapon : TuningFork) -> None:
        self.window.update(dt)
        if self.running and not weapon.busy:
            self.running = False
            self.window.start()             # terminó un golpe: corre el tiempo para seguir la cadena

    def advance(self, weapon : TuningFork) -> bool:
        '''Arranca el siguiente golpe de la cadena si el arma está libre. Devuelve si salió.'''
        if weapon.busy:
            return False
        if not self.window.active:
            self.step = 0
        if not weapon.start(self.sequence[self.step]):
            return False
        self.step = (self.step + 1) % len(self.sequence)
        self.window.stop()
        self.running = True
        return True
