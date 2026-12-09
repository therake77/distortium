from typing import Protocol, override

from pygame import Rect, Vector2

from distortium.entities.health import Health
from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer


class BossReadout(Protocol):
    '''Lo que el HUD necesita de una pelea de jefe (``TigerFight`` lo cumple).'''

    @property
    def boss_fraction(self) -> float: ...       # vida del jefe, 0..1 (0: no mostrar la barra)

    @property
    def phase(self) -> str: ...

    fade : float                                # niebla que tapa la pantalla, 0..1


class ProvisionalHud(BackgroundLayer):
    '''HUD PROVISIONAL, solo para probar: vida del jugador, barra del jefe y la niebla al morir.

    Todo son rectángulos (``Renderer.fill_rect``), sin arte ni texto, en coordenadas de pantalla (ignora
    la cámara). Vive aparte del juego (paquete ``ui``) y se engancha como capa ``World.hud``: para
    reemplazarlo basta con pasar otra capa. ``boss`` es opcional (escenas sin jefe).

    En la fase de susurros la barra del jefe cambia de color: lo que sube es la regeneración. La
    marca vertical señala ``threshold`` (la mitad, donde cae el tigre).
    '''

    MARGIN : int = 24
    PIP : int = 14
    PIP_GAP : int = 6
    BAR_SIZE : tuple[int, int] = (560, 8)
    BAR_BOTTOM : int = 30
    FULL : Color = (232, 226, 214)
    EMPTY : Color = (40, 36, 44)
    OUTLINE : Color = (12, 10, 14)
    BOSS : Color = (226, 220, 212)
    REGEN : Color = (196, 52, 52)
    FOG : tuple[int, int, int] = (232, 226, 214)
    REGEN_PHASES : frozenset[str] = frozenset({"susurros", "regeneracion"})

    health : Health
    boss : BossReadout | None
    threshold : float

    def __init__(self, health : Health, boss : BossReadout | None = None, threshold : float = 0.5) -> None:
        self.health = health
        self.boss = boss
        self.threshold = threshold

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self._draw_health(renderer)
        if self.boss is not None:
            self._draw_boss(renderer, self.boss)
            if self.boss.fade > 0:
                alpha = round(255 * min(self.boss.fade, 1.0))
                renderer.fill_rect(Rect(0, 0, int(renderer.size.x), int(renderer.size.y)), (*self.FOG, alpha))

    def _draw_health(self, renderer : Renderer) -> None:
        for index in range(round(self.health.maximum)):
            x = self.MARGIN + index * (self.PIP + self.PIP_GAP)
            box = Rect(x, self.MARGIN, self.PIP, self.PIP)
            renderer.fill_rect(box.inflate(4, 4), self.OUTLINE)
            renderer.fill_rect(box, self.FULL if index < self.health.current else self.EMPTY)

    def _draw_boss(self, renderer : Renderer, boss : BossReadout) -> None:
        fraction = max(0.0, min(1.0, boss.boss_fraction))
        if fraction <= 0:
            return
        width, height = self.BAR_SIZE
        x = round((renderer.size.x - width) / 2)
        y = round(renderer.size.y - self.BAR_BOTTOM - height)
        frame = Rect(x, y, width, height)
        renderer.fill_rect(frame.inflate(6, 6), self.OUTLINE)
        renderer.fill_rect(frame, self.EMPTY)
        color = self.REGEN if boss.phase in self.REGEN_PHASES else self.BOSS
        renderer.fill_rect(Rect(x, y, round(width * fraction), height), color)
        marker = x + round(width * self.threshold)
        renderer.fill_rect(Rect(marker - 1, y - 5, 2, height + 10), self.FULL)
