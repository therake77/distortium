from dataclasses import dataclass


@dataclass(frozen=True)
class BossInfo:
    '''Quién es un jefe, para mostrarlo (patrón Value Object): lo leen el HUD, el cartel de victoria y
    la pantalla del desafío, sin conocer al jefe.

    ``name``: cómo se llama en el juego. ``proverb``: su chengyu, en chino (la fuente provisional de la
    interfaz no tiene esos glifos). ``translation``: el proverbio en castellano.
    '''

    name : str
    proverb : str
    translation : str
