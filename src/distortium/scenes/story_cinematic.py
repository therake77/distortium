from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import ClassVar

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.animator import Animator
from distortium.animation.clip import AnimationClip, Keyframe
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.skeleton import Skeleton
from distortium.levels.professor_rig import ProfessorRig
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.shared.asset_manager import AssetManager


@dataclass(frozen=True)
class StoryShot:
    character: str | None = None
    background: str | None = None
    prop: str | None = None
    duration: float = 5.5


class StoryCinematic:
    '''Composición 2.5D por capas y cortes de cámara para las viñetas de introducción y final.'''

    INTRO_DIR: ClassVar[str] = "vignettes/story/intro"
    ENDING_DIR: ClassVar[str] = "vignettes/story/ending"

    SHOTS: ClassVar[dict[str, StoryShot]] = {
        "office_night": StoryShot(
            character=f"{INTRO_DIR}/intro_01_profesor.png",
            background=f"{INTRO_DIR}/intro_01_oficina_bg.png",
            duration=5.5,
        ),
        "monitor": StoryShot(
            character=f"{INTRO_DIR}/intro_02_profesor.png",
            background=f"{INTRO_DIR}/intro_02_pantalla_bg.png",
            duration=5.0,
        ),
        "door": StoryShot(
            character=f"{INTRO_DIR}/intro_03_profesor.png",
            background=f"{INTRO_DIR}/intro_03_puerta_bg.png",
            duration=5.0,
        ),
        "hallway": StoryShot(
            background=f"{INTRO_DIR}/intro_04_pasillo_bg.png",
            prop=f"{INTRO_DIR}/intro_04_columna_fg.png",
            duration=6.0,
        ),
        "mist": StoryShot(
            character=f"{INTRO_DIR}/intro_05_profesor.png",
            background=f"{INTRO_DIR}/intro_04_pasillo_bg.png",
            prop=f"{INTRO_DIR}/intro_05_niebla_layer.png",
            duration=5.5,
        ),
        "other_side": StoryShot(
            character=f"{INTRO_DIR}/intro_06_profesor.png",
            prop=f"{INTRO_DIR}/intro_06_diapason.png",
            duration=6.0,
        ),
        "office_wake": StoryShot(
            character=f"{ENDING_DIR}/final_01_profesor.png",
            background=f"{INTRO_DIR}/intro_01_oficina_bg.png",
            duration=5.5,
        ),
        "desk_fork": StoryShot(
            background=f"{INTRO_DIR}/intro_02_pantalla_bg.png",
            prop=f"{INTRO_DIR}/intro_06_diapason.png",
            duration=6.0,
        ),
    }

    BG_DARK: Color = (8, 8, 12)
    SILHOUETTE: Color = (0, 0, 0)
    WALL: Color = (38, 34, 44)
    LIGHT_WARM: Color = (242, 222, 168)
    LIGHT_COLD: Color = (182, 206, 224)
    MIST: Color = (232, 226, 214)
    ACCENT: Color = (200, 55, 45)
    HALLWAY_TINT: Color = (196, 204, 218)

    _assets: AssetManager
    _scaled: dict[tuple[str, int, int], Surface | None]
    _skeleton: Skeleton | None
    _animator: Animator | None

    def __init__(self, assets: AssetManager) -> None:
        self._assets = assets
        self._scaled = {}
        self._skeleton = None
        self._animator = None

    def supports_story_art(self, kind: str) -> bool:
        shot = self.SHOTS.get(kind)
        if shot is None:
            return False
        if kind == "hallway":
            return (
                (self._assets.root / ProfessorRig.ASSET_PREFIX).is_dir()
                and shot.background is not None
                and (self._assets.root / shot.background).is_file()
            )
        if shot.character is not None and not (self._assets.root / shot.character).is_file():
            return False
        if shot.background is not None and not (self._assets.root / shot.background).is_file():
            return False
        if kind == "desk_fork" and (shot.prop is None or not (self._assets.root / shot.prop).is_file()):
            return False
        return True

    def update(self, kind: str, dt: float) -> None:
        if kind == "hallway" and self._animator is not None:
            self._animator.update(dt)

    def draw(self, renderer: Renderer, box: Rect, kind: str, elapsed: float) -> bool:
        if not self.supports_story_art(kind):
            return False
        if kind == "office_night":
            self._draw_office_scene(renderer, box, elapsed, self.SHOTS["office_night"].character or "", awake=False)
        elif kind == "office_wake":
            self._draw_office_scene(renderer, box, elapsed, self.SHOTS["office_wake"].character or "", awake=True)
        elif kind == "monitor":
            self._draw_monitor_25d(renderer, box, elapsed)
        elif kind == "door":
            self._draw_door_25d(renderer, box, elapsed)
        elif kind == "hallway":
            self._draw_hallway_25d(renderer, box, elapsed)
        elif kind == "mist":
            self._draw_mist_25d(renderer, box, elapsed)
        elif kind == "other_side":
            self._draw_other_side_25d(renderer, box, elapsed)
        elif kind == "desk_fork":
            self._draw_desk_fork_25d(renderer, box, elapsed)
        else:
            return False
        return True

    def _draw_office_scene(
            self,
            renderer: Renderer,
            box: Rect,
            elapsed: float,
            character_path: str,
            *,
            awake: bool,
        ) -> None:
        ease = self._ease(elapsed, 5.5)
        bg_dx = 10.0 * ease if awake else -12.0 * ease
        fg_dx = -12.0 * ease if awake else 14.0 * ease

        bg = self._load_scaled(f"{self.INTRO_DIR}/intro_01_oficina_bg.png", int(box.height * 1.12))
        if bg is not None:
            offset_x = min(0, int((box.width - bg.get_width()) * 0.5))
            renderer.draw(
                bg,
                Vector2(box.x + offset_x + bg_dx, box.y - int(box.height * 0.05)),
                tint=(186, 184, 198),
            )

        clock = self._load_scaled(f"{self.INTRO_DIR}/intro_01_reloj_2340.png", int(box.height * 0.15))
        if clock is not None:
            renderer.draw(
                clock,
                Vector2(box.right - 148 + bg_dx * 1.05, box.y + 48),
                tint=(172, 170, 182),
            )

        self._draw_radial_glow(renderer, Vector2(box.x + box.width * 0.24 + bg_dx, box.bottom - 190), 210, self.LIGHT_WARM, 52)

        renderer.fill_rect(Rect(box.x, box.bottom - 38, box.width, 38), self.SILHOUETTE)

        prof = self._load_scaled(character_path, int(box.height * 0.88))
        if prof is not None:
            scale = self._quantized_scale(1.0 + (0.04 if not awake else 0.03) * ease)
            pos = Vector2(
                box.x + box.width * 0.28 + (-6.0 if awake else 10.0) * ease,
                box.bottom - prof.get_height() + 12.0 - 6.0 * ease,
            )
            renderer.draw(prof, pos, scale=scale)

        mon = self._load_scaled(f"{self.INTRO_DIR}/intro_01_monitor.png", int(box.height * 0.58))
        if mon is not None:
            mon_x = box.right - mon.get_width() + 52 + fg_dx
            mon_y = box.bottom - mon.get_height() + 26
            self._draw_radial_glow(renderer, Vector2(mon_x - 60, mon_y - 10), 240, self.LIGHT_COLD, 48)
            renderer.draw(mon, Vector2(mon_x, mon_y), tint=(198, 206, 220))

    def _draw_monitor_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.0)
        bg_dx = -16.0 * ease

        bg = self._load_scaled(f"{self.INTRO_DIR}/intro_02_pantalla_bg.png", int(box.height * 1.12))
        if bg is not None:
            offset_x = min(0, int((box.width - bg.get_width()) * 0.72))
            renderer.draw(bg, Vector2(box.x + offset_x + bg_dx, box.y - int(box.height * 0.05)))
        self._draw_glow_cone(renderer, Rect(int(box.centerx + bg_dx), box.y + 42, 420, 310), self.LIGHT_COLD, 54)

        prof = self._load_scaled(self.SHOTS["monitor"].character or "", int(box.height * 0.94))
        if prof is not None:
            scale = self._quantized_scale(1.0 + 0.06 * ease)
            pos = Vector2(
                box.x + box.width * 0.08 + 14.0 * ease,
                box.bottom - prof.get_height() + 10.0 - 8.0 * ease,
            )
            renderer.draw(prof, pos, scale=scale)

        renderer.fill_rect(Rect(box.x, box.y, box.width, 16), (0, 0, 0, 185))
        renderer.fill_rect(Rect(box.x, box.bottom - 16, box.width, 16), (0, 0, 0, 200))

    def _draw_door_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.0)
        bg_dx = -12.0 * ease
        floor_y = box.bottom - 44

        bg = self._load_scaled(f"{self.INTRO_DIR}/intro_03_puerta_bg.png", int(box.height * 1.08))
        if bg is not None:
            offset_x = min(0, int((box.width - bg.get_width()) * 0.65))
            renderer.draw(bg, Vector2(box.x + offset_x + bg_dx, box.y - int(box.height * 0.04)))

        self._draw_glow_cone(renderer, Rect(int(box.right - 340 + bg_dx), box.y + 30, 320, 420), self.LIGHT_COLD, 40)
        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)

        prof = self._load_scaled(self.SHOTS["door"].character or "", int(box.height * 0.72))
        if prof is not None:
            bob = abs(math.sin(elapsed * 4.2)) * 3.0
            scale = self._quantized_scale(0.96 + 0.07 * ease)
            pos = Vector2(
                box.x + box.width * 0.30 + 52.0 * ease,
                floor_y - prof.get_height() + 10.0 - bob,
            )
            renderer.draw(prof, pos, scale=scale)

        fg_dx = -34.0 * ease
        renderer.fill_rect(Rect(int(box.x - 24 + fg_dx), box.y, 64, box.height), self.SILHOUETTE)

    def _draw_hallway_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        floor_y = box.bottom - 52
        wall = self._load_scaled(f"{self.INTRO_DIR}/intro_04_pasillo_bg.png", int(box.height * 1.04))
        if wall is not None:
            tile_w = wall.get_width()
            scroll = (elapsed * 54.0) % tile_w
            start_x = box.x - scroll
            while start_x < box.right:
                renderer.draw(wall, Vector2(start_x, box.y - int(box.height * 0.02)), tint=(188, 192, 206))
                start_x += tile_w

        light_scroll = (elapsed * 68.0) % 340.0
        for idx in range(-1, 5):
            lx = int(box.x + idx * 340 - light_scroll)
            flicker = 110 if (idx % 3) != 1 else 45 + int(65 * abs(math.sin(elapsed * 14.0)))
            self._draw_glow_cone(renderer, Rect(lx, box.y + 42, 180, 230), self.LIGHT_COLD, flicker // 2)

        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)
        self._ensure_hallway_rig()
        if self._skeleton is not None and self._animator is not None:
            ground = Vector2(box.x + box.width * 0.43 + min(1.0, elapsed / 6.0) * 58.0, float(floor_y))
            self._skeleton.draw(renderer, ground, self._animator.pose)

        col = self._load_scaled(f"{self.INTRO_DIR}/intro_04_columna_fg.png", int(box.height * 1.06))
        if col is not None:
            fg_scroll = (elapsed * 168.0) % 680.0
            for idx in range(-1, 3):
                col_x = int(box.x + idx * 680 - fg_scroll)
                renderer.draw(col, Vector2(col_x, box.y - 12), tint=(145, 152, 168))

    def _draw_mist_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.5)
        floor_y = box.bottom - 48
        bg_dx = -10.0 * ease

        wall = self._load_scaled(f"{self.INTRO_DIR}/intro_04_pasillo_bg.png", int(box.height * 1.04))
        if wall is not None:
            offset_x = min(0, int((box.width - wall.get_width()) * 0.5))
            renderer.draw(wall, Vector2(box.x + offset_x + bg_dx, box.y - int(box.height * 0.02)), tint=(142, 140, 154))

        mist = self._load_scaled(f"{self.INTRO_DIR}/intro_05_niebla_layer.png", int(box.height * 1.12))
        if mist is not None:
            back_y = box.bottom - mist.get_height() + int(34.0 * (1.0 - ease))
            self._draw_wrapped_layer(renderer, mist, box, elapsed * 18.0, back_y, alpha=210)

        prof = self._load_scaled(self.SHOTS["mist"].character or "", int(box.height * 0.90))
        if prof is not None:
            scale = self._quantized_scale(1.0 + 0.06 * ease)
            breath = math.sin(elapsed * 1.6) * 2.0
            pos = Vector2(
                box.centerx - prof.get_width() * 0.5,
                box.bottom - prof.get_height() + 12.0 + breath - 6.0 * ease,
            )
            renderer.draw(prof, pos, scale=scale)

        if mist is not None:
            front_y = box.bottom - mist.get_height() + int(68.0 * (1.0 - 0.7 * ease))
            self._draw_wrapped_layer(renderer, mist, box, elapsed * 28.0, front_y, alpha=175, flip_x=True)

    def _draw_other_side_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 6.0)
        floor_y = box.bottom - 52
        bg_dx = -10.0 * ease

        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (56, 52, 62))
        scene_h = max(1, floor_y - box.y)
        building = self._load_scaled("layers/piso1/n1_l3_edificio.png", scene_h)
        wall = self._load_scaled("layers/piso1/n1_l2_pared.png", scene_h)
        if building is not None and wall is not None:
            renderer.draw(building, Vector2(box.x + bg_dx * 0.5, box.y), tint=(74, 68, 82), alpha=170)
            wall_x = box.x + bg_dx
            renderer.draw(wall, Vector2(wall_x, box.y + 12), tint=(44, 40, 52), alpha=215)
            if wall_x + wall.get_width() < box.right:
                renderer.draw(wall, Vector2(wall_x + wall.get_width(), box.y + 12), tint=(44, 40, 52), alpha=215)

        mist = self._load_scaled(f"{self.INTRO_DIR}/intro_05_niebla_layer.png", int(box.height * 0.72))
        if mist is not None:
            self._draw_wrapped_layer(renderer, mist, box, elapsed * 14.0, floor_y - mist.get_height() + 48, alpha=155)
        else:
            renderer.fill_rect(Rect(box.x, floor_y - 78, box.width, 78), (*self.MIST, 105))

        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)

        prof = self._load_scaled(self.SHOTS["other_side"].character or "", int(box.height * 0.72))
        if prof is not None:
            scale = self._quantized_scale(1.0 + 0.04 * ease)
            pos = Vector2(
                box.x + box.width * 0.30 + 6.0 * ease,
                floor_y - prof.get_height() + 8.0,
            )
            renderer.draw(prof, pos, scale=scale)

        fork_path = self.SHOTS["other_side"].prop
        fork = self._load_scaled(fork_path, int(box.height * 0.44)) if fork_path else None
        if fork is not None:
            pulse = 120 + int(65 * abs(math.sin(elapsed * 2.6)))
            glow = self._load_scaled("vfx/particulas/luz.png", 96, 96)
            fork_pos = Vector2(
                box.x + box.width * 0.52 + 10.0 * ease,
                floor_y - fork.get_height() * 0.62,
            )
            if glow is not None:
                tip_pos = Vector2(fork_pos.x + fork.get_width() * 0.64, fork_pos.y + fork.get_height() * 0.36)
                renderer.draw(glow, tip_pos, blend=BlendMode.ADD, tint=self.LIGHT_WARM, alpha=pulse)
            renderer.draw(fork, fork_pos, angle=-62.0, scale=self._quantized_scale(1.0 + 0.06 * ease))

    def _draw_desk_fork_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 6.0)
        bg_dx = -10.0 * ease

        bg = self._load_scaled(f"{self.INTRO_DIR}/intro_02_pantalla_bg.png", int(box.height * 2.15))
        if bg is not None:
            pos = Vector2(box.right - bg.get_width() + 24 + bg_dx, box.bottom - bg.get_height() + 18)
            renderer.draw(bg, pos, tint=(122, 126, 144))

        fork = self._load_scaled(self.SHOTS["desk_fork"].prop or "", int(box.height * 0.40))
        if fork is not None:
            pulse = 120 + int(65 * abs(math.sin(elapsed * 2.2)))
            glow = self._load_scaled("vfx/particulas/luz.png", 118, 118)
            fork_pos = Vector2(
                box.centerx + 26.0 + 6.0 * ease,
                box.bottom - fork.get_height() - 48.0,
            )
            if glow is not None:
                tip_pos = Vector2(fork_pos.x + fork.get_width() * 0.65, fork_pos.y + fork.get_height() * 0.34)
                renderer.draw(glow, tip_pos, blend=BlendMode.ADD, tint=self.LIGHT_WARM, alpha=pulse)
            renderer.draw(fork, fork_pos, angle=-74.0, scale=self._quantized_scale(1.0 + 0.05 * ease))

        renderer.fill_rect(Rect(box.x, box.y, box.width, 18), (0, 0, 0, 195))
        renderer.fill_rect(Rect(box.x, box.bottom - 18, box.width, 18), (0, 0, 0, 210))

    def _draw_wrapped_layer(
            self,
            renderer: Renderer,
            surface: Surface,
            box: Rect,
            drift_px: float,
            y: float,
            *,
            alpha: int,
            flip_x: bool = False,
        ) -> None:
        tile_w = surface.get_width()
        first_idx = int(drift_px // tile_w)
        offset = drift_px % tile_w
        x = box.x - offset
        tile_idx = 0
        while x < box.right:
            renderer.draw(surface, Vector2(x, y), alpha=alpha, flip_x=flip_x ^ ((first_idx + tile_idx) % 2 == 1))
            x += tile_w
            tile_idx += 1

    def _draw_radial_glow(self, renderer: Renderer, pos: Vector2, size: int, color: Color, alpha: int) -> None:
        if alpha <= 0:
            return
        glow = self._load_scaled("vfx/particulas/luz.png", max(1, size), max(1, size))
        if glow is not None:
            renderer.draw(glow, pos, blend=BlendMode.ADD, tint=color, alpha=min(255, alpha))

    def _draw_glow_cone(self, renderer: Renderer, rect: Rect, color: Color, alpha: int) -> None:
        if alpha <= 0:
            return
        cone = self._load_scaled("props/hallway/light_glow.png", max(1, rect.height), max(1, rect.width))
        if cone is not None:
            renderer.draw(cone, Vector2(rect.topleft), blend=BlendMode.ADD, tint=color, alpha=min(255, alpha))
            return
        renderer.fill_rect(rect, (*color[:3], min(255, alpha // 2)))

    def _ensure_hallway_rig(self) -> None:
        if self._skeleton is not None and self._animator is not None:
            return
        rig = ProfessorRig.spec()
        unarmed_bones = tuple(
            bone
            for bone in rig.bones
            if bone.name not in (ProfessorRig.WEAPON_BACK, ProfessorRig.WEAPON_HAND, ProfessorRig.WEAPON_GLOW)
        )
        tinted = tuple(
            replace(bone, tint=self.HALLWAY_TINT) if bone.blend is BlendMode.NORMAL else bone
            for bone in unarmed_bones
        )
        spec = RigSpec(rig.name, tinted)
        self._skeleton = Skeleton.load(spec, self._assets, 175.0)
        lib = PoseLibrary(ProfessorRig.pack())
        self._animator = Animator({"walk": self._walk_clip(lib)}, "walk")

    @staticmethod
    def _walk_clip(lib: PoseLibrary) -> AnimationClip:
        base = lib.pose("idle")
        step_a = base.with_angles(**{
            ProfessorRig.TORSO: -4.0,
            ProfessorRig.HEAD: 4.0,
            ProfessorRig.SKIRT: -6.0,
            ProfessorRig.THIGH_NEAR: 20.0,
            ProfessorRig.SHIN_NEAR: -12.0,
            ProfessorRig.SHOE_NEAR: -4.0,
            ProfessorRig.THIGH_FAR: -18.0,
            ProfessorRig.SHIN_FAR: -18.0,
            ProfessorRig.SHOE_FAR: -8.0,
            ProfessorRig.ARM_NEAR: -10.0,
            ProfessorRig.FOREARM_NEAR: 18.0,
            ProfessorRig.ARM_FAR: 24.0,
            ProfessorRig.FOREARM_FAR: 16.0,
        })
        passing = base.with_angles(**{
            ProfessorRig.TORSO: -3.0,
            ProfessorRig.HEAD: 3.0,
            ProfessorRig.SKIRT: -4.0,
            ProfessorRig.THIGH_NEAR: 2.0,
            ProfessorRig.SHIN_NEAR: -6.0,
            ProfessorRig.THIGH_FAR: 4.0,
            ProfessorRig.SHIN_FAR: -24.0,
        })
        step_b = base.with_angles(**{
            ProfessorRig.TORSO: -4.0,
            ProfessorRig.HEAD: 4.0,
            ProfessorRig.SKIRT: -6.0,
            ProfessorRig.THIGH_NEAR: -18.0,
            ProfessorRig.SHIN_NEAR: -18.0,
            ProfessorRig.SHOE_NEAR: -8.0,
            ProfessorRig.THIGH_FAR: 20.0,
            ProfessorRig.SHIN_FAR: -12.0,
            ProfessorRig.SHOE_FAR: -4.0,
            ProfessorRig.ARM_NEAR: 24.0,
            ProfessorRig.FOREARM_NEAR: 16.0,
            ProfessorRig.ARM_FAR: -10.0,
            ProfessorRig.FOREARM_FAR: 18.0,
        })
        period = 1.15
        return AnimationClip(
            "walk",
            [
                Keyframe(0.0, step_a),
                Keyframe(period * 0.25, passing),
                Keyframe(period * 0.5, step_b),
                Keyframe(period * 0.75, passing),
            ],
            period,
            loop=True,
            blend_in=0.15,
        )

    def _load_optional(self, name: str) -> Surface | None:
        if not (self._assets.root / name).is_file():
            return None
        try:
            return self._assets.load_image(name)
        except pygame.error:
            return None

    def _load_scaled(self, name: str, target_height: int, target_width: int = 0) -> Surface | None:
        key = (name, target_height, target_width)
        if key not in self._scaled:
            raw = self._load_optional(name)
            if raw is None or target_height <= 0:
                self._scaled[key] = None
            else:
                width = target_width if target_width > 0 else max(1, round(raw.get_width() * (target_height / raw.get_height())))
                self._scaled[key] = pygame.transform.smoothscale(raw, (width, target_height))
        return self._scaled[key]

    @staticmethod
    def _ease(elapsed: float, duration: float) -> float:
        t = max(0.0, min(1.0, elapsed / duration))
        return 1.0 - (1.0 - t) ** 2

    @staticmethod
    def _quantized_scale(scale: float) -> float:
        return round(scale, 2)
