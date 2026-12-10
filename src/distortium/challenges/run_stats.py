from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class RunStats:
    '''Lo que pasó en un intento de desafío (lo arma ``FightRecorder``, lo guarda ``ChallengeRecords``).

    Tiempos en segundos de simulación del mundo (ver ``FightRecorder``). ``boss_remaining``: la vida que
    le quedaba al jefe (0..1) al terminar; en una victoria, 0. ``phase_times``: cuánto duró cada fase
    de la pelea, por el nombre que le da el jefe (``BossFight.phase``).
    '''

    challenge : str
    victory : bool
    time : float = 0.0
    damage_taken : float = 0.0
    hits_taken : int = 0
    parries : int = 0               # intentos (se levantó la guardia)
    parries_succeeded : int = 0
    hits_landed : int = 0           # golpes del diapasón que dañaron
    damage_dealt : float = 0.0      # a cualquier enemigo (jefe y figuras), con cualquier ataque
    waves : int = 0                 # ondas sonoras soltadas
    tunings : int = 0               # veces que se afinó el diapasón (combos enteros que acertaron)
    dashes : int = 0
    boss_remaining : float = 1.0
    phase_times : dict[str, float] = field(default_factory=dict)
    date : str = ""                 # cuándo terminó (ISO 8601, hora local)

    @property
    def parry_rate(self) -> float:
        '''Fracción de parries que rebatieron algo (0 si no hubo ninguno).'''
        return self.parries_succeeded / self.parries if self.parries > 0 else 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data : dict[str, Any]) -> RunStats:
        '''Lee una partida guardada; ignora campos desconocidos y completa los que falten con su valor por defecto.'''
        known = {name for name in cls.__dataclass_fields__}
        values = {key: value for key, value in data.items() if key in known}
        if "phase_times" in values:
            values["phase_times"] = {str(k): float(v) for k, v in dict(values["phase_times"]).items()}
        return cls(**values)
