import math
from typing import Protocol, override

from pygame import Rect, Vector2

from distortium.entities.health import Health
from distortium.render.renderer import Color, Renderer
from distortium.ui.hud_sprites import HudSprites
from distortium.world.background.background_layer import BackgroundLayer


class BossReadout(Protocol):
    '''Lo que el HUD necesita de una pelea de jefe (``TigerFight`` lo cumple).'''

    @property
    def boss_fraction(self) -> float: ...       # vida del jefe, 0..1 (0: no mostrar la barra)

    @property
    def phase(self) -> str: ...

    @property
    def pending_fraction(self) -> float: ...    # vida que devolverían las voces vivas (0: nada)

    @property
    def timer_fraction(self) -> float: ...      # lo que queda de la fase con tiempo (0: no mostrar)


class ProvisionalHud(BackgroundLayer):
    '''HUD PROVISIONAL, solo para probar: vida del jugador y barra del jefe.

    Todo son imágenes pequeñas (``HudSprites``, ``assets/ui/``), sin texto, en coordenadas de pantalla
    (ignora la cámara). Vive aparte del juego (paquete ``ui``) y se engancha como capa ``World.hud``: para
    reemplazarlo basta con pasar otra capa. ``boss`` es opcional (escenas sin jefe). La niebla al morir
    ya no es suya: es el fundido de la escena (``FadeTransition``).

    En la fase de susurros, después de la vida aparece un tramo rojo que late (``REGEN``): la vida que le
    devolverían al jefe las voces que siguen vivas (se achica con cada figura que cae). Debajo de la
    barra, una línea fina se acorta con el tiempo que queda de la fase. La marca vertical señala
    ``threshold`` (la mitad, donde cae el tigre).
    '''

    MARGIN : int = 24
    PIP : int = 14                  # lado del cuadro de vida, sin contorno
    PIP_GAP : int = 6
    PIP_OUTLINE : int = 2           # grosor del contorno del cuadro (ya está en la imagen)
    BAR_SIZE : tuple[int, int] = (560, 8)
    BAR_OUTLINE : int = 3           # grosor del contorno de la barra (ya está en el marco)
    BAR_BOTTOM : int = 30
    MARKER_SIZE : tuple[int, int] = (2, 18)
    FULL : Color = (232, 226, 214)  # tinte de la marca
    BOSS : Color = (226, 220, 212)  # tinte del relleno
    REGEN : Color = (196, 52, 52)
    PULSE : float = 0.8             # s de un latido del tramo por restaurar
    TIMER_GAP : int = 6             # px entre la barra y la línea del tiempo
    TIMER_HEIGHT : int = 2

    health : Health
    sprites : HudSprites
    boss : BossReadout | None
    threshold : float
    time : float

    def __init__(self, health : Health, sprites : HudSprites, boss : BossReadout | None = None, threshold : float = 0.5) -> None:
        self.health = health
        self.sprites = sprites
        self.boss = boss
        self.threshold = threshold
        self.time = 0.0

    @override
    def update(self, dt : float) -> None:
        self.time += dt

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self._draw_health(renderer)
        if self.boss is not None:
            self._draw_boss(renderer, self.boss)

    def _draw_health(self, renderer : Renderer) -> None:
        edge = self.MARGIN - self.PIP_OUTLINE
        for index in range(round(self.health.maximum)):
            x = self.MARGIN + index * (self.PIP + self.PIP_GAP) - self.PIP_OUTLINE
            image = self.sprites.pip_full if index < self.health.current else self.sprites.pip_empty
            renderer.draw(image, Vector2(x, edge))

    def _draw_boss(self, renderer : Renderer, boss : BossReadout) -> None:
        fraction = max(0.0, min(1.0, boss.boss_fraction))
        if fraction <= 0:
            return
        width, height = self.BAR_SIZE
        x = round((renderer.size.x - width) / 2)
        y = round(renderer.size.y - self.BAR_BOTTOM - height)
        outline = self.BAR_OUTLINE
        renderer.draw(self.sprites.boss_frame, Vector2(x - outline, y - outline))
        filled = round(width * fraction)
        fill = self.sprites.fill(filled)
        if fill is not None:
            renderer.draw(fill, Vector2(x, y), tint=self.BOSS)
        pending = self.sprites.fill(min(width - filled, round(width * boss.pending_fraction)))
        if pending is not None:
            beat = 0.5 + 0.5 * math.sin(self.time * 2 * math.pi / self.PULSE)
            alpha = round((120 + 110 * beat) / 15) * 15
            renderer.draw(pending, Vector2(x + filled, y), alpha=alpha, tint=self.REGEN)
        left = round(width * max(0.0, min(1.0, boss.timer_fraction)))
        if left > 0:
            renderer.fill_rect(Rect(x, y + height + outline + self.TIMER_GAP, left, self.TIMER_HEIGHT), self.REGEN)
        marker_width, marker_height = self.MARKER_SIZE
        marker = x + round(width * self.threshold)
        renderer.draw(self.sprites.boss_marker, Vector2(marker - marker_width // 2, y - (marker_height - height) // 2), tint=self.FULL)
