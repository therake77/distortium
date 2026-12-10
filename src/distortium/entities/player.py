from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from pygame import Vector2

from distortium.entities.appearance import Appearance
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Team
from distortium.entities.health import Health, HealthEvent
from distortium.entities.hurt_feedback import HurtFeedback
from distortium.entities.mist_yield import MistYield
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryParams
from distortium.entities.player_controller import PlayerController
from distortium.entities.visual import StateResolver
from distortium.entities.weapon import TuningFork
from distortium.input.input_state import InputState
from distortium.physics.body import Body
from distortium.shared.config import Config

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
    golpear solo se ve su estela (``StabTrail``).

    Muerte: al quedarse sin vida pierde el control y "cede a la niebla" (``mist_yield``); al terminar,
    ``mist_yield`` avisa a sus suscriptores (el nivel emite ``PlayerDied``).

    ``input_state`` es el que actualiza la escena de juego (``GameplayScene``) en cada paso fijo.
    '''

    DRAW_LAYER : int = 30
    BODY_WIDTH : int = 24
    BODY_HEIGHT : int = 54
    STATES : tuple[str, ...] = (MovementState.IDLE, MovementState.RUN, MovementState.JUMP, MovementState.FALL)
    FALLBACKS : ClassVar[dict[str, str]] = {
        MovementState.WALL_SLIDE: MovementState.FALL,
        MovementState.HURT: MovementState.FALL,
        MovementState.DODGE: MovementState.RUN,
        MovementState.ATTACK_UP: MovementState.ATTACK,
        MovementState.ATTACK_DOWN: MovementState.ATTACK,
        MovementState.COMBO_1: MovementState.ATTACK,
        MovementState.COMBO_2: MovementState.ATTACK,
        MovementState.COMBO_3: MovementState.ATTACK,
        MovementState.COMBO_4: MovementState.ATTACK,
        MovementState.CARGA_ONDA: MovementState.ATTACK,
    }
    BLINK_ALPHA : int = 70          # opacidad en la mitad "apagada" del parpadeo

    controller : PlayerController
    mist_yield : MistYield
    hurt_feedback : HurtFeedback
    weapon_part : str | None
    weapon_hand_part : str | None
    weapon_glow_part : str | None
    _blink : float

    def __init__(
            self,
            position : Vector2,
            appearance : Appearance,
            input_state : InputState,
            params : MovementParams | None = None,
            parry_params : ParryParams | None = None,
            weapon : TuningFork | None = None
        ) -> None:
        missing = [state for state in self.STATES if state not in appearance.states]
        if missing:
            raise ValueError(f"[Player]: faltan gráficos para los estados {missing}")

        body = Body(size=Vector2(self.BODY_WIDTH, self.BODY_HEIGHT))
        resolver = StateResolver(appearance.states, MovementState.IDLE, self.FALLBACKS)
        self.controller = PlayerController(input_state, params, parry_params, weapon)
        self.weapon_part = appearance.weapon_part
        self.weapon_hand_part = appearance.weapon_hand_part
        self.weapon_glow_part = appearance.weapon_glow_part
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
        assert self.health is not None
        self.hurt_feedback = HurtFeedback(self.health)
        self.controller.bind_health(self.health)
        self.health.subscribe(self._on_health)
        self._update_weapon_visibility()

    @property
    def parry(self) -> Parry:
        '''El parry del jugador: los ataques enemigos llaman ``parry.try_deflect`` y la UI se suscribe a sus eventos.'''
        return self.controller.parry

    @property
    def weapon(self) -> TuningFork:
        return self.controller.weapon

    @property
    def resonance_step(self) -> int:
        return self.controller.resonance_step

    @property
    def tuned(self) -> bool:
        return self.controller.tuned

    @property
    def harmony_fraction(self) -> float:
        return self.controller.harmony_fraction

    @property
    def hurt_flash(self) -> float:
        return self.hurt_feedback.intensity

    @property
    def dodge_ready(self) -> bool:
        return self.controller.dodge_ready

    @property
    def wave_charge_fraction(self) -> float:
        return self.controller.wave_charge_fraction

    @override
    def update(self, dt : float, world : World) -> None:
        self.hurt_feedback.bind(world)
        self.hurt_feedback.update(dt)
        super().update(dt, world)
        self._update_weapon_visibility()
        self._update_blink(dt)
        self.mist_yield.update(dt, self, world)

    @override
    def deflects(self, attack : Attack) -> bool:
        return self.parry.try_deflect(attack, self)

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
        self.mist_yield.reset()
        self.hurt_feedback.reset()
        self.alive = True
        if self.visual is not None:
            self.visual.alpha = 255
        self._update_weapon_visibility()

    def _on_health(self, event : HealthEvent, amount : float) -> None:
        '''Al morir: sin control (el cuerpo sigue cayendo y frenando) y empieza a ceder a la niebla.'''
        if event == HealthEvent.DIED:
            self.controller.enabled = False
            self.mist_yield.start()

    def _update_weapon_visibility(self) -> None:
        '''Muestra el arma en mano durante ataque, carga o parry, a la espalda en reposo, y brillo solo si está afinada.'''
        if self.visual is None:
            return
        in_hand = self.weapon.busy or self.parry.busy or self.controller.charging_wave
        if self.weapon_part is not None:
            self.visual.set_part_hidden(self.weapon_part, in_hand)
        if self.weapon_hand_part is not None:
            self.visual.set_part_hidden(self.weapon_hand_part, not in_hand)
        if self.weapon_glow_part is not None:
            tuned = bool(getattr(self.weapon, "tuned", False)) or self.controller.tuned
            self.visual.set_part_hidden(self.weapon_glow_part, not (in_hand and tuned))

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
