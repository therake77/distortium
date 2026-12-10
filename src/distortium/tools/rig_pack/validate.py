from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pygame

from distortium.animation.rig_pack import RigPack


def validate_pack(pack_dir : Path) -> list[str]:
    '''Valida un pack de rig articulado y devuelve la lista de errores encontrados.'''
    errors : list[str] = []
    if not pack_dir.is_dir():
        return [f"No existe el directorio del pack: {pack_dir}"]

    rig_files = sorted(pack_dir.glob("rig_*.json"))
    if len(rig_files) != 1:
        errors.append(
            f"Se esperaba exactamente un rig_*.json en {pack_dir}, encontrados: {len(rig_files)}"
        )
        return errors

    rig_path = rig_files[0]
    pack_name = rig_path.stem.removeprefix("rig_")

    if not (pack_dir / "README.txt").is_file():
        errors.append(f"Falta README.txt en {pack_dir}")

    try:
        pack = RigPack.load(rig_path)
    except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
        errors.append(f"JSON de rig inválido ({rig_path.name}): {exc}")
        return errors

    partes_dir = pack_dir / "partes"
    if not partes_dir.is_dir():
        errors.append(f"Falta directorio partes/ en {pack_dir}")
    else:
        for filename, part in pack.partes.items():
            part_path = partes_dir / filename
            if not part_path.is_file():
                errors.append(f"Falta PNG de pieza: partes/{filename}")
                continue
            try:
                size = pygame.image.load(part_path).get_size()
            except pygame.error as exc:
                errors.append(f"No se pudo leer partes/{filename}: {exc}")
                continue
            expected_size = (part.ancho_px, part.alto_px)
            if size != expected_size:
                errors.append(
                    f"Tamaño distinto en partes/{filename}: real={size}, json={expected_size}"
                )
            px, py = (
                part.pivote_px
                if part.pivote_px is not None
                else (round(part.ancho_px * part.pivote_norm[0]), round(part.alto_px * part.pivote_norm[1]))
            )
            if not (0 <= px < part.ancho_px and 0 <= py < part.alto_px):
                errors.append(
                    f"pivote_px fuera de límites en {filename}: {(px, py)} para {expected_size}"
                )

    ref_dir = pack_dir / "referencia"
    expected_refs = (
        "hoja_catalogo_piezas.png",
        f"{pack_name}_ensamblado.png",
        f"{pack_name}_esqueleto_preview.png",
    )
    for ref_name in expected_refs:
        if not (ref_dir / ref_name).is_file():
            errors.append(f"Falta referencia/{ref_name}")

    return errors


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m distortium.tools.rig_pack",
        description="Herramientas de generación y validación de packs de rigs articulados.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    val_parser = subparsers.add_parser("validate", help="Valida la integridad de un pack de rig.")
    val_parser.add_argument("pack", type=Path, help="Ruta al directorio del pack.")
    return parser


def main(argv : list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "validate":
        errors = validate_pack(args.pack)
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"OK: {args.pack}")
        return 0
    return 1
