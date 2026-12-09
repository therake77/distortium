from __future__ import annotations

from pygame import Vector2

from distortium.entities.appearance import Appearance
from distortium.entities.base import Entity
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryParams
from distortium.entities.player_controller import PlayerController
from distortium.entities.visual import StateResolver
from distortium.input.input_state import InputState
from distortium.physics.body import Body


class Player(Entity):
    '''El jugador: ``Entity`` armada con cuerpo, cerebro (``PlayerController``) y un visual.

    El aspecto se inyecta desde afuera como un ``Appearance`` (patrón Strategy): una hoja de frames o
    un esqueleto por piezas, el jugador no lo distingue. Debe cubrir al menos los estados de
    ``STATES``; los que falten se dibujan con uno parecido (``FALLBACKS``) o con ``IDLE``, así se
    pueden agregar estados nuevos antes de tener su animación. Se dibuja mirando a la derecha,
    centrado sobre la hitbox y apoyado en su borde inferior.

    ``input_state`` es el que actualiza ``Game`` en cada paso fijo.
    '''

    BODY_WIDTH : int = 24
    BODY_HEIGHT : int = 54
    STATES : tuple[str, ...] = (MovementState.IDLE, MovementState.RUN, MovementState.JUMP, MovementState.FALL)
    FALLBACKS : dict[str, str] = {
        MovementState.WALL_SLIDE: MovementState.FALL,
    }

    controller : PlayerController

    def __init__(
            self,
            position : Vector2,
            appearance : Appearance,
            input_state : InputState,
            params : MovementParams | None = None,
            parry_params : ParryParams | None = None
        ) -> None:
        missing = [state for state in self.STATES if state not in appearance.states]
        if missing:
            raise ValueError(f"[Player]: faltan gráficos para los estados {missing}")

        body = Body(size=Vector2(self.BODY_WIDTH, self.BODY_HEIGHT))
        resolver = StateResolver(appearance.states, MovementState.IDLE, self.FALLBACKS)
        self.controller = PlayerController(input_state, params, parry_params)
        super().__init__(
            position,
            body=body,
            brain=self.controller,
            visual=appearance.build(Vector2(self.BODY_WIDTH, self.BODY_HEIGHT), resolver)
        )

    @property
    def parry(self) -> Parry:
        '''El parry del jugador: los ataques enemigos llaman ``parry.try_deflect`` y la UI se suscribe a sus eventos.'''
        return self.controller.parry
