from distortium.shared.config import Config


class Progression:
    '''Orden de los pisos: qué nivel sigue al completar uno.

    ``order`` sale de ``Config.LEVEL_ORDER``. Después del último no sigue nada (``next_after`` devuelve
    ``None``): la historia terminó y ``StoryMode`` abre el final. Un nivel que no está en el orden (la
    arena suelta "jefe1", que se juega directo para desarrollar) lleva al primero.
    '''

    order : tuple[str, ...]

    def __init__(self, order : tuple[str, ...] | None = None) -> None:
        self.order = tuple(order) if order is not None else tuple(Config.LEVEL_ORDER)
        if not self.order:
            raise ValueError("[Progression]: hace falta al menos un nivel en el orden")

    @property
    def first(self) -> str:
        return self.order[0]

    def next_after(self, level : str) -> str | None:
        '''El nivel que sigue a ``level``; ``None`` si ``level`` era el último.'''
        if level not in self.order:
            return self.first
        index = self.order.index(level) + 1
        return self.order[index] if index < len(self.order) else None
