from __future__ import annotations

import weakref
from dataclasses import dataclass
from typing import ClassVar

import pygame
from OpenGL import GL
from pygame import Surface

from distortium.render.gl.gl_state_cache import GLStateCache


class GLTexture:
    '''Una textura 2D en la GPU: RGBA8 con alfa premultiplicado.

    Las filas se suben en el orden de pygame (la fila 0 es la de arriba), así que la coordenada
    ``v = 0`` es el borde SUPERIOR de la imagen: no hay que invertir nada al dibujar.
    '''

    texture_id : int
    width : int
    height : int

    def __init__(self, texture_id : int, width : int, height : int) -> None:
        self.texture_id = texture_id
        self.width = width
        self.height = height

    @classmethod
    def upload(cls, surface : Surface, filter_mode : int, state : GLStateCache) -> GLTexture:
        '''Crea la textura con el contenido de ``surface`` y el filtrado indicado.'''
        width, height = surface.get_size()
        texture = cls(GL.glGenTextures(1), width, height)
        state.bind_texture(texture.texture_id)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, filter_mode)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, filter_mode)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
        GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexImage2D(
            GL.GL_TEXTURE_2D, 0, GL.GL_RGBA8, width, height, 0,
            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, GLTexture._pixels(surface)
        )
        return texture

    def update(self, surface : Surface, state : GLStateCache) -> None:
        '''Vuelve a subir el contenido de ``surface`` (mismo tamaño que la textura).'''
        state.bind_texture(self.texture_id)
        GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
        GL.glTexSubImage2D(
            GL.GL_TEXTURE_2D, 0, 0, 0, self.width, self.height,
            GL.GL_RGBA, GL.GL_UNSIGNED_BYTE, GLTexture._pixels(surface)
        )

    def release(self, state : GLStateCache) -> None:
        if self.texture_id:
            GL.glDeleteTextures([self.texture_id])
            state.forget_texture(self.texture_id)
            self.texture_id = 0

    @staticmethod
    def _pixels(surface : Surface) -> bytes:
        '''Bytes RGBA de ``surface``, fila de arriba primero, con alfa premultiplicado.

        Si la imagen no tiene alfa por píxel (``convert()``, colorkey) se convierte antes, así el
        colorkey pasa a ser transparencia igual que cuando pygame la dibuja.

        Las subsurfaces se copian primero: en pygame 2.6.1 ``premul_alpha`` lee mal los píxeles
        de una subsurface (ignora su desplazamiento dentro de la hoja).
        '''
        if surface.get_parent() is not None:
            surface = surface.copy()
        if surface.get_bitsize() != 32 or not surface.get_flags() & pygame.SRCALPHA:
            surface = surface.convert_alpha()
        return pygame.image.tobytes(surface.premul_alpha(), "RGBA")


@dataclass(frozen=True, slots=True)
class TextureRegion:
    '''Lo que el backend OpenGL guarda en cada ``Texture``: una textura de GPU y el rectángulo
    (en coordenadas UV, ``v`` hacia abajo) que ocupa la imagen dentro de ella.'''

    texture : GLTexture
    width : int         # tamaño de la imagen en píxeles
    height : int
    u0 : float
    v0 : float
    u1 : float
    v1 : float


class GLTextureCache:
    '''Fábrica perezosa y dueña de todas las texturas de GPU del renderer.

    ``region_for`` es la función que ``GLRenderer`` le pasa a ``Texture.handle``: se llama la
    primera vez que se dibuja cada imagen (patrón Proxy de ``Texture`` + carga perezosa).

    Patrón Flyweight: con filtrado ``nearest`` las subsurfaces de una misma hoja (tiles, cuadros
    de animación de ``AssetManager.load_sheet``) comparten UNA textura de GPU, la de su Surface
    raíz, y cada una recibe solo su región UV. Así la hoja se sube una vez y todos sus sprites
    caen en el mismo lote de dibujo. Con filtrado ``linear`` cada subsurface se sube aparte: el
    filtro mezcla con los texeles vecinos y, en una hoja compartida, "sangrarían" los sprites de
    al lado.

    Si ``region_for`` se vuelve a pedir para una Surface que ya tenía región es porque alguien
    llamó a ``Texture.invalidate`` (dibujó sobre ella): se vuelve a subir su textura.

    Vida de las texturas: la caché NO mantiene vivas las Surfaces (las guarda con referencias
    débiles). Cuando una Surface subida muere, ``weakref.finalize`` encola su textura; borrarla
    en ese instante no es seguro (el recolector puede correr a mitad de un lote que todavía la
    usa), así que se borra en ``collect``, al empezar el frame siguiente. ``release_all`` (al
    cerrar el renderer) borra todas.
    '''

    FILTERS : ClassVar[dict[str, int]] = {
        "nearest": GL.GL_NEAREST,
        "linear": GL.GL_LINEAR,
    }

    _state : GLStateCache
    _filter : int
    _share_parents : bool
    _textures : weakref.WeakKeyDictionary[Surface, GLTexture]   # Surface subida -> su textura (la raíz si se comparte)
    _finalizers : dict[GLTexture, weakref.finalize]             # textura viva -> aviso de muerte de su Surface
    _dead : list[GLTexture]                                     # texturas de Surfaces muertas, a borrar en collect
    _seen : weakref.WeakSet[Surface]                            # Surfaces a las que ya se les dio una región

    def __init__(self, state : GLStateCache, texture_filter : str) -> None:
        if texture_filter not in self.FILTERS:
            raise ValueError(f"[GLTextureCache]: filtro desconocido '{texture_filter}' (usar {list(self.FILTERS)})")
        self._state = state
        self._filter = self.FILTERS[texture_filter]
        self._share_parents = texture_filter == "nearest"
        self._textures = weakref.WeakKeyDictionary()
        self._finalizers = {}
        self._dead = []
        self._seen = weakref.WeakSet()

    @property
    def count(self) -> int:
        '''Cantidad de texturas de GPU vivas (incluye las que esperan ``collect``).'''
        return len(self._finalizers)

    def region_for(self, surface : Surface) -> TextureRegion:
        if self._share_parents:
            source = surface.get_abs_parent()
            offset_x, offset_y = surface.get_abs_offset()
        else:
            source, offset_x, offset_y = surface, 0, 0

        texture = self._textures.get(source)
        if texture is None:
            texture = GLTexture.upload(source, self._filter, self._state)
            self._textures[source] = texture
            # El aviso guarda la textura (no la Surface): no la mantiene viva
            self._finalizers[texture] = weakref.finalize(source, self._dead.append, texture)
        elif surface in self._seen:
            texture.update(source, self._state)
        self._seen.add(surface)

        width, height = surface.get_size()
        return TextureRegion(
            texture, width, height,
            offset_x / texture.width, offset_y / texture.height,
            (offset_x + width) / texture.width, (offset_y + height) / texture.height
        )

    def collect(self) -> int:
        '''Borra las texturas de Surfaces que murieron. Devuelve cuántas borró.'''
        dead = self._dead
        for texture in dead:
            self._finalizers.pop(texture, None)
            texture.release(self._state)
        count = len(dead)
        dead.clear()
        return count

    def release_all(self) -> None:
        for finalizer in self._finalizers.values():
            finalizer.detach()
        for texture in self._finalizers:
            texture.release(self._state)
        self._finalizers.clear()
        self._dead.clear()
        self._textures = weakref.WeakKeyDictionary()
        self._seen = weakref.WeakSet()
