from __future__ import annotations

import random

from pygame import Rect, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.chest.chest_fight import ChestFight
from distortium.bosses.chest.chest_rig import ChestRig
from distortium.bosses.chest.chest_tuning import ChestTuning
from distortium.bosses.rigged_creature import ArenaBounds
from distortium.entities.player import Player
from distortium.input.input_state import InputState
from distortium.levels.boss_encounter import BossEncounter
from distortium.levels.level_events import LevelEvents
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.scenes.game_session import GameSession
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.hud import Hud
from distortium.ui.hud_sprites import HudSprites
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.vfx_library import VfxLibrary
from distortium.world.backdrops.procedural_backdrop import ProceduralBackdrop
from distortium.world.backdrops.procedural_tiles import ProceduralTiles
from distortium.world.background.base import Background
from distortium.world.background.gloom_layer import GloomLayer
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class FloorTwoLevel:
    '''Piso 2 del mundo distorsionado: pasillo de jade y oro hasta la arena simétrica de El Cofre.'''

    TILE_SIZE : int = 32
    ROWS : int = 23
    FLOOR_ROW : int = 20
    HALL_COLUMNS : int = 50
    ARENA_COLUMNS : int = 48
    SPAWN : tuple[int, int] = (192, 520)

    ENTRY_DEPTH : int = 96
    PLAYER_ARENA_SPAWN_X : int = 220
    CHEST_SPAWN_OFFSET_X : int = 1140
    GATE_COLUMNS : int = 2
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20
    CEILING_LIFT : int = 160
    CEILING_LIFT_TIME : float = 1.5
    ARENA_SEED : int | None = None

    world : World
    player : Player
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    encounter : BossEncounter
    fight : ChestFight | None
    arena_rect : Rect
    arena_bounds : ArenaBounds
    arena_entry_x : float
    chest_spawn_x : float
    chest_skeleton : Skeleton
    hud_sprites : HudSprites
    gate : TileLayer
    gloom : GloomLayer
    ceiling : SlidingLayer

    def __init__(self, assets : AssetManager, input_state : InputState, session : GameSession | None = None) -> None:
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        ts = self.TILE_SIZE
        grid = self._build_grid()
        self.bounds = Rect(0, 0, len(grid[0]) * ts, len(grid) * ts)

        arena_x = self.HALL_COLUMNS * ts
        arena_w = self.ARENA_COLUMNS * ts
        floor_y = self.FLOOR_ROW * ts
        self.arena_rect = Rect(arena_x, 0, arena_w, self.bounds.height)
        self.arena_bounds = ArenaBounds(arena_x, arena_x + arena_w, floor_y)
        self.arena_entry_x = float(arena_x + self.ENTRY_DEPTH)
        self.chest_spawn_x = float(arena_x + self.CHEST_SPAWN_OFFSET_X)
        self.fight = None

        backdrop = ProceduralBackdrop(2, Config.W_WIDTH, Config.W_HEIGHT)
        background = backdrop.build_background()
        self.gloom = GloomLayer(assets.load_image(GloomLayer.TOP_IMAGE))
        background.layers.append(self.gloom)
        self.ceiling = backdrop.build_ceiling()
        foreground = Background([self.ceiling])

        tileset = ProceduralTiles.tileset_for(2, ts)
        self.gate = self._build_gate(arena_x)
        ground = Ground([
            TileLayer(grid, tileset, ts),
            *self._build_barriers(grid),
            self.gate,
        ])
        self.world = World(background, ground, foreground=foreground, vfx=self.vfx)
        foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 2))

        self.chest_skeleton = Skeleton.load(ChestRig.spec(), assets, ChestTuning.HEIGHT)
        self.hud_sprites = HudSprites.load(assets)

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else Vector2(self.SPAWN)
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        assert self.player.health is not None
        self.world.hud.layers.append(
            Hud(
                self.player.health,
                self.hud_sprites,
                threshold=ChestTuning.PHASE_TWO_AT,
                resonance=self.player.controller.resonance,
                combat=self.player,
            )
        )

        checkpoint = Vector2(arena_x + self.PLAYER_ARENA_SPAWN_X, floor_y - Player.BODY_HEIGHT)
        self.encounter = BossEncounter(
            self.arena_rect,
            self.arena_entry_x,
            checkpoint,
            self.player,
            [self.gate],
            self._start_fight,
            self.events,
        )
        self.world.add_system(self.encounter)

    def _start_fight(self, world : World, player : Player, instant : bool = False) -> ChestFight:
        self.fight = ChestFight(
            world,
            player,
            self.arena_bounds,
            self.chest_spawn_x,
            self.chest_skeleton,
            random.Random(self.ARENA_SEED),
        )
        assert player.health is not None
        attached = False
        for layer in world.hud.layers:
            if isinstance(layer, Hud):
                layer.boss = self.fight
                layer.threshold = ChestTuning.PHASE_TWO_AT
                layer.resonance = player.controller.resonance
                attached = True
                break
        if not attached:
            world.hud.layers.append(
                Hud(
                    player.health,
                    self.hud_sprites,
                    self.fight,
                    ChestTuning.PHASE_TWO_AT,
                    resonance=player.controller.resonance,
                    combat=player,
                )
            )
        self.gloom.show(instant)
        self.ceiling.slide(Vector2(0, -self.CEILING_LIFT), 0.0 if instant else self.CEILING_LIFT_TIME)
        return self.fight

    def _build_grid(self) -> list[str]:
        rows : list[str] = []
        hall_w = self.HALL_COLUMNS
        arena_w = self.ARENA_COLUMNS
        for y in range(self.ROWS):
            if y >= self.FLOOR_ROW:
                rows.append("#" * (hall_w + arena_w))
                continue
            hall = ["."] * hall_w
            arena = ["."] * arena_w
            if y == 17:
                for col in range(14, 19):
                    hall[col] = "="
                for col in range(30, 35):
                    hall[col] = "="
                for col in range(6, 12):
                    arena[col] = "="
                    arena[arena_w - 1 - col] = "="
            elif y == 14:
                for col in range(22, 27):
                    hall[col] = "="
            elif y in (18, 19):
                for col in range(38, 41):
                    hall[col] = "#"
            rows.append("".join(hall) + "".join(arena))
        return rows

    def _build_gate(self, arena_x : int) -> TileLayer:
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = self.ROWS + self.BARRIER_EXTRA_ROWS
        grid = ["B" * self.GATE_COLUMNS] * rows
        origin = Vector2(arena_x - self.GATE_COLUMNS * ts, -self.BARRIER_EXTRA_ROWS * ts)
        return TileLayer(grid, {"B": wall}, ts, origin=origin, collidable=False)

    def _build_barriers(self, grid : list[str]) -> list[TileLayer]:
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = len(grid) + self.BARRIER_EXTRA_ROWS
        barrier = ["B" * self.BARRIER_COLUMNS] * rows
        top = -self.BARRIER_EXTRA_ROWS * ts
        width = self.BARRIER_COLUMNS * ts
        return [
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(-width, top)),
            TileLayer(list(barrier), {"B": wall}, ts, origin=Vector2(len(grid[0]) * ts, top)),
        ]
