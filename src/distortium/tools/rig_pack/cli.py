from __future__ import annotations

import argparse
import sys
from pathlib import Path

from distortium.shared.config import Config
from distortium.tools.rig_pack.reference_sheets import ReferenceSheets
from distortium.tools.rig_pack.validate import PackValidator


class RigPackCli:
    '''Línea de comandos de los packs de rig: ``validate`` revisa un pack y ``sheets`` regenera sus
    hojas de ``referencia/``. Las carpetas relativas se buscan dentro de ``assets/``.

    Ejemplos::

        python -m distortium.tools.rig_pack validate sprites/cofre
        python -m distortium.tools.rig_pack sheets sprites/rana --pose croar
    '''

    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="python -m distortium.tools.rig_pack",
            description="Valida packs de rig articulados y genera sus hojas de referencia.",
        )
        commands = parser.add_subparsers(dest="command", required=True)
        validate = commands.add_parser("validate", help="revisa que el pack esté completo y coherente")
        validate.add_argument("pack", type=Path, help=f"carpeta del pack (relativa a {Config.ASSETS_DIR.name}/ o absoluta)")
        sheets = commands.add_parser("sheets", help="regenera las hojas de referencia/ a partir de las piezas")
        sheets.add_argument("pack", type=Path, help=f"carpeta del pack (relativa a {Config.ASSETS_DIR.name}/ o absoluta)")
        sheets.add_argument("--pose", help="pose de referencia para el esqueleto armado (por defecto idle)")
        return parser

    @staticmethod
    def main(argv : list[str] | None = None) -> int:
        args = RigPackCli.parser().parse_args(argv)
        folder : Path = args.pack if args.pack.is_absolute() else Config.ASSETS_DIR / args.pack
        if args.command == "sheets":
            for path in ReferenceSheets(folder).generate(args.pose):
                print(f"  {path}")
            return 0
        errors = PackValidator(folder).errors()
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        if not errors:
            print(f"OK: {folder}")
        return 1 if errors else 0
