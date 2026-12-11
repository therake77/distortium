from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.animation.rig import RigSpec
from distortium.animation.skeleton import Skeleton
from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.movement_state import MovementState
from distortium.input.action import Action
from distortium.render.renderer import Renderer
from distortium.scenes.cinematics.cinematic_shot import CinematicShot, FrameMatte
from distortium.scenes.cinematics.cinematic_stage import CinematicStage
from distortium.scenes.cinematics.professor_silhouette import ProfessorSilhouette
from distortium.scenes.cinematics.story_shots import StoryShots
from distortium.scenes.scene import Scene
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.key_hint import HintRow, KeyHint
from distortium.ui.ui_skin import UiSkin
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.particle_tuning import AmbientSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


# ---------------------------------------------------------------------- lo que se anima sobre una viñeta

class VignetteOverlay(ABC):
    '''Algo que se anima encima de la imagen fija de una viñeta (patrón Strategy): cada viñeta puede
    tener uno. ``frame`` es el rectángulo de la viñeta en pantalla y ``time`` los segundos que lleva a la
    vista. Las imágenes son PNG de ``assets/vignettes/`` (horneados del dibujo de feat/combate-rapido).'''

    @abstractmethod
    def draw(self, renderer : Renderer, assets : AssetManager, frame : Rect, time : float) -> None:
        pass


@dataclass(frozen=True)
class FlickerOverlay(VignetteOverlay):
    '''Una imagen que parpadea (el tubo fluorescente del pasillo): opacidad ``peak * |sin(frequency * t)|``.'''

    image : str
    offset : tuple[int, int]        # dónde va, relativo a la esquina de la viñeta
    peak : int                      # opacidad máxima (0-255)
    frequency : float               # rad/s

    @override
    def draw(self, renderer : Renderer, assets : AssetManager, frame : Rect, time : float) -> None:
        alpha = round(self.peak * abs(math.sin(self.frequency * time)))
        if alpha > 0:
            renderer.draw(assets.load_image(self.image), Vector2(frame.left + self.offset[0], frame.top + self.offset[1]), alpha=alpha)


@dataclass(frozen=True)
class RisingMistOverlay(VignetteOverlay):
    '''Una banda de niebla que sube desde el piso: lleva ``rise = min(top, start + speed * t)`` px subida y
    se ve solo su parte de arriba (``rise + tail`` px), con el borde de abajo fijo en ``floor`` px del borde
    superior de la viñeta más ``tail``.'''

    image : str
    floor : int                     # y (relativa a la viñeta) del piso del que sube
    start : float                   # px subidos al aparecer
    speed : float                   # px/s
    top : float                     # px que sube como máximo
    tail : int                      # px que se ven por debajo del piso

    @override
    def draw(self, renderer : Renderer, assets : AssetManager, frame : Rect, time : float) -> None:
        image = assets.load_image(self.image)
        rise = int(min(self.top, self.start + self.speed * time))
        height = min(image.get_height(), rise + self.tail)
        if height <= 0:
            return
        renderer.draw(image.subsurface(Rect(0, 0, image.get_width(), height)), Vector2(frame.left, frame.top + self.floor - rise))


# ---------------------------------------------------------------------- datos de las viñetas

@dataclass(frozen=True)
class VignetteProfessor:
    '''El profesor en silueta dentro de una viñeta: un instante (``time`` s) del clip ``clip`` de
    ``ProfessorClips``, con los pies en ``position`` (fracción de la viñeta) y ``height`` px de alto.'''

    clip : str
    position : tuple[float, float]
    height : float
    time : float = 0.0
    flip : bool = False


@dataclass(frozen=True)
class VignetteFrame:
    '''Una viñeta: la imagen fija (``assets/``), la línea de texto y lo que se anima encima.

    ``particles``: partículas que flotan sobre la viñeta (``ParticleTuning.VIGNETTE_*``); ``particle_area``
    las limita a un rectángulo relativo a la viñeta (``None``: la viñeta entera).

    ``shot``: el plano 2.5D con el arte nuevo (``CinematicShot``). Mientras estén sus archivos reemplaza a
    ``image``, ``professor`` y ``overlay``; si falta alguno, la viñeta se ve como siempre, con la imagen
    fija. Las partículas se dibujan en los dos casos.
    '''

    image : str
    line : str
    professor : VignetteProfessor | None = None
    overlay : VignetteOverlay | None = None
    particles : AmbientSpec | None = None
    particle_area : tuple[int, int, int, int] | None = None
    shot : CinematicShot | None = None


# ---------------------------------------------------------------------- escena

class VignetteScene(Scene):
    '''Viñetas: cuadros fijos con una línea de texto cada uno, que se pasan con un toque y se pueden saltar.

    Las imágenes son PNG (``assets/vignettes/``); encima se anima lo que cada viñeta tenga
    (``VignetteOverlay``, partículas) y el profesor en silueta, dibujado con su propio esqueleto
    (``ProfessorRig``) teñido de negro y en una pose de ``ProfessorClips``. En la intro todavía no tiene el
    diapasón: esos huesos no se dibujan.

    Entrada: confirmar, atacar o derecha (o un clic) pasa a la siguiente; Esc (``Action.BACK``) o el botón
    "Saltar" terminan. Al terminar llama ``on_complete`` (que decide la escena siguiente) y traba la
    entrada, para que el toque no se cuele en el juego. Mientras está a la vista la música baja
    (``GameFlow.music``).

    Con el arte nuevo (``assets/vignettes/story/``) cada viñeta se dibuja con su plano 2.5D
    (``CinematicShot``, ver ``scenes/cinematics/``): capas con parallax y zoom, luces y el profesor
    caminando en el pasillo. El plano ocupa el cuadro y lo que se sale de él lo tapa el marco
    (``FrameMatte``). Sin ese arte la viñeta se ve como siempre, con su imagen fija. Al aparecer cada viñeta
    entra desde el negro (``CUT_FADE_TIME``), como un corte de cámara.

    ``intro`` y ``ending`` arman las dos secuencias del juego.
    '''

    BACKGROUND : tuple[int, int, int] = (8, 8, 12)
    FRAME_COLOR : tuple[int, int, int] = (16, 15, 22)
    SILHOUETTE : tuple[int, int, int] = ProfessorSilhouette.TINT
    FRAME_MARGIN : tuple[int, int, int] = (80, 56, 154)     # (lados, arriba, abajo): el cuadro de 1120x510 en 1280x720
    FADE_IN_TIME : float = 0.35     # s en que aparece la línea de texto
    CUT_FADE_TIME : float = 0.2     # s en que la viñeta entra desde el negro (corte de cámara)
    CUT_FADE_ALPHA : int = 190      # opacidad del negro al empezar el corte (0-255)
    LINE_SIZE : int = 28
    SMALL_SIZE : int = 17
    FOOTER : int = 42               # px desde el borde de abajo hasta el centro de las ayudas
    DOT_GAP : int = 14              # px entre los puntos de avance
    HIDDEN_PARTS : frozenset[str] = ProfessorSilhouette.HIDDEN_PARTS

    INTRO : tuple[VignetteFrame, ...] = (
        VignetteFrame("vignettes/intro_01_oficina.png", "23:40. Otra vez el último en irse.",
                      shot=StoryShots.office(awake=False)),
        VignetteFrame("vignettes/intro_02_pantalla.png", "Ganó el proyecto de siempre, con los contactos de siempre.",
                      shot=StoryShots.monitor()),
        VignetteFrame("vignettes/intro_03_puerta.png", "Necesito caminar.",
                      professor=VignetteProfessor(MovementState.IDLE, (0.36, 0.9), 150.0), shot=StoryShots.door()),
        VignetteFrame("vignettes/intro_04_pasillo.png", "Los mismos rumores. Las mismas cifras. Cada uno encerrado en lo suyo.",
                      professor=VignetteProfessor(MovementState.RUN, (0.5, 0.9), 150.0, time=0.1),
                      overlay=FlickerOverlay("vignettes/intro_04_pasillo_tubo.png", (468, 36), 60, 14.0),
                      shot=StoryShots.hallway()),
        VignetteFrame("vignettes/intro_05_niebla.png", "¿Para qué sigo haciendo esto?",
                      professor=VignetteProfessor(MovementState.IDLE, (0.5, 0.9), 150.0),
                      overlay=RisingMistOverlay("vignettes/intro_05_niebla_banda.png", 458, 60.0, 45.0, 180.0, 52),
                      particles=ParticleTuning.VIGNETTE_MIST, shot=StoryShots.mist()),
        VignetteFrame("vignettes/intro_06_otro_lado.png", "Un diapasón. La, 440 hercios.",
                      professor=VignetteProfessor(MovementState.IDLE, (0.4, 0.9), 150.0),
                      particles=ParticleTuning.VIGNETTE_FORK, particle_area=(470, 320, 260, 170), shot=StoryShots.other_side()),
    )
    ENDING : tuple[VignetteFrame, ...] = (
        VignetteFrame("vignettes/final_01_oficina.png", "23:41.", shot=StoryShots.office(awake=True)),
        VignetteFrame("vignettes/final_02_escritorio.png", "",
                      particles=ParticleTuning.VIGNETTE_FORK, particle_area=(540, 210, 220, 130), shot=StoryShots.desk_fork()),
    )

    flow : GameFlow
    frames : tuple[VignetteFrame, ...]
    on_complete : Callable[[], None]
    index : int
    time : float                    # s que lleva a la vista la viñeta actual
    completed : bool
    sounds : SoundLibrary
    _stage : CinematicStage
    _shots : dict[int, CinematicShot | None]     # el plano que se usa en cada viñeta (``None``: la imagen fija)
    _skeleton : Skeleton | None
    _particles : AmbientParticleLayer | None
    _vfx : VfxLibrary | None
    _images : dict[str, Surface]
    _skin : UiSkin
    _continue : HintRow
    _skip : KeyHint

    def __init__(
            self,
            flow : GameFlow,
            frames : tuple[VignetteFrame, ...],
            on_complete : Callable[[], None],
            sounds : SoundLibrary | None = None
        ) -> None:
        super().__init__()
        if not frames:
            raise ValueError("[VignetteScene]: hace falta al menos una viñeta")
        self.flow = flow
        self.frames = tuple(frames)
        self.on_complete = on_complete
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self.index = 0
        self.time = 0.0
        self.completed = False
        self._stage = CinematicStage(flow.assets)
        self._shots = {}
        self._skeleton = None
        self._particles = None
        self._vfx = None
        self._images = {}
        self._skin = UiSkin.shared(flow.assets)
        self._continue = HintRow([KeyHint.of("continuar", Config.KEYS_JUMP[:1], Config.MOUSE_CONFIRM)], self.SMALL_SIZE)
        self._skip = KeyHint.of("saltar", Config.KEYS_BACK)

    @classmethod
    def intro(cls, flow : GameFlow, on_complete : Callable[[], None]) -> VignetteScene:
        '''La introducción de la historia: de la oficina a la niebla.'''
        return cls(flow, cls.INTRO, on_complete)

    @classmethod
    def ending(cls, flow : GameFlow, on_complete : Callable[[], None]) -> VignetteScene:
        '''El final: de vuelta en la oficina, un minuto después.'''
        return cls(flow, cls.ENDING, on_complete)

    @property
    def frame(self) -> VignetteFrame:
        return self.frames[self.index]

    @property
    def active_shot(self) -> CinematicShot | None:
        '''El plano 2.5D de la viñeta actual, si lo tiene y están todos sus archivos; ``None``: se usa la imagen fija.'''
        if self.index not in self._shots:
            shot = self.frame.shot
            self._shots[self.index] = shot if shot is not None and shot.available(self._stage) else None
        return self._shots[self.index]

    @property
    def frame_rect(self) -> Rect:
        side, top, bottom = self.FRAME_MARGIN
        width, height = round(self.flow.viewport.x), round(self.flow.viewport.y)
        return Rect(side, top, width - 2 * side, height - top - bottom)

    @property
    def skip_rect(self) -> Rect:
        '''La ayuda "Esc saltar", abajo a la derecha: un clic ahí salta la secuencia.'''
        width = self._skip.width(self._skin, self.flow.text, self.SMALL_SIZE)
        height = round(self.SMALL_SIZE * 2.2)
        right = round(self.flow.viewport.x) - self.FRAME_MARGIN[0]
        return Rect(right - width, round(self.flow.viewport.y - self.FOOTER - height / 2), width, height)

    # ------------------------------------------------------------------ ciclo de vida

    @override
    def enter(self) -> None:
        self.flow.music.duck()

    @override
    def exit(self) -> None:
        self.flow.music.restore()

    @override
    def update(self, dt : float) -> None:
        self.time += dt
        if self._particles is not None:
            self._particles.update(dt)
        inp = self.flow.input
        if not self.input_enabled or self.completed:
            inp.clear()
            return
        inp.update()
        if inp.was_pressed(Action.BACK):
            self.skip()
        elif inp.was_pressed(Action.CONFIRM) and inp.held_by_mouse(Action.CONFIRM):
            if self.skip_rect.collidepoint(inp.pointer.x, inp.pointer.y):
                self.skip()
            else:
                self.advance()
        elif any(inp.was_pressed(action) for action in (Action.CONFIRM, Action.ATTACK, Action.RIGHT)):
            self.advance()

    def advance(self) -> None:
        '''Pasa a la viñeta siguiente; después de la última, termina.'''
        if self.completed:
            return
        self.sounds.play(SoundCue.UI_MOVE)
        if self.index + 1 < len(self.frames):
            self.index += 1
            self.time = 0.0
            self._particles = None
            return
        self._finish()

    def skip(self) -> None:
        if self.completed:
            return
        self.sounds.play(SoundCue.UI_ACCEPT)
        self._finish()

    def _finish(self) -> None:
        self.completed = True
        self.flow.input.latch()
        self.on_complete()

    # ------------------------------------------------------------------ dibujo

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.reset_view()
        width, height = round(self.flow.viewport.x), round(self.flow.viewport.y)
        renderer.fill_rect(Rect(0, 0, width, height), self.BACKGROUND)
        box = self.frame_rect
        frame = self.frame
        shot = self.active_shot
        renderer.fill_rect(box, self.FRAME_COLOR)
        if shot is not None:
            shot.draw(renderer, self._stage, box, self.time)
            FrameMatte.draw(renderer, box, width, height, self.BACKGROUND)
        else:
            renderer.draw(self._image(frame.image, box), Vector2(box.topleft))
            if frame.overlay is not None:
                frame.overlay.draw(renderer, self.flow.assets, box, self.time)
            if frame.professor is not None:
                self._draw_professor(renderer, box, frame.professor)
        if frame.particles is not None:
            self._draw_particles(renderer, box, frame, shot)
        if self.time < self.CUT_FADE_TIME:
            alpha = round(self.CUT_FADE_ALPHA * (1.0 - self.time / self.CUT_FADE_TIME))
            renderer.fill_rect(box, (0, 0, 0, alpha))
        self._skin.frame.draw(renderer, box.inflate(2 * UiSkin.FRAME_OUTSET, 2 * UiSkin.FRAME_OUTSET))
        self._draw_text(renderer, width, height)

    def _draw_text(self, renderer : Renderer, width : int, height : int) -> None:
        '''La línea de la viñeta (aparece con un fundido) y, al pie, los puntos de avance, cómo seguir y cómo
        saltar.'''
        text, skin = self.flow.text, self._skin
        fade = min(1.0, self.time / self.FADE_IN_TIME)
        if self.frame.line:
            line_y = self.frame_rect.bottom + 30
            text.draw(renderer, self.frame.line, Vector2(width / 2, line_y), self.LINE_SIZE,
                      (*Config.UI_TEXT, round(255 * fade)), "center")
        footer = height - self.FOOTER
        self._draw_dots(renderer, Vector2(self.FRAME_MARGIN[0], footer))
        self._continue.draw(renderer, skin, text, Vector2(width / 2, footer))
        skip = self.skip_rect
        self._skip.draw(renderer, skin, text, self.SMALL_SIZE, Vector2(skip.left, skip.centery))

    def _draw_dots(self, renderer : Renderer, left : Vector2) -> None:
        '''Un punto por viñeta: las vistas, tenues; la actual, clara; las que faltan, casi invisibles.'''
        dot = self._skin.dot
        for index in range(len(self.frames)):
            if index == self.index:
                tint, alpha = Config.UI_TEXT, 255
            elif index < self.index:
                tint, alpha = Config.UI_TEXT_DIM, 200
            else:
                tint, alpha = Config.UI_TEXT_DIM, 70
            position = Vector2(left.x + index * self.DOT_GAP, left.y - dot.get_height() / 2)
            renderer.draw(dot, position, tint=tint, alpha=alpha)

    def _image(self, name : str, box : Rect) -> Surface:
        '''La imagen de la viñeta al tamaño del cuadro (los PNG ya vienen a 1120x510; con otra vista se escalan).'''
        image = self._images.get(name)
        if image is None:
            image = self.flow.assets.load_image(name)
            if image.get_size() != box.size:
                image = pygame.transform.smoothscale(image, box.size)
            self._images[name] = image
        return image

    def _draw_professor(self, renderer : Renderer, box : Rect, professor : VignetteProfessor) -> None:
        if self._skeleton is None:
            self._skeleton = Skeleton.load(self.silhouette_rig(), self.flow.assets, professor.height)
        pose = self._stage.pose(professor.clip, professor.time)
        ground = Vector2(box.left + professor.position[0] * box.width, box.top + professor.position[1] * box.height)
        self._skeleton.draw(renderer, ground, pose, flip_x=professor.flip, hidden=self.HIDDEN_PARTS)

    def _draw_particles(self, renderer : Renderer, box : Rect, frame : VignetteFrame, shot : CinematicShot | None) -> None:
        if self._particles is None:
            assert frame.particles is not None
            if self._vfx is None:
                self._vfx = VfxLibrary(self.flow.assets)
            area = shot.particle_area if shot is not None and shot.particle_area is not None else frame.particle_area
            bounds = box if area is None else Rect(box.left + area[0], box.top + area[1], area[2], area[3])
            self._particles = AmbientParticleLayer(self._vfx, frame.particles, bounds=bounds)
        self._particles.draw(renderer, Vector2(0, 0))

    @classmethod
    def silhouette_rig(cls) -> RigSpec:
        '''El rig del profesor con todas las piezas teñidas de negro: su silueta.'''
        return ProfessorSilhouette.rig()
