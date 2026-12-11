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
    character: str
    prop: str | None = None
    duration: float = 5.0


class IntroCinematic:
    '''Composición 2.5D por capas y cortes de cámara para las seis viñetas de introducción.'''

    SHOTS: ClassVar[dict[str, StoryShot]] = {
        "office_night": StoryShot("vignettes/story/intro_01_profesor.png", duration=5.5),
        "monitor": StoryShot("vignettes/story/intro_02_profesor.png", duration=5.0),
        "door": StoryShot("vignettes/story/intro_03_profesor.png", duration=5.0),
        "mist": StoryShot("vignettes/story/intro_05_profesor.png", duration=5.5),
        "other_side": StoryShot(
            "vignettes/story/intro_06_profesor.png",
            prop="vignettes/story/intro_06_diapason.png",
            duration=6.0,
        ),
    }

    BG_DARK: Color = (8, 8, 12)
    SILHOUETTE: Color = (0, 0, 0)
    WALL: Color = (38, 34, 44)
    MID: Color = (68, 62, 74)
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
        if kind == "hallway":
            return (self._assets.root / ProfessorRig.ASSET_PREFIX).is_dir()
        shot = self.SHOTS.get(kind)
        if shot is None:
            return False
        return (self._assets.root / shot.character).is_file()

    def update(self, kind: str, dt: float) -> None:
        if kind == "hallway" and self._animator is not None:
            self._animator.update(dt)

    def draw(self, renderer: Renderer, box: Rect, kind: str, elapsed: float) -> bool:
        if not self.supports_story_art(kind):
            return False
        if kind == "hallway":
            self._draw_hallway_25d(renderer, box, elapsed)
            return True
        if kind == "office_night":
            self._draw_office_25d(renderer, box, elapsed)
        elif kind == "monitor":
            self._draw_monitor_25d(renderer, box, elapsed)
        elif kind == "door":
            self._draw_door_25d(renderer, box, elapsed)
        elif kind == "mist":
            self._draw_mist_25d(renderer, box, elapsed)
        elif kind == "other_side":
            self._draw_other_side_25d(renderer, box, elapsed)
        else:
            return False
        return True

    def _draw_office_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.5)
        bg_dx = -10.0 * ease
        fg_dx = 14.0 * ease
        floor_y = box.bottom - 48

        renderer.fill_rect(box, (18, 16, 24))
        win = Rect(int(box.x + 86 + bg_dx), box.y + 52, 164, 210)
        renderer.fill_rect(win, (22, 28, 42))
        renderer.fill_rect(Rect(win.x + 10, win.y + 10, 66, 90), (*self.LIGHT_COLD, 42))
        renderer.fill_rect(Rect(win.x + 88, win.y + 10, 66, 90), (*self.LIGHT_COLD, 32))
        renderer.fill_rect(Rect(win.x + 10, win.y + 112, 66, 88), (*self.LIGHT_COLD, 26))
        renderer.fill_rect(Rect(win.x + 88, win.y + 112, 66, 88), (*self.LIGHT_COLD, 20))

        clock_x = int(box.right - 170 + bg_dx)
        clock_y = box.y + 44
        renderer.fill_rect(Rect(clock_x, clock_y, 58, 58), (44, 40, 52))
        renderer.fill_rect(Rect(clock_x + 5, clock_y + 5, 48, 48), (208, 202, 192))
        renderer.fill_rect(Rect(clock_x + 28, clock_y + 13, 2, 17), self.SILHOUETTE)
        renderer.fill_rect(Rect(clock_x + 28, clock_y + 28, 16, 2), self.SILHOUETTE)

        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)
        lamp_x = int(box.x + 258 + bg_dx * 1.4)
        self._draw_glow_cone(renderer, Rect(lamp_x - 36, floor_y - 210, 210, 210), self.LIGHT_WARM, 65)
        renderer.fill_rect(Rect(lamp_x + 30, floor_y - 210, 10, 115), self.SILHOUETTE)
        renderer.fill_rect(Rect(lamp_x + 22, floor_y - 222, 52, 16), self.SILHOUETTE)

        sprite = self._load_scaled(self.SHOTS["office_night"].character, int(box.height * 0.90))
        if sprite is not None:
            scale = self._quantized_scale(1.0 + 0.06 * ease)
            pos = Vector2(
                box.centerx - sprite.get_width() * 0.62 + 12.0 * ease,
                box.bottom - sprite.get_height() + 8.0 - 8.0 * ease,
            )
            renderer.draw(sprite, pos, scale=scale)

        mon_x = int(box.centerx + 150 + fg_dx)
        mon_y = box.bottom - 246
        self._draw_glow_cone(renderer, Rect(mon_x - 54, mon_y - 36, 296, 200), self.LIGHT_COLD, 68)
        renderer.fill_rect(Rect(mon_x, mon_y, 188, 128), (22, 30, 44))
        renderer.fill_rect(Rect(mon_x + 12, mon_y + 12, 164, 102), (*self.LIGHT_COLD, 125))
        renderer.fill_rect(Rect(mon_x + 76, mon_y + 128, 36, 70), self.SILHOUETTE)
        renderer.fill_rect(Rect(box.x, box.bottom - 52, box.width, 52), self.SILHOUETTE)

    def _draw_monitor_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.0)
        bg_dx = -14.0 * ease

        renderer.fill_rect(box, (10, 12, 18))
        screen_x = int(box.centerx + 40 + bg_dx)
        screen_y = box.y + 72
        self._draw_glow_cone(renderer, Rect(screen_x - 80, screen_y - 50, 550, 360), self.LIGHT_COLD, 72)
        renderer.fill_rect(Rect(screen_x, screen_y, 390, 260), (20, 28, 42))
        renderer.fill_rect(Rect(screen_x + 16, screen_y + 16, 358, 228), (34, 52, 74))
        renderer.fill_rect(Rect(screen_x + 36, screen_y + 44, 210, 12), (*self.LIGHT_COLD, 165))
        renderer.fill_rect(Rect(screen_x + 36, screen_y + 74, 280, 14), (*self.ACCENT, 210))
        renderer.fill_rect(Rect(screen_x + 36, screen_y + 104, 240, 10), (*self.LIGHT_COLD, 120))
        renderer.fill_rect(Rect(screen_x + 36, screen_y + 128, 190, 10), (*self.LIGHT_COLD, 95))

        sprite = self._load_scaled(self.SHOTS["monitor"].character, int(box.height * 0.94))
        if sprite is not None:
            scale = self._quantized_scale(1.0 + 0.08 * ease)
            pos = Vector2(
                box.x + box.width * 0.14 + 14.0 * ease,
                box.bottom - sprite.get_height() + 10.0 - 10.0 * ease,
            )
            renderer.draw(sprite, pos, scale=scale)

        renderer.fill_rect(Rect(box.x, box.y, box.width, 18), (0, 0, 0, 185))
        renderer.fill_rect(Rect(box.x, box.bottom - 18, box.width, 18), (0, 0, 0, 200))

    def _draw_door_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.0)
        bg_dx = -10.0 * ease
        fg_dx = -34.0 * ease
        floor_y = box.bottom - 52

        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (13, 13, 19))
        desk_x = int(box.x + 80 + bg_dx)
        renderer.fill_rect(Rect(desk_x, floor_y - 84, 220, 84), self.SILHOUETTE)
        renderer.fill_rect(Rect(desk_x + 36, floor_y - 160, 10, 76), self.SILHOUETTE)
        renderer.fill_rect(Rect(desk_x + 28, floor_y - 170, 44, 16), self.SILHOUETTE)

        door_x = int(box.right - 280 + bg_dx * 1.3)
        door = Rect(door_x, floor_y - 330, 170, 330)
        self._draw_glow_cone(renderer, Rect(door.x - 100, door.y - 20, door.width + 180, door.height + 34), self.LIGHT_COLD, 75)
        renderer.fill_rect(door, (*self.LIGHT_COLD, 125))
        renderer.fill_rect(Rect(door.x + 24, door.y + 18, door.width - 48, door.height - 18), (156, 184, 208, 170))
        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)

        sprite = self._load_scaled(self.SHOTS["door"].character, int(box.height * 0.72))
        if sprite is not None:
            bob = abs(math.sin(elapsed * 4.2)) * 3.0
            scale = self._quantized_scale(0.97 + 0.07 * ease)
            pos = Vector2(
                box.x + box.width * 0.34 + 46.0 * ease,
                floor_y - sprite.get_height() + 8.0 - bob,
            )
            renderer.draw(sprite, pos, scale=scale)

        renderer.fill_rect(Rect(int(box.x - 20 + fg_dx), box.y, 72, box.height), self.SILHOUETTE)

    def _draw_hallway_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        floor_y = box.bottom - 52
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), self.WALL)

        far_scroll = (elapsed * 34.0) % 240.0
        for idx in range(-1, 6):
            x = int(box.x + idx * 240 - far_scroll)
            renderer.fill_rect(Rect(x + 30, floor_y - 230, 92, 230), (22, 20, 28))
            renderer.fill_rect(Rect(x + 150, floor_y - 180, 62, 180), (28, 25, 34))

        mid_scroll = (elapsed * 68.0) % 280.0
        for idx in range(-1, 6):
            x = int(box.x + idx * 280 - mid_scroll)
            flicker = 185 if (idx % 3) != 1 else 65 + int(75 * abs(math.sin(elapsed * 14.0)))
            renderer.fill_rect(Rect(x + 40, box.y + 30, 72, 10), (*self.LIGHT_COLD, flicker))
            self._draw_glow_cone(renderer, Rect(x - 4, box.y + 36, 160, 220), self.LIGHT_COLD, flicker // 3)

        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)
        self._ensure_hallway_rig()
        if self._skeleton is not None and self._animator is not None:
            ground = Vector2(box.x + box.width * 0.44 + min(1.0, elapsed / 6.0) * 56.0, float(floor_y))
            self._skeleton.draw(renderer, ground, self._animator.pose)

        fg_scroll = (elapsed * 175.0) % 680.0
        for idx in range(-1, 4):
            col_x = int(box.x + idx * 680 - fg_scroll)
            renderer.fill_rect(Rect(col_x, box.y, 28, box.height), self.SILHOUETTE)

    def _draw_mist_25d(self, renderer: Renderer, box: Rect, elapsed: float) -> None:
        ease = self._ease(elapsed, 5.5)
        floor_y = box.bottom - 52
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (48, 44, 54))

        bg_dx = -8.0 * ease
        for idx in range(4):
            door_x = int(box.x + 120 + idx * 260 + bg_dx)
            renderer.fill_rect(Rect(door_x, floor_y - 230, 88, 230), (30, 28, 36))

        back_rise = int(min(230, 80 + elapsed * 30.0))
        renderer.fill_rect(Rect(box.x, floor_y - back_rise, box.width, back_rise), (*self.MIST, 105))
        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)

        sprite = self._load_scaled(self.SHOTS["mist"].character, int(box.height * 0.92))
        if sprite is not None:
            scale = self._quantized_scale(1.0 + 0.07 * ease)
            breath = math.sin(elapsed * 1.7) * 2.0
            pos = Vector2(
                box.centerx - sprite.get_width() * 0.5,
                box.bottom - sprite.get_height() + 12.0 + breath - 6.0 * ease,
            )
            renderer.draw(sprite, pos, scale=scale)

        front_rise = int(min(185, 65 + elapsed * 24.0))
        for step, factor, alpha in ((0, 1.0, 48), (1, 0.78, 62), (2, 0.56, 78), (3, 0.34, 96)):
            drift = int(math.sin(elapsed * (0.6 + step * 0.18) + step) * 24.0)
            band_h = max(18, int(front_rise * factor))
            renderer.fill_rect(Rect(box.x - 40 + drift, box.bottom - band_h, box.width + 80, band_h), (*self.MIST, alpha))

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
        else:
            for idx in range(8):
                w = max(18, 64 - idx * 6)
                h = max(70, 210 - idx * 18)
                x = int(box.x + 50 + idx * 96 + bg_dx)
                renderer.fill_rect(Rect(x, floor_y - h, w, h), (26 + idx * 10, 22 + idx * 10, 30 + idx * 10))

        renderer.fill_rect(Rect(box.x, floor_y - 78, box.width, 78), (*self.MIST, 105))
        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)

        prof = self._load_scaled(self.SHOTS["other_side"].character, int(box.height * 0.72))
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
