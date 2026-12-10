from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import pygame
from pygame import Surface

from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_tuning import ChestTuning as T
from distortium.shared.asset_manager import AssetManager


@dataclass(frozen=True)
class ChestSprites:
    '''Las imágenes sueltas de la pelea del cofre, cargadas y escaladas una vez (patrón Flyweight): todas
    las monedas, gemas y destellos comparten las mismas superficies.

    - ``coin``: la moneda (``sprites/cofre/efectos/moneda.png``, del tamaño de su hitbox).
    - ``gems``: las tres gemas señuelo del pack (rubí, esmeralda, zafiro), algo más grandes que su hitbox.
    - ``gem_glint``: el destello rojo que late sobre cada gema al caer.
    - ``telegraph``: el destello de aviso sobre la boca (dorado o rojo: se tiñe al dibujarlo).

    Se cargan con el nivel (bajo el fundido) y no al encerrar: sin tirones.
    '''

    GEM_SCALE : ClassVar[tuple[float, float]] = (1.3, 1.25)     # la gema dibujada respecto de su hitbox
    GEM_GLINT_SCALE : ClassVar[tuple[float, float]] = (1.4, 1.1)

    coin : Surface
    gems : tuple[Surface, ...]
    gem_glint : Surface
    telegraph : Surface

    @classmethod
    def load(cls, assets : AssetManager) -> ChestSprites:
        gw, gh = T.GEM_SIZE
        gem_size = (round(gw * cls.GEM_SCALE[0]), round(gh * cls.GEM_SCALE[1]))
        glint_size = (round(gw * cls.GEM_GLINT_SCALE[0]), round(gh * cls.GEM_GLINT_SCALE[1]))
        glint = assets.load_image(ChestRig.part_image(ChestRig.GLINT))
        return cls(
            coin=assets.load_image(ChestRig.COIN),
            gems=tuple(pygame.transform.smoothscale(assets.load_image(ChestRig.part_image(name)), gem_size)
                       for name in ChestRig.GEMS),
            gem_glint=pygame.transform.smoothscale(glint, glint_size),
            telegraph=pygame.transform.smoothscale(glint, T.GLINT_SIZE),
        )
