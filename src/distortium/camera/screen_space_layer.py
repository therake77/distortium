from typing import override

from pygame import Vector2

from distortium.render.renderer import Renderer
from distortium.world.background.background_layer import BackgroundLayer


class ScreenSpaceLayer(BackgroundLayer):
    '''Capa invisible que vuelve a la vista identidad: todo lo que se dibuja después (la interfaz del mundo)
    queda en espacio de pantalla aunque el mundo se haya dibujado con zoom. Va primera en ``World.hud``.'''

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        renderer.reset_view()
