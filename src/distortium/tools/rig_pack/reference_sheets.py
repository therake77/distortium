from __future__ import annotations

import math
from pathlib import Path
from typing import override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.pose import Pose
from distortium.animation.rig_pack import RigPack
from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.animation.skeleton import PiecePlacement, Skeleton
from distortium.render.blend_mode import BlendMode
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.pygame_renderer import PygameRenderer, TransformCache
from distortium.render.renderer import Color, Renderer
from distortium.render.texture import Texture
from distortium.shared.asset_manager import AssetManager


class SurfaceRenderer(Renderer):
    '''``Renderer`` que dibuja sobre una ``Surface`` cualquiera, sin ventana (para herramientas).

    Dibuja como ``PygameRenderer`` (misma caché de transformaciones y mismos modos de mezcla), pero
    sin vista: ``view`` se ignora.
    '''

    surface : Surface

    def __init__(self, surface : Surface) -> None:
        self.surface = surface

    @property
    @override
    def size(self) -> Vector2:
        return Vector2(self.surface.get_size())

    @override
    def _apply_view(self, matrix : Matrix3) -> None:
        pass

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
        rgb, alpha = Renderer._resolve_tint(tint, alpha)
        if alpha <= 0:
            return
        texture = Texture.of(image)
        source = texture.surface
        x, y = position.x, position.y
        if flip_x or flip_y or angle != 0 or scale != 1 or blend is not BlendMode.NORMAL or rgb is not None:
            cache : TransformCache = texture.handle(PygameRenderer.BACKEND, TransformCache)
            prepared = cache.get(flip_x, flip_y, angle, scale, blend, alpha, rgb)
            x += (source.get_width() - prepared.get_width()) / 2
            y += (source.get_height() - prepared.get_height()) / 2
            source = prepared
        dest = (math.floor(x + 0.5), math.floor(y + 0.5))
        flags = PygameRenderer.BLEND_FLAGS[blend]
        if alpha >= 255 or blend is not BlendMode.NORMAL:
            self.surface.blit(source, dest, special_flags=flags)
            return
        previous = source.get_alpha()
        source.set_alpha(alpha)
        self.surface.blit(source, dest, special_flags=flags)
        source.set_alpha(previous)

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
        pass

    @override
    def screenshot(self) -> Surface:
        return self.surface.copy()


class ReferenceSheets:
    '''Genera las tres hojas de ``referencia/`` de un pack a partir de sus piezas (no crea arte nuevo:
    son láminas de revisión para quien anima, hechas con los PNG que ya existen):

    - ``hoja_catalogo_piezas.png``: cada pieza en su celda con su pivote marcado;
    - ``<nombre>_ensamblado.png``: el esqueleto armado en una pose, sobre transparencia;
    - ``<nombre>_esqueleto_preview.png``: lo mismo sobre fondo oscuro con huesos y pivotes.

    El esqueleto se arma con ``RigPackAdapter`` igual que en el juego: si la hoja se ve bien, el jefe
    también.
    '''

    CATALOG : str = "hoja_catalogo_piezas.png"
    ASSEMBLED : str = "{name}_ensamblado.png"
    PREVIEW : str = "{name}_esqueleto_preview.png"
    HEIGHT : float = 520.0          # alto del esqueleto armado en las hojas
    CELL : tuple[int, int] = (260, 260)
    COLUMNS : int = 5
    GAP : int = 16
    MARGIN : int = 24
    HEADER : int = 56
    PAD : int = 40                  # margen alrededor del esqueleto armado
    PREVIEW_HEADER : int = 44
    SHEET_BG : Color = (22, 24, 30, 255)
    PREVIEW_BG : Color = (20, 22, 28, 255)
    CELL_BG : Color = (30, 33, 42, 255)
    CELL_BORDER : Color = (52, 58, 72, 255)
    TEXT : Color = (220, 224, 232)
    LABEL : Color = (195, 200, 212)
    BONE_LINE : Color = (235, 85, 65, 255)
    PIVOT : Color = (255, 225, 80, 255)

    folder : Path
    name : str
    pack : RigPack

    def __init__(self, folder : Path, name : str | None = None) -> None:
        self.folder = folder
        found = [folder / f"rig_{name}.json"] if name is not None else sorted(folder.glob(RigPackAdapter.PACK_GLOB))
        if not found or not found[0].is_file():
            raise FileNotFoundError(f"[ReferenceSheets]: no hay rig_*.json en {folder}")
        self.name = name if name is not None else found[0].stem.removeprefix("rig_")
        self.pack = RigPack.load(found[0])

    def generate(self, pose_name : str | None = None) -> list[Path]:
        '''Escribe las tres hojas en ``referencia/`` y devuelve sus rutas.'''
        opened = ReferenceSheets._ensure_display()
        try:
            directory = self.folder / "referencia"
            directory.mkdir(parents=True, exist_ok=True)
            catalog = self._save(self._catalog(), directory / self.CATALOG)
            assembled, preview = self._assembled(self._pose(pose_name))
            return [catalog,
                    self._save(assembled, directory / self.ASSEMBLED.format(name=self.name)),
                    self._save(preview, directory / self.PREVIEW.format(name=self.name))]
        finally:
            if opened:
                pygame.quit()

    # ------------------------------------------------------------------ hojas

    def _catalog(self) -> Surface:
        parts = list(self.pack.parts.items())
        columns = min(self.COLUMNS, max(1, len(parts)))
        rows = max(1, math.ceil(len(parts) / columns))
        cell_w, cell_h = self.CELL
        width = self.MARGIN * 2 + columns * cell_w + (columns - 1) * self.GAP
        height = self.MARGIN * 2 + self.HEADER + rows * cell_h + (rows - 1) * self.GAP
        sheet = Surface((width, height), pygame.SRCALPHA)
        sheet.fill(self.SHEET_BG)
        title = pygame.font.Font(None, 26).render(f"DISTORTIUM — {self.pack.character} ({len(parts)} partes)", True, self.TEXT)
        sheet.blit(title, (self.MARGIN, self.MARGIN))
        label_font = pygame.font.Font(None, 18)
        for index, (filename, part) in enumerate(parts):
            cell = Rect(self.MARGIN + (index % columns) * (cell_w + self.GAP),
                        self.MARGIN + self.HEADER + (index // columns) * (cell_h + self.GAP), cell_w, cell_h)
            pygame.draw.rect(sheet, self.CELL_BG, cell, border_radius=6)
            pygame.draw.rect(sheet, self.CELL_BORDER, cell, width=1, border_radius=6)
            sheet.blit(label_font.render(f"{filename} ({part.width}x{part.height})", True, self.LABEL), (cell.x + 8, cell.y + 8))
            image = pygame.image.load(self.folder / "partes" / filename).convert_alpha()
            room = Vector2(cell_w - 32, cell_h - 54)
            scale = min(room.x / max(1, image.get_width()), room.y / max(1, image.get_height()), 1.0)
            size = (max(1, round(image.get_width() * scale)), max(1, round(image.get_height() * scale)))
            corner = (cell.x + (cell_w - size[0]) // 2, cell.y + 26 + (round(room.y) - size[1]) // 2)
            sheet.blit(pygame.transform.smoothscale(image, size), corner)
            pivot = (corner[0] + round(part.pivot_norm[0] * size[0]), corner[1] + round(part.pivot_norm[1] * size[1]))
            self._cross(sheet, pivot)
        return sheet

    def _assembled(self, pose : Pose) -> tuple[Surface, Surface]:
        skeleton = Skeleton.load(RigPackAdapter(self.pack).spec(), AssetManager(self.folder), self.HEIGHT)
        placements = skeleton.solve(pose)
        left, top, right, bottom = ReferenceSheets._bounds(placements)
        size = (max(128, math.ceil(right - left) + self.PAD * 2), max(128, math.ceil(bottom - top) + self.PAD * 2))
        ground = Vector2(-left + self.PAD, -top + self.PAD)

        assembled = Surface(size, pygame.SRCALPHA)
        canvas = SurfaceRenderer(assembled)
        canvas.begin_frame((0, 0, 0, 0))
        skeleton.draw(canvas, ground, pose)

        preview = Surface((size[0], size[1] + self.PREVIEW_HEADER), pygame.SRCALPHA)
        canvas = SurfaceRenderer(preview)
        canvas.begin_frame(self.PREVIEW_BG)
        origin = ground + Vector2(0, self.PREVIEW_HEADER)
        skeleton.draw(canvas, origin, pose)
        preview.blit(pygame.font.Font(None, 22).render(f"DISTORTIUM — {self.pack.character}", True, self.TEXT), (16, 12))
        by_name = {placement.bone.spec.name: placement for placement in placements}
        for placement in placements:
            if placement.bone.parent is not None:
                parent = by_name[placement.bone.parent.spec.name]
                pygame.draw.line(preview, self.BONE_LINE, origin + parent.pivot, origin + placement.pivot, 3)
        for placement in placements:
            pygame.draw.circle(preview, self.BONE_LINE, origin + placement.pivot, 6)
            pygame.draw.circle(preview, self.PIVOT, origin + placement.pivot, 4)
        return assembled, preview

    # ------------------------------------------------------------------ ayudas

    def _pose(self, name : str | None) -> Pose:
        '''La pose pedida; si no se pide, ``idle`` o la primera del pack (o el reposo si no hay).'''
        poses = RigPackAdapter(self.pack).poses()
        if not poses.poses:
            return Pose()
        chosen = name if name is not None else ("idle" if "idle" in poses.poses else poses.names[0])
        return poses.pose(chosen)

    def _cross(self, sheet : Surface, point : tuple[int, int]) -> None:
        x, y = point
        pygame.draw.line(sheet, self.BONE_LINE, (x - 7, y), (x + 7, y), 2)
        pygame.draw.line(sheet, self.BONE_LINE, (x, y - 7), (x, y + 7), 2)
        pygame.draw.circle(sheet, self.PIVOT, point, 2)

    @staticmethod
    def _bounds(placements : list[PiecePlacement]) -> tuple[float, float, float, float]:
        '''Caja (izquierda, arriba, derecha, abajo) de todas las piezas giradas, en el espacio del modelo.'''
        xs : list[float] = []
        ys : list[float] = []
        for placement in placements:
            half = placement.bone.size / 2
            for corner in (Vector2(-half.x, -half.y), Vector2(half.x, -half.y), Vector2(-half.x, half.y), half):
                point = placement.center + Skeleton._rotate(corner, placement.angle)
                xs.append(point.x)
                ys.append(point.y)
            xs.append(placement.pivot.x)
            ys.append(placement.pivot.y)
        return min(xs), min(ys), max(xs), max(ys)

    @staticmethod
    def _save(sheet : Surface, path : Path) -> Path:
        pygame.image.save(sheet, path)
        return path

    @staticmethod
    def _ensure_display() -> bool:
        '''Abre pygame y una ventana oculta si hace falta (``convert_alpha`` la necesita). Devuelve si
        la abrió (entonces la cierra quien llamó).'''
        opened = False
        if not pygame.get_init():
            pygame.init()
            opened = True
        if pygame.display.get_surface() is None:
            pygame.display.set_mode((1, 1), pygame.HIDDEN)
            opened = True
        return opened
