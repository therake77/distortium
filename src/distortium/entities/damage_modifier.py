from __future__ import annotations

from abc import ABC, abstractmethod
from enum import IntEnum
from typing import TYPE_CHECKING, override

from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.entities.resonance import Resonance
    from distortium.entities.weapon import WeaponMove


class ModifierStage(IntEnum):
    '''En qué orden se aplican los modificadores: primero los que suman, después los que multiplican.
    Así el +1 del parry también se duplica con el diapasón afinado: (base + 1) x 2.'''
    ADD = 0
    MULTIPLY = 1


class DamageModifier(ABC):
    '''Algo que cambia el daño de un golpe del diapasón (patrón Strategy, encadenado en ``TuningFork``).

    ``TuningFork`` aplica todos sus modificadores en orden de ``STAGE`` (``ModifierStage``) al armar cada
    ``Attack``, y les avisa con ``landed`` cuando un golpe acierta (para los que se gastan, como el bonus
    del parry). Cada uno decide solo si aplica en ese momento.
    '''

    STAGE : ModifierStage = ModifierStage.ADD

    @abstractmethod
    def apply(self, move : WeaponMove, damage : int) -> int:
        '''El daño de ``move`` después de este modificador (``damage``: el que traía de los anteriores).'''

    def landed(self) -> None:
        '''Un golpe con este modificador acertó. Por defecto no hace nada.'''


class ParryBonus(DamageModifier):
    '''Rebatir carga el próximo golpe: suma ``amount`` hasta que un golpe acierta (``ParryRewards`` lo arma).'''

    STAGE = ModifierStage.ADD

    amount : int                # 0: desarmado

    def __init__(self) -> None:
        self.amount = 0

    @property
    def armed(self) -> bool:
        return self.amount > 0

    def arm(self, amount : int = Config.PARRY_BONUS_DAMAGE) -> None:
        '''El próximo golpe que acierte suma ``amount`` (dos parries seguidos no se acumulan).'''
        self.amount = max(self.amount, amount)

    def clear(self) -> None:
        self.amount = 0

    @override
    def apply(self, move : WeaponMove, damage : int) -> int:
        return damage + self.amount

    @override
    def landed(self) -> None:
        self.amount = 0


class TunedMultiplier(DamageModifier):
    '''Con el diapasón afinado (``Resonance.tuned``), los golpes cuerpo a cuerpo hacen ``factor`` veces más.'''

    STAGE = ModifierStage.MULTIPLY

    resonance : Resonance
    factor : int

    def __init__(self, resonance : Resonance, factor : int = Config.TUNED_MELEE_MULTIPLIER) -> None:
        self.resonance = resonance
        self.factor = factor

    @override
    def apply(self, move : WeaponMove, damage : int) -> int:
        return damage * self.factor if self.resonance.tuned else damage
