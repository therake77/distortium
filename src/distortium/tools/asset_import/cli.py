from __future__ import annotations

import argparse
import time
from collections.abc import Callable
from pathlib import Path

from distortium.shared.config import Config
from distortium.tools.asset_import.framing import ContentCropper, Resizer
from distortium.tools.asset_import.importer import AssetImporter
from distortium.tools.asset_import.keyers import BackdropKeyer, ChromaKeyer, Keyer, LumaKeyer, MaskKeyer, PassthroughKeyer
from distortium.tools.asset_import.sheet_splitter import SheetSplitter

Levels = tuple[int, int] | None


class AssetImportCli:
    '''Línea de comandos del importador: arma el ``AssetImporter`` a partir de los argumentos.

    ``KEYERS`` es el registro de keyers por nombre (patrón Factory): agregar un tipo de
    original nuevo es agregar una entrada.
    '''

    KEYERS : dict[str, Callable[[Levels], Keyer]] = {
        "mask": lambda levels: MaskKeyer(levels),
        "luma": lambda levels: LumaKeyer(levels),
        "chroma-green": lambda levels: ChromaKeyer(ChromaKeyer.GREEN, levels),
        "chroma-magenta": lambda levels: ChromaKeyer(ChromaKeyer.MAGENTA, levels),
        "alpha": lambda levels: PassthroughKeyer(levels),
        "backdrop": lambda levels: BackdropKeyer(*levels) if levels is not None else BackdropKeyer(),
    }

    EPILOG : str = '''tipos de original (--keyer):
  mask            máscara: silueta blanca (y acentos cian) sobre magenta, o sobre transparencia
                  (PNG de Inkscape). Guarda NOMBRE.png y, si hay cian, NOMBRE_accent.png
  luma            efecto o icono blanco sobre negro: el alfa sale de la luminancia y el color queda blanco
                  (el juego lo tiñe). Con --levels se sube o baja el umbral (p. ej. 20 200 vuelve opaco un gris)
  chroma-green    ilustración a color sobre croma verde #00FF00 (niveles 1 y 3, personajes)
  chroma-magenta  ilustración a color sobre croma magenta #FF00FF (nivel 2)
  alpha           PNG que ya trae transparencia y se deja tal cual (a color). Con --levels
                  se aplica una rampa al alfa (p. ej. --levels 16 24 borra píxeles sueltos casi invisibles)
  backdrop        ilustración sobre un fondo liso o con ruido leve (sin croma): borra lo conectado al
                  borde parecido al color de las esquinas; conserva lo encerrado por el contorno.
                  Con --levels TOLERANCIA SUAVIZADO (por defecto 24 y 60)

ejemplos:
  tira repetible (no se recorta en horizontal):
    python -m distortium.tools.asset_import art_source/piso1/n1_l4_horizonte.jpeg layers/piso1/n1_l4_horizonte.png --keep-width
  lámina con varios elementos, un archivo por elemento:
    python -m distortium.tools.asset_import art_source/piso1/n1_tigres_niebla.jpeg sprites/tigres_niebla/tigre_niebla.png --split
  ilustración sobre croma verde, a 160 px de alto:
    python -m distortium.tools.asset_import art_source/piso1/n1_tigre.jpeg sprites/tigre/tigre.png --keyer chroma-green --height 160
'''

    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="python -m distortium.tools.asset_import",
            description="Convierte un original (JPEG/PNG) en PNG RGBA recortados y listos en assets/.",
            epilog=AssetImportCli.EPILOG,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        parser.add_argument("source", type=Path, help="imagen original (JPEG o PNG)")
        parser.add_argument("destination", type=Path,
                            help=f"PNG de salida, relativo a {Config.ASSETS_DIR.name}/ salvo que sea absoluto "
                                 "(con --split es el nombre base: se numera _1, _2...)")
        parser.add_argument("--keyer", choices=AssetImportCli.KEYERS, default="mask",
                            help="cómo separar la figura del fondo (por defecto: mask)")
        parser.add_argument("--levels", type=int, nargs=2, metavar=("BAJO", "ALTO"),
                            help="niveles del keyer, para quitar el ruido del JPEG (mask: sobre el verde, "
                                 f"por defecto {MaskKeyer.LEVELS}; chroma: sobre la distancia al croma, "
                                 f"por defecto {ChromaKeyer.LEVELS}). Para un PNG limpio: 0 255")

        split = parser.add_argument_group("láminas")
        split.add_argument("--split", action="store_true", help="separa la lámina en un archivo por elemento")
        split.add_argument("--merge-distance", type=int, default=SheetSplitter.MERGE_DISTANCE, metavar="PX",
                           help="fragmentos a esta distancia o menos se unen al mismo elemento "
                                f"(por defecto {SheetSplitter.MERGE_DISTANCE})")
        split.add_argument("--min-area", type=int, default=SheetSplitter.MIN_AREA, metavar="PX",
                           help=f"descarta elementos con menos píxeles (por defecto {SheetSplitter.MIN_AREA})")

        frame = parser.add_argument_group("recorte y tamaño")
        frame.add_argument("--keep-width", action="store_true",
                           help="no recorta en horizontal (tiras de fondo repetibles)")
        frame.add_argument("--keep-height", action="store_true", help="no recorta en vertical")
        frame.add_argument("--margin", type=int, default=Config.ASSET_MARGIN, metavar="PX",
                           help=f"margen transparente en los lados recortados (por defecto {Config.ASSET_MARGIN})")
        size = frame.add_mutually_exclusive_group()
        size.add_argument("--width", type=int, metavar="PX", help="escala el contenido a este ancho")
        size.add_argument("--height", type=int, metavar="PX", help="escala el contenido a este alto")
        return parser

    @staticmethod
    def build(args : argparse.Namespace) -> AssetImporter:
        levels : Levels = tuple(args.levels) if args.levels else None
        resizer = Resizer(args.width, args.height) if args.width or args.height else None
        splitter = SheetSplitter(args.merge_distance, args.min_area) if args.split else None
        cropper = ContentCropper(crop_x=not args.keep_width, crop_y=not args.keep_height, margin=args.margin)
        return AssetImporter(AssetImportCli.KEYERS[args.keyer](levels), cropper, resizer, splitter)

    @staticmethod
    def main(argv : list[str] | None = None) -> None:
        args = AssetImportCli.parser().parse_args(argv)
        destination : Path = args.destination
        if not destination.is_absolute():
            destination = Config.ASSETS_DIR / destination
        start = time.perf_counter()
        written = AssetImportCli.build(args).run(args.source, destination.with_suffix(".png"))
        for file in written:
            print(f"  {file.path}  {file.size[0]}x{file.size[1]}{'  (acento)' if file.accent else ''}")
        print(f"{len(written)} archivo(s) en {time.perf_counter() - start:.1f} s")
