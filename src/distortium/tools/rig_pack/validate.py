from __future__ import annotations

import json
from pathlib import Path

import pygame

from distortium.animation.rig_pack import RigPack
from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.tools.rig_pack.reference_sheets import ReferenceSheets


class PackValidator:
    '''Revisa que un pack de rig esté completo y coherente antes de que el juego lo use.

    Comprueba: un solo ``rig_*.json`` válido (ver ``RigPack``), el ``README.txt``, cada pieza en
    ``partes/`` con el tamaño que dice el JSON y su pivote dentro de la pieza, y las tres hojas de
    ``referencia/``. ``errors`` devuelve la lista de problemas (vacía: el pack está bien).
    '''

    README : str = "README.txt"

    folder : Path

    def __init__(self, folder : Path) -> None:
        self.folder = folder

    def errors(self) -> list[str]:
        if not self.folder.is_dir():
            return [f"No existe la carpeta del pack: {self.folder}"]
        rigs = sorted(self.folder.glob(RigPackAdapter.PACK_GLOB))
        if len(rigs) != 1:
            return [f"Se esperaba exactamente un {RigPackAdapter.PACK_GLOB} en {self.folder}, hay {len(rigs)}"]
        errors : list[str] = []
        if not (self.folder / self.README).is_file():
            errors.append(f"Falta {self.README} en {self.folder}")
        try:
            pack = RigPack.load(rigs[0])
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as error:
            return errors + [f"JSON de rig inválido ({rigs[0].name}): {error}"]
        errors += self._part_errors(pack)
        errors += self._reference_errors(rigs[0].stem.removeprefix("rig_"))
        return errors

    def _part_errors(self, pack : RigPack) -> list[str]:
        directory = self.folder / RigPackAdapter.PARTS_DIR
        if not directory.is_dir():
            return [f"Falta la carpeta {RigPackAdapter.PARTS_DIR}/ en {self.folder}"]
        errors : list[str] = []
        for filename, part in pack.parts.items():
            path = directory / filename
            if not path.is_file():
                errors.append(f"Falta la pieza {RigPackAdapter.PARTS_DIR}/{filename}")
                continue
            try:
                size = pygame.image.load(path).get_size()
            except pygame.error as error:
                errors.append(f"No se pudo leer {RigPackAdapter.PARTS_DIR}/{filename}: {error}")
                continue
            if size != (part.width, part.height):
                errors.append(f"Tamaño distinto en {filename}: real={size}, json={(part.width, part.height)}")
            px, py = part.pivot_px if part.pivot_px is not None else (round(part.pivot[0]), round(part.pivot[1]))
            if not (0 <= px < part.width and 0 <= py < part.height):
                errors.append(f"El pivote de {filename} cae fuera de la pieza: {(px, py)} en {(part.width, part.height)}")
        return errors

    def _reference_errors(self, name : str) -> list[str]:
        directory = self.folder / "referencia"
        expected = (ReferenceSheets.CATALOG, ReferenceSheets.ASSEMBLED.format(name=name),
                    ReferenceSheets.PREVIEW.format(name=name))
        return [f"Falta referencia/{sheet}" for sheet in expected if not (directory / sheet).is_file()]
