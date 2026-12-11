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
    - ``barrido.png``: seis cuadros de la estela de un barrido (dos arcos paralelos alrededor del centro
      de la celda, de arriba a abajo por la derecha): tres en que el arco se dibuja y tres en que se apaga.
    - ``onda_trazo.png``: el trazo corto con que se dibujan los frentes de la onda sonora del diapasón,
      en tres variantes (nítido, medio, difuso), horizontal.
    - ``destello.png``: un destello en estrella de cuatro puntas (aviso en los ojos del tigre, parry exitoso).
    - ``asta_brillo.png``: el brillo que recorre el asta del diapasón al rebatir, apuntando a la derecha.
    - ``marca_suelo.png`` y ``marca_suelo_brillo.png``: la marca del suelo de los pilares y su resplandor.
    - ``particulas/``: ``luz``, ``mota``, ``chispa`` y ``copo`` (ver ``ParticleKind``), blancos con alfa, que
      se escalan una vez a cada tamaño que piden las partículas.
    '''

    DIR : str = "vfx/"
    RINGS : str = DIR + "anillos.png"
    BLOBS : str = DIR + "niebla.png"
    SHOCKWAVE : str = DIR + "onda_choque.png"
    WHISPER : str = DIR + "susurro.png"
    STAB : str = DIR + "estocada.png"
    SWEEP : str = DIR + "barrido.png"
    FLARE : str = DIR + "destello.png"
    WAVE_DASH : str = DIR + "onda_trazo.png"
    SHAFT_GLOW : str = DIR + "asta_brillo.png"
    FLOOR_MARK : str = DIR + "marca_suelo.png"
    FLOOR_GLOW : str = DIR + "marca_suelo_brillo.png"
    PARTICLES : str = DIR + "particulas/"
    CLAW : str = DIR + "zarpazo.png"
    SPARK : str = DIR + "impacto.png"
    GROUND_WAVE : str = DIR + "onda_suelo.png"
    GROUND_CRACK : str = DIR + "grieta_suelo.png"
    SPIN : str = DIR + "estela_giro.png"
    SPEED_LINES : str = DIR + "lineas_velocidad.png"
    SPLASH : str = DIR + "salpicadura.png"

    SHOCKWAVE_HEIGHT : int = 220            # radio del arco más interno tal como está dibujado en la hoja
    WHISPER_RADIUS : int = 22               # radio de la onda de los susurros tal como está dibujado
    WHISPER_FRAMES : int = 4
    WHISPER_CELL : tuple[int, int] = (80, 80)
    STAB_FRAMES : int = 4
    STAB_CELL : tuple[int, int] = (128, 32)     # (largo, grueso) de cada cuadro de la estela
    SWEEP_FRAMES : int = 6
    SWEEP_GROW_FRAMES : int = 3             # los primeros cuadros dibujan el arco; el resto lo apaga
    SWEEP_CELL : tuple[int, int] = (128, 128)
    SWEEP_RADIUS : int = 58                 # radio de la púa exterior tal como está dibujada (centro de la celda)
    FLARE_SIZE : tuple[int, int] = (64, 64)
    WAVE_DASH_CELL : tuple[int, int] = (24, 16)
    WAVE_DASH_VARIANTS : int = 3
    FLARE_STEP : int = 4                    # los tamaños del destello se redondean a múltiplos de esto
    SHAFT_GLOW_SIZE : tuple[int, int] = (128, 24)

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

    def wave_dash(self, variant : int) -> Surface:
        '''El trazo de los frentes de la onda sonora: 0 nítido, 1 medio, 2 difuso (horizontal).'''
        cells = self.assets.load_sheet(self.WAVE_DASH, *self.WAVE_DASH_CELL)[0]
        return cells[max(0, min(variant, self.WAVE_DASH_VARIANTS - 1))]

    # ------------------------------------------------------------------ estela de la estocada

    def stab(self, length : int, width : int) -> list[Surface]:
        '''Los cuadros de la estela de la estocada, apuntando a la derecha, de ``length`` x ``width`` px.'''
        cells = self.assets.load_sheet(self.STAB, *self.STAB_CELL)[0][:self.STAB_FRAMES]
        key = ("stab", length, width)
        if key not in self._scaled:
            self._scaled[key] = [pygame.transform.smoothscale(cell, (max(1, length), max(1, width))) for cell in cells]
        return self._scaled[key]

    def sweep(self, radius : float) -> list[Surface]:
        '''Los cuadros de la estela de un barrido con la púa exterior a ``radius`` px del centro de la imagen.'''
        sheet = self.assets.load_sheet(self.SWEEP, *self.SWEEP_CELL)[0][:self.SWEEP_FRAMES]
        return self._resized(("sweep", round(radius)), sheet, round(radius) / self.SWEEP_RADIUS)

    # ------------------------------------------------------------------ destellos

    def flare(self, size : float) -> Surface:
        '''El destello en estrella de ``size`` px de lado (redondeado a ``FLARE_STEP``: se escala una vez por tamaño).'''
        side = max(self.FLARE_STEP, round(size / self.FLARE_STEP) * self.FLARE_STEP)
        image = self.assets.load_image(self.FLARE)
        return self._resized(("flare", side), [image], side / self.FLARE_SIZE[0])[0]

    def shaft_glow(self, length : float) -> Surface:
        '''El brillo del asta de ``length`` px de largo (redondeado a 2 px), apuntando a la derecha.'''
        long = max(2, round(length / 2) * 2)
        key = ("shaft", long)
        if key not in self._scaled:
            image = self.assets.load_image(self.SHAFT_GLOW)
            self._scaled[key] = [pygame.transform.smoothscale(image, (long, image.get_height()))]
        return self._scaled[key][0]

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

    # ------------------------------------------------------------------ ataques de los jefes (opcionales)

    def claw(self, width : float) -> list[Surface] | None:
        '''Los 4 cuadros del zarpazo (hoja 2x2), de ``width`` px de lado, o ``None`` si falta la textura.'''
        return self._grid(self.CLAW, 2, 2, width)

    def spark(self, width : float) -> list[Surface] | None:
        '''Los 4 cuadros del destello de impacto (hoja 2x2), de ``width`` px de lado, o ``None`` si falta.'''
        return self._grid(self.SPARK, 2, 2, width)

    def ground_wave(self, width : float) -> list[Surface] | None:
        '''Los 4 cuadros de la onda que corre por el suelo (hoja de 4 filas), de ``width`` px de ancho, o ``None``.'''
        return self._grid(self.GROUND_WAVE, 1, 4, width)

    def spin(self, width : float) -> list[Surface] | None:
        '''Los 4 cuadros de la estela del diapasón girando (hoja 2x2), de ``width`` px de lado, o ``None``.'''
        return self._grid(self.SPIN, 2, 2, width)

    def splash(self, width : float) -> list[Surface] | None:
        '''Los 4 cuadros de la salpicadura (hoja 2x2), de ``width`` px de lado, o ``None`` si falta la textura.'''
        return self._grid(self.SPLASH, 2, 2, width)

    def ground_crack(self, width : float) -> Surface | None:
        '''La grieta del suelo, de ``width`` px de ancho, o ``None`` si falta la textura.'''
        image = self._optional(self.GROUND_CRACK)
        if image is None:
            return None
        return self._resized(("crack", round(width)), [image], round(width) / image.get_width())[0]

    def speed_lines(self) -> Surface | None:
        '''Las líneas de velocidad de pantalla completa (a su tamaño original), o ``None`` si falta la textura.'''
        return self._optional(self.SPEED_LINES)

    # ------------------------------------------------------------------ marca del suelo

    def floor_mark(self) -> Surface:
        '''La marca circular del suelo donde sube un pilar (ya con sus colores).'''
        return self.assets.load_image(self.FLOOR_MARK)

    def floor_glow(self) -> Surface:
        '''El resplandor blanco que sube desde la marca.'''
        return self.assets.load_image(self.FLOOR_GLOW)

    # ------------------------------------------------------------------ ayudas

    def _optional(self, path : str) -> Surface | None:
        '''La imagen de ``path``, o ``None`` si no está en disco (el efecto simplemente no se dibuja).'''
        try:
            return self.assets.load_image(path)
        except (FileNotFoundError, pygame.error):
            return None

    def _grid(self, path : str, columns : int, rows : int, width : float) -> list[Surface] | None:
        '''Los cuadros de una hoja de ``columns`` x ``rows`` (por filas), escalados para que cada uno mida ``width`` px de ancho.'''
        sheet = self._optional(path)
        if sheet is None:
            return None
        cell_w, cell_h = sheet.get_width() // columns, sheet.get_height() // rows
        cells = [sheet.subsurface((column * cell_w, row * cell_h, cell_w, cell_h))
                 for row in range(rows) for column in range(columns)]
        return self._resized(("grid", path, round(width)), cells, round(width) / cell_w)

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
