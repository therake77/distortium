from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from typing import TYPE_CHECKING

from pygame import Rect

from distortium.entities.attack import Attack

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class Team(StrEnum):
    '''Bando de una entidad: un golpe nunca daña a los de su mismo bando.'''
    NEUTRAL = "neutral"
    PLAYER = "player"
    ENEMY = "enemy"


class HitResult(StrEnum):
    '''Cómo terminó un golpe al llegar a una entidad (ver ``Entity.receive_hit``).'''
    IGNORED = "ignored"      # no tuvo efecto (invulnerable, sin vida, muerta)
    PARRIED = "parried"      # el objetivo lo rebatió
    PUSHED = "pushed"        # solo empujó (ataques sin daño)
    DAMAGED = "damaged"
    KILLED = "killed"        # el golpe le quitó la última vida

    @property
    def landed(self) -> bool:
        '''¿Dañó?'''
        return self in (HitResult.DAMAGED, HitResult.KILLED)


class WaveReaction(StrEnum):
    '''Cómo responde una entidad a una onda del jugador (la onda sonora, el acorde perfecto): ver
    ``Entity.react_to_wave``. Las que reaccionan no reciben además el golpe de la onda.'''
    NONE = "none"              # no le pasa nada especial: la onda la golpea como a cualquiera
    CANCELED = "canceled"      # se deshizo (un susurro: dos ondas que se encuentran se cancelan)
    DEFLECTED = "deflected"    # la onda la desvió (una moneda que sale rebotada)


class Strike:
    '''Un golpe activo: un área que alcanza UNA vez a cada objetivo que toque mientras dura.

    Lo usan la lanza del jugador, los zarpazos del tigre, las ondas de los susurros... El atacante
    llama ``sweep`` en cada paso de su ventana activa con el área del golpe en ese momento (puede
    moverse con la animación) y ``reset`` al empezar un golpe nuevo.

    ``build_attack`` arma el ``Attack`` en el momento del impacto (así el origen es la posición
    actual del atacante). Solo se tocan entidades vivas, de otro bando y con ``hurtbox``.
    '''

    team : Team
    build_attack : Callable[[], Attack]
    _hit : set[int]                 # ids de las entidades ya alcanzadas por este golpe

    def __init__(self, team : Team, build_attack : Callable[[], Attack]) -> None:
        self.team = team
        self.build_attack = build_attack
        self._hit = set()

    def reset(self) -> None:
        self._hit.clear()

    def sweep(self, area : Rect, world : World) -> list[tuple[Entity, HitResult]]:
        '''Golpea a las entidades cuya ``hurtbox`` toca ``area``. Devuelve cada una con su resultado.'''
        results : list[tuple[Entity, HitResult]] = []
        for entity in list(world.entities):
            if not entity.alive or entity.team == self.team or id(entity) in self._hit:
                continue
            box = entity.hurtbox
            if box is None or not box.colliderect(area):
                continue
            self._hit.add(id(entity))
            results.append((entity, entity.receive_hit(self.build_attack())))
        return results

    def hit(self, target : Entity) -> HitResult:
        '''Golpea a ``target`` directamente (si no fue alcanzado ya por este golpe).'''
        if not target.alive or id(target) in self._hit:
            return HitResult.IGNORED
        self._hit.add(id(target))
        return target.receive_hit(self.build_attack())
