from distortium.shared.config import Config


class Progression:
    '''Orden de los pisos: qué nivel sigue al completar uno.

    ``order`` sale de ``Config.LEVEL_ORDER``. Al completar el último se vuelve al primero (por ahora:
    todavía no hay final). Un nivel que no está en el orden (las escenas de prueba "jefe1" o
    "pasillo") también lleva al primero.
    '''

    order : tuple[str, ...]

    def __init__(self, order : tuple[str, ...] | None = None) -> None:
        self.order = tuple(order) if order is not None else tuple(Config.LEVEL_ORDER)
        if not self.order:
            raise ValueError("[Progression]: hace falta al menos un nivel en el orden")

    @property
    def first(self) -> str:
        return self.order[0]

    def is_final(self, level : str) -> bool:
        return level == self.order[-1]

    def next_after(self, level : str) -> str:
        if level not in self.order:
            return self.first
        index = self.order.index(level) + 1
        return self.order[index] if index < len(self.order) else self.first
