from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Challenge:
    '''Un desafío: pelear contra un jefe en su arena, sin recorrer el piso.

    ``id``: clave estable de los registros (no cambiarla: los récords guardados se pierden).
    ``name``: el nombre que se muestra. ``title``: el proverbio, en chino (la fuente provisional de los
    menús no tiene esos glifos: por ahora solo se muestra ``name``). ``level``: el nivel que se juega,
    por su nombre en ``LevelRegistry`` (una arena sola, como "jefe1").
    '''

    id : str
    name : str
    level : str
    title : str = ""


class ChallengeCatalog:
    '''Los desafíos del modo desafío, en el orden en que se muestran (patrón Registry).

    Por ahora están todos disponibles desde el principio. Para sumar el de un jefe nuevo, basta con
    registrar aquí su arena (que tiene que estar en ``LevelRegistry``).
    '''

    CHALLENGES : tuple[Challenge, ...] = (
        Challenge("tigre", "El tigre de los rumores", "jefe1", "三人成虎"),
        Challenge("cofre", "El cofre y la perla", "jefe2", "买椟还珠"),
        Challenge("rana", "La rana en el pozo", "jefe3", "井底之蛙"),
    )

    @classmethod
    def all(cls) -> tuple[Challenge, ...]:
        return cls.CHALLENGES

    @classmethod
    def get(cls, challenge_id : str) -> Challenge:
        for challenge in cls.CHALLENGES:
            if challenge.id == challenge_id:
                return challenge
        options = ", ".join(challenge.id for challenge in cls.CHALLENGES)
        raise ValueError(f"Desafío desconocido: {challenge_id!r}. Opciones: {options}")
