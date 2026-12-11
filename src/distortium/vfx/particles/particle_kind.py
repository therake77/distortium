from enum import Enum

from distortium.render.blend_mode import BlendMode


class ParticleKind(Enum):
    '''Tipo de partícula: su textura de ``assets/vfx/particulas/`` y su modo de mezcla.

    El orden de la declaración es el orden de dibujo: primero los de mezcla normal y luego los
    aditivos, así cada tipo sale en una tanda consecutiva (el ``SpriteBatch`` de GL la agrupa).
    ``sizes`` son los anchos en px (a lo sumo 4) en que se prerrenderiza la textura.
    '''

    FLAKE = ("copo", BlendMode.NORMAL, (10, 14, 20))
    MOTE = ("mota", BlendMode.NORMAL, (4, 6, 9))
    SHARD = ("esquirla", BlendMode.NORMAL, (6, 9, 12))
    DUST = ("polvo", BlendMode.NORMAL, (14, 22, 32))
    LIGHT = ("luz", BlendMode.ADD, (16, 28, 44))
    SPARK = ("chispa", BlendMode.ADD, (4, 6, 9))

    asset : str
    blend : BlendMode
    sizes : tuple[int, ...]

    def __init__(self, asset : str, blend : BlendMode, sizes : tuple[int, ...]) -> None:
        self.asset = asset
        self.blend = blend
        self.sizes = sizes
