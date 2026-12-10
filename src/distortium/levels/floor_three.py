from __future__ import annotations

import random

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.skeleton import Skeleton
from distortium.bosses.frog.frog_fight import FrogFight
from distortium.bosses.frog.frog_rig import FrogRig
from distortium.bosses.frog.frog_tuning import FrogTuning
from distortium.bosses.frog.well import WellSystem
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
from distortium.world.backdrops import ProceduralBackdrop, ProceduralTiles
from distortium.world.background.sliding_layer import SlidingLayer
from distortium.world.base import World
from distortium.world.ground.ground import Ground
from distortium.world.ground.ground_layer import TileLayer
from distortium.world.ground.material import Material


class FloorThreeLevel:
    '''Piso 3 (El Pozo): descenso vertical hacia la arena de La Rana en el Pozo (井底之蛙).'''

    TILE_SIZE : int = 32
    ARENA_COLUMNS : int = 48
    APPROACH_COLUMNS : int = 38
    ROWS : int = 28
    FLOOR_ROW : int = 24
    SPAWN : tuple[int, int] = (160, 120)
    ENTRY_DEPTH : int = 96
    PLAYER_ARENA_OFFSET_X : int = 220
    FROG_ARENA_OFFSET_X : int = 1120
    TONGUE_SPRITE_PATH : str = "sprites/new/Distortium_Jefe3_Rana/partes/04_lengua.png"
    BARRIER_COLUMNS : int = 2
    BARRIER_EXTRA_ROWS : int = 20

    world : World
    player : Player
    bounds : Rect
    events : LevelEvents
    vfx : VfxLibrary
    well : WellSystem
    encounter : BossEncounter
    hud_sprites : HudSprites
    frog_skeleton : Skeleton
    tongue_sprite : Surface
    arena_bounds : ArenaBounds
    arena_rect : Rect
    frog_spawn_x : float
    seed : int | None

    def __init__(
            self,
            assets : AssetManager,
            input_state : InputState,
            session : GameSession | None = None,
            seed : int | None = None,
        ) -> None:
        self.events = LevelEvents()
        self.vfx = VfxLibrary(assets)
        self.seed = seed
        ts = self.TILE_SIZE
        grid = self._build_grid()
        self.bounds = Rect(0, 0, len(grid[0]) * ts, len(grid) * ts)

        arena_x = self.APPROACH_COLUMNS * ts
        arena_w = self.ARENA_COLUMNS * ts
        floor_y = self.FLOOR_ROW * ts
        self.arena_rect = Rect(arena_x, 0, arena_w, self.bounds.height)
        self.arena_bounds = ArenaBounds(float(arena_x), float(arena_x + arena_w - 2 * ts), float(floor_y))
        self.frog_spawn_x = float(arena_x + self.FROG_ARENA_OFFSET_X)

        backdrop = ProceduralBackdrop(3, Config.W_WIDTH, Config.W_HEIGHT)
        background, foreground = backdrop.build(starry=True)
        ceiling = foreground.layers[0] if foreground.layers and isinstance(foreground.layers[0], SlidingLayer) else None
        self.well = WellSystem(ceiling=ceiling, active=False, manage_ceiling=False)
        foreground.layers.append(self.well)

        tileset = ProceduralTiles.tileset_for(3, ts)
        gate = self._build_gate(arena_x)
        layers : list[TileLayer] = [
            TileLayer(grid, tileset, ts),
            *self._build_barriers(grid),
            gate,
        ]
        self.world = World(background, Ground(layers), foreground=foreground, vfx=self.vfx)
        foreground.layers.append(AmbientParticleLayer.for_floor(self.vfx, 3))

        self.frog_skeleton = Skeleton.load(FrogRig.spec(), assets, FrogTuning.HEIGHT)
        raw_tongue = assets.load_image(self.TONGUE_SPRITE_PATH)
        self.tongue_sprite = pygame.transform.smoothscale(
            raw_tongue,
            (96, max(12, int(FrogTuning.TONGUE_THICKNESS))),
        )
        self.hud_sprites = HudSprites.load(assets)

        spawn = session.checkpoint if session is not None and session.checkpoint is not None else Vector2(self.SPAWN)
        self.player = Player(spawn, ProfessorAppearance.load(assets), input_state)
        self.world.add(self.player)
        self.events.watch_player(self.player)
        assert self.player.health is not None
        self.world.hud.layers.append(
            Hud(self.player.health, self.hud_sprites, resonance=self.player.controller.resonance, combat=self.player)
        )

        checkpoint = Vector2(arena_x + self.PLAYER_ARENA_OFFSET_X, floor_y - Player.BODY_HEIGHT)
        self.encounter = BossEncounter(
            self.arena_rect,
            arena_x + self.ENTRY_DEPTH,
            checkpoint,
            self.player,
            [gate],
            self._start_fight,
            self.events,
        )
        self.world.add_system(self.encounter)

    def _start_fight(self, world : World, player : Player, instant : bool = False) -> FrogFight:
        self.well.enter_well(instant=instant)
        fight = FrogFight(
            world,
            player,
            self.arena_bounds,
            self.frog_spawn_x,
            self.frog_skeleton,
            self.well,
            self.tongue_sprite,
            random.Random(self.seed),
        )
        assert player.health is not None
        attached = False
        for layer in world.hud.layers:
            if isinstance(layer, Hud):
                layer.boss = fight
                layer.threshold = FrogTuning.PHASE_TWO_AT
                layer.resonance = player.controller.resonance
                attached = True
                break
        if not attached:
            world.hud.layers.append(
                Hud(
                    player.health,
                    self.hud_sprites,
                    fight,
                    FrogTuning.PHASE_TWO_AT,
                    resonance=player.controller.resonance,
                    combat=player,
                )
            )
        return fight

    def _build_grid(self) -> list[str]:
        total_cols = self.APPROACH_COLUMNS + self.ARENA_COLUMNS
        rows : list[list[str]] = [["."] * total_cols for _ in range(self.ROWS)]
        for r in range(self.FLOOR_ROW, self.ROWS):
            for c in range(total_cols):
                rows[r][c] = "#"
        for r in range(2, self.FLOOR_ROW):
            rows[r][0] = "C"
            rows[r][1] = "C"
            rows[r][total_cols - 2] = "C"
            rows[r][total_cols - 1] = "C"

        for c in range(4, 9):
            rows[6][c] = "#"
        ledges : tuple[tuple[int, int, int], ...] = (
            (9, 11, 17),
            (12, 20, 26),
            (15, 11, 17),
            (18, 20, 26),
            (21, 29, 35),
        )
        for row, start, end in ledges:
            for c in range(start, end):
                rows[row][c] = "="
        return ["".join(row) for row in rows]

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

    def _build_gate(self, arena_x : int) -> TileLayer:
        ts = self.TILE_SIZE
        wall = Material.invisible(solid=True, grippable=False)
        rows = self.ROWS + self.BARRIER_EXTRA_ROWS
        grid = ["B" * self.BARRIER_COLUMNS] * rows
        origin = Vector2(arena_x - self.BARRIER_COLUMNS * ts, -self.BARRIER_EXTRA_ROWS * ts)
        return TileLayer(grid, {"B": wall}, ts, origin=origin, collidable=False)
