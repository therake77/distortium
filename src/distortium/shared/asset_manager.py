

from pathlib import Path

from pygame import Surface
from pygame.mixer import Sound
import pygame

from distortium.shared.config import Config


class AssetManager:

    root : Path
    image_cache : dict[str,Surface]
    sheets_cache : dict[tuple[str,int,int],list[list[Surface]]] 
    sound_cache : dict[str, Sound | None]

    def __init__(
            self,
            root : Path
        ) -> None:
        self.root = root
        self.image_cache = {}
        self.sheets_cache = {}
        self.sound_cache = {}

    def load_image(self, name):
        '''Loads an image given its name. Ensure to include MIME type in ``name`` '''
        if name not in self.image_cache:
            '''cache miss'''
            self.image_cache[name] = pygame.image.load(self.root / name).convert_alpha()
        return self.image_cache[name]

    def load_sheet(self, name : str, cell_w : int, cell_h : int):
        key = (name, cell_w, cell_h)
        if key not in self.sheets_cache:
            img = self.load_image(name)
            self.sheets_cache[key] = [
                [
                    img.subsurface((c * cell_w, r * cell_h, cell_w, cell_h))
                    for c in range(img.get_width() // cell_w) 
                ]
                
                for r in range(img.get_height() // cell_h)
            ]
        return self.sheets_cache[key]

    def load_sound(self, name : str) -> Sound | None:
        '''Carga un sonido (``name`` con extensión, relativo a la carpeta de assets) una sola vez.

        Devuelve ``None`` si el audio está apagado (``Config.AUDIO_ENABLED``), si no hay salida de audio
        (pruebas sin ventana, sin placa de sonido) o si el archivo no se puede leer: quien lo use
        simplemente no suena, igual que ``ToneSynth`` sin audio.
        '''
        if name not in self.sound_cache:
            self.sound_cache[name] = self._read_sound(name)
        return self.sound_cache[name]

    def _read_sound(self, name : str) -> Sound | None:
        if not Config.AUDIO_ENABLED:
            return None
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init()
            if pygame.mixer.get_num_channels() != Config.SFX_CHANNELS:
                pygame.mixer.set_num_channels(Config.SFX_CHANNELS)
            path = self.root / name
            if not path.is_file():
                raise FileNotFoundError(path)
            return Sound(file=str(path))
        except (pygame.error, OSError) as error:
            print(f"[AssetManager]: no se pudo cargar el sonido {name!r}: {error}")
            return None
