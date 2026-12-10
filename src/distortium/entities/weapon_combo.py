from __future__ import annotations

from distortium.entities.weapon import TuningFork
from distortium.shared.config import Config
from distortium.shared.timer import Timer


class WeaponCombo:
    '''La cadena de golpes horizontales del diapasón: qué movimiento sigue a cada toque.

    ``sequence`` (por defecto ``Config.WEAPON_COMBO``: barrido, contrabarrido, golpe descendente y
    estocada final) se recorre en orden. El combo avanza al apretar, acierte o no el golpe:

    - Un toque mientras el arma está ocupada se recuerda ``buffer`` s y sale apenas termina el golpe.
    - Si después de un golpe pasan más de ``window`` s sin apretar, el combo vuelve al primero.
    - Después del último golpe vuelve a empezar.

    No sabe de teclas: ``PlayerController`` llama ``request`` con cada toque y ``update`` en cada paso,
    diciéndole si en este momento se puede atacar. ``reset`` lo corta (empujado, otro ataque, reaparecer).
    '''

    sequence : tuple[str, ...]
    step : int                  # índice del próximo golpe de ``sequence``
    buffer : Timer              # un toque pendiente
    window : Timer              # tiempo para seguir la cadena tras terminar un golpe
    running : bool              # hay un golpe del combo en curso

    def __init__(
            self,
            sequence : tuple[str, ...] = Config.WEAPON_COMBO,
            buffer : float = Config.WEAPON_BUFFER,
            window : float = Config.WEAPON_COMBO_WINDOW
        ) -> None:
        self.sequence = tuple(sequence)
        self.step = 0
        self.buffer = Timer(buffer)
        self.window = Timer(window)
        self.running = False

    def request(self) -> None:
        '''Se apretó atacar (sin dirección): el próximo golpe sale apenas se pueda.'''
        self.buffer.start()

    def reset(self) -> None:
        self.step = 0
        self.buffer.stop()
        self.window.stop()
        self.running = False

    def update(self, dt : float, weapon : TuningFork, allowed : bool) -> None:
        self.buffer.update(dt)
        self.window.update(dt)
        if self.running and not weapon.busy:
            self.running = False
            self.window.start()             # terminó un golpe: corre el tiempo para seguir la cadena
        if not self.buffer.active or weapon.busy or not allowed:
            return
        if not self.window.active:
            self.step = 0
        if weapon.start(self.sequence[self.step]):
            self.step = (self.step + 1) % len(self.sequence)
            self.buffer.stop()
            self.window.stop()
            self.running = True
