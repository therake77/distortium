from __future__ import annotations

from typing import TYPE_CHECKING, Protocol

from distortium.shared.config import Config

if TYPE_CHECKING:
    from distortium.bosses.boss_info import BossInfo
    from distortium.entities.health import Health
    from distortium.entities.player import Player


class PlayerReadout(Protocol):
    '''Lo que el HUD lee del jugador. ``ProfessorReadout`` lo arma a partir de un ``Player``.'''

    @property
    def health(self) -> Health: ...

    @property
    def chain(self) -> int: ...             # notas encadenadas de la resonancia (0..4)

    @property
    def tuned(self) -> bool: ...            # el diapasón está afinado

    @property
    def wave_charge(self) -> float: ...     # carga de la onda, 0..1 (1: completa)

    @property
    def harmony(self) -> float: ...         # Armonía, 0..1 (1: el acorde está disponible)

    @property
    def dash_ready(self) -> bool: ...

    @property
    def hurt_flash(self) -> float: ...      # cuánto se ve el borde rojo de un golpe recibido, 0..1


class BossReadout(Protocol):
    '''Lo que el HUD lee de una pelea de jefe (``BossFight`` lo cumple).'''

    @property
    def info(self) -> BossInfo: ...

    @property
    def boss_fraction(self) -> float: ...       # vida del jefe, 0..1 (0: no mostrar la barra)

    @property
    def phase(self) -> str: ...

    @property
    def pending_fraction(self) -> float: ...    # vida que recuperaría el jefe (0: nada)

    @property
    def timer_fraction(self) -> float: ...      # lo que queda de la fase con tiempo (0: no mostrar)


class ProfessorReadout:
    '''Adapta un ``Player`` a ``PlayerReadout`` (patrón Adapter): el HUD no conoce al jugador ni a sus
    componentes (controlador, resonancia, onda, Armonía, dash, ``HurtFeedback``).'''

    player : Player

    def __init__(self, player : Player) -> None:
        self.player = player

    @property
    def health(self) -> Health:
        assert self.player.health is not None
        return self.player.health

    @property
    def chain(self) -> int:
        return self.player.controller.resonance.chain

    @property
    def tuned(self) -> bool:
        return self.player.controller.resonance.tuned

    @property
    def wave_charge(self) -> float:
        charge = self.player.controller.charge
        if not charge.charging:
            return 0.0
        return max(0.0, min(1.0, charge.charge / Config.WAVE_FULL_CHARGE))

    @property
    def harmony(self) -> float:
        return self.player.controller.harmony.fraction

    @property
    def dash_ready(self) -> bool:
        controller = self.player.controller
        return not controller.dash.active and not controller.dash_cooldown.active

    @property
    def hurt_flash(self) -> float:
        return self.player.hurt_feedback.intensity
