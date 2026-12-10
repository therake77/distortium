from dataclasses import dataclass
from typing import ClassVar

import pygame
from pygame import Rect, Surface

from distortium.shared.graphics import Graphic, Still
from distortium.world.backdrops.backdrop_tuning import BackdropTuning as T
from distortium.world.backdrops.palettes import RGB, FloorPalette, palette_for
from distortium.world.ground.material import Material

MASK_TOP: int = 1
MASK_RIGHT: int = 2
MASK_BOTTOM: int = 4
MASK_LEFT: int = 8


def _mix(a: RGB, b: RGB, factor: float) -> RGB:
    t = max(0.0, min(1.0, factor))
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


@dataclass(frozen=True)
class FloorTileSet:
    '''Conjunto de materiales procedurales con autotiling de 16 piezas para un piso.'''

    floor_id: int
    tile_size: int
    floor: Material
    wall: Material
    one_way: Material

    def as_tileset(self) -> dict[str, Material]:
        return {
            "#": self.floor,
            "C": self.wall,
            "=": self.one_way,
        }


class ProceduralTiles:
    '''Construye y cachea materiales de autotiling (16 piezas) por ``(floor_id, tile_size)``.'''

    _CACHE: ClassVar[dict[tuple[int, int], FloorTileSet]] = {}

    @classmethod
    def clear_cache(cls) -> None:
        cls._CACHE.clear()

    @classmethod
    def for_floor(cls, floor: FloorPalette | int, tile_size: int = 32) -> FloorTileSet:
        if tile_size <= 0:
            raise ValueError(f"tile_size debe ser positivo: {tile_size}")
        palette = floor if isinstance(floor, FloorPalette) else palette_for(floor)
        key = (palette.floor_id, tile_size)
        cached = cls._CACHE.get(key)
        if cached is not None:
            return cached

        tile_set = FloorTileSet(
            floor_id=palette.floor_id,
            tile_size=tile_size,
            floor=cls._build_solid_material(palette, tile_size, is_wall=False),
            wall=cls._build_solid_material(palette, tile_size, is_wall=True),
            one_way=cls._build_one_way_material(palette, tile_size),
        )
        cls._CACHE[key] = tile_set
        return tile_set

    @classmethod
    def tileset_for(cls, floor: FloorPalette | int, tile_size: int = 32) -> dict[str, Material]:
        return cls.for_floor(floor, tile_size).as_tileset()

    @classmethod
    def _build_solid_material(cls, palette: FloorPalette, size: int, *, is_wall: bool) -> Material:
        pieces: dict[int, list[Graphic]] = {}
        for mask in range(16):
            variants: list[Graphic] = []
            for variant in range(T.TILE_VARIANTS):
                surface = cls._render_solid_piece(palette, size, mask, variant, is_wall=is_wall)
                variants.append(Still(surface))
            pieces[mask] = variants
        return Material(pieces=pieces, solid=True, one_way=False, autotile=True)

    @classmethod
    def _build_one_way_material(cls, palette: FloorPalette, size: int) -> Material:
        pieces: dict[int, list[Graphic]] = {}
        for mask in range(16):
            variants: list[Graphic] = []
            for variant in range(T.TILE_VARIANTS):
                surface = cls._render_one_way_piece(palette, size, mask, variant)
                variants.append(Still(surface))
            pieces[mask] = variants
        return Material(pieces=pieces, solid=False, one_way=True, autotile=True)

    @staticmethod
    def _render_solid_piece(
        palette: FloorPalette,
        size: int,
        mask: int,
        variant: int,
        *,
        is_wall: bool,
    ) -> Surface:
        surf = Surface((size, size), pygame.SRCALPHA)
        base_color = _mix(palette.l1, palette.l0, 0.35 if is_wall else 0.15)
        seam_color = _mix(palette.l0, palette.l1, 0.25)
        edge_color = _mix(palette.l2, palette.l3, 0.35)
        top_color = _mix(palette.l3, palette.accent, 0.28)
        glint_color = _mix(palette.accent, palette.l4, 0.35)
        bevel = max(T.TILE_BEVEL_MIN, size // T.TILE_BEVEL_DIVISOR)

        surf.fill((*base_color, 255))
        ProceduralTiles._draw_interior_pattern(
            surf, palette, size, variant, seam_color, edge_color, is_wall=is_wall
        )

        if not (mask & MASK_LEFT):
            pygame.draw.rect(surf, (*edge_color, 255), Rect(0, 0, bevel, size))
        if not (mask & MASK_RIGHT):
            pygame.draw.rect(surf, (*edge_color, 255), Rect(size - bevel, 0, bevel, size))
        if not (mask & MASK_BOTTOM):
            pygame.draw.rect(surf, (*palette.l0, 255), Rect(0, size - bevel, size, bevel))
        if not (mask & MASK_TOP):
            pygame.draw.rect(surf, (*top_color, 255), Rect(0, 0, size, bevel))
            pygame.draw.line(surf, (*glint_color, 255), (0, 0), (size - 1, 0), 1)
        return surf

    @staticmethod
    def _draw_interior_pattern(
        surf: Surface,
        palette: FloorPalette,
        size: int,
        variant: int,
        seam_color: RGB,
        edge_color: RGB,
        *,
        is_wall: bool,
    ) -> None:
        mid = size // 2
        if is_wall:
            flute_x = max(4, size // 4 + variant * 2)
            pygame.draw.line(surf, (*seam_color, 255), (flute_x, 0), (flute_x, size - 1), 1)
            pygame.draw.line(surf, (*seam_color, 255), (size - flute_x - 1, 0), (size - flute_x - 1, size - 1), 1)
            if palette.floor_id == 2:
                pygame.draw.line(surf, (*edge_color, 255), (mid, 2), (mid, size - 3), 1)
            return

        if palette.floor_id == 2:
            inset = max(4, size // 5)
            pygame.draw.rect(surf, (*seam_color, 255), Rect(inset, inset, size - inset * 2, size - inset * 2), 1)
            if variant == 1:
                pygame.draw.line(surf, (*edge_color, 255), (inset + 2, mid), (size - inset - 3, mid), 1)
        elif palette.floor_id == 3:
            step = max(6, size // 3)
            offset = 3 if variant else 0
            pygame.draw.line(surf, (*seam_color, 255), (0, step + offset), (size - 1, step + offset), 1)
            pygame.draw.line(surf, (*seam_color, 255), (mid, step + offset), (mid, size - 1), 1)
        else:
            pygame.draw.line(surf, (*seam_color, 255), (0, mid), (size - 1, mid), 1)
            joint_x = (size // 3) if variant == 0 else (2 * size // 3)
            pygame.draw.line(surf, (*seam_color, 255), (joint_x, 0), (joint_x, mid), 1)

    @staticmethod
    def _render_one_way_piece(
        palette: FloorPalette,
        size: int,
        mask: int,
        variant: int,
    ) -> Surface:
        surf = Surface((size, size), pygame.SRCALPHA)
        plank_h = max(T.ONE_WAY_MIN_HEIGHT, size // T.ONE_WAY_HEIGHT_DIVISOR)
        bevel = max(T.TILE_BEVEL_MIN, size // T.TILE_BEVEL_DIVISOR)
        body_color = _mix(palette.l2, palette.l1, 0.45)
        top_color = _mix(palette.l3, palette.accent, 0.42)
        trim_color = palette.accent

        pygame.draw.rect(surf, (*body_color, 255), Rect(0, 0, size, plank_h))
        pygame.draw.rect(surf, (*top_color, 255), Rect(0, 0, size, bevel))
        pygame.draw.line(surf, (*trim_color, 255), (0, 0), (size - 1, 0), 1)
        pygame.draw.line(surf, (*palette.l0, 255), (0, plank_h - 1), (size - 1, plank_h - 1), 1)

        if variant == 1 and size >= 16:
            notch_x = size // 2
            pygame.draw.line(surf, (*palette.l0, 255), (notch_x, bevel), (notch_x, plank_h - 2), 1)

        if not (mask & MASK_LEFT):
            pygame.draw.rect(surf, (*palette.l0, 255), Rect(0, 0, bevel, plank_h))
            pygame.draw.polygon(
                surf,
                (*body_color, 255),
                [(0, plank_h), (bevel * 2, plank_h), (0, min(size - 1, plank_h + bevel * 2))],
            )
        if not (mask & MASK_RIGHT):
            pygame.draw.rect(surf, (*palette.l0, 255), Rect(size - bevel, 0, bevel, plank_h))
            pygame.draw.polygon(
                surf,
                (*body_color, 255),
                [(size, plank_h), (size - bevel * 2, plank_h), (size, min(size - 1, plank_h + bevel * 2))],
            )
        return surf
