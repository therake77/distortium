
from pygame import Surface

from distortium.shared.graphics import Graphic


class AutoTillingHelper:


    @staticmethod
    def get_neighbour_mask(grid : list[str], x:int, y:int):
        character = grid[y][x]
        def same(dx : int, dy: int):
            nx, ny = x+dx, y+dy
            return 0 <= ny < len(grid) and 0 <= nx < len(grid[0]) and grid[ny][nx] == character
        return (
            (same(0,-1) << 0) | 
            (same(1,0) << 1) | 
            (same(0,1) << 2) |
            (same(-1,0) << 3)
        )

    @staticmethod
    def pick_variant(
        options : list[Graphic],
        x : int,
        y : int
    ):
        return options[
            (x * 73856093 ^ y * 19349663) % len(options)
        ]