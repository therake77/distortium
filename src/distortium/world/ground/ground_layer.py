from pygame import Rect, Vector2
from distortium.render.renderer import Color, Renderer
from distortium.shared.graphics import Graphic
from distortium.world.ground.autotiling import AutoTilingHelper
from distortium.world.ground.material import Material



class TileLayer:

    grid : list[str]
    tileset : dict[str,Material]
    tile_size : int 
    collidable : bool
    width : int
    height : int
    time : float
    origin: Vector2
    tint : Color | None     # multiplica el color de los tiles (None: sin tinte); ver Renderer.draw
    cells : list[list[Graphic | None]]
    
    def __init__(
            self,
            grid: list[str], tileset: dict[str,Material],
            tile_size : int, origin : Vector2 | None = None, collidable : bool = True,
            tint : Color | None = None
        ) -> None:
        '''check all rows have the same amount of characters'''
        if len({len(row) for row in grid}) > 1:
            raise ValueError("All strings should have same length")
        self.grid = grid
        self.tileset = tileset
        self.tile_size = tile_size
        self.collidable = collidable
        # Copia propia: evita que varias capas compartan (y muevan) el mismo Vector2
        self.origin = Vector2(origin) if origin is not None else Vector2(0, 0)
        self.width, self.height = len(grid[0]), len(grid)        
        self.time = 0.0
        self.tint = tint

        self.cells = [
            [self._resolve(x,y) for x in range(self.width)] for y in range(self.height)
        ]

    def update(self, dt: float):
        self.time += dt

    def get_bounds(self):
        wh = Vector2(self.width * self.tile_size, self.height* self.tile_size)
        bound = Rect(self.origin,wh )
        return bound

    def draw(self, renderer: Renderer, camera_offset: Vector2):
        view = Rect(camera_offset, renderer.logical_size)
        if not self.get_bounds().colliderect(view):
            return
        xs,ys = self._cell_range(view)
        base = self.origin - camera_offset
        for y in ys:
            row = self.cells[y]
            for x in xs:
                g = row[x]
                if g is not None:
                    renderer.draw(g.frame_at(self.time),
                                  Vector2(base.x + x * self.tile_size, base.y + y * self.tile_size),
                                  tint=self.tint)


    def tiles_in(self, rect: Rect):
        out : list[tuple[Rect,Material]] = []
        xs, ys = self._cell_range(rect)
        for y in ys:
            for x in xs:
                tile = self.tileset.get(self.grid[y][x])
                if tile is not None:
                    out.append(
                        ( Rect(
                            int(self.origin.x) + x * self.tile_size,
                            int(self.origin.y) + y * self.tile_size,
                            self.tile_size, self.tile_size
                        ), tile )
                    )
        return out
         
    def _cell_range(self, rect: Rect):
            local = rect.move(-self.origin.x,-self.origin.y)
            ts = self.tile_size
            xs = range( max(0,local.left // self.tile_size), min( self.width, (local.right - 1) // self.tile_size + 1))
            ys = range( max(0,local.top // self.tile_size), min( self.height, (local.bottom - 1) // self.tile_size + 1 ))
            return xs, ys

    def _resolve(self,x:int, y:int):
        tile = self.tileset.get(self.grid[y][x])
        if tile is None or not tile.visible:
            return None
        return AutoTilingHelper.pick_variant(
            tile.piece_for(AutoTilingHelper.get_neighbour_mask(self.grid,x,y)),
            x, y
        )
         