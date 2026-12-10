

from pathlib import Path

import pygame
from pygame import Surface


class AssetManager:

    root : Path
    image_cache : dict[str,Surface]
    sheets_cache : dict[tuple[str,int,int],list[list[Surface]]] 

    def __init__(
            self,
            root : Path
        ) -> None:
        self.root = root
        self.image_cache = {}
        self.sheets_cache = {}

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