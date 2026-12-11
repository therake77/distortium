from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.audio.combat_audio import CombatAudio
from distortium.audio.sound_library import SoundLibrary
from distortium.entities.appearance import Appearance
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Team
from distortium.entities.health import Health, HealthEvent
from distortium.entities.hurt_feedback import HurtFeedback
from distortium.entities.mist_yield import MistYield
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryParams
from distortium.entities.parry_feedback import ParryFeedback
from distortium.entities.parry_rewards import ParryRewards
from distortium.entities.player_controller import PlayerController
from distortium.entities.skeleton_visual import SkeletonVisual
from distortium.entities.visual import StateResolver
from distortium.entities.weapon import TuningFork
from distortium.input.input_state import InputState
from distortium.physics.body import Body
from distortium.shared.config import Config
from distortium.vfx.particles.combat_particles import CombatParticles

if TYPE_CHECKING:
    from distortium.world.base import World


class Player(Entity):
    '''El jugador: ``Entity`` armada con cuerpo, cerebro (``PlayerController``), vida y un visual.

    El aspecto se inyecta desde afuera como un ``Appearance`` (patrón Strategy): una hoja de frames o
    un esqueleto por piezas, el jugador no lo distingue. Debe cubrir al menos los estados de
    ``STATES``; los que falten se dibujan con uno parecido (``FALLBACKS``) o con ``IDLE``, así se
    pueden agregar estados nuevos antes de tener su animación. Se dibuja mirando a la derecha,
    centrado sobre la hitbox y apoyado en su borde inferior.

    Combate: rebate con su parry (``deflects``), los empujes pasan por el controlador (``knock_back``)
    y tras recibir daño parpadea mientras es invulnerable. El diapasón se dibuja como una pieza del
    aspecto (``Appearance.weapon_part``, colgada a la espalda) que se oculta mientras el arma ataca: al
    golpear solo se ve su estela (``StabTrail`` o ``SweepTrail``).

    Rebatir: toma el diapasón en la mano (``guard_part``, se oculta el de la espalda) y ``parry_feedback``
    suma los brillos, el destello y la cámara lenta (``ParryFeedback``). El impacto de lo rebatido lo hace
    retroceder un poco (``PlayerController.recoil``).

    Recompensas y golpes recibidos: ``rewards`` (``ParryRewards``) cura y carga el próximo golpe al
    rebatir; ``hurt_feedback`` (``HurtFeedback``) congela, sacude y enciende el borde rojo al recibir daño.
    La Armonía del controlador también escucha la vida (perder afina).

    Sonido y partículas: ``audio`` (``CombatAudio``, con los efectos de ``sounds``) y ``particles``
    (``CombatParticles``) escuchan los eventos del parry, el arma, la onda, la Armonía, la vida y el
    movimiento; el jugador solo los conecta al crearse.

    Muerte: al quedarse sin vida pierde el control y "cede a la niebla" (``mist_yield``); al terminar,
    ``mist_yield`` avisa a sus suscriptores (el nivel emite ``PlayerDied``).

    ``input_state`` es el que actualiza la escena de juego (``GameplayScene``) en cada paso fijo.
    '''

    DRAW_LAYER : int = 30
    BODY_WIDTH : int = 24
    BODY_HEIGHT : int = 54
    STATES : tuple[str, ...] = (MovementState.IDLE, MovementState.RUN, MovementState.JUMP, MovementState.FALL)
    FALLBACKS : dict[str, str] = {
        MovementState.WALL_SLIDE: MovementState.FALL,
        MovementState.DASH: MovementState.RUN,
        MovementState.HURT: MovementState.FALL,
        MovementState.ATTACK_UP: MovementState.ATTACK,
        MovementState.ATTACK_DOWN: MovementState.ATTACK,
        MovementState.SWEEP: MovementState.ATTACK,
        MovementState.COUNTER_SWEEP: MovementState.ATTACK,
        MovementState.SLAM: MovementState.ATTACK,
        MovementState.PARRY_RIPOSTE: MovementState.PARRY,
        MovementState.PARRY_RECOVER: MovementState.PARRY,
        MovementState.WAVE_CHARGE: MovementState.ATTACK,
        MovementState.WAVE_RELEASE: MovementState.ATTACK,
        MovementState.THROW: MovementState.ATTACK,
    }
    BLINK_ALPHA : int = 70          # opacidad en la mitad "apagada" del parpadeo

    controller : PlayerController
    mist_yield : MistYield
    weapon_part : str | None        # pieza del aspecto que dibuja el arma (se oculta al atacar)
    guard_part : str | None         # la misma arma en la mano (solo se ve al rebatir)
    guard_ends : tuple[tuple[float, float], tuple[float, float]] | None
    parry_feedback : ParryFeedback
    rewards : ParryRewards
    hurt_feedback : HurtFeedback
    audio : CombatAudio
    particles : CombatParticles
    _blink : float

    def __init__(
            self,
            position : Vector2,
            appearance : Appearance,
            input_state : InputState,
            params : MovementParams | None = None,
            parry_params : ParryParams | None = None,
            weapon : TuningFork | None = None,
            sounds : SoundLibrary | None = None
        ) -> None:
        missing = [state for state in self.STATES if state not in appearance.states]
        if missing:
            raise ValueError(f"[Player]: faltan gráficos para los estados {missing}")

        body = Body(size=Vector2(self.BODY_WIDTH, self.BODY_HEIGHT))
        resolver = StateResolver(appearance.states, MovementState.IDLE, self.FALLBACKS)
        self.controller = PlayerController(input_state, params, parry_params, weapon)
        self.weapon_part = appearance.weapon_part
        self.guard_part = appearance.guard_part
        self.guard_ends = appearance.guard_ends
        self._blink = 0.0
        super().__init__(
            position,
            body=body,
            brain=self.controller,
            visual=appearance.build(Vector2(self.BODY_WIDTH, self.BODY_HEIGHT), resolver),
            health=Health(Config.PLAYER_MAX_HEALTH, Config.PLAYER_INVULNERABILITY),
            team=Team.PLAYER
        )
        self.mist_yield = MistYield()
        self.parry_feedback = ParryFeedback(self.parry, self.spear, lambda: Vector2(self.center), self.weapon.impact_color)
        assert self.health is not None
        self.rewards = ParryRewards(self.parry, self.controller.parry_bonus, self.health)
        self.hurt_feedback = HurtFeedback(self.health, lambda: Vector2(self.center))
        self.controller.harmony.watch(self.health)
        self.audio = CombatAudio(sounds)
        self.audio.bind(self)
        self.particles = CombatParticles(self.fork_tip, self.weapon.impact_color, lambda: Vector2(self.center))
        self.particles.bind(self)
        self.controller.charge.fork = self.spear
        self.controller.charge.tip = self.fork_tip
        self._update_weapon_visibility()
        self.health.subscribe(self._on_health)

    @property
    def parry(self) -> Parry:
        '''El parry del jugador: los ataques enemigos llaman ``parry.try_deflect`` y la UI se suscribe a sus eventos.'''
        return self.controller.parry

    @property
    def weapon(self) -> TuningFork:
        return self.controller.weapon

    @override
    def update(self, dt : float, world : World) -> None:
        super().update(dt, world)
        self._update_weapon_visibility()
        self.parry_feedback.update(world)
        self.hurt_feedback.update(dt, world)
        self.particles.update(world)
        self.audio.update()
        self._update_blink(dt)
        self.mist_yield.update(dt, self, world)

    @override
    def deflects(self, attack : Attack) -> bool:
        '''Rebate con el parry; si lo logra, el impacto lo empuja un poco lejos de donde vino el golpe.'''
        if not self.parry.try_deflect(attack, self):
            return False
        self.controller.recoil(attack.origin, self.center, self.facing)
        return True

    @override
    def receive_hit(self, attack : Attack) -> HitResult:
        '''Resuelve el golpe y, si dañó, avisa a ``hurt_feedback`` de dónde vino.'''
        result = super().receive_hit(attack)
        if result.landed:
            self.hurt_feedback.struck(attack.origin)
        return result

    @override
    def knock_back(self, velocity : Vector2, duration : float) -> None:
        assert self.body is not None
        self.controller.push(self.body, velocity, duration)

    def respawn(self, position : Vector2, facing : int = 1) -> None:
        '''Vuelve a empezar en ``position``: vida llena, quieto y con control.'''
        assert self.body is not None and self.health is not None
        self.position = Vector2(position)
        self.facing = facing
        self.body.velocity = Vector2(0, 0)
        self.health.reset()
        self.controller.reset()
        self.parry_feedback.reset()
        self.hurt_feedback.reset()
        self.particles.reset()
        self.audio.reset()
        self.mist_yield.reset()
        self.alive = True
        if self.visual is not None:
            self.visual.alpha = 255

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        '''Al morir: sin control (el cuerpo sigue cayendo y frenando) y empieza a ceder a la niebla.'''
        if event == HealthEvent.DIED:
            self.controller.enabled = False
            self.mist_yield.start()

    def spear(self) -> tuple[Vector2, Vector2] | None:
        '''Pomo y púas del diapasón en la mano, en el mundo (para los efectos del parry). Sin esqueleto,
        una diagonal aproximada delante del pecho.'''
        if self.guard_part is not None and self.guard_ends is not None and isinstance(self.visual, SkeletonVisual):
            pommel = self.visual.locate(self, self.guard_part, self.guard_ends[0])
            tines = self.visual.locate(self, self.guard_part, self.guard_ends[1])
            if pommel is not None and tines is not None:
                return pommel[0], tines[0]
        center = Vector2(self.center)
        return center + Vector2(-12 * self.facing, 18), center + Vector2(16 * self.facing, -24)

    def fork_tip(self) -> Vector2:
        '''Las púas del diapasón que se ve: en la mano si lo tiene ahí, si no a la espalda.'''
        if self.controller.holds_fork:
            ends = self.spear()
            if ends is not None:
                return ends[1]
        if self.weapon_part is not None and self.guard_ends is not None and isinstance(self.visual, SkeletonVisual):
            found = self.visual.locate(self, self.weapon_part, self.guard_ends[1])
            if found is not None:
                return found[0]
        return Vector2(self.center) + Vector2(-8 * self.facing, -30)

    def _update_weapon_visibility(self) -> None:
        '''El arma de la espalda se esconde mientras ataca (el golpe se ve como una estela), rebate o carga
        la onda (la toma en la mano: ``guard_part``) y vuelve al terminar. Mientras anda lanzada
        (``fork_out``) no se ve ni en la espalda ni en la mano: se dibuja el ``ThrownFork``.'''
        if self.visual is None:
            return
        guarding = self.controller.holds_fork
        away = self.controller.fork_out
        if self.weapon_part is not None:
            self.visual.set_part_hidden(self.weapon_part, self.weapon.busy or guarding or away)
        if self.guard_part is not None:
            self.visual.set_part_hidden(self.guard_part, not guarding or away)

    def _update_blink(self, dt : float) -> None:
        '''Mientras es invulnerable tras un golpe, el profesor parpadea.'''
        if self.visual is None or self.health is None:
            return
        if not self.health.invulnerability.active or not self.health.alive:
            self._blink = 0.0
            if self.health.alive:
                self.visual.alpha = 255
            return
        self._blink += dt
        on = int(self._blink / Config.PLAYER_BLINK_PERIOD) % 2 == 0
        self.visual.alpha = 255 if on else self.BLINK_ALPHA
