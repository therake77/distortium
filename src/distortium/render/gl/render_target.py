from __future__ import annotations

import ctypes

import pygame
from OpenGL import GL
from pygame import Surface

from distortium.render.gl.gl_state_cache import GLStateCache
from distortium.render.gl.shader_program import ShaderProgram


class RenderTarget:
    '''Framebuffer fuera de pantalla (FBO) con una textura de color RGBA8.

    El juego dibuja aquí y no directo en la ventana. Ventajas: su contenido sigue disponible
    después de ``display.flip`` (para ``screenshot``) y es la entrada natural de un futuro
    post-procesado: varios ``RenderTarget`` encadenados con ``ScreenPass``.
    '''

    framebuffer_id : int
    texture_id : int
    width : int
    height : int

    def __init__(self, width : int, height : int, state : GLStateCache) -> None:
        self.width = width
        self.height = height

        self.texture_id = GL.glGenTextures(1)
        state.bind_texture(self.texture_id)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_NEAREST)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, width, height, 0, GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, None)

        self.framebuffer_id = GL.glGenFramebuffers(1)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self.framebuffer_id)
        GL.glFramebufferTexture2D(GL.GL_FRAMEBUFFER, GL.GL_COLOR_ATTACHMENT0, GL.GL_TEXTURE_2D, self.texture_id, 0)
        status = GL.glCheckFramebufferStatus(GL.GL_FRAMEBUFFER)
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, 0)
        if status != GL.GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError(f"[RenderTarget]: framebuffer incompleto (estado 0x{status:x})")

    def bind(self) -> None:
        '''Dibujar desde ahora en este destino (también ajusta el viewport).'''
        GL.glBindFramebuffer(GL.GL_FRAMEBUFFER, self.framebuffer_id)
        GL.glViewport(0, 0, self.width, self.height)

    def read_pixels(self) -> Surface:
        '''Copia el contenido a una ``Surface`` RGB con la orientación de pygame (fila 0 arriba).'''
        buffer = (ctypes.c_ubyte * (self.width * self.height * 3))()
        GL.glBindFramebuffer(GL.GL_READ_FRAMEBUFFER, self.framebuffer_id)
        GL.glPixelStorei(GL.GL_PACK_ALIGNMENT, 1)
        GL.glReadPixels(0, 0, self.width, self.height, GL.GL_RGB, GL.GL_UNSIGNED_BYTE, buffer)
        # OpenGL entrega primero la fila de abajo: se invierte al crear la Surface
        return pygame.image.frombytes(bytes(buffer), (self.width, self.height), "RGB", True)

    def release(self, state : GLStateCache) -> None:
        if self.framebuffer_id:
            GL.glDeleteFramebuffers(1, [self.framebuffer_id])
            GL.glDeleteTextures([self.texture_id])
            state.forget_texture(self.texture_id)
            self.framebuffer_id = self.texture_id = 0


class ScreenPass:
    '''Pasada de pantalla completa: dibuja una textura de origen con un programa de shaders.

    Hoy hay una sola, la de presentación (copia el ``RenderTarget`` del frame a la ventana). Es
    también la pieza de los efectos futuros (niebla, distorsión, viñeta...): cada efecto sería un
    ``ScreenPass`` con su propio fragment shader, encadenados entre ``RenderTarget``s
    (ping-pong) antes del de presentación. El destino lo elige quien llama (framebuffer enlazado).
    '''

    program : ShaderProgram
    _vao : int

    def __init__(self, program : ShaderProgram) -> None:
        self.program = program
        self.program.use()
        self.program.set_int("u_source", 0)
        # El triángulo sale de gl_VertexID, pero el perfil core exige un VAO enlazado igual
        self._vao = GL.glGenVertexArrays(1)

    def draw(self, source_texture_id : int, state : GLStateCache) -> None:
        self.program.use()
        GL.glBindVertexArray(self._vao)
        state.bind_texture(source_texture_id)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)

    def release(self) -> None:
        self.program.release()
        if self._vao:
            GL.glDeleteVertexArrays(1, [self._vao])
            self._vao = 0
