from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from distortium.animation.rig_pack import RigPack


@dataclass(frozen=True)
class PackInfo:
    '''Lo que el ``README.txt`` de un pack cuenta y el JSON no trae: el proverbio del jefe y una
    descripción por pieza (las que falten se describen con su tamaño).'''

    proverb : str | None = None
    descriptions : dict[str, str] = field(default_factory=dict)


class PackWriter:
    '''Escribe un pack de rig en disco con la estructura que espera el juego (ver ``RigPackAdapter``):

    ``<carpeta>/rig_<nombre>.json``, ``<carpeta>/README.txt`` y las carpetas ``partes/`` (los PNG los
    pone el pipeline de arte) y ``referencia/`` (las hojas las genera ``ReferenceSheets``).
    '''

    RULE : str = "=" * 72

    @staticmethod
    def write_json(pack : RigPack, path : Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(pack.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def write_readme(cls, pack : RigPack, name : str, path : Path, info : PackInfo | None = None) -> Path:
        details = info if info is not None else PackInfo()
        lines = [cls.RULE, f"DISTORTIUM — PACK DE ASSETS ARTICULADOS: {pack.character.upper()}"]
        if details.proverb:
            lines.append(f"Proverbio: {details.proverb}")
        lines += [cls.RULE, "", f"1. partes/ ({len(pack.parts)} sprites PNG individuales con fondo transparente)"]
        for filename, part in pack.parts.items():
            lines.append(f"   - {filename:<28}: {details.descriptions.get(filename, f'{part.width}x{part.height} px')}")
        lines += [
            "",
            "2. referencia/",
            f"   - {name}_ensamblado.png        : Vista previa ensamblada con fondo transparente.",
            f"   - {name}_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.",
            "   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.",
            "",
            f"3. rig_{name}.json",
            f"   - Jerarquía padre-hijo de {len(pack.bones)} huesos y pivotes normalizados.",
        ]
        if pack.poses:
            lines.append(f"   - Poses de referencia: {', '.join(pack.poses)}.")
        if pack.notes:
            lines += ["", "NOTA PARA PYGAME:", f"- {pack.notes}"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    @classmethod
    def write_pack(cls, pack : RigPack, folder : Path, name : str, info : PackInfo | None = None) -> tuple[Path, Path]:
        '''Crea la estructura del pack en ``folder`` y escribe el JSON y el README. Devuelve sus rutas.'''
        (folder / "partes").mkdir(parents=True, exist_ok=True)
        (folder / "referencia").mkdir(exist_ok=True)
        json_path = cls.write_json(pack, folder / f"rig_{name}.json")
        return json_path, cls.write_readme(pack, name, folder / "README.txt", info)
