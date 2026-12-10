from __future__ import annotations

import pygame
from pygame import Surface

from distortium.shared.asset_manager import AssetManager
from distortium.vfx.blob_sheet import BlobSheet
from distortium.vfx.ring_sheet import RingSheet


class VfxLibrary:
    '''Las imágenes de los efectos visuales, cargadas una sola vez y compartidas (patrón Flyweight).

    Ningún efecto dibuja nada por código: cada uno pide aquí su imagen, que sale de un PNG de
    ``assets/vfx/`` cargado con ``AssetManager``. Todas las instancias de un efecto comparten las
    mismas ``Surface`` (y, con ello, la misma textura de GPU). Los PNG son blancos con alfa: el color
    del efecto sale del tinte con el que se dibujan (``Renderer.draw(..., tint=...)``).

    La biblioteca se arma una vez por nivel y se inyecta en el ``World`` (``World.vfx``): quien crea un
    efecto la recibe de ahí, sin globales. Lo que hay que ajustar de tamaño (la onda de choque, los
    susurros, la estela de la estocada) se escala UNA vez, la primera vez que se pide, y se guarda: así
    el backend pygame no escala por frame.

    Hojas (todas en ``assets/vfx/``):

    - ``anillos.png``: anillos de cada grosor y radio (``RingSheet``).
    - ``niebla.png``: manchas de niebla de cada radio y aplastamiento (``BlobSheet``).
    - ``onda_choque.png``: tres arcos concéntricos abiertos hacia la izquierda, de ``SHOCKWAVE_HEIGHT`` px de radio.
    - ``susurro.png``: cuatro cuadros de arcos de la onda de los susurros, de ``WHISPER_RADIUS`` px de radio.
    - ``estocada.png``: cuatro cuadros de la estela de la estocada (dos trazos paralelos), apuntando a la derecha.
    - ``particulas/``: ``luz``, ``mota``, ``chispa`` y ``copo`` (ver ``ParticleKind``), blancos con alfa, que se escalan por tamaño.
    - ``marca_suelo.png`` y ``marca_suelo_brillo.png``: la marca del suelo de los pilares y su resplandor.
    '''

    DIR : str = "vfx/"
    RINGS : str = DIR + "anillos.png"
    BLOBS : str = DIR + "niebla.png"
    SHOCKWAVE : str = DIR + "onda_choque.png"
    WHISPER : str = DIR + "susurro.png"
    STAB : str = DIR + "estocada.png"
    FLOOR_MARK : str = DIR + "marca_suelo.png"
    FLOOR_GLOW : str = DIR + "marca_suelo_brillo.png"
    PARTICLES : str = DIR + "particulas/"

    SHOCKWAVE_HEIGHT : int = 220            # radio del arco más interno tal como está dibujado en la hoja
    WHISPER_RADIUS : int = 22               # radio de la onda de los susurros tal como está dibujado
    WHISPER_FRAMES : int = 4
    WHISPER_CELL : tuple[int, int] = (80, 80)
    STAB_FRAMES : int = 4
    STAB_CELL : tuple[int, int] = (128, 32)     # (largo, grueso) de cada cuadro de la estela

    assets : AssetManager
    rings : RingSheet
    blobs : BlobSheet
    _scaled : dict[tuple[object, ...], list[Surface]]

    def __init__(self, assets : AssetManager) -> None:
        self.assets = assets
        self.rings = RingSheet(assets.load_image(self.RINGS))
        self.blobs = BlobSheet(assets.load_image(self.BLOBS))
        self._scaled = {}

    # ------------------------------------------------------------------ anillos y niebla

    def ring(self, radius : float, width : int = 2) -> Surface:
        '''Un anillo blanco de ``width`` px de grosor y ``radius`` px de radio, centrado en su imagen.'''
        return self.rings.frame(radius, width)

    def blob(self, radius : float, squash : float = 1.0) -> Surface:
        '''Una mancha de niebla blanca de ``radius`` px, aplastada en vertical por ``squash``.'''
        return self.blobs.frame(radius, squash)

    # ------------------------------------------------------------------ ondas

    def shockwave(self, height : int) -> Surface:
        '''Los arcos de la onda de choque con ``height`` px de radio. Su centro de curvatura es el centro de la imagen.'''
        sheet = self.assets.load_image(self.SHOCKWAVE)
        return self._resized(("shockwave", height), [sheet], height / self.SHOCKWAVE_HEIGHT)[0]

    def whisper(self, radius : float) -> list[Surface]:
        '''Los ``WHISPER_FRAMES`` cuadros de la onda de los susurros, de ``radius`` px, centrados en su imagen.'''
        sheet = self.assets.load_sheet(self.WHISPER, *self.WHISPER_CELL)[0][:self.WHISPER_FRAMES]
        return self._resized(("whisper", round(radius)), sheet, round(radius) / self.WHISPER_RADIUS)

    # ------------------------------------------------------------------ estela de la estocada

    def stab(self, length : int, width : int) -> list[Surface]:
        '''Los cuadros de la estela de la estocada, apuntando a la derecha, de ``length`` x ``width`` px.'''
        cells = self.assets.load_sheet(self.STAB, *self.STAB_CELL)[0][:self.STAB_FRAMES]
        key = ("stab", length, width)
        if key not in self._scaled:
            self._scaled[key] = [pygame.transform.smoothscale(cell, (max(1, length), max(1, width))) for cell in cells]
        return self._scaled[key]

    # ------------------------------------------------------------------ partículas

    def particle(self, asset : str, size : int) -> Surface:
        '''La textura ``assets/vfx/particulas/<asset>.png`` escalada a ``size`` px de ancho (se guarda).'''
        return self.particle_set(asset, (size,))[0]

    def particle_set(self, asset : str, sizes : tuple[int, ...]) -> list[Surface]:
        '''``particle`` para cada tamaño de ``sizes``, en ese orden.'''
        image = self.assets.load_image(f"{self.PARTICLES}{asset}.png")
        result : list[Surface] = []
        for size in sizes:
            key = ("particle", asset, size)
            if key not in self._scaled:
                height = max(1, round(image.get_height() * size / image.get_width()))
                self._scaled[key] = [pygame.transform.smoothscale(image, (max(1, size), height))]
            result.append(self._scaled[key][0])
        return result

    # ------------------------------------------------------------------ marca del suelo

    def floor_mark(self) -> Surface:
        '''La marca circular del suelo donde sube un pilar (ya con sus colores).'''
        return self.assets.load_image(self.FLOOR_MARK)

    def floor_glow(self) -> Surface:
        '''El resplandor blanco que sube desde la marca.'''
        return self.assets.load_image(self.FLOOR_GLOW)

    # ------------------------------------------------------------------ ayudas

    def _resized(self, key : tuple[object, ...], images : list[Surface], factor : float) -> list[Surface]:
        '''``images`` escaladas ``factor`` veces (una sola vez: se guardan). Con factor 1 son las originales.'''
        if key not in self._scaled:
            if abs(factor - 1.0) < 1e-6:
                self._scaled[key] = list(images)
            else:
                self._scaled[key] = [
                    pygame.transform.smoothscale(image, (max(1, round(image.get_width() * factor)), max(1, round(image.get_height() * factor))))
                    for image in images
                ]
        return self._scaled[key]
