from __future__ import annotations

from distortium.entities.damage_modifier import ParryBonus
from distortium.entities.health import Health
from distortium.entities.parry import Parry, ParryEvent
from distortium.shared.config import Config


class ParryRewards:
    '''Lo que gana el jugador al rebatir (patrón Observer del parry exitoso).

    - Cura ``PARRY_HEAL`` de vida.
    - Arma el ``ParryBonus`` del diapasón: el próximo golpe que acierte suma ``PARRY_BONUS_DAMAGE``.

    La Armonía que suma rebatir la cuenta ``Harmony`` por su lado; los destellos, el sonido y el retroceso
    tampoco son de aquí (``ParryFeedback``, ``CombatAudio``, ``PlayerController.recoil``).
    '''

    bonus : ParryBonus
    health : Health

    def __init__(self, parry : Parry, bonus : ParryBonus, health : Health) -> None:
        self.bonus = bonus
        self.health = health
        parry.subscribe(self._on_parry)

    def _on_parry(self, event : ParryEvent) -> None:
        if event != ParryEvent.SUCCEEDED:
            return
        self.health.heal(Config.PARRY_HEAL)
        self.bonus.arm(Config.PARRY_BONUS_DAMAGE)
