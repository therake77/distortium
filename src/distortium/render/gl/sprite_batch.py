from __future__ import annotations

import ctypes
from array import array

from OpenGL import GL

from distortium.render.blend_mode import BlendMode
from distortium.render.gl.gl_state_cache import GLStateCache
from distortium.render.gl.gl_texture import GLTexture


class SpriteBatch:
    '''Agrupa sprites para dibujarlos con pocas llamadas a OpenGL (batching).

    Los quads consecutivos que comparten textura y modo de mezcla se acumulan en un ``array``
    de floats en la CPU. El lote se vacía (sube los vértices y hace UN ``glDrawElements``)
    cuando cambia la textura o la mezcla, cuando se llena o cuando se llama a ``flush`` (fin del
    frame, captura). El orden de dibujo se conserva: solo se agrupan sprites seguidos.

    Formato de vértice: ``(x, y, u, v, r, g, b, a)`` en floats (ver ``SpriteQuad``). Los
    índices de los triángulos son siempre los mismos, así que se suben una sola vez.

    Se asume que el programa de sprites y el VAO del lote están en uso al vaciarlo (lo hace
    ``GLRenderer.begin_frame``).
    '''

    MAX_QUADS : int = 4096                   # con índices de 16 bits: 4096 * 4 vértices < 65536
    FLOATS_PER_VERTEX : int = 8
    FLOATS_PER_QUAD : int = 4 * FLOATS_PER_VERTEX
    INDICES_PER_QUAD : int = 6
    FLOAT_SIZE : int = ctypes.sizeof(ctypes.c_float)

    draw_calls : int             # glDrawElements hechos desde el último reset_stats
    quads : int                  # sprites dibujados desde el último reset_stats
    _state : GLStateCache
    _vao : int
    _vbo : int
    _ebo : int
    _vertices : array
    _texture : GLTexture | None
    _blend : BlendMode

    def __init__(self, state : GLStateCache) -> None:
        self._state = state
        self._vertices = array("f")
        self._texture = None
        self._blend = BlendMode.NORMAL
        self.draw_calls = 0
        self.quads = 0

        self._vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._vao)

        self._vbo = GL.glGenBuffers(1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo)
        stride = self.FLOATS_PER_VERTEX * self.FLOAT_SIZE
        self._attribute(0, 2, stride, 0)        # a_position
        self._attribute(1, 2, stride, 2)        # a_uv
        self._attribute(2, 4, stride, 4)        # a_color

        # El EBO queda registrado en el VAO
        self._ebo = GL.glGenBuffers(1)
        GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, self._ebo)
        indices = SpriteBatch._quad_indices(self.MAX_QUADS)
        GL.glBufferData(
            GL.GL_ELEMENT_ARRAY_BUFFER, len(indices) * indices.itemsize,
            SpriteBatch._pointer(indices), GL.GL_STATIC_DRAW
        )

    def bind(self) -> None:
        GL.glBindVertexArray(self._vao)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo)

    def add(self, texture : GLTexture, blend : BlendMode, quad : tuple[float, ...]) -> None:
        '''Suma un quad (32 floats de ``SpriteQuad``) al lote; vacía antes si no puede agruparlo.'''
        if texture is not self._texture or blend is not self._blend:
            self.flush()
            self._texture = texture
            self._blend = blend
        elif len(self._vertices) >= self.MAX_QUADS * self.FLOATS_PER_QUAD:
            self.flush()
        self._vertices.extend(quad)

    def flush(self) -> None:
        '''Dibuja lo acumulado con una sola llamada y deja el lote vacío.'''
        vertices = self._vertices
        if not vertices or self._texture is None:
            return
        quads = len(vertices) // self.FLOATS_PER_QUAD
        self._state.bind_texture(self._texture.texture_id)
        self._state.use_blend(self._blend)
        # glBufferData (y no glBufferSubData) "huérfana" el buffer anterior: el driver da memoria
        # nueva en vez de esperar a que la GPU termine de leer el lote previo
        GL.glBufferData(
            GL.GL_ARRAY_BUFFER, len(vertices) * self.FLOAT_SIZE,
            SpriteBatch._pointer(vertices), GL.GL_STREAM_DRAW
        )
        GL.glDrawElements(GL.GL_TRIANGLES, quads * self.INDICES_PER_QUAD, GL.GL_UNSIGNED_SHORT, ctypes.c_void_p(0))
        del vertices[:]
        self.draw_calls += 1
        self.quads += quads

    def reset_stats(self) -> None:
        self.draw_calls = 0
        self.quads = 0

    def release(self) -> None:
        del self._vertices[:]
        self._texture = None
        if self._vao:
            GL.glDeleteBuffers(2, [self._vbo, self._ebo])
            GL.glDeleteVertexArrays(1, [self._vao])
            self._vao = self._vbo = self._ebo = 0

    @staticmethod
    def _attribute(location : int, components : int, stride : int, first_float : int) -> None:
        GL.glEnableVertexAttribArray(location)
        GL.glVertexAttribPointer(
            location, components, GL.GL_FLOAT, GL.GL_FALSE, stride,
            ctypes.c_void_p(first_float * SpriteBatch.FLOAT_SIZE)
        )

    @staticmethod
    def _quad_indices(quads : int) -> array:
        '''Dos triángulos por quad: (0, 1, 2) y (2, 3, 0) sobre sus 4 vértices.'''
        indices = array("H")
        for quad in range(quads):
            first = quad * 4
            indices.extend((first, first + 1, first + 2, first + 2, first + 3, first))
        return indices

    @staticmethod
    def _pointer(data : array) -> ctypes.c_void_p:
        '''Puntero a los datos de ``data`` sin copiarlos (el array no debe cambiar de tamaño mientras se usa).'''
        return ctypes.c_void_p(data.buffer_info()[0])
