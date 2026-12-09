from distortium.render.pygame_renderer import PygameRenderer
from distortium.render.renderer import Renderer


class RendererFactory:
    '''Crea el renderer según el backend elegido (``Config.RENDER_BACKEND``).'''

    @staticmethod
    def create(backend : str, width : int, height : int, caption : str = "") -> Renderer:
        if backend == PygameRenderer.BACKEND:
            return PygameRenderer(width, height, caption)
        if backend == "opengl":
            # Import diferido: PyOpenGL solo se carga si se elige este backend
            from distortium.render.gl.gl_renderer import GLRenderer
            return GLRenderer(width, height, caption)
        raise ValueError(f"[RendererFactory]: backend desconocido '{backend}'")
