from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, ClassVar, override

import pygame
from pygame import Rect, Surface, Vector2
from pygame.event import Event

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_bank import SoundBank, SoundCue
from distortium.levels.professor_rig import ProfessorRig
from distortium.render.blend_mode import BlendMode
from distortium.render.renderer import Color, Renderer
from distortium.scenes.story_cinematic import StoryCinematic
from distortium.scenes.scene import Scene
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.particle_tuning import AmbientSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


@dataclass(frozen=True)
class VignetteProfessor:
    pose: str
    position: tuple[float, float]
    height: float
    flip: bool = False


@dataclass(frozen=True)
class VignetteFrame:
    kind: str
    title: str
    line: str
    image: str | None = None
    professor: VignetteProfessor | None = None


class VignetteScene(Scene):
    '''Viñetas en silueta con una línea de texto por cuadro, avanzar y opción de saltar.'''

    INTRO_VIGNETTES: tuple[VignetteFrame, ...] = (
        VignetteFrame(
            "office_night", "La oficina, de noche", "23:40. Otra vez el último en irse.",
            image="vignettes/intro_01_oficina.png",
        ),
        VignetteFrame(
            "monitor", "La pantalla", "Ganó el proyecto de siempre, con los contactos de siempre.",
            image="vignettes/intro_02_pantalla.png",
        ),
        VignetteFrame(
            "door", "La puerta", "Necesito caminar.",
            image="vignettes/intro_03_puerta.png",
            professor=VignetteProfessor("idle", (0.36, 0.9), 150.0),
        ),
        VignetteFrame(
            "hallway", "El pasillo", "Los mismos rumores. Las mismas cifras. Cada uno encerrado en lo suyo.",
            image="vignettes/intro_04_pasillo.png",
            professor=VignetteProfessor("correr_a", (0.5, 0.9), 150.0),
        ),
        VignetteFrame(
            "mist", "La niebla", "¿Para qué sigo haciendo esto?",
            image="vignettes/intro_05_niebla.png",
            professor=VignetteProfessor("idle", (0.5, 0.9), 150.0),
        ),
        VignetteFrame(
            "other_side", "El otro lado", "Un diapasón. La, 440 hercios.",
            image="vignettes/intro_06_otro_lado.png",
            professor=VignetteProfessor("idle", (0.4, 0.9), 150.0),
        ),
    )
    ENDING_VIGNETTES: tuple[VignetteFrame, ...] = (
        VignetteFrame("office_wake", "La oficina", "23:41.", image="vignettes/final_01_oficina.png"),
        VignetteFrame("desk_fork", "El escritorio", "", image="vignettes/final_02_escritorio.png"),
    )

    BG_DARK: Color = (8, 8, 12)
    SILHOUETTE: Color = (0, 0, 0)
    WALL: Color = (38, 34, 44)
    MID: Color = (68, 62, 74)
    LIGHT_WARM: Color = (242, 222, 168)
    LIGHT_COLD: Color = (182, 206, 224)
    MIST: Color = (232, 226, 214)
    BONE: Color = (232, 226, 214)
    MUTED: Color = (146, 140, 154)
    ACCENT: Color = (200, 55, 45)
    FADE_IN_TIME: float = 0.35

    flow: GameFlow
    frames: tuple[VignetteFrame, ...]
    on_complete: Callable[[], None]
    index: int
    skip_rect: Rect
    _elapsed: float
    _completed: bool
    _images: dict[str, Surface | None]
    _skeleton: Skeleton | None
    _poses: PoseLibrary | None
    _vfx: VfxLibrary | None
    _particles: AmbientParticleLayer | None
    _cinematic: StoryCinematic
    CUT_FADE_TIME: float = 0.20
    PARTICLES: ClassVar[dict[str, AmbientSpec]] = {
        "mist": ParticleTuning.VIGNETTE_MIST,
        "other_side": ParticleTuning.VIGNETTE_FORK,
        "desk_fork": ParticleTuning.VIGNETTE_FORK,
    }

    def __init__(
            self,
            flow: GameFlow,
            frames: tuple[VignetteFrame, ...],
            on_complete: Callable[[], None],
        ) -> None:
        super().__init__()
        if not frames:
            raise ValueError("[VignetteScene]: hace falta al menos una viñeta")
        self.flow = flow
        self.frames = frames
        self.on_complete = on_complete
        self.index = 0
        self._elapsed = 0.0
        self._completed = False
        self._images = {}
        self._skeleton = None
        self._poses = None
        self._vfx = None
        self._particles = None
        self._cinematic = StoryCinematic(flow.assets)
        self.skip_rect = self._build_skip_rect()

    @classmethod
    def intro(cls, flow: GameFlow) -> VignetteScene:
        return cls(flow, cls.INTRO_VIGNETTES, flow.start_from_intro)

    @classmethod
    def ending(cls, flow: GameFlow) -> VignetteScene:
        return cls(flow, cls.ENDING_VIGNETTES, flow.return_to_title)

    @override
    def handle_event(self, event: Event) -> None:
        if not self.input_enabled or self._completed:
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.skip()
            elif event.key in (
                pygame.K_RETURN,
                pygame.K_SPACE,
                pygame.K_RIGHT,
                pygame.K_d,
                pygame.K_z,
                pygame.K_x,
            ):
                self.advance()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.skip_rect.collidepoint(event.pos):
                self.skip()
            else:
                self.advance()

    @override
    def update(self, dt: float) -> None:
        self._elapsed += dt
        self._cinematic.update(self.frames[self.index].kind, dt)
        if self._particles is not None:
            self._particles.update(dt)

    def advance(self) -> None:
        if self._completed:
            return
        SoundBank.shared().play(SoundCue.UI_MOVE)
        if self.index + 1 < len(self.frames):
            self.index += 1
            self._elapsed = 0.0
            self._particles = None
            return
        self._finish()

    def skip(self) -> None:
        if self._completed:
            return
        SoundBank.shared().play(SoundCue.UI_ACCEPT)
        self._finish()

    @override
    def draw(self, renderer: Renderer) -> None:
        renderer.reset_view()
        size = renderer.size
        width, height = int(size.x), int(size.y)
        renderer.fill_rect(Rect(0, 0, width, height), self.BG_DARK)

        frame_rect = Rect(80, 56, max(200, width - 160), max(180, height - 210))
        renderer.fill_rect(frame_rect, (16, 15, 22))
        frame = self.frames[self.index]
        image = self._frame_image(frame, frame_rect)
        if image is not None:
            renderer.draw(image, Vector2(frame_rect.topleft))
            if frame.professor is not None:
                self._draw_professor(renderer, frame_rect, frame.professor)
        elif frame.image is not None and self._cinematic.draw(renderer, frame_rect, frame.kind, self._elapsed):
            pass
        else:
            self._draw_silhouette_scene(renderer, frame_rect, frame.kind)
            if frame.professor is not None:
                self._draw_professor(renderer, frame_rect, frame.professor)
        self._draw_particles(renderer, frame_rect, frame.kind)

        if self._elapsed < self.CUT_FADE_TIME:
            cut_alpha = max(0, min(255, round(190 * (1.0 - self._elapsed / self.CUT_FADE_TIME))))
            renderer.fill_rect(frame_rect, (0, 0, 0, cut_alpha))

        self._draw_frame_matte(renderer, frame_rect, width, height)

        fade = min(1.0, self._elapsed / self.FADE_IN_TIME)
        text_alpha = max(0, min(255, round(255 * fade)))
        if frame.line:
            renderer.draw_text(
                frame.line,
                Vector2(width / 2, height - 118),
                size=24,
                color=self.BONE,
                align="center",
                alpha=text_alpha,
            )

        counter = f"{self.index + 1} / {len(self.frames)}"
        renderer.draw_text(counter, Vector2(86, height - 48), size=16, color=self.MUTED, align="left")
        renderer.draw_text(
            "Espacio / Clic: continuar",
            Vector2(width / 2, height - 48),
            size=16,
            color=self.MUTED,
            align="center",
        )
        self.skip_rect = self._build_skip_rect()
        renderer.fill_rect(self.skip_rect, (28, 24, 34, 210))
        renderer.draw_text(
            "Saltar (Esc)",
            Vector2(self.skip_rect.centerx, self.skip_rect.y + 8),
            size=16,
            color=self.BONE,
            align="center",
        )

    def _frame_image(self, frame: VignetteFrame, box: Rect) -> Surface | None:
        if frame.image is None:
            return None
        if frame.image not in self._images:
            self._images[frame.image] = self._load_image(frame.image, box)
        return self._images[frame.image]

    def _load_image(self, name: str, box: Rect) -> Surface | None:
        assets = self.flow.assets
        if not (assets.root / name).is_file():
            return None
        try:
            image = assets.load_image(name)
        except pygame.error:
            return None
        if image.get_size() != box.size:
            image = pygame.transform.smoothscale(image, box.size)
        return image

    def _draw_professor(self, renderer: Renderer, box: Rect, professor: VignetteProfessor) -> None:
        if not (self.flow.assets.root / ProfessorRig.ASSET_PREFIX).is_dir():
            return
        if self._skeleton is None or self._poses is None:
            self._skeleton = Skeleton.load(self._silhouette_rig(), self.flow.assets, professor.height)
            self._poses = PoseLibrary(ProfessorRig.pack())
        ground = Vector2(
            box.x + professor.position[0] * box.width,
            box.y + professor.position[1] * box.height,
        )
        self._skeleton.draw(renderer, ground, self._poses.pose(professor.pose), flip_x=professor.flip)

    def _draw_particles(self, renderer: Renderer, box: Rect, kind: str) -> None:
        spec = self.PARTICLES.get(kind)
        if spec is None:
            return
        if self._particles is None:
            if self._vfx is None:
                self._vfx = VfxLibrary(self.flow.assets)
            bounds = box if kind == "mist" else Rect(box.centerx - 90, box.bottom - 190, 260, 170)
            self._particles = AmbientParticleLayer(self._vfx, spec, bounds=bounds)
        self._particles.draw(renderer, Vector2())

    @staticmethod
    def _silhouette_rig() -> RigSpec:
        rig = ProfessorRig.spec()
        bones = tuple(
            replace(bone, tint=VignetteScene.SILHOUETTE) if bone.blend is BlendMode.NORMAL else bone
            for bone in rig.bones
        )
        return RigSpec(rig.name, bones)

    def _finish(self) -> None:
        self._completed = True
        self.on_complete()

    def _build_skip_rect(self) -> Rect:
        width = int(self.flow.viewport.x)
        height = int(self.flow.viewport.y)
        return Rect(width - 200, height - 56, 120, 34)

    def _draw_frame_matte(self, renderer: Renderer, box: Rect, width: int, height: int) -> None:
        renderer.fill_rect(Rect(0, 0, width, box.y), self.BG_DARK)
        renderer.fill_rect(Rect(0, box.bottom, width, max(0, height - box.bottom)), self.BG_DARK)
        renderer.fill_rect(Rect(0, box.y, box.x, box.height), self.BG_DARK)
        renderer.fill_rect(Rect(box.right, box.y, max(0, width - box.right), box.height), self.BG_DARK)
        border = (36, 32, 44)
        renderer.fill_rect(Rect(box.x, box.y, box.width, 1), border)
        renderer.fill_rect(Rect(box.x, box.bottom - 1, box.width, 1), border)
        renderer.fill_rect(Rect(box.x, box.y, 1, box.height), border)
        renderer.fill_rect(Rect(box.right - 1, box.y, 1, box.height), border)

    def _draw_silhouette_scene(self, renderer: Renderer, box: Rect, kind: str) -> None:
        floor_y = box.bottom - 52
        renderer.fill_rect(Rect(box.x, floor_y, box.width, box.bottom - floor_y), self.SILHOUETTE)
        if kind in ("office_night", "office_wake"):
            self._draw_office(renderer, box, floor_y, awake=kind == "office_wake")
        elif kind == "monitor":
            self._draw_monitor(renderer, box)
        elif kind == "door":
            self._draw_door(renderer, box, floor_y)
        elif kind == "hallway":
            self._draw_hallway(renderer, box, floor_y)
        elif kind == "mist":
            self._draw_mist_scene(renderer, box, floor_y)
        elif kind == "other_side":
            self._draw_other_side(renderer, box, floor_y)
        elif kind == "desk_fork":
            self._draw_desk_fork(renderer, box, floor_y)

    def _draw_office(self, renderer: Renderer, box: Rect, floor_y: int, *, awake: bool) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (18, 17, 24))
        clock_x, clock_y = box.right - 130, box.y + 48
        renderer.fill_rect(Rect(clock_x, clock_y, 52, 52), (48, 44, 54))
        renderer.fill_rect(Rect(clock_x + 4, clock_y + 4, 44, 44), (210, 204, 194))
        renderer.fill_rect(Rect(clock_x + 25, clock_y + 12, 2, 16), self.SILHOUETTE)
        renderer.fill_rect(Rect(clock_x + 25, clock_y + 26, 14, 2), self.SILHOUETTE)
        desk = Rect(box.centerx - 170, floor_y - 68, 340, 68)
        renderer.fill_rect(Rect(desk.x + 20, desk.y - 86, 14, 86), self.SILHOUETTE)
        renderer.fill_rect(Rect(desk.x + 16, desk.y - 96, 48, 16), self.SILHOUETTE)
        renderer.fill_rect(Rect(desk.x + 10, desk.y - 80, 96, 80), (*self.LIGHT_WARM, 42))
        renderer.fill_rect(Rect(desk.right - 110, desk.y - 64, 88, 56), (40, 46, 56))
        renderer.fill_rect(Rect(desk.right - 104, desk.y - 58, 76, 44), (*self.LIGHT_COLD, 145))
        renderer.fill_rect(desk, self.SILHOUETTE)
        prof_x = box.centerx - 18
        if awake:
            renderer.fill_rect(Rect(prof_x, desk.y - 84, 34, 84), self.SILHOUETTE)
            renderer.fill_rect(Rect(prof_x + 14, desk.y - 60, 6, 32), self.BONE)
            renderer.fill_rect(Rect(desk.x + 120, desk.y - 10, 44, 4), self.MIST)
        else:
            renderer.fill_rect(Rect(prof_x, desk.y - 72, 34, 72), self.SILHOUETTE)
            renderer.fill_rect(Rect(prof_x + 14, desk.y - 54, 6, 28), self.BONE)

    def _draw_monitor(self, renderer: Renderer, box: Rect) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, box.height), (12, 14, 22))
        glow = Rect(box.centerx - 180, box.y + 50, 360, 220)
        renderer.fill_rect(glow, (*self.LIGHT_COLD, 48))
        renderer.fill_rect(Rect(box.centerx - 140, box.y + 82, 280, 160), (24, 34, 48))
        renderer.fill_rect(Rect(box.centerx - 120, box.y + 110, 180, 10), (*self.LIGHT_COLD, 175))
        renderer.fill_rect(Rect(box.centerx - 120, box.y + 134, 220, 10), (*self.ACCENT, 190))
        renderer.fill_rect(Rect(box.centerx - 45, box.bottom - 190, 90, 140), self.SILHOUETTE)
        renderer.fill_rect(Rect(box.centerx - 12, box.bottom - 178, 24, 8), self.LIGHT_COLD)

    def _draw_door(self, renderer: Renderer, box: Rect, floor_y: int) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (14, 14, 20))
        door = Rect(box.centerx + 40, floor_y - 240, 110, 240)
        renderer.fill_rect(door, (*self.LIGHT_COLD, 85))
        renderer.fill_rect(Rect(door.x + 8, door.y + 8, door.width - 16, door.height - 8), (22, 24, 32))

    def _draw_hallway(self, renderer: Renderer, box: Rect, floor_y: int) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), self.WALL)
        for idx in range(5):
            x = box.x + 60 + idx * max(120, (box.width - 120) // 5)
            renderer.fill_rect(Rect(x, floor_y - 180, 74, 180), self.SILHOUETTE)
            flicker = 190 if idx != 2 else 70 + int(60 * abs(math.sin(self._elapsed * 14)))
            renderer.fill_rect(Rect(x + 8, box.y + 36, 58, 8), (*self.LIGHT_COLD, flicker))
            renderer.fill_rect(Rect(x - 10, box.y + 44, 94, 90), (*self.LIGHT_COLD, 22))

    def _draw_mist_scene(self, renderer: Renderer, box: Rect, floor_y: int) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), self.MID)
        mist_rise = int(min(180, 60 + self._elapsed * 45))
        renderer.fill_rect(Rect(box.x, floor_y - mist_rise, box.width, mist_rise + 52), (*self.MIST, 195))

    def _draw_other_side(self, renderer: Renderer, box: Rect, floor_y: int) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (58, 54, 64))
        for idx in range(8):
            w = max(18, 64 - idx * 6)
            h = max(70, 210 - idx * 18)
            x = box.x + 50 + idx * 96
            renderer.fill_rect(Rect(x, floor_y - h, w, h), (26 + idx * 10, 22 + idx * 10, 30 + idx * 10))
        renderer.fill_rect(Rect(box.x, floor_y - 60, box.width, 60), (*self.MIST, 95))
        renderer.fill_rect(Rect(box.centerx + 10, floor_y - 12, 86, 5), self.MIST)
        renderer.fill_rect(Rect(box.centerx + 96, floor_y - 16, 24, 3), self.LIGHT_WARM)
        renderer.fill_rect(Rect(box.centerx + 96, floor_y - 8, 24, 3), self.LIGHT_WARM)

    def _draw_desk_fork(self, renderer: Renderer, box: Rect, floor_y: int) -> None:
        renderer.fill_rect(Rect(box.x, box.y, box.width, floor_y - box.y), (18, 18, 24))
        desk_top = box.centery + 30
        renderer.fill_rect(Rect(box.x + 60, desk_top, box.width - 120, box.bottom - desk_top), self.SILHOUETTE)
        renderer.fill_rect(Rect(box.x + 120, desk_top - 48, 220, 42), (34, 36, 44))
        fork_x = box.centerx + 30
        fork_y = desk_top - 12
        renderer.fill_rect(Rect(fork_x, fork_y, 76, 5), self.MIST)
        renderer.fill_rect(Rect(fork_x + 76, fork_y - 6, 36, 4), self.LIGHT_WARM)
        renderer.fill_rect(Rect(fork_x + 76, fork_y + 4, 36, 4), self.LIGHT_WARM)
        renderer.fill_rect(Rect(fork_x + 64, fork_y - 14, 56, 30), (*self.LIGHT_WARM, 42))
