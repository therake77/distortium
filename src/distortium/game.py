import pygame
from pygame import Vector2
from pygame.time import Clock

from distortium.audio.music_player import MusicPlayer
from distortium.audio.sound_library import SoundLibrary
from distortium.challenges.records import ChallengeRecords
from distortium.input.input_state import InputState
from distortium.render.renderer import Renderer
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.game_flow import GameFlow
from distortium.scenes.game_session import GameSession
from distortium.scenes.progression import Progression
from distortium.scenes.scene_manager import SceneManager
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config


class Game:
    '''La ventana y el bucle principal: eventos globales -> pasos fijos -> dibujo.

    Lo que se juega vive en las escenas (``SceneManager``): ``Game`` no sabe de niveles ni de cámaras.
    Al construirse arma la partida (``GameFlow``, la raíz de composición) y arranca en
    ``Config.START_SCENE`` (el menú principal, o un nivel directo para desarrollar).

    Cerrar la ventana sale del juego; Esc ya no: es "volver" en los menús y la pausa en el juego. Salir
    del menú principal llega aquí por ``GameFlow.on_quit`` (``stop``).

    ``records``: los registros del modo desafío; por defecto los de ``Config.RECORDS_PATH`` (las pruebas
    pasan unos en una carpeta temporal).

    Sonido: carga de antemano los efectos (``SoundLibrary``) y crea la música (``music``), que se la pasa
    a ``GameFlow`` y avanza una vez por frame con el tiempo real.
    '''

    CAPTION : str = "Distortium | A/D mover, W/S apuntar, Espacio saltar, clic izq. atacar, clic der. parry | Teclado: flechas, Z saltar, X atacar, C parry | Shift izq./V dash | Abajo + saltar: bajar de plataforma | Esc: pausa"
    CLEAR_COLOR : tuple[int, int, int] = (12, 10, 14)

    running : bool
    clock : Clock
    renderer : Renderer         # crea la ventana; el backend sale de Config.RENDER_BACKEND
    assets : AssetManager
    input : InputState          # lo actualiza la escena activa, una vez por paso fijo
    scenes : SceneManager
    flow : GameFlow
    music : MusicPlayer
    accumulator : float         # tiempo real pendiente de simular (s)

    def __init__(self, records : ChallengeRecords | None = None) -> None:
        self.running = False
        self.clock = Clock()
        self.accumulator = 0.0
        pygame.init()
        self.renderer = RendererFactory.create(Config.RENDER_BACKEND, Config.W_WIDTH, Config.W_HEIGHT, self.CAPTION)
        # El AssetManager convierte las imágenes con convert_alpha(): necesita la ventana ya creada
        self.assets = AssetManager(Config.ASSETS_DIR)
        self.input = InputState()
        self.scenes = SceneManager()
        self.music = MusicPlayer.create(Config.ASSETS_DIR)
        SoundLibrary.shared().preload()
        progression = Progression(Config.LEVEL_ORDER)
        self.flow = GameFlow(
            self.scenes, self.assets, self.input, Vector2(Config.W_WIDTH, Config.W_HEIGHT),
            GameSession(progression.first), progression, GameOverPolicy(),
            records if records is not None else ChallengeRecords(),
            TextCache(Config.ASSETS_DIR / Config.UI_FONT if Config.UI_FONT is not None else None),
            self.stop,
            self.music
        )
        self.flow.start(Config.START_SCENE)
        self.music.start()
        self.scenes.take_loaded()

    def run(self) -> None:
        self.running = True
        self.clock.tick()       # descarta el tiempo que tardó la carga: no cuenta como frame
        try:
            while self.running:
                frame_time = self.clock.tick(Config.FPS) / 1000.0
                self.handle_events()
                self.update(frame_time)
                self.music.update(frame_time)
                self.draw()
        finally:
            self.music.stop()
            # Antes de pygame.quit: liberar la GPU necesita la ventana (y su contexto) vivos
            self.renderer.close()
            pygame.quit()

    def stop(self) -> None:
        '''Termina el bucle al final del frame (Salir del menú principal).'''
        self.running = False

    def handle_events(self) -> None:
        '''Los eventos globales (cerrar la ventana) se resuelven aquí; el resto va a la escena activa.'''
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            else:
                self.scenes.handle_event(event)

    def update(self, frame_time : float) -> int:
        '''Avanza la simulación en pasos fijos de ``Config.FIXED_DT`` y devuelve cuántos dio.

        El tiempo real del frame se acumula y se consume de a un paso fijo, así la física no
        depende de los FPS. El tope ``MAX_FRAME_TIME`` evita la "espiral de la muerte": si un
        frame tarda demasiado (ventana arrastrada, pausa del depurador) se pierde ese tiempo
        en vez de intentar recuperarlo con cientos de pasos seguidos.

        Si en este frame se construyó una escena nueva (con la pantalla cubierta por un fundido),
        el tiempo que tardó la carga se descarta, como al arrancar.
        '''
        self.accumulator += min(frame_time, Config.MAX_FRAME_TIME)
        steps = 0
        while self.accumulator >= Config.FIXED_DT:
            self.scenes.update(Config.FIXED_DT)
            self.accumulator -= Config.FIXED_DT
            steps += 1
        if self.scenes.take_loaded():
            self.clock.tick()
        return steps

    def draw(self) -> None:
        '''Dibuja una vez por frame, con el estado del último paso de simulación.'''
        self.renderer.begin_frame(self.CLEAR_COLOR)
        self.scenes.draw(self.renderer)
        self.renderer.end_frame()
