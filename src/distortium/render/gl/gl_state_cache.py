from __future__ import annotations

from typing import ClassVar

from OpenGL import GL

from distortium.render.blend_mode import BlendMode


class GLStateCache:
    '''Copia en Python del estado de OpenGL que cambia seguido (textura enlazada, modo de mezcla).

    Cada llamada de PyOpenGL cuesta tiempo de CPU, así que antes de cambiar un estado se mira si
    ya está puesto. Todo el backend enlaza texturas y cambia la mezcla a través de esta clase;
    si alguien toca ese estado por fuera, debe llamar a ``invalidate``.

    ``BLEND_FUNCS`` traduce cada ``BlendMode`` a factores de ``glBlendFunc`` (mismo papel que
    ``PygameRenderer.BLEND_FLAGS``). Suponen alfa premultiplicado (ver ``ShaderSources``):
    - NORMAL:   dst = src + dst * (1 - a)                -> mezcla por alfa
    - ADD:      dst = src + dst                           -> suma, ponderada por el alfa de src
    - MULTIPLY: dst = dst * src.rgb + dst * (1 - a)       -> multiplica donde src es opaco
    '''

    BLEND_FUNCS : ClassVar[dict[BlendMode, tuple[int, int]]] = {
        BlendMode.NORMAL: (GL.GL_ONE, GL.GL_ONE_MINUS_SRC_ALPHA),
        BlendMode.ADD: (GL.GL_ONE, GL.GL_ONE),
        BlendMode.MULTIPLY: (GL.GL_DST_COLOR, GL.GL_ONE_MINUS_SRC_ALPHA),
    }

    _texture_id : int | None
    _blend : BlendMode | None

    def __init__(self) -> None:
        self._texture_id = None
        self._blend = None

    def bind_texture(self, texture_id : int) -> None:
        '''Enlaza ``texture_id`` en la unidad 0 (la única que usa el backend).'''
        if texture_id != self._texture_id:
            GL.glBindTexture(GL.GL_TEXTURE_2D, texture_id)
            self._texture_id = texture_id

    def forget_texture(self, texture_id : int) -> None:
        '''Avisa que ``texture_id`` se borró: OpenGL puede reutilizar ese número para otra.'''
        if texture_id == self._texture_id:
            self._texture_id = None

    def use_blend(self, mode : BlendMode) -> None:
        if mode is not self._blend:
            GL.glBlendFunc(*self.BLEND_FUNCS[mode])
            self._blend = mode

    def invalidate(self) -> None:
        '''Olvida lo recordado: la próxima petición vuelve a llamar a OpenGL.'''
        self._texture_id = None
        self._blend = None
