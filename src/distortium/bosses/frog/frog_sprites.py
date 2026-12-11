from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

import pygame
from pygame import Surface

from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.shared.asset_manager import AssetManager


@dataclass(frozen=True)
class FrogSprites:
    '''Las imágenes sueltas de la pelea de la rana (lo que no es parte del esqueleto), cargadas una vez
    con el nivel y compartidas por todas las lenguas y renacuajos.

    - ``tongue``: el tramo de lengua que se repite a lo largo de la lengua estirada. Sale de la pieza
      ``04_lengua.png`` del pack, reducida a ``TONGUE_SEGMENT`` x ``TONGUE_THICKNESS``; si el pack no la
      tiene, el tramo ya horneado ``efectos/lengua_tramo.png``.
    - ``tadpole``: los cuadros del renacuajo (hoja en fila, mirando a la derecha).

    Todo es arte en archivos (ver temp/manifiesto_arte_combate_rapido.md): aquí solo se carga y se escala.
    '''

    TONGUE_FALLBACK : ClassVar[str] = "sprites/rana/efectos/lengua_tramo.png"
    TADPOLE_SHEET : ClassVar[str] = "sprites/rana/efectos/renacuajo.png"
    TADPOLE_CELL : ClassVar[tuple[int, int]] = (40, 24)

    tongue : Surface
    tadpole : tuple[Surface, ...]

    @classmethod
    def load(cls, assets : AssetManager) -> FrogSprites:
        return cls(
            tongue=cls._tongue(assets),
            tadpole=tuple(assets.load_sheet(cls.TADPOLE_SHEET, *cls.TADPOLE_CELL)[0]),
        )

    @classmethod
    def _tongue(cls, assets : AssetManager) -> Surface:
        try:
            piece = assets.load_image(FrogRig.tongue_image())
        except (FileNotFoundError, pygame.error):
            return assets.load_image(cls.TONGUE_FALLBACK)
        return pygame.transform.smoothscale(piece, (T.TONGUE_SEGMENT, round(T.TONGUE_THICKNESS)))
