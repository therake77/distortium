from distortium.shared.config import Config
from typing import Any

import pygame
from pygame import Surface
from pygame.time import Clock


class Game:

    running : bool
    clock : Clock
    screen : Surface
    
    def __init__(self) -> None:
        self.running = False
        self.clock = Clock()
        pygame.init()

    def run(self):
        self.screen = pygame.display.set_mode((Config.W_WIDTH,Config.W_HEIGHT))
        self.running = True
        while(self.running):
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self.running = False

            self.screen.fill((255,0,0))

            #draw something here
            
            pygame.display.flip()
            self.clock.tick(Config.FPS)
            
            

            
            

            