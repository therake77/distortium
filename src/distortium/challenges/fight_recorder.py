from __future__ import annotations

import weakref
from datetime import datetime
from typing import TYPE_CHECKING, override

from distortium.bosses.boss_fight import BossFight
from distortium.challenges.run_stats import RunStats
from distortium.entities.combat import Team
from distortium.entities.health import HealthEvent
from distortium.entities.parry import ParryEvent
from distortium.entities.weapon import WeaponHit
from distortium.levels.level_events import ArenaLocked, LevelEvent
from distortium.world.base import WorldSystem

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.entities.player import Player
    from distortium.levels.level_events import LevelEvents
    from distortium.world.base import World


class FightRecorder(WorldSystem):
    '''Registra un intento de desafío y arma su ``RunStats`` (patrón Observer: solo escucha).

    No toca la pelea ni al jugador: se suscribe a lo que ya avisan y lee unos pocos contadores.

    - Reloj: arranca con ``ArenaLocked`` (el encierro en la arena) y se para cuando el jefe llega a 0
      (``BossFight.finished``, aunque todavía se esté deshaciendo) o cuando el jugador muere (``Health``
      ``DIED``, no al terminar de ceder a la niebla). Cuenta **tiempo de simulación del mundo**: corre
      como ``WorldSystem``, así que recibe el ``dt`` que recibe el mundo. Los congelamientos de los
      golpes (*hit stop*) no suman y la cámara lenta suma a su velocidad (un parry no te cuesta tiempo).
      La pausa tampoco suma: el mundo no corre.
    - Jugador: daño y golpes recibidos (``Health``), parries intentados y exitosos (``Parry``), golpes
      del diapasón que dañaron (``TuningFork``); y, por diferencia entre el principio y el final,
      dashes (``PlayerController.dashes``), ondas (``WaveCharge.waves_fired``) y afinaciones
      (``Resonance.tunings``).
    - Enemigos: el daño hecho se suma de la vida de cada entidad enemiga (el tigre, las figuras, el tigre
      nuevo que aparece al regenerarse): cuenta todos los ataques, también las ondas.
    - Pelea (``BossFight``): cuánto dura cada fase (``phase``) y la vida que le queda al jefe
      (``boss_fraction``), que queda como progreso en una derrota.

    Se agrega al mundo como sistema (``ChallengeMode`` lo hace al armar el nivel) y ``finish`` cierra el
    intento una sola vez.
    '''

    challenge : str
    player : Player
    fight : BossFight | None
    stats : RunStats
    started : bool              # la arena ya se cerró
    stopped : bool              # el reloj ya se paró (el jefe cayó o el jugador murió)
    result : RunStats | None    # el intento cerrado (``finish``)
    _watching : weakref.WeakSet[Entity]     # entidades enemigas cuya vida ya se escucha
    _pending_start : bool       # se cerró la arena: buscar la pelea en el próximo ``update``
    _base_dashes : int
    _base_waves : int
    _base_tunings : int

    def __init__(self, challenge : str, player : Player, events : LevelEvents) -> None:
        self.challenge = challenge
        self.player = player
        self.fight = None
        self.stats = RunStats(challenge, victory=False)
        self.started = False
        self.stopped = False
        self.result = None
        self._watching = weakref.WeakSet()
        self._pending_start = False
        controller = player.controller
        self._base_dashes = controller.dashes
        self._base_waves = controller.charge.waves_fired
        self._base_tunings = controller.resonance.tunings
        events.subscribe(self._on_level_event)
        assert player.health is not None
        player.health.subscribe(self._on_player_health)
        player.parry.subscribe(self._on_parry)
        player.weapon.subscribe(self._on_weapon_hit)

    @property
    def running(self) -> bool:
        return self.started and not self.stopped and self.result is None

    @property
    def boss_defeated(self) -> bool:
        return self.fight is not None and self.fight.finished

    @override
    def update(self, dt : float, world : World) -> None:
        if self._pending_start:
            self._pending_start = False
            self.fight = next((system for system in world.systems if isinstance(system, BossFight)), None)
        self._watch_enemies(world)
        if self.fight is not None and self.fight.finished:
            self.stopped = True             # el jefe cayó en el paso anterior: el reloj no suma este
        if not self.running:
            return
        self.stats.time += dt
        if self.fight is not None:
            phase = self.fight.phase
            self.stats.phase_times[phase] = self.stats.phase_times.get(phase, 0.0) + dt

    def finish(self, victory : bool) -> RunStats:
        '''Cierra el intento (una sola vez: las siguientes llamadas devuelven lo mismo).'''
        if self.result is not None:
            return self.result
        stats = self.stats
        stats.victory = victory
        controller = self.player.controller
        stats.dashes = controller.dashes - self._base_dashes
        stats.waves = controller.charge.waves_fired - self._base_waves
        stats.tunings = controller.resonance.tunings - self._base_tunings
        stats.boss_remaining = 0.0 if victory else (self.fight.boss_fraction if self.fight is not None else 1.0)
        stats.date = datetime.now().isoformat(timespec="seconds")
        self.result = stats
        return stats

    # ------------------------------------------------------------------ oyentes

    def _on_level_event(self, event : LevelEvent) -> None:
        if isinstance(event, ArenaLocked) and not self.started:
            self.started = True
            self._pending_start = True

    def _on_player_health(self, event : HealthEvent, amount : float) -> None:
        if not self.running:
            return
        if event == HealthEvent.DAMAGED:
            self.stats.damage_taken += amount
            self.stats.hits_taken += 1
        elif event == HealthEvent.DIED:
            self.stopped = True

    def _on_parry(self, event : ParryEvent) -> None:
        if not self.running:
            return
        if event == ParryEvent.STARTED:
            self.stats.parries += 1
        elif event == ParryEvent.SUCCEEDED:
            self.stats.parries_succeeded += 1

    def _on_weapon_hit(self, hit : WeaponHit) -> None:
        if self.running and hit.result.landed:
            self.stats.hits_landed += 1

    def _on_enemy_health(self, event : HealthEvent, amount : float) -> None:
        if self.running and event == HealthEvent.DAMAGED:
            self.stats.damage_dealt += amount

    def _watch_enemies(self, world : World) -> None:
        '''Empieza a escuchar la vida de las entidades enemigas nuevas.'''
        for entity in world.entities:
            if entity.team == Team.ENEMY and entity.health is not None and entity not in self._watching:
                self._watch(entity)

    def _watch(self, entity : Entity) -> None:
        assert entity.health is not None
        self._watching.add(entity)
        entity.health.subscribe(self._on_enemy_health)
