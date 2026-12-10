from __future__ import annotations

from abc import ABC, abstractmethod

import pygame
from pygame import Rect, Surface, Vector2
from pygame.font import Font

from distortium.render.blend_mode import BlendMode
from distortium.render.geometry.matrix3 import Matrix3
from distortium.render.texture import Texture
from distortium.shared.config import Config

Color = tuple[int, int, int] | tuple[int, int, int, int]


class Renderer(ABC):
    '''Interfaz de dibujo del juego. Cada backend (pygame, OpenGL...) la implementa.

    Todo lo que se dibuja pasa por aquí: los objetos del juego no saben qué backend está activo.
    El backend crea y maneja la ventana, porque eso también depende de él (OpenGL necesita
    pedir un contexto al crearla).

    Coordenadas en píxeles de pantalla, origen arriba a la izquierda.

    Vista (``view``): una ``Matrix3`` que se aplica a todo lo que se dibuja DESPUÉS de cada
    transformación propia del dibujo (zoom o rotación de cámara, temblor de pantalla). Por
    defecto es la identidad y entonces no cuesta nada. Es estado del renderer: vale para los
    dibujos siguientes, también en frames siguientes, hasta que se cambie. Cambiarla a mitad de
    frame es válido (por ejemplo, mundo con zoom y después la interfaz con ``reset_view()``): lo
    ya dibujado conserva la vista con la que se dibujó.

    ``view`` es una propiedad con una plantilla (patrón Template Method): el setter compara y
    guarda la matriz, y cada backend solo implementa el gancho ``_apply_view``.
    '''

    # Matrix3 es inmutable: compartir la identidad como valor por defecto es seguro
    _view : Matrix3 = Matrix3.IDENTITY
    TEXT_CACHE_LIMIT : int = Config.TEXT_CACHE_LIMIT
    TEXT_ALIGNS : frozenset[str] = frozenset({"left", "center", "right"})

    _font_cache : dict[tuple[str | None, int], Font]
    _text_cache : dict[tuple[str, int, tuple[int, int, int], str | None], Surface]

    def __init__(self) -> None:
        self._font_cache = {}
        self._text_cache = {}

    @property
    @abstractmethod
    def size(self) -> Vector2:
        '''Tamaño del área de dibujo en píxeles.'''

    @property
    def view(self) -> Matrix3:
        '''Transformación de vista: píxeles de la escena -> píxeles de pantalla.'''
        return self._view

    @view.setter
    def view(self, matrix : Matrix3) -> None:
        if matrix != self._view:
            self._apply_view(matrix)        # el backend todavía puede leer la vista anterior
            self._view = matrix

    def reset_view(self) -> None:
        '''Vuelve a la vista identidad.'''
        self.view = Matrix3.IDENTITY

    @abstractmethod
    def _apply_view(self, matrix : Matrix3) -> None:
        '''Gancho: el backend adopta ``matrix`` para los dibujos siguientes (``self.view`` todavía
        es la anterior). Lo ya dibujado en el frame debe conservar la vista vieja.'''

    @abstractmethod
    def begin_frame(self, clear_color : Color) -> None:
        '''Empieza un frame limpiando la pantalla.'''

    @abstractmethod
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
        '''Dibuja una imagen.

        ``position`` es la esquina superior izquierda de la imagen SIN transformar. Rotación
        (``angle``, en grados, antihorario) y escala se aplican alrededor del centro de la
        imagen, así el centro queda siempre en ``position + tamaño / 2``.

        ``alpha`` (0-255) multiplica la opacidad de la imagen en todos los modos de mezcla.
        ADD y MULTIPLY respetan el alfa: un píxel transparente no suma ni oscurece nada.

        ``tint`` multiplica el color de cada píxel, canal por canal (``None`` o blanco: sin
        tinte). Sobre una máscara blanca da exactamente ese color: así se pinta cada capa de
        silueta con el tono de su piso. Si trae alfa (RGBA), ese alfa multiplica a ``alpha``.
        Ver ``_resolve_tint``.
        '''

    @staticmethod
    def _resolve_tint(tint : Color | None, alpha : int) -> tuple[tuple[int, int, int] | None, int]:
        '''Normaliza los argumentos de ``draw`` para los backends: ``(rgb, alpha)`` donde ``rgb``
        es ``None`` si no hay que teñir (sin tinte o blanco) y ``alpha`` ya incluye el alfa del
        tinte, recortado a 0-255.'''
        alpha = max(0, min(alpha, 255))
        if tint is None:
            return None, alpha
        if len(tint) == 4:
            alpha = (alpha * tint[3] + 127) // 255
        rgb = (tint[0], tint[1], tint[2])
        return (None if rgb == (255, 255, 255) else rgb), alpha

    @abstractmethod
    def fill_rect(self, rect : Rect, color : Color) -> None:
        '''Rellena un rectángulo. Si ``color`` trae alfa (RGBA) se mezcla por transparencia.'''

    @property
    def text_cache_size(self) -> int:
        '''Cantidad de textos renderizados actualmente en la caché.'''
        _, text_cache = self._ensure_text_caches()
        return len(text_cache)

    def clear_text_cache(self) -> None:
        '''Vacía la caché de fuentes y superficies de texto.'''
        font_cache, text_cache = self._ensure_text_caches()
        text_cache.clear()
        font_cache.clear()

    def measure_text(self, text : str, *, size : int = 24, font_name : str | None = None) -> Vector2:
        '''Devuelve el tamaño en píxeles que ocuparía ``text`` sin dibujarlo.'''
        if not text:
            return Vector2(0, 0)
        return Vector2(self._text_font(font_name, size).size(text))

    def draw_text(
            self,
            text : str,
            position : Vector2,
            *,
            size : int = 24,
            color : Color = (232, 226, 214),
            align : str = "left",
            font_name : str | None = None,
            alpha : int = 255
        ) -> Vector2:
        '''Dibuja texto con caché LRU y alineación horizontal ("left", "center", "right").'''
        if align not in self.TEXT_ALIGNS:
            raise ValueError(f"[Renderer]: alineación de texto desconocida {align!r}")
        resolved_alpha = max(0, min(alpha, 255))
        if len(color) == 4:
            resolved_alpha = (resolved_alpha * color[3] + 127) // 255
        if not text or resolved_alpha <= 0:
            return Vector2(0, 0)
        rgb = (color[0], color[1], color[2])
        surface = self._text_surface(text, size, rgb, font_name)
        x = position.x
        if align == "center":
            x -= surface.get_width() / 2
        elif align == "right":
            x -= surface.get_width()
        self.draw(surface, Vector2(x, position.y), alpha=resolved_alpha)
        return Vector2(surface.get_size())

    def _ensure_text_caches(
            self
        ) -> tuple[dict[tuple[str | None, int], Font], dict[tuple[str, int, tuple[int, int, int], str | None], Surface]]:
        if not hasattr(self, "_font_cache"):
            self._font_cache = {}
        if not hasattr(self, "_text_cache"):
            self._text_cache = {}
        return self._font_cache, self._text_cache

    def _text_font(self, font_name : str | None, size : int) -> Font:
        font_cache, _ = self._ensure_text_caches()
        key = (font_name, max(1, size))
        font = font_cache.get(key)
        if font is None:
            if not pygame.font.get_init():
                pygame.font.init()
            font = pygame.font.Font(None, key[1]) if font_name is None else pygame.font.SysFont(font_name, key[1])
            font_cache[key] = font
        return font

    def _text_surface(
            self,
            text : str,
            size : int,
            rgb : tuple[int, int, int],
            font_name : str | None
        ) -> Surface:
        _, text_cache = self._ensure_text_caches()
        key = (text, max(1, size), rgb, font_name)
        surface = text_cache.pop(key, None)
        if surface is None:
            surface = self._text_font(font_name, key[1]).render(text, True, rgb)
        text_cache[key] = surface
        while len(text_cache) > self.TEXT_CACHE_LIMIT:
            oldest = next(iter(text_cache))
            text_cache.pop(oldest)
        return surface

    @abstractmethod
    def end_frame(self) -> None:
        '''Termina el frame y lo muestra en pantalla.'''

    @abstractmethod
    def screenshot(self) -> Surface:
        '''Copia de lo dibujado en el frame actual (para pruebas y depuración).'''

    def close(self) -> None:
        '''Libera los recursos del backend (texturas de GPU, buffers...). Se llama una vez al
        salir, con la ventana todavía abierta. Por defecto no hay nada que liberar.'''
