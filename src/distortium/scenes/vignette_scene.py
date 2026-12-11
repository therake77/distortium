from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.audio.sound_library import SoundLibrary
from distortium.audio.voice_player import VoicePlayer
from distortium.input.action import Action
from distortium.render.renderer import Renderer
from distortium.scenes.cinematics.cinematic_shot import CinematicShot, FrameMatte
from distortium.scenes.cinematics.cinematic_stage import CinematicStage
from distortium.scenes.cinematics.story_shots import StoryShots
from distortium.scenes.scene import Scene
from distortium.scenes.vignette_layout import FullScreenLayout, VignetteLayout
from distortium.shared.config import Config
from distortium.ui.key_hint import HintRow, KeyHint
from distortium.ui.ui_skin import UiSkin
from distortium.vfx.particles.ambient_particle_layer import AmbientParticleLayer
from distortium.vfx.particles.particle_tuning import AmbientSpec, ParticleTuning
from distortium.vfx.vfx_library import VfxLibrary

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


@dataclass(frozen=True)
class VignetteFrame:
    '''Una viñeta: la imagen (``assets/``), el texto del narrador y su plano.

    ``shot``: el plano (``CinematicShot``) con los movimientos de cámara, brillos y efectos. Mientras estén
    sus archivos reemplaza a ``image``; si falta alguno, la viñeta se ve quieta, con la imagen sola.
    ``particles``: partículas que flotan sobre la viñeta (``ParticleTuning.VIGNETTE_*``); ``particle_area``
    las limita a un rectángulo relativo a la viñeta (``None``: la viñeta entera; el plano puede dar el suyo).
    '''

    image : str
    line : str
    particles : AmbientSpec | None = None
    particle_area : tuple[int, int, int, int] | None = None
    shot : CinematicShot | None = None
    voice : str | None = None


class VignetteScene(Scene):
    '''Viñetas: ilustraciones con el texto de un narrador, que se pasan con un toque y se pueden saltar.

    Dónde va la imagen y el texto lo decide su ``VignetteLayout`` (hoy, ``FullScreenLayout``: la ilustración a
    pantalla completa y el texto como subtítulo). El texto del narrador se parte en líneas
    (``TextCache.draw_paragraph``).

    Entrada: confirmar, atacar o derecha (o un clic) pasa a la siguiente; Esc (``Action.BACK``) o un clic en
    "saltar" terminan. Al terminar llama ``on_complete`` (que decide la escena siguiente) y traba la
    entrada, para que el toque no se cuele en el juego. Mientras está a la vista la música baja
    (``GameFlow.music``).
    '''

    BACKGROUND : tuple[int, int, int] = (8, 8, 12)
    FRAME_COLOR : tuple[int, int, int] = (16, 15, 22)
    FADE_IN_TIME : float = 0.35     # s en que aparece el texto
    CUT_FADE_TIME : float = 0.2     # s en que la viñeta entra desde el negro (corte de cámara)
    CUT_FADE_ALPHA : int = 190      # opacidad del negro al empezar el corte (0-255)
    LINE_SIZE : int = 22
    LINE_WIDTH : int = 1000         # px: el texto del narrador se parte en líneas de este ancho
    LEADING : float = 1.35          # interlineado, en múltiplos del tamaño
    SMALL_SIZE : int = 17
    FOOTER : int = 36               # px desde el borde de abajo hasta el centro de las ayudas
    DOT_GAP : int = 14              # px entre los puntos de avance

    # El narrador cuenta en tercera persona y en presente (temp/historia.md). El arma no tiene nombre: es un
    # objeto extraño que suena limpio.
    INTRO_DIR : str = "vignettes/intro/"
    INTERLUDE_DIR : str = "vignettes/interludes/"
    INTRO : tuple[VignetteFrame, ...] = (
        VignetteFrame(INTRO_DIR + "v1_oficina.png",
                      "Muy entrada la noche, cuando la facultad ya se ha vaciado, me dispongo a cerrar la jornada. "
                      "Como todas las noches, soy el último en irme.",
                      shot=StoryShots.office_night(), voice="voice/intro/i1.ogg"),
        VignetteFrame(INTRO_DIR + "v2_pantalla.png",
                      "Antes de apagar el monitor, un aviso me detiene: uno de mis colegas acaba de publicar un artículo "
                      "nuevo, en la misma revista que a mí lleva años cerrándome la puerta.",
                      shot=StoryShots.notice(), voice="voice/intro/i2.ogg"),
        VignetteFrame(INTRO_DIR + "v3_puerta.png",
                      "¿Cómo puede un equipo sin un solo trabajo en el tema firmar ese artículo? Conozco la respuesta, "
                      "y eso es lo que más me pesa.",
                      shot=StoryShots.leaving(), voice="voice/intro/i3.ogg"),
        VignetteFrame(INTRO_DIR + "v4_pasillo.png",
                      "Camino sin rumbo por los pasillos. El mundo académico no es justo, y lo sé: rumores que deciden "
                      "reputaciones, cifras que valen más que las ideas, colegas encerrados en lo suyo. Y yo, a pesar "
                      "de todo mi esfuerzo, sigo en el mismo lugar.",
                      shot=StoryShots.wandering(), voice="voice/intro/i4.ogg"),
        VignetteFrame(INTRO_DIR + "v5_niebla.png",
                      "¿Para qué sigo haciendo todo esto? Tan hundido voy en la pregunta que no noto cuándo empezó la "
                      "niebla. Sigo caminando, pero algo no cuadra: esa puerta ya la había pasado. Y la anterior también.",
                      particles=ParticleTuning.VIGNETTE_MIST, shot=StoryShots.mist_walk(),
                      voice="voice/intro/i5.ogg"),
        VignetteFrame(INTRO_DIR + "v6_objeto.png",
                      "Más adelante, algo brilla en el suelo, entre la niebla: un objeto extraño, de metal frío, que "
                      "vibra solo con una nota limpia, como si me estuviera esperando.",
                      particles=ParticleTuning.VIGNETTE_FORK, shot=StoryShots.object_found(),
                      voice="voice/intro/i6.ogg"),
        VignetteFrame(INTRO_DIR + "v7_arma.png",
                      "Al tomarlo, el metal se estira y se retuerce entre mis dedos hasta volverse un arma. La nota "
                      "sigue sonando, clara, en medio de tanto ruido.",
                      particles=ParticleTuning.VIGNETTE_FORK, shot=StoryShots.weapon(),
                      voice="voice/intro/i7.ogg"),
    )
    # El final es de mañana (pasó toda la noche): la luz entra a la oficina, un colega pregunta y el objeto
    # pequeño sobre el escritorio cierra con las mismas palabras de la viñeta 6.
    FINAL_DIR : str = "vignettes/final/"
    ENDING : tuple[VignetteFrame, ...] = (
        VignetteFrame(FINAL_DIR + "f1_manana.png",
                      "La luz de la mañana entra por la ventana y me encuentra dormido sobre el escritorio.",
                      shot=StoryShots.morning()),
        VignetteFrame(FINAL_DIR + "f2_colega.png",
                      "—¿Te quedaste toda la noche? —me pregunta un colega desde la puerta. Asiento, confundido, sin "
                      "saber muy bien qué responder.",
                      shot=StoryShots.colleague()),
        VignetteFrame(FINAL_DIR + "f3_objeto.png",
                      "Junto al teclado hay un objeto pequeño, de metal frío. Vibra apenas, con una nota limpia.",
                      particles=ParticleTuning.VIGNETTE_FORK, shot=StoryShots.the_object()),
    )
    INTERLUDES : dict[str, tuple[VignetteFrame, ...]] = {
        "piso1": (
            VignetteFrame(INTERLUDE_DIR + "i1a_borradores.png",
                          "Cuando las voces callan, el tigre desaparece. Y por primera vez, sin el ruido de los "
                          "demás, miro mis propios borradores sin excusas: parte de mi trabajo realmente no era bueno.",
                          shot=StoryShots.interlude_1a(), voice=None),
            VignetteFrame(INTERLUDE_DIR + "i1b_sin_escudo.png",
                          "Durante años usé los rumores como escudo para no admitir mis propios fallos. Duele "
                          "aceptarlo, pero al menos esta vez no me estoy mintiendo.",
                          shot=StoryShots.interlude_1b(), voice=None),
        ),
        "piso2": (
            VignetteFrame(INTERLUDE_DIR + "i2a_estuche.png",
                          "Me repetí que cada noche en vela garantizaba una recompensa. Hoy entiendo que no todos "
                          "los esfuerzos traen un premio, ni todo mérito encuentra aplauso.",
                          shot=StoryShots.interlude_2a(), voice=None),
            VignetteFrame(INTERLUDE_DIR + "i2b_perla.png",
                          "Me quejaba de quienes solo miraban el estuche, pero yo también trabajaba para brillar "
                          "ante ellos. Si quito el prestigio, ¿qué queda que valga de verdad?",
                          shot=StoryShots.interlude_2b(), voice=None),
        ),
        "piso3": (
            VignetteFrame(INTERLUDE_DIR + "i3a_pozo.png",
                          "No eran solo los demás quienes vivían encerrados en su pozo. Yo también medía mi vida "
                          "entera por el tamaño del círculo que me dejaban ver.",
                          shot=StoryShots.interlude_3a(), voice=None),
            VignetteFrame(INTERLUDE_DIR + "i3b_reconocerse.png",
                          "Ahora lo entiendo: la felicidad no viene de si te reconocen, sino de si te reconoces a "
                          "ti mismo. No investigo para ganarles; investigo porque quiero comprender.",
                          shot=StoryShots.interlude_3b(), voice=None),
        ),
    }

    flow : GameFlow
    frames : tuple[VignetteFrame, ...]
    on_complete : Callable[[], None]
    layout : VignetteLayout
    index : int
    time : float                    # s que lleva a la vista la viñeta actual
    completed : bool
    sounds : SoundLibrary
    _voice : VoicePlayer
    _stage : CinematicStage
    _shots : dict[int, CinematicShot | None]     # el plano que se usa en cada viñeta (``None``: la imagen sola)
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
            layout : VignetteLayout | None = None,
            sounds : SoundLibrary | None = None
        ) -> None:
        super().__init__()
        if not frames:
            raise ValueError("[VignetteScene]: hace falta al menos una viñeta")
        self.flow = flow
        self.frames = tuple(frames)
        self.on_complete = on_complete
        self.layout = layout if layout is not None else FullScreenLayout()
        self.sounds = sounds if sounds is not None else SoundLibrary.shared()
        self._voice = VoicePlayer(flow.assets)
        self.index = 0
        self.time = 0.0
        self.completed = False
        self._stage = CinematicStage(flow.assets)
        self._shots = {}
        self._particles = None
        self._vfx = None
        self._images = {}
        self._skin = UiSkin.shared(flow.assets)
        self._continue = HintRow([KeyHint.of("continuar", Config.KEYS_JUMP[:1], Config.MOUSE_CONFIRM)], self.SMALL_SIZE)
        self._skip = KeyHint.of("saltar", Config.KEYS_BACK)

    @classmethod
    def intro(cls, flow : GameFlow, on_complete : Callable[[], None]) -> VignetteScene:
        '''La introducción de la historia: de la oficina al arma, a pantalla completa.'''
        return cls(flow, cls.INTRO, on_complete, FullScreenLayout())

    @classmethod
    def ending(cls, flow : GameFlow, on_complete : Callable[[], None]) -> VignetteScene:
        '''El final: la oficina a la mañana siguiente, a pantalla completa.'''
        return cls(flow, cls.ENDING, on_complete, FullScreenLayout())

    @classmethod
    def interlude(cls, flow : GameFlow, level : str, on_complete : Callable[[], None]) -> VignetteScene:
        '''Interludio tras derrotar al jefe de un piso, a pantalla completa.'''
        return cls(flow, cls.INTERLUDES[level], on_complete, FullScreenLayout())

    @property
    def frame(self) -> VignetteFrame:
        return self.frames[self.index]

    @property
    def active_shot(self) -> CinematicShot | None:
        '''El plano de la viñeta actual, si lo tiene y están todos sus archivos; ``None``: la imagen sola.'''
        if self.index not in self._shots:
            shot = self.frame.shot
            self._shots[self.index] = shot if shot is not None and shot.available(self._stage) else None
        return self._shots[self.index]

    @property
    def frame_rect(self) -> Rect:
        return self.layout.frame(self.flow.viewport)

    @property
    def skip_rect(self) -> Rect:
        '''La ayuda "Esc saltar", abajo a la derecha: un clic ahí salta la secuencia.'''
        width = self._skip.width(self._skin, self.flow.text, self.SMALL_SIZE)
        height = round(self.SMALL_SIZE * 2.2)
        right = round(self.flow.viewport.x) - self.layout.SIDE
        return Rect(right - width, round(self.flow.viewport.y - self.FOOTER - height / 2), width, height)

    # ------------------------------------------------------------------ ciclo de vida

    @override
    def enter(self) -> None:
        self.flow.music.duck()
        self._voice.play(self.frame.voice)

    @override
    def exit(self) -> None:
        self._voice.stop()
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
            self._voice.play(self.frame.voice)
            return
        self._finish()

    def skip(self) -> None:
        if self.completed:
            return
        self.sounds.play(SoundCue.UI_ACCEPT)
        self._finish()

    def _finish(self) -> None:
        self.completed = True
        self._voice.stop()
        self.flow.input.latch()
        self.on_complete()

    # ------------------------------------------------------------------ dibujo

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.reset_view()
        viewport = self.flow.viewport
        width, height = round(viewport.x), round(viewport.y)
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
        if frame.particles is not None:
            self._draw_particles(renderer, box, frame, shot)
        if self.time < self.CUT_FADE_TIME:
            alpha = round(self.CUT_FADE_ALPHA * (1.0 - self.time / self.CUT_FADE_TIME))
            renderer.fill_rect(box, (0, 0, 0, alpha))
        self.layout.draw_chrome(renderer, self._skin, box, viewport)
        self._draw_text(renderer, box, width, height)

    def _draw_text(self, renderer : Renderer, box : Rect, width : int, height : int) -> None:
        '''El texto del narrador (aparece con un fundido) y, al pie, los puntos de avance, cómo seguir y cómo
        saltar.'''
        text, skin = self.flow.text, self._skin
        fade = min(1.0, self.time / self.FADE_IN_TIME)
        if self.frame.line:
            lines = len(text.wrap(self.frame.line, self.LINE_SIZE, self.LINE_WIDTH))
            top = self.layout.text_top(box, self.flow.viewport, lines * self.LINE_SIZE * self.LEADING)
            text.draw_paragraph(renderer, self.frame.line, Vector2(width / 2, top), self.LINE_SIZE,
                                (*Config.UI_TEXT, round(255 * fade)), self.LINE_WIDTH, self.LEADING)
        footer = height - self.FOOTER
        self._draw_dots(renderer, Vector2(self.layout.SIDE, footer))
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
        '''La imagen de la viñeta al tamaño del cuadro (los PNG ya vienen a su tamaño; con otra vista se escalan).'''
        image = self._images.get(name)
        if image is None:
            try:
                image = self.flow.assets.load_image(name)
                if image.get_size() != box.size:
                    image = pygame.transform.smoothscale(image, box.size)
            except (FileNotFoundError, pygame.error):
                image = Surface(box.size)
                image.fill(self.FRAME_COLOR)
            self._images[name] = image
        return image

    def _draw_particles(self, renderer : Renderer, box : Rect, frame : VignetteFrame, shot : CinematicShot | None) -> None:
        if self._particles is None:
            assert frame.particles is not None
            if self._vfx is None:
                self._vfx = VfxLibrary(self.flow.assets)
            area = shot.particle_area if shot is not None and shot.particle_area is not None else frame.particle_area
            bounds = box if area is None else Rect(box.left + area[0], box.top + area[1], area[2], area[3])
            self._particles = AmbientParticleLayer(self._vfx, frame.particles, bounds=bounds)
        self._particles.draw(renderer, Vector2(0, 0))
