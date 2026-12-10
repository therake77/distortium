from dataclasses import dataclass, field
from typing import Any

from pygame import Surface

from distortium.shared.graphics import Graphic


@dataclass
class Material:
    '''Class that defines the type of a ground block.

    Un material ``visible`` necesita al menos la pieza 15 (el comodín del autotiling). Uno invisible no
    necesita ninguna imagen: solo colisiona (ver ``Material.invisible``).
    '''
    pieces: dict[int, list[Graphic]]
    solid : bool = False
    one_way: bool = False
    autotile : bool = True
    props : dict[str,Any] = field(default_factory=dict)
    visible : bool = True       # False: colisiona igual pero no se dibuja (el suelo lo dibuja otra capa)
    grippable : bool = True     # False: bloquea, pero no se puede deslizar ni saltar desde ella (barreras invisibles)

    #Validation if i do a mistake
    def __post_init__(self):
        if self.visible and not self.pieces.get(15):
            raise ValueError("[Material]: Autotiling requiere al menos 16 piezas como failback")

    def piece_for(self, mask:int):
        if not self.autotile:
            return self.pieces[15]
        return self.pieces.get(mask) or self.pieces[15]

    @staticmethod
    def _is_empty(surface : Surface):
        return surface.get_bounding_rect().width == 0
    
    @staticmethod
    def load_material(cells: list[list[Surface]], fps : float = 0.0, **kwargs):
        n_variants = len(cells)//4
        n_frames = len(cells[0]) // 4
        pieces : dict[int, list[Graphic]] = {}
        for mask in range(16):
            col, row = mask % 4, mask // 4
            variants : list[Graphic] = []
            for v in range(n_variants):
                frames = [cells[row + 4 * v][col + 4 * f] for f in range(n_frames)]
                if not all(Material._is_empty(f) for f in frames):
                    variants.append(Graphic.from_frames(frames,fps))
            if variants:
                pieces[mask] = variants
        return Material(pieces,**kwargs)

    @staticmethod
    def invisible(**kwargs):
        '''Material que colisiona pero no se dibuja, sin ninguna imagen: barreras, suelos que dibuja otra
        capa, salientes de los pilares. ``kwargs``: ``solid``, ``one_way``, ``grippable``...'''
        return Material({}, autotile=False, visible=False, **kwargs)

    @staticmethod
    def load_single(frames : Surface | list[Surface], fps: float = 0.0, **kwargs):
        if isinstance(frames, Surface):
            frames = [frames]
        return Material({15 : [Graphic.from_frames(frames,fps)]}, autotile=False, **kwargs)