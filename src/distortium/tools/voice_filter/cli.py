from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from distortium.shared.config import Config


@dataclass(frozen=True)
class VoiceMetrics:
    '''Métricas medidas sobre un archivo de audio procesado o de entrada.'''

    path : Path
    duration : float
    mean_db : float
    max_db : float


@dataclass(frozen=True)
class VoiceFilterSpec:
    '''Parámetros de limpieza de ruido, gravedad tonal y normalización de voz.'''

    SAMPLE_RATE = 44100
    SILENCE_THRESHOLD = "-54dB"
    LOUDNESS = "I=-16:TP=-2.0:LRA=9"

    pitch : float = 0.88
    tempo : float = 1.0
    noise_reduction : float = 16.0
    noise_floor : float = -32.0
    fade : float = 0.02

    def filters(self) -> str:
        chain = [
            "highpass=f=75",
            f"afftdn=nr={self.noise_reduction}:nf={self.noise_floor}:tn=1",
            f"rubberband=pitch={self.pitch}:tempo={self.tempo}:transients=smooth:detector=soft:phase=laminar",
            "equalizer=f=125:t=q:w=1.2:g=4.0",
            "equalizer=f=300:t=q:w=1.4:g=-2.0",
            "equalizer=f=2600:t=q:w=1.2:g=1.5",
            "lowpass=f=11500",
            "compand=attacks=0.02:decays=0.20:points=-80/-80|-35/-30|-18/-14|0/-4:soft-knee=6",
            f"silenceremove=start_periods=1:start_threshold={self.SILENCE_THRESHOLD}:start_silence=0.10",
            f"areverse,silenceremove=start_periods=1:start_threshold={self.SILENCE_THRESHOLD}:start_silence=0.15,areverse",
            f"loudnorm={self.LOUDNESS}",
        ]
        if self.fade > 0:
            chain.append(f"afade=t=in:d={self.fade}")
            chain.append(f"areverse,afade=t=in:d={self.fade},areverse")
        return ",".join(chain)


class VoiceProcessor:
    '''Aplica ``VoiceFilterSpec`` con ``ffmpeg`` y mide duración y volumen del resultado.'''

    @staticmethod
    def run(source : Path, destination : Path, spec : VoiceFilterSpec) -> VoiceMetrics:
        ffmpeg = VoiceProcessor._require_binary("ffmpeg")
        if not source.is_file():
            raise SystemExit(f"[voice_filter]: no existe {source}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        command = [
            ffmpeg, "-y", "-v", "error", "-i", str(source), "-vn",
            "-af", spec.filters(),
            "-ac", "1", "-ar", str(VoiceFilterSpec.SAMPLE_RATE),
            "-c:a", "libvorbis", "-q:a", "6",
            str(destination),
        ]
        result = subprocess.run(command, check=False, capture_output=True, text=True)
        if result.returncode != 0:
            raise SystemExit(f"[voice_filter]: ffmpeg falló con {source.name}: {result.stderr.strip()}")
        return VoiceProcessor.measure(destination)

    @staticmethod
    def measure(path : Path) -> VoiceMetrics:
        ffprobe = VoiceProcessor._require_binary("ffprobe")
        ffmpeg = VoiceProcessor._require_binary("ffmpeg")
        probe = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            check=False, capture_output=True, text=True,
        )
        duration = float(probe.stdout.strip() or 0.0)
        vol = subprocess.run(
            [ffmpeg, "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
            check=False, capture_output=True, text=True,
        )
        mean_match = re.search(r"mean_volume:\s*([-\d.]+)\s*dB", vol.stderr)
        max_match = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vol.stderr)
        return VoiceMetrics(
            path=path,
            duration=duration,
            mean_db=float(mean_match.group(1)) if mean_match else 0.0,
            max_db=float(max_match.group(1)) if max_match else 0.0,
        )

    @staticmethod
    def _require_binary(name : str) -> str:
        found = shutil.which(name)
        if found is None:
            raise SystemExit(f"[voice_filter]: {name} no está instalado")
        return found


class VoiceFilterCli:
    '''Línea de comandos para procesar todas las voces de ``assets/story/voice/``.'''

    DEFAULT_INPUT = Config.ASSETS_DIR / "story" / "voice"
    DEFAULT_OUTPUT = Config.ASSETS_DIR / "voice"

    @staticmethod
    def parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(
            prog="python -m distortium.tools.voice_filter",
            description="Limpia ruido de fondo, engrosa/grava la voz y exporta los audios narrativos a OGG.",
        )
        parser.add_argument("--input", type=Path, default=VoiceFilterCli.DEFAULT_INPUT,
                            help="carpeta origen con subcarpetas intro/ y final/")
        parser.add_argument("--output", type=Path, default=VoiceFilterCli.DEFAULT_OUTPUT,
                            help="carpeta destino para los OGG procesados")
        parser.add_argument("--pitch", type=float, default=VoiceFilterSpec.pitch,
                            help="factor de tono (< 1.0 más grave, por defecto 0.88)")
        parser.add_argument("--tempo", type=float, default=VoiceFilterSpec.tempo,
                            help="factor de velocidad (por defecto 1.0)")
        parser.add_argument("--nr", type=float, default=VoiceFilterSpec.noise_reduction,
                            help="reducción de ruido dB para afftdn (por defecto 16.0)")
        parser.add_argument("--nf", type=float, default=VoiceFilterSpec.noise_floor,
                            help="piso de ruido dB para afftdn (por defecto -32.0)")
        return parser

    @staticmethod
    def main(argv : list[str] | None = None) -> None:
        args = VoiceFilterCli.parser().parse_args(argv)
        spec = VoiceFilterSpec(
            pitch=args.pitch,
            tempo=args.tempo,
            noise_reduction=args.nr,
            noise_floor=args.nf,
        )
        sources = sorted(
            path for sub in ("intro", "final")
            for path in (args.input / sub).glob("*")
            if path.is_file() and path.suffix.lower() in {".mp4", ".wav", ".mp3", ".ogg", ".m4a"}
        )
        if not sources:
            raise SystemExit(f"[voice_filter]: no se encontraron audios en {args.input}")
        for source in sources:
            rel = source.relative_to(args.input).with_suffix(".ogg")
            dest = args.output / rel
            before = VoiceProcessor.measure(source)
            after = VoiceProcessor.run(source, dest, spec)
            print(
                f"{rel.as_posix():18s}  "
                f"{before.duration:5.2f}s -> {after.duration:5.2f}s  "
                f"mean {before.mean_db:5.1f} -> {after.mean_db:5.1f} dB  "
                f"max {before.max_db:5.1f} -> {after.max_db:5.1f} dB"
            )
