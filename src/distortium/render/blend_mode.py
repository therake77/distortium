from enum import Enum, auto


class BlendMode(Enum):
    '''Cómo se combina una imagen con lo que ya está dibujado.'''
    NORMAL = auto()     # mezcla por alfa
    ADD = auto()        # suma colores: brillos, luces, fuego
    MULTIPLY = auto()   # multiplica colores: sombras, tintes oscuros
