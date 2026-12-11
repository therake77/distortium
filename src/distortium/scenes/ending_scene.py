from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

import pygame
from pygame import Rect, Surface, Vector2

from distortium.audio.voice_player import VoicePlayer
from distortium.input.action import Action
from distortium.render.renderer import Renderer
from distortium.scenes.cinematics.cinematic_shot import CinematicShot
from distortium.scenes.cinematics.cinematic_stage import CinematicStage
from distortium.scenes.cinematics.story_shots import StoryShots
from distortium.scenes.scene import Scene
from distortium.shared.config import Config
from distortium.world.background.gradient_layer import GradientLayer

if TYPE_CHECKING:
    from distortium.scenes.game_flow import GameFlow


@dataclass(frozen=True)
class Star:
    '''Una estrella del cielo del final: dónde está (fracción de la pantalla), su tamaño y cómo titila.'''

    x : float
    y : float
    size : int                      # px de lado (la imagen ``STAR`` se escala a esto)
    speed : float                   # rad/s del titilar
    phase : float                   # rad


class EndingScene(Scene):
    '''El final de la historia: el pozo se abrió y se ve el cielo entero.

    Se dibuja con PNG de ``assets/ending/`` (horneados del dibujo de feat/combate-rapido): el cielo
    (``cielo.png``, un degradado estirado con ``GradientLayer``), las estrellas y la silueta del borde del
    pozo con el profesor (``silueta.png``). Cada estrella es la misma imagen (``estrella.png``) escalada a su
    tamaño y con opacidad ``0.55 + 0.45 * sin(speed * t + phase)``; sus posiciones salen siempre de la
    misma semilla (``SEED``), así el cielo es siempre el mismo.

    Con el arte nuevo (``assets/vignettes/story/ending/``: el cielo del pozo y el profesor mirando arriba)
    el cielo es un plano 2.5D (``StoryShots.ending_sky``, un ``CinematicShot``) con un zoom lento que se
    aleja; las estrellas que caen en la abertura del pozo se siguen dibujando con ``estrella.png``. Sin ese
    arte se ve el cielo de siempre.

    Confirmar, atacar, Esc o un clic (o esperar ``AUTO_ADVANCE_TIME`` s) siguen: llama ``on_complete``
    una sola vez y traba la entrada.
    '''

    SKY : str = "ending/cielo.png"
    STAR : str = "ending/estrella.png"
    SILHOUETTE : str = "ending/silueta.png"
    VOICE : str | None = "voice/final/f0.ogg"
    LINE : str = ("Sobre el pozo abierto, el cielo entero. Así lo miraba, hace muchos años, cuando decidí dedicar "
                  "mi vida a entenderlo.")
    LINE_WIDTH : int = 900          # px: la línea del narrador se parte en líneas de este ancho
    HINT : str = "Enter, Espacio o Clic: continuar"
    STORY_HINT : str = "Pulsa Enter, Espacio o Clic para continuar"
    STORY_LINE_SIZE : int = 30      # con el arte nuevo el texto es más chico y va arriba (el profesor ocupa el centro)
    STORY_HINT_SIZE : int = 16
    STORY_HINT_COLOR : tuple[int, int, int] = (182, 186, 206)     # más claro que el del cielo de siempre: el fondo tiene piedra oscura
    STORY_LINE_Y : float = 0.12     # fracción del alto
    OPENING : tuple[float, float, float, float] = (0.24, 0.16, 0.76, 0.48)     # la abertura del pozo (fracciones x0, y0, x1, y1): ahí se ven las estrellas
    SEED : int = 440
    STAR_COUNT : int = 84
    STAR_SIZES : tuple[int, ...] = (2, 2, 3, 4)
    STAR_MIN_ALPHA : int = 60
    AUTO_ADVANCE_TIME : float = 10.5
    TEXT_FADE_TIME : float = 1.2
    LINE_SIZE : int = 34
    HINT_SIZE : int = 18
    STARLIGHT : tuple[int, int, int] = (255, 246, 216)

    flow : GameFlow
    on_complete : Callable[[], None]
    stars : tuple[Star, ...]
    time : float
    completed : bool
    _sky : GradientLayer
    _scaled : Surface | None        # la silueta escalada, si la vista no es de 1280x720
    _stage : CinematicStage
    _story : CinematicShot | None   # el cielo 2.5D, si está el arte nuevo
    _voice : VoicePlayer

    def __init__(self, flow : GameFlow, on_complete : Callable[[], None]) -> None:
        super().__init__()
        self.flow = flow
        self.on_complete = on_complete
        self.time = 0.0
        self.completed = False
        self._sky = GradientLayer(flow.assets.load_image(self.SKY))
        self._scaled = None
        self._stage = CinematicStage(flow.assets)
        self._voice = VoicePlayer(flow.assets)
        self._story = StoryShots.ending_sky(self.AUTO_ADVANCE_TIME)
        if not self._story.available(self._stage):
            self._story = None
        rng = random.Random(self.SEED)
        self.stars = tuple(
            Star(rng.random(), rng.uniform(0.04, 0.74), rng.choice(self.STAR_SIZES), rng.uniform(1.2, 3.4), rng.uniform(0.0, math.tau))
            for _ in range(self.STAR_COUNT)
        )

    @override
    def enter(self) -> None:
        self.flow.music.duck()
        self._voice.play(self.VOICE)

    @override
    def exit(self) -> None:
        self._voice.stop()
        self.flow.music.restore()

    @override
    def update(self, dt : float) -> None:
        self.time += dt
        inp = self.flow.input
        if not self.input_enabled or self.completed:
            inp.clear()
            return
        inp.update()
        pressed = any(inp.was_pressed(action) for action in (Action.CONFIRM, Action.ATTACK, Action.BACK))
        if pressed or self.time >= self.AUTO_ADVANCE_TIME:
            self.completed = True
            self._voice.stop()
            inp.latch()
            self.on_complete()

    def star_alpha(self, star : Star) -> int:
        twinkle = 0.55 + 0.45 * math.sin(self.time * star.speed + star.phase)
        return max(self.STAR_MIN_ALPHA, min(255, round(255 * twinkle)))

    @property
    def has_story_art(self) -> bool:
        '''¿Están el cielo y el profesor nuevos? Si no, se ve el cielo de siempre.'''
        return self._story is not None

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.reset_view()
        width, height = round(self.flow.viewport.x), round(self.flow.viewport.y)
        renderer.fill_rect(Rect(0, 0, width, height), (0, 0, 0))
        if self._story is not None:
            self._story.draw(renderer, self._stage, Rect(0, 0, width, height), self.time)
            self._draw_stars(renderer, width, height, self.OPENING)
        else:
            self._sky.draw(renderer, Vector2(0, 0))
            self._draw_stars(renderer, width, height, None)
            renderer.draw(self._fitted(self.SILHOUETTE, width, height), Vector2(0, 0))
        alpha = round(255 * min(1.0, self.time / self.TEXT_FADE_TIME))
        text = self.flow.text
        if self._story is not None:
            text.draw_paragraph(renderer, self.LINE, Vector2(width / 2, height * self.STORY_LINE_Y), self.STORY_LINE_SIZE,
                                (*self.STARLIGHT, alpha), self.LINE_WIDTH)
            text.draw(renderer, self.STORY_HINT, Vector2(width / 2, height - 42), self.STORY_HINT_SIZE, (*self.STORY_HINT_COLOR, alpha), "center")
            return
        text.draw_paragraph(renderer, self.LINE, Vector2(width / 2, height * 0.40), self.LINE_SIZE, (*self.STARLIGHT, alpha),
                            self.LINE_WIDTH)
        text.draw(renderer, self.HINT, Vector2(width / 2, height - 44), self.HINT_SIZE, (*Config.UI_TEXT_DIM, alpha), "center")

    def _draw_stars(self, renderer : Renderer, width : int, height : int, area : tuple[float, float, float, float] | None) -> None:
        '''Las estrellas con ``estrella.png``; ``area`` (fracciones x0, y0, x1, y1) deja solo las que caen ahí.'''
        star = self.flow.assets.load_image(self.STAR)
        base = star.get_width()
        for item in self.stars:
            if area is not None and not (area[0] <= item.x <= area[2] and area[1] <= item.y <= area[3]):
                continue
            # draw escala alrededor del centro de la imagen: se la ubica para que el centro caiga en la estrella
            center = Vector2(item.x * width + item.size / 2, item.y * height + item.size / 2)
            renderer.draw(star, center - Vector2(base, base) / 2, scale=item.size / base, alpha=self.star_alpha(item))

    def _fitted(self, name : str, width : int, height : int) -> Surface:
        '''La imagen a pantalla completa (el PNG ya viene a 1280x720; con otra vista se escala una vez).'''
        image = self.flow.assets.load_image(name)
        if image.get_size() == (width, height):
            return image
        if self._scaled is None or self._scaled.get_size() != (width, height):
            self._scaled = pygame.transform.smoothscale(image, (width, height))
        return self._scaled
