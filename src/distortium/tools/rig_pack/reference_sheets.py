from __future__ import annotations

import math
import os
from pathlib import Path
from typing import ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.pose import Pose
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import PiecePlacement, Skeleton
from distortium.render.blend_mode import BlendMode
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.pygame_renderer import TransformCache
from distortium.render.renderer import Color, Renderer
from distortium.render.texture import Texture
from distortium.shared.asset_manager import AssetManager


class OffscreenSurfaceRenderer(Renderer):
    '''Renderer sobre una ``Surface`` fuera de pantalla reutilizando ``TransformCache``.'''

    BACKEND : ClassVar[str] = "pygame"
    BLEND_FLAGS : ClassVar[dict[BlendMode, int]] = {
        BlendMode.NORMAL: 0,
        BlendMode.ADD: pygame.BLEND_RGB_ADD,
        BlendMode.MULTIPLY: pygame.BLEND_RGB_MULT,
    }

    surface : Surface

    def __init__(self, surface : Surface) -> None:
        self.surface = surface

    @property
    @override
    def size(self) -> Vector2:
        return Vector2(self.surface.get_size())

    @override
    def _apply_view(self, matrix : Matrix3) -> None:
        return None

    @override
    def begin_frame(self, clear_color : Color) -> None:
        self.surface.fill(clear_color)

    @override
    def draw(
            self,
            image : Surface | Texture,
            position : Vector2,
            *,
            angle : float = 0.0,
            scale : float = 1.0,
            flip_x : bool = False,
            flip_y : bool = False,
            alpha : int = 255,
            blend : BlendMode = BlendMode.NORMAL,
            tint : Color | None = None
        ) -> None:
        rgb, resolved_alpha = Renderer._resolve_tint(tint, alpha)
        if resolved_alpha <= 0:
            return
        texture = Texture.of(image)
        surf = texture.surface
        x, y = position.x, position.y
        if flip_x or flip_y or angle != 0 or scale != 1 or blend is not BlendMode.NORMAL or rgb is not None:
            cache : TransformCache = texture.handle(self.BACKEND, TransformCache)
            prepared = cache.get(flip_x, flip_y, angle, scale, blend, resolved_alpha, rgb)
            x += (surf.get_width() - prepared.get_width()) / 2
            y += (surf.get_height() - prepared.get_height()) / 2
            surf = prepared
        dest = (math.floor(x + 0.5), math.floor(y + 0.5))
        flags = self.BLEND_FLAGS[blend]
        if resolved_alpha >= 255 or blend is not BlendMode.NORMAL:
            self.surface.blit(surf, dest, special_flags=flags)
            return
        previous = surf.get_alpha()
        surf.set_alpha(resolved_alpha)
        self.surface.blit(surf, dest, special_flags=flags)
        surf.set_alpha(previous)

    @override
    def fill_rect(self, rect : Rect, color : Color) -> None:
        if len(color) == 4 and color[3] < 255:
            overlay = Surface(Rect(rect).size, pygame.SRCALPHA)
            overlay.fill(color)
            self.surface.blit(overlay, Rect(rect).topleft)
        else:
            self.surface.fill(color[:3], Rect(rect))

    @override
    def end_frame(self) -> None:
        return None

    @override
    def screenshot(self) -> Surface:
        return self.surface.copy()


def _ensure_display() -> bool:
    created = False
    if not pygame.get_init():
        pygame.init()
        created = True
    if pygame.display.get_surface() is None:
        if not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.display.set_mode((1, 1), pygame.HIDDEN)
        created = True
    return created


def _resolve_rig_file(pack_dir : Path, name : str | None, rig_path : Path | None) -> tuple[Path, str]:
    if rig_path is not None:
        resolved_name = name or rig_path.stem.removeprefix("rig_")
        return rig_path, resolved_name
    if name is not None:
        candidate = pack_dir / f"rig_{name}.json"
        if candidate.is_file():
            return candidate, name
    candidates = sorted(pack_dir.glob("rig_*.json"))
    if not candidates:
        raise FileNotFoundError(f"[ReferenceSheets]: no se encontró rig_*.json en {pack_dir}")
    chosen = candidates[0]
    return chosen, name or chosen.stem.removeprefix("rig_")


def _placement_bounds(placements : list[PiecePlacement]) -> tuple[float, float, float, float]:
    xs : list[float] = []
    ys : list[float] = []
    for placement in placements:
        half_w = placement.bone.size.x / 2
        half_h = placement.bone.size.y / 2
        for dx, dy in ((-half_w, -half_h), (half_w, -half_h), (-half_w, half_h), (half_w, half_h)):
            corner = placement.center + Skeleton._rotate(Vector2(dx, dy), placement.angle)
            xs.append(corner.x)
            ys.append(corner.y)
        xs.append(placement.pivot.x)
        ys.append(placement.pivot.y)
    return min(xs), min(ys), max(xs), max(ys)


def _select_pose(pack : RigPack, pose_name : str | None) -> Pose:
    if not pack.poses_referencia_grados:
        return Pose(grounded=1.0)
    lib = PoseLibrary(pack)
    if pose_name is not None:
        return lib.pose(pose_name, grounded=1.0)
    if "idle" in lib.poses:
        return lib.pose("idle", grounded=1.0)
    first_pose = next(iter(lib.poses))
    return lib.pose(first_pose, grounded=1.0)


def render_catalog_sheet(pack : RigPack, pack_dir : Path, output_path : Path) -> Path:
    parts = list(pack.partes.items())
    cols = min(5, max(1, len(parts)))
    rows = max(1, math.ceil(len(parts) / cols))
    cell_w, cell_h = 260, 260
    gap, margin, header_h = 16, 24, 56
    width = margin * 2 + cols * cell_w + (cols - 1) * gap
    height = margin * 2 + header_h + rows * cell_h + (rows - 1) * gap

    canvas = Surface((width, height), pygame.SRCALPHA, 32)
    canvas.fill((22, 24, 30, 255))
    font_title = pygame.font.Font(None, 26)
    font_label = pygame.font.Font(None, 18)
    title = font_title.render(
        f"DISTORTIUM — {pack.personaje} ({len(parts)} partes)", True, (220, 224, 232)
    )
    canvas.blit(title, (margin, margin))

    for index, (filename, part) in enumerate(parts):
        col = index % cols
        row = index // cols
        cx = margin + col * (cell_w + gap)
        cy = margin + header_h + row * (cell_h + gap)
        pygame.draw.rect(canvas, (30, 33, 42, 255), (cx, cy, cell_w, cell_h), border_radius=6)
        pygame.draw.rect(canvas, (52, 58, 72, 255), (cx, cy, cell_w, cell_h), width=1, border_radius=6)

        label = font_label.render(f"{filename} ({part.ancho_px}x{part.alto_px})", True, (195, 200, 212))
        canvas.blit(label, (cx + 8, cy + 8))

        img = pygame.image.load(pack_dir / "partes" / filename).convert_alpha()
        area_pad = 16
        avail_w = cell_w - area_pad * 2
        avail_h = cell_h - area_pad * 2 - 22
        scale = min(avail_w / max(1, img.get_width()), avail_h / max(1, img.get_height()), 1.0)
        draw_w = max(1, round(img.get_width() * scale))
        draw_h = max(1, round(img.get_height() * scale))
        scaled = pygame.transform.smoothscale(img, (draw_w, draw_h))
        ox = cx + (cell_w - draw_w) // 2
        oy = cy + 26 + (avail_h - draw_h) // 2
        canvas.blit(scaled, (ox, oy))

        px = ox + round(part.pivote_norm[0] * draw_w)
        py = oy + round(part.pivote_norm[1] * draw_h)
        pygame.draw.line(canvas, (255, 80, 70, 255), (px - 7, py), (px + 7, py), 2)
        pygame.draw.line(canvas, (255, 80, 70, 255), (px, py - 7), (px, py + 7), 2)
        pygame.draw.circle(canvas, (255, 220, 70, 255), (px, py), 2)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(canvas, output_path)
    return output_path


def render_assembled_sheets(
        pack : RigPack,
        pack_dir : Path,
        assembled_path : Path,
        preview_path : Path,
        *,
        pose_name : str | None = None,
        target_height : float = 520.0
    ) -> tuple[Path, Path]:
    rig = RigPackAdapter.to_rig_spec(pack, "partes")
    skeleton = Skeleton.load(rig, AssetManager(pack_dir), target_height)
    pose = _select_pose(pack, pose_name)
    placements = skeleton.solve(pose)
    min_x, min_y, max_x, max_y = _placement_bounds(placements)

    pad = 40
    top_extra = 44
    width = max(128, math.ceil(max_x - min_x) + pad * 2)
    height = max(128, math.ceil(max_y - min_y) + pad * 2)

    assembled = Surface((width, height), pygame.SRCALPHA, 32)
    assembled_renderer = OffscreenSurfaceRenderer(assembled)
    assembled_renderer.begin_frame((0, 0, 0, 0))
    ground = Vector2(-min_x + pad, -min_y + pad)
    skeleton.draw(assembled_renderer, ground, pose)
    assembled_renderer.end_frame()

    assembled_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(assembled, assembled_path)

    preview = Surface((width, height + top_extra), pygame.SRCALPHA, 32)
    preview_renderer = OffscreenSurfaceRenderer(preview)
    preview_renderer.begin_frame((20, 22, 28, 255))
    preview_ground = Vector2(ground.x, ground.y + top_extra)
    skeleton.draw(preview_renderer, preview_ground, pose)
    preview_renderer.end_frame()

    font = pygame.font.Font(None, 22)
    header = font.render(f"DISTORTIUM — {pack.personaje}", True, (220, 224, 232))
    preview.blit(header, (16, 12))

    by_name = {p.bone.spec.name: p for p in placements}
    for placement in placements:
        if placement.bone.parent is not None:
            parent = by_name[placement.bone.parent.spec.name]
            start = preview_ground + parent.pivot
            end = preview_ground + placement.pivot
            pygame.draw.line(preview, (235, 85, 65, 255), start, end, 3)
    for placement in placements:
        pos = preview_ground + placement.pivot
        pygame.draw.circle(preview, (235, 85, 65, 255), pos, 6)
        pygame.draw.circle(preview, (255, 225, 80, 255), pos, 4)

    preview_path.parent.mkdir(parents=True, exist_ok=True)
    pygame.image.save(preview, preview_path)
    return assembled_path, preview_path


def generate_reference_sheets(
        pack_dir : Path,
        name : str | None = None,
        *,
        rig_path : Path | None = None,
        pose_name : str | None = None,
        target_height : float = 520.0
    ) -> list[Path]:
    created_display = _ensure_display()
    try:
        resolved_rig, resolved_name = _resolve_rig_file(pack_dir, name, rig_path)
        pack = RigPack.load(resolved_rig)
        ref_dir = pack_dir / "referencia"
        catalog = render_catalog_sheet(pack, pack_dir, ref_dir / "hoja_catalogo_piezas.png")
        assembled, preview = render_assembled_sheets(
            pack,
            pack_dir,
            ref_dir / f"{resolved_name}_ensamblado.png",
            ref_dir / f"{resolved_name}_esqueleto_preview.png",
            pose_name=pose_name,
            target_height=target_height,
        )
        return [catalog, assembled, preview]
    finally:
        if created_display:
            pygame.quit()
