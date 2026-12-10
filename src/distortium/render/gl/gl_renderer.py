from __future__ import annotations

from dataclasses import dataclass
from typing import override

import pygame
from OpenGL import GL
from pygame import Rect, Surface, Vector2

from distortium.render.blend_mode import BlendMode
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.gl.gl_state_cache import GLStateCache
from distortium.render.gl.gl_texture import GLTextureCache, TextureRegion
from distortium.render.gl.render_target import RenderTarget, ScreenPass
from distortium.render.gl.shader_program import ShaderProgram
from distortium.render.gl.shader_sources import ShaderSources
from distortium.render.gl.sprite_batch import SpriteBatch
from distortium.render.gl.sprite_quad import SpriteQuad, Tint
from distortium.render.renderer import Color, Renderer
from distortium.render.texture import Texture
from distortium.shared.config import Config


@dataclass(slots=True)
class FrameStats:
    '''Números del último frame terminado (para medir el batching).'''
    draw_calls : int = 0        # glDrawElements de sprites (no cuenta la pasada de presentación)
    sprites : int = 0           # quads dibujados (sprites + fill_rect)
    textures : int = 0          # texturas de GPU creadas hasta ahora


class GLRenderer(Renderer):
    '''Backend por GPU: OpenGL 3.3 core vía PyOpenGL (shaders, VAO/VBO; sin pipeline fijo).

    Es una de las implementaciones del puente ``Renderer`` (patrón Bridge/Strategy) y actúa como
    fachada (patrón Facade) de las piezas del paquete ``render.gl``:
    - ``GLStateCache``: evita repetir cambios de estado de OpenGL.
    - ``GLTextureCache``: sube las imágenes a la GPU la primera vez que se dibujan.
    - ``SpriteQuad`` + ``SpriteBatch``: geometría de cada sprite y agrupado en pocas llamadas.
    - ``RenderTarget`` + ``ScreenPass``: el frame se dibuja fuera de pantalla y se presenta al
      final (el lugar donde se enchufará el post-procesado).

    Transformaciones: la de modelo de cada sprite se resuelve en sus vértices (``SpriteQuad``);
    la vista (``Renderer.view``) y la proyección son uniforms ``mat3`` del vertex shader. Cambiar
    la vista vacía antes el lote pendiente, así lo ya dibujado conserva la vista anterior.

    Color con alfa premultiplicado en todo el pipeline (ver ``ShaderSources``). Las texturas se
    filtran según ``Config.TEXTURE_FILTER``.

    Las texturas de GPU de una ``Surface`` que deja de existir se liberan al empezar el frame
    siguiente (``GLTextureCache.collect``).
    '''

    BACKEND : str = "opengl"
    GL_VERSION : tuple[int, int] = (3, 3)
    WINDOW_FLAGS : int = pygame.OPENGL | pygame.DOUBLEBUF

    stats : FrameStats
    _size : Vector2
    _window_size : tuple[int, int]
    _state : GLStateCache
    _textures : GLTextureCache
    _sprite_program : ShaderProgram
    _batch : SpriteBatch
    _frame : RenderTarget
    _present : ScreenPass
    _white_surface : Surface        # textura de 1x1 blanca que usa fill_rect
    _white : TextureRegion
    _closed : bool

    def __init__(self, width : int, height : int, caption : str = "") -> None:
        super().__init__()
        GLRenderer._request_context(self.GL_VERSION)
        pygame.display.set_mode((width, height), self.WINDOW_FLAGS)
        pygame.display.set_caption(caption)
        self._size = Vector2(width, height)
        self._window_size = pygame.display.get_window_size()
        self.stats = FrameStats()
        self._closed = False

        self._state = GLStateCache()
        self._textures = GLTextureCache(self._state, Config.TEXTURE_FILTER)

        self._sprite_program = ShaderProgram(ShaderSources.SPRITE_VERTEX, ShaderSources.SPRITE_FRAGMENT)
        self._sprite_program.use()
        self._sprite_program.set_int("u_texture", 0)
        self._sprite_program.set_mat3("u_projection", Matrix3.orthographic(width, height))
        self._sprite_program.set_mat3("u_view", self.view)

        self._batch = SpriteBatch(self._state)
        self._frame = RenderTarget(width, height, self._state)
        self._present = ScreenPass(ShaderProgram(ShaderSources.SCREEN_VERTEX, ShaderSources.PRESENT_FRAGMENT))

        self._white_surface = Surface((1, 1), pygame.SRCALPHA)
        self._white_surface.fill((255, 255, 255, 255))
        self._white = self._textures.region_for(self._white_surface)

        GL.glActiveTexture(GL.GL_TEXTURE0)
        GL.glDisable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_CULL_FACE)       # el espejo invierte el sentido de los triángulos

    @property
    @override
    def size(self) -> Vector2:
        return Vector2(self._size)

    @override
    def _apply_view(self, matrix : Matrix3) -> None:
        self._batch.flush()                 # lo pendiente se dibuja con la vista anterior
        self._sprite_program.use()
        self._sprite_program.set_mat3("u_view", matrix)

    @override
    def begin_frame(self, clear_color : Color) -> None:
        # Seguro aquí: el frame anterior ya se dibujó, ningún lote usa texturas muertas
        self._textures.collect()
        self._batch.reset_stats()
        self._frame.bind()
        GL.glClearColor(clear_color[0] / 255, clear_color[1] / 255, clear_color[2] / 255, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glEnable(GL.GL_BLEND)
        self._sprite_program.use()
        self._batch.bind()

    @override
    def draw(
            self,
            image : Surface | Texture,
            position : Vector2,
            *,
            angle : float = 0.0,
            scale : float = 1.0,
            flip_x : bool = False,
            flip_y : bool = False,
            alpha : int = 255,
            blend : BlendMode = BlendMode.NORMAL,
            tint : Color | None = None
        ) -> None:
        rgb, alpha = Renderer._resolve_tint(tint, alpha)
        if alpha <= 0:
            return
        region : TextureRegion = Texture.of(image).handle(self.BACKEND, self._textures.region_for)
        quad = SpriteQuad.build(
            region, position.x, position.y, angle, scale, flip_x, flip_y,
            GLRenderer._vertex_tint(rgb, alpha / 255)
        )
        self._batch.add(region.texture, blend, quad)

    @override
    def fill_rect(self, rect : Rect, color : Color) -> None:
        rect = Rect(rect)
        if rect.width <= 0 or rect.height <= 0:
            return
        opacity = (color[3] if len(color) == 4 else 255) / 255
        if opacity <= 0:
            return
        tint = GLRenderer._vertex_tint((color[0], color[1], color[2]), opacity)
        white = self._white
        quad = SpriteQuad.axis_aligned(rect.left, rect.top, rect.right, rect.bottom, white.u0, white.v0, white.u1, white.v1, tint)
        self._batch.add(white.texture, BlendMode.NORMAL, quad)

    @override
    def end_frame(self) -> None:
        self._batch.flush()
        self.stats = FrameStats(self._batch.draw_calls, self._batch.quads, self._textures.count)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
        GL.glViewport(0, 0, *self._window_size)
        GL.glDisable(GL.GL_BLEND)
        self._present.draw(self._frame.texture_id, self._state)
        pygame.display.flip()

    @override
    def screenshot(self) -> Surface:
        self._batch.flush()
        return self._frame.read_pixels()

    @override
    def close(self) -> None:
        '''Libera todo lo creado en la GPU. Debe llamarse con la ventana todavía abierta.'''
        if self._closed:
            return
        self._closed = True
        self.clear_text_cache()
        self._batch.release()
        self._sprite_program.release()
        self._present.release()
        self._frame.release(self._state)
        self._textures.release_all()
        # Las Texture guardan regiones de texturas que ya no existen: se olvidan
        Texture.discard_backend(self.BACKEND)

    @staticmethod
    def _vertex_tint(rgb : tuple[int, int, int] | None, opacity : float) -> Tint:
        '''Color por vértice de un quad: ``rgb`` (0-255, ``None`` = blanco) premultiplicado por
        ``opacity`` (0-1), la convención de todo el pipeline (ver ``ShaderSources``).'''
        if rgb is None:
            return (opacity, opacity, opacity, opacity)
        return (rgb[0] / 255 * opacity, rgb[1] / 255 * opacity, rgb[2] / 255 * opacity, opacity)

    @staticmethod
    def _request_context(version : tuple[int, int]) -> None:
        '''Pide un contexto core de la versión dada (antes de crear la ventana).'''
        major, minor = version
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, major)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, minor)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE)
        # macOS solo da contextos core "forward compatible"; en el resto no cambia nada
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_FLAGS, pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)
