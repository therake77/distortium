from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from distortium.challenges.run_stats import RunStats
from distortium.shared.config import Config


@dataclass
class ChallengeRecord:
    '''Los registros de un desafío.

    ``best_time`` y ``least_damage`` salen solo de victorias, cada uno por su lado (pueden venir de
    partidas distintas). ``best_progress``: la menor vida que le quedó al jefe en una derrota (0..1),
    para ver si se mejora aunque todavía no se gane. ``recent``: las últimas partidas, la más nueva al
    final. Los abandonos no se registran.
    '''

    attempts : int = 0
    victories : int = 0
    best_time : float | None = None
    least_damage : float | None = None
    best_progress : float | None = None
    recent : list[RunStats] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempts": self.attempts,
            "victories": self.victories,
            "best_time": self.best_time,
            "least_damage": self.least_damage,
            "best_progress": self.best_progress,
            "recent": [run.to_dict() for run in self.recent],
        }

    @classmethod
    def from_dict(cls, data : dict[str, Any]) -> ChallengeRecord:
        def optional(key : str) -> float | None:
            value = data.get(key)
            return float(value) if value is not None else None
        return cls(
            attempts=int(data.get("attempts", 0)),
            victories=int(data.get("victories", 0)),
            best_time=optional("best_time"),
            least_damage=optional("least_damage"),
            best_progress=optional("best_progress"),
            recent=[RunStats.from_dict(run) for run in data.get("recent", [])],
        )


@dataclass(frozen=True)
class RecordUpdate:
    '''Qué récords batió una partida (para avisarlo en la pantalla de resultados).'''

    best_time : bool = False
    least_damage : bool = False
    best_progress : bool = False

    @property
    def any(self) -> bool:
        return self.best_time or self.least_damage or self.best_progress


class ChallengeRecords:
    '''Los registros del modo desafío, guardados en un JSON (patrón Repository).

    Archivo: ``path`` (por defecto ``Config.RECORDS_PATH`` o, si es ``None``, ``default_path``: en
    Windows ``%APPDATA%/distortium/records.json``, en otros sistemas ``~/.distortium/records.json``).
    Nunca dentro del repo. Formato::

        {"version": 1, "challenges": {"tigre": {"attempts": ..., "recent": [...]}, ...}}

    Robusto: si el archivo no existe se empieza de cero; si está roto (JSON inválido, versión
    desconocida) se aparta como ``records.json.corrupt`` (no se pierde) y se empieza de cero. Si no se
    puede escribir, se avisa por consola y el juego sigue. La escritura es atómica: se escribe un
    temporal en la misma carpeta y se reemplaza con ``os.replace``, así un cierre a mitad de escritura
    no deja el archivo a medias.
    '''

    VERSION : int = 1

    path : Path
    recent_limit : int
    challenges : dict[str, ChallengeRecord]
    writable : bool                 # False si el archivo existe pero no se pudo leer: no se lo pisa

    def __init__(self, path : Path | None = None, recent_limit : int | None = None) -> None:
        self.path = Path(path) if path is not None else (Config.RECORDS_PATH or self.default_path())
        self.recent_limit = recent_limit if recent_limit is not None else Config.RECORDS_RECENT
        self.challenges = {}
        self.writable = True
        self.load()

    @staticmethod
    def default_path() -> Path:
        appdata = os.environ.get("APPDATA")
        if sys.platform == "win32" and appdata:
            return Path(appdata) / "distortium" / "records.json"
        return Path.home() / ".distortium" / "records.json"

    def get(self, challenge_id : str) -> ChallengeRecord:
        '''Los registros de un desafío (vacíos si nunca se jugó).'''
        return self.challenges.get(challenge_id, ChallengeRecord())

    def add(self, stats : RunStats) -> RecordUpdate:
        '''Suma una partida terminada (victoria o derrota), guarda y dice qué récords batió.'''
        record = self.challenges.setdefault(stats.challenge, ChallengeRecord())
        record.attempts += 1
        best_time = least_damage = best_progress = False
        if stats.victory:
            record.victories += 1
            if record.best_time is None or stats.time < record.best_time:
                record.best_time = stats.time
                best_time = True
            if record.least_damage is None or stats.damage_taken < record.least_damage:
                record.least_damage = stats.damage_taken
                least_damage = True
        elif record.best_progress is None or stats.boss_remaining < record.best_progress:
            record.best_progress = stats.boss_remaining
            best_progress = True
        record.recent.append(stats)
        del record.recent[:-self.recent_limit]
        self.save()
        return RecordUpdate(best_time, least_damage, best_progress)

    # ------------------------------------------------------------------ archivo

    def load(self) -> None:
        self.challenges = {}
        if not self.path.exists():
            return
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as error:
            print(f"[ChallengeRecords]: no se pudieron leer los registros de {self.path}: {error}")
            self.writable = False
            return
        try:
            data = json.loads(text)
            if not isinstance(data, dict) or data.get("version") != self.VERSION:
                raise ValueError(f"versión desconocida: {data.get('version') if isinstance(data, dict) else data!r}")
            self.challenges = {
                str(key): ChallengeRecord.from_dict(value) for key, value in dict(data.get("challenges", {})).items()
            }
        except (ValueError, TypeError, KeyError, AttributeError) as error:
            # json.JSONDecodeError es un ValueError
            self.challenges = {}
            self._set_aside(error)

    def save(self) -> bool:
        '''Escribe el archivo (atómico). Devuelve si pudo.'''
        if not self.writable:
            return False
        data = {
            "version": self.VERSION,
            "challenges": {key: record.to_dict() for key, record in self.challenges.items()},
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            handle, temporary = tempfile.mkstemp(prefix=self.path.name, suffix=".tmp", dir=self.path.parent)
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as file:
                    json.dump(data, file, ensure_ascii=False, indent=2)
                os.replace(temporary, self.path)
            except BaseException:
                Path(temporary).unlink(missing_ok=True)
                raise
            return True
        except OSError as error:
            print(f"[ChallengeRecords]: no se pudieron guardar los registros en {self.path}: {error}")
            return False

    def _set_aside(self, error : Exception) -> None:
        '''El archivo no se pudo leer: se aparta (para no pisarlo al guardar) y se empieza de cero.'''
        corrupt = self.path.with_name(self.path.name + ".corrupt")
        print(f"[ChallengeRecords]: registros ilegibles en {self.path} ({error}); se apartan como {corrupt.name}")
        try:
            os.replace(self.path, corrupt)
        except OSError:
            pass
