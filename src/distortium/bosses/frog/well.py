from __future__ import annotations

from typing import override

from pygame import Surface, Vector2

from distortium.bosses.frog.frog_tuning import FrogTuning as T
from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer
from distortium.world.background.sliding_layer import SlidingLayer


class WellLayer(BackgroundLayer):
    '''El pozo de la rana: dos telones de muro a los lados de la pantalla y, entre ellos, la luz del cielo.

    ``opening`` (0 cerrado, 1 cielo entero) se acerca a ``target_opening`` a ``WELL_OPEN_SPEED`` por
    segundo. Lo mueven dos avisos, que manda la pelea (``FrogFight``, que escucha a la rana):

    - ``widen``: cada golpe que recibe la rana agranda el círculo de cielo (hasta ``WELL_MAX_OPENING_ALIVE``
      mientras viva) y sube un poco el primer plano (``ceiling``);
    - ``open_sky``: la rana cayó; el cielo se abre entero y el primer plano sube del todo.

    Se dibuja en coordenadas de pantalla (no se mueve con la cámara), con imágenes ya horneadas
    (``FrogSprites``): ``wall`` es el telón izquierdo (el derecho es el mismo espejado) y ``beam`` el haz
    de luz que se repite a lo ancho del hueco, más visible cuanto más abierto (``starlight_alpha``).

    El primer plano (``ceiling``) lo actualiza el fondo que lo contiene; aquí solo se le pide que se corra.
    Hasta que empieza la pelea (``enter_well``) el pozo no se dibuja.
    '''

    ALPHA_STEP : int = 15                   # el alfa del haz se cuantiza (el backend pygame cachea por alfa)
    BASE_ALPHA : float = 35.0               # alfa del haz con el pozo cerrado
    ALPHA_RANGE : float = 115.0             # cuánto sube el alfa del haz con el pozo abierto
    CURTAIN_SPAN : float = 0.42             # fracción de la pantalla que tapa cada telón con el pozo cerrado

    beam : Surface
    wall : Surface
    ceiling : SlidingLayer | None
    opening : float
    target_opening : float
    sky_opened : bool
    active : bool
    hits_taken : int

    def __init__(
            self,
            beam : Surface,
            wall : Surface,
            ceiling : SlidingLayer | None = None,
            initial_opening : float = T.WELL_INITIAL_OPENING,
            active : bool = False
        ) -> None:
        super().__init__()
        self.beam = beam
        self.wall = wall
        self.ceiling = ceiling
        self.opening = max(0.0, min(1.0, initial_opening))
        self.target_opening = self.opening
        self.sky_opened = False
        self.active = active
        self.hits_taken = 0

    @property
    def starlight_alpha(self) -> int:
        raw = self.BASE_ALPHA + self.ALPHA_RANGE * self.opening
        return round(raw / self.ALPHA_STEP) * self.ALPHA_STEP

    def curtain_width(self, screen_width : float) -> int:
        '''Ancho de cada telón con la apertura actual.'''
        return round(screen_width * self.CURTAIN_SPAN * max(0.0, 1.0 - self.opening))

    def enter_well(self, instant : bool = False) -> None:
        '''Empieza la pelea: el pozo se ve (con ``instant``, ya en su apertura, sin animar).'''
        self.active = True
        if instant and not self.sky_opened:
            self.opening = self.target_opening

    def widen(self) -> None:
        '''Un golpe a la rana: el círculo de cielo se agranda y el primer plano sube un poco.'''
        if self.sky_opened:
            return
        self.hits_taken += 1
        self.target_opening = min(T.WELL_MAX_OPENING_ALIVE, self.target_opening + T.WELL_OPENING_PER_HIT)
        if self.ceiling is not None:
            span = T.WELL_MAX_OPENING_ALIVE - T.WELL_INITIAL_OPENING
            progress = max(0.0, min(1.0, (self.target_opening - T.WELL_INITIAL_OPENING) / span))
            self.ceiling.slide(Vector2(0, -T.WELL_CEILING_LIFT * T.WELL_WIDEN_LIFT * progress), T.WELL_WIDEN_TIME)

    def open_sky(self, instant : bool = False) -> None:
        '''La rana cayó: el cielo se abre entero.'''
        self.active = True
        self.sky_opened = True
        self.target_opening = 1.0
        if instant:
            self.opening = 1.0
        if self.ceiling is not None:
            self.ceiling.slide(Vector2(0, -T.WELL_CEILING_LIFT), 0.0 if instant else T.WELL_SKY_OPEN_TIME)

    @override
    def update(self, dt : float) -> None:
        if not self.active:
            return
        speed = T.WELL_OPEN_SPEED * (T.WELL_SKY_SPEEDUP if self.sky_opened else 1.0)
        if self.opening < self.target_opening:
            self.opening = min(self.target_opening, self.opening + speed * dt)
        else:
            self.opening = max(self.target_opening, self.opening - speed * dt)

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if not self.active:
            return
        width = renderer.logical_size.x
        curtain = self.curtain_width(width)
        gap = width - 2 * curtain
        if gap > 0:
            beam_width = self.beam.get_width()
            alpha = self.starlight_alpha
            x = float(curtain)
            while x < curtain + gap:
                renderer.draw(self.beam, Vector2(round(x), 0), alpha=alpha)
                x += beam_width
        if curtain > 0:
            wall_width = self.wall.get_width()
            renderer.draw(self.wall, Vector2(curtain - wall_width, 0))
            renderer.draw(self.wall, Vector2(round(width) - curtain, 0), flip_x=True)
