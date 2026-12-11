from __future__ import annotations

import argparse
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from distortium.shared.config import Config


@dataclass(frozen=True)
class AudioClip:
    '''Qué tramo de un original queda y cómo se nivela (se traduce a una cadena de filtros de ``ffmpeg``).

    ``start``: segundo desde el que se busca el sonido. ``max_duration``: largo máximo del recorte.
    ``fade``: fundido de entrada y de salida en segundos (evita el clic al cortar y deja los bucles limpios).
    '''

    SAMPLE_RATE = 44100
    SILENCE_THRESHOLD = "-45dB"
    LOUDNESS = "I=-18:TP=-1.5:LRA=11"

    start : float = 0.0
    max_duration : float | None = None
    fade : float = 0.01

    def filters(self) -> str:
        chain = []
        if self.start > 0:
            chain.append(f"atrim=start={self.start}")
        chain.append(f"silenceremove=start_periods=1:start_threshold={self.SILENCE_THRESHOLD}")
        if self.max_duration is not None:
            chain.append(f"atrim=duration={self.max_duration}")
        chain.append("asetpts=PTS-STARTPTS")
        chain.append(f"loudnorm={self.LOUDNESS}")
        if self.fade > 0:
            chain.append(f"afade=t=in:d={self.fade}")
            chain.append(f"areverse,afade=t=in:d={self.fade},areverse")
        return ",".join(chain)


class AudioImporter:
    '''Convierte un original a ``.ogg`` mono de ``AudioClip.SAMPLE_RATE`` Hz con ``ffmpeg``.'''

    @staticmethod
    def run(source : Path, destination : Path, clip : AudioClip) -> Path:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise SystemExit("[audio_import]: ffmpeg no está instalado")
        if not source.is_file():
            raise SystemExit(f"[audio_import]: no existe {source}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = [
            ffmpeg, "-y", "-v", "error", "-i", str(source), "-vn", "-af", clip.filters(),
            "-ac", "1", "-ar", str(AudioClip.SAMPLE_RATE), "-c:a", "libvorbis", "-q:a", "5", str(destination),
        ]
        result = subprocess.run(command, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"[audio_import]: ffmpeg falló con {source.name}: {result.stderr.strip()}")
        return destination


class AudioImportCli:
    '''Línea de comandos del importador de audio.'''

    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="python -m distortium.tools.audio_import",
            description="Recorta, nivela y convierte un efecto de sonido a OGG mono para assets/sound-effects/.",
        )
        parser.add_argument("source", type=Path, help="audio original (mp3, wav...)")
        parser.add_argument("destination", type=Path,
                            help=f"OGG de salida, relativo a {Config.ASSETS_DIR.name}/ salvo que sea absoluto")
        parser.add_argument("--start", type=float, default=0.0, metavar="S",
                            help="segundo desde el que se busca el sonido (después se quita el silencio inicial)")
        parser.add_argument("--max", type=float, dest="max_duration", metavar="S", help="largo máximo del recorte")
        parser.add_argument("--fade", type=float, default=AudioClip.fade, metavar="S",
                            help=f"fundido de entrada y de salida (por defecto {AudioClip.fade})")
        return parser

    @staticmethod
    def main(argv : list[str] | None = None) -> None:
        args = AudioImportCli.parser().parse_args(argv)
        destination : Path = args.destination
        if not destination.is_absolute():
            destination = Config.ASSETS_DIR / destination
        clip = AudioClip(args.start, args.max_duration, args.fade)
        print(f"  {AudioImporter.run(args.source, destination.with_suffix('.ogg'), clip)}")
