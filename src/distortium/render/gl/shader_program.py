from __future__ import annotations

import ctypes

from OpenGL import GL

from distortium.render.geometry.matrix3 import Matrix3


class ShaderProgram:
    '''Programa de shaders GLSL ya compilado y enlazado.

    Encapsula la compilación (con mensajes de error legibles), la búsqueda de uniforms (cacheada:
    preguntarle a OpenGL por nombre cuesta una llamada) y la liberación del programa.
    '''

    program_id : int
    _uniforms : dict[str, int]

    def __init__(self, vertex_source : str, fragment_source : str) -> None:
        shaders = [
            ShaderProgram._compile(GL.GL_VERTEX_SHADER, vertex_source),
            ShaderProgram._compile(GL.GL_FRAGMENT_SHADER, fragment_source),
        ]
        try:
            self.program_id = ShaderProgram._link(shaders)
        finally:
            # Una vez enlazados (o si falló el enlace) los shaders sueltos ya no hacen falta
            for shader in shaders:
                GL.glDeleteShader(shader)
        self._uniforms = {}

    def use(self) -> None:
        GL.glUseProgram(self.program_id)

    def set_int(self, name : str, value : int) -> None:
        '''Fija un uniform entero (o sampler). El programa debe estar en uso.'''
        GL.glUniform1i(self._location(name), value)

    def set_vec2(self, name : str, x : float, y : float) -> None:
        '''Fija un uniform ``vec2``. El programa debe estar en uso.'''
        GL.glUniform2f(self._location(name), x, y)

    def set_mat3(self, name : str, matrix : Matrix3) -> None:
        '''Fija un uniform ``mat3`` (orden por columnas). El programa debe estar en uso.'''
        values = matrix.to_array()
        GL.glUniformMatrix3fv(self._location(name), 1, GL.GL_FALSE, (ctypes.c_float * len(values)).from_buffer(values))

    def release(self) -> None:
        if self.program_id:
            GL.glDeleteProgram(self.program_id)
            self.program_id = 0

    def _location(self, name : str) -> int:
        location = self._uniforms.get(name)
        if location is None:
            location = GL.glGetUniformLocation(self.program_id, name)
            if location < 0:
                raise KeyError(f"[ShaderProgram]: el uniform '{name}' no existe (o el compilador lo descartó)")
            self._uniforms[name] = location
        return location

    @staticmethod
    def _compile(kind : int, source : str) -> int:
        shader = GL.glCreateShader(kind)
        GL.glShaderSource(shader, source)
        GL.glCompileShader(shader)
        if not GL.glGetShaderiv(shader, GL.GL_COMPILE_STATUS):
            log = ShaderProgram._text(GL.glGetShaderInfoLog(shader))
            GL.glDeleteShader(shader)
            stage = "vertex" if kind == GL.GL_VERTEX_SHADER else "fragment"
            raise RuntimeError(f"[ShaderProgram]: error compilando el {stage} shader:\n{log}")
        return shader

    @staticmethod
    def _link(shaders : list[int]) -> int:
        program = GL.glCreateProgram()
        for shader in shaders:
            GL.glAttachShader(program, shader)
        GL.glLinkProgram(program)
        for shader in shaders:
            GL.glDetachShader(program, shader)
        if not GL.glGetProgramiv(program, GL.GL_LINK_STATUS):
            log = ShaderProgram._text(GL.glGetProgramInfoLog(program))
            GL.glDeleteProgram(program)
            raise RuntimeError(f"[ShaderProgram]: error enlazando el programa:\n{log}")
        return program

    @staticmethod
    def _text(log : bytes | str) -> str:
        return log.decode(errors="replace") if isinstance(log, bytes) else log
