from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pygame
from pygame import Surface

from distortium.tools.asset_import.framing import ContentCropper, Resizer
from distortium.tools.asset_import.keyers import KeyedImage, Keyer
from distortium.tools.asset_import.sheet_splitter import SheetSplitter


@dataclass(frozen=True)
class ImportedFile:
    '''Un PNG escrito por el importador.'''
    path : Path
    size : tuple[int, int]
    accent : bool               # True si es la máscara ``_accent`` de otro archivo


class AssetImporter:
    '''Pipeline de importación (patrón Facade sobre las piezas del paquete):

        cargar -> keyer -> [separar lámina] -> recortar -> [escalar] -> margen -> guardar PNG

    Cada paso es un objeto intercambiable: ``Keyer`` (estrategia según el tipo de original),
    ``SheetSplitter`` (opcional), ``ContentCropper`` y ``Resizer`` (opcional). La base y su
    acento pasan juntos por todos los pasos, así quedan siempre del mismo tamaño.

    Nombres: ``destination`` es el PNG final (``layers/piso1/n1_l4_horizonte.png``). Una lámina
    separada numera sus elementos desde 1 (``tigre_niebla_1.png``...) y el acento lleva el
    sufijo ``_accent`` (``tigre_niebla_1_accent.png``).
    '''

    ACCENT_SUFFIX : str = "_accent"

    keyer : Keyer
    cropper : ContentCropper
    resizer : Resizer | None
    splitter : SheetSplitter | None

    def __init__(
            self,
            keyer : Keyer,
            cropper : ContentCropper | None = None,
            resizer : Resizer | None = None,
            splitter : SheetSplitter | None = None
        ) -> None:
        self.keyer = keyer
        self.cropper = cropper or ContentCropper()
        self.resizer = resizer
        self.splitter = splitter

    def run(self, source : Path, destination : Path) -> list[ImportedFile]:
        keyed = self.keyer.key(pygame.image.load(source))
        elements = self._split(keyed)
        if not elements:
            raise ValueError(f"[AssetImporter]: no se encontró ninguna figura en {source}")
        numbered = self.splitter is not None
        written : list[ImportedFile] = []
        for number, element in enumerate(elements, start=1):
            stem = f"{destination.stem}_{number}" if numbered else destination.stem
            written += self._save(self._frame(element), destination.with_name(stem + ".png"))
        return written

    def _split(self, keyed : KeyedImage) -> list[KeyedImage]:
        if self.splitter is None:
            return [keyed]
        elements : list[KeyedImage] = []
        for region in self.splitter.split(keyed.base):
            accent = SheetSplitter.isolate(keyed.accent, region) if keyed.accent is not None else None
            if accent is not None and accent.get_bounding_rect(min_alpha=1).width == 0:
                accent = None           # este elemento no tiene partes de acento
            elements.append(KeyedImage(SheetSplitter.isolate(keyed.base, region), accent))
        return elements

    def _frame(self, keyed : KeyedImage) -> KeyedImage:
        '''Recorte, escala y margen, iguales para la base y el acento.'''
        content = self.cropper.content_rect(keyed.base)
        padding = self.cropper.padding(keyed.base.get_rect(), content)
        size = self.resizer.target_size(content.size) if self.resizer is not None else content.size

        def finish(image : Surface) -> Surface:
            cropped = Resizer.resize(ContentCropper.crop(image, content), size)
            return ContentCropper.pad(cropped, padding)

        return KeyedImage(finish(keyed.base), finish(keyed.accent) if keyed.accent is not None else None)

    def _save(self, keyed : KeyedImage, path : Path) -> list[ImportedFile]:
        path.parent.mkdir(parents=True, exist_ok=True)
        pygame.image.save(keyed.base, path)
        saved = [ImportedFile(path, keyed.base.get_size(), accent=False)]
        if keyed.accent is not None:
            accent_path = path.with_name(path.stem + self.ACCENT_SUFFIX + path.suffix)
            pygame.image.save(keyed.accent, accent_path)
            saved.append(ImportedFile(accent_path, keyed.accent.get_size(), accent=True))
        return saved
