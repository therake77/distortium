import pygame
from pygame import Vector2
from pygame.time import Clock

from distortium.camera.behaviors import CameraBounds
from distortium.camera.camera import Camera
from distortium.input.input_state import InputState
from distortium.levels.level import Level
from distortium.levels.level_registry import LevelRegistry
from distortium.render.renderer import Renderer
from distortium.render.renderer_factory import RendererFactory
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class Game:

    CAPTION : str = "Distortium | Flechas o A/D: mover | Arriba, W o Z: saltar | Espacio: parry | X o J: atacar | Abajo + Z: bajar de plataforma | Esc: salir"
    CLEAR_COLOR : tuple[int, int, int] = (12, 10, 14)

    running : bool
    clock : Clock
    renderer : Renderer         # crea la ventana; el backend sale de Config.RENDER_BACKEND
    assets : AssetManager
    input : InputState          # se actualiza una vez por paso fijo, antes del mundo
    level : Level               # escena actual; sale de Config.START_LEVEL
    camera : Camera
    accumulator : float         # tiempo real pendiente de simular (s)

    def __init__(self) -> None:
        self.running = False
        self.clock = Clock()
        self.accumulator = 0.0
        pygame.init()
        self.renderer = RendererFactory.create(Config.RENDER_BACKEND, Config.W_WIDTH, Config.W_HEIGHT, self.CAPTION)
        # El AssetManager convierte las imágenes con convert_alpha(): necesita la ventana ya creada
        self.assets = AssetManager(Config.ASSETS_DIR)
        self.input = InputState()
        self.level = LevelRegistry.create(Config.START_LEVEL, self.assets, self.input)
        self.camera = Camera(
            Vector2(Config.W_WIDTH, Config.W_HEIGHT),
            bounds=CameraBounds(self.level.bounds)
        )
        self.camera.follow(self.level.player)

    def run(self) -> None:
        self.running = True
        self.clock.tick()       # descarta el tiempo que tardó la carga: no cuenta como frame
        try:
            while self.running:
                frame_time = self.clock.tick(Config.FPS) / 1000.0
                self.handle_events()
                self.update(frame_time)
                self.draw()
        finally:
            # Antes de pygame.quit: liberar la GPU necesita la ventana (y su contexto) vivos
            self.renderer.close()
            pygame.quit()

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.running = False

    def update(self, frame_time : float) -> int:
        '''Avanza la simulación en pasos fijos de ``Config.FIXED_DT`` y devuelve cuántos dio.

        El tiempo real del frame se acumula y se consume de a un paso fijo, así la física no
        depende de los FPS. El tope ``MAX_FRAME_TIME`` evita la "espiral de la muerte": si un
        frame tarda demasiado (ventana arrastrada, pausa del depurador) se pierde ese tiempo
        en vez de intentar recuperarlo con cientos de pasos seguidos.
        '''
        self.accumulator += min(frame_time, Config.MAX_FRAME_TIME)
        steps = 0
        while self.accumulator >= Config.FIXED_DT:
            self.input.update()                     # pressed/released se calculan respecto al paso anterior
            self.level.world.update(Config.FIXED_DT)
            self.camera.shake.add(self.level.world.take_trauma())
            self.camera.update(Config.FIXED_DT)     # después del mundo: sigue la posición ya resuelta
            self.accumulator -= Config.FIXED_DT
            steps += 1
        return steps

    def draw(self) -> None:
        '''Dibuja una vez por frame, con el estado del último paso de simulación.'''
        self.renderer.begin_frame(self.CLEAR_COLOR)
        # camera.offset ya viene en enteros: fondo, suelo y entidades se redondean igual
        self.level.world.draw(self.renderer, self.camera.offset)
        self.renderer.end_frame()
