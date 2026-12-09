from __future__ import annotations

from typing import override

from pygame import Vector2

from distortium.entities.base import Entity
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.player_controller import PlayerController
from distortium.entities.visual import StateVisual
from distortium.input.input_state import InputState
from distortium.physics.body import Body
from distortium.shared.graphics import Graphic


class PlayerVisual(StateVisual):
    '''Dibuja al jugador según ``entity.state``, que escribe el ``PlayerController``.

    Si no hay gráfico para un estado se usa uno parecido (``FALLBACKS``), así se pueden
    agregar estados nuevos antes de tener su animación.
    '''

    FALLBACKS : dict[str, str] = {
        MovementState.WALL_SLIDE: MovementState.FALL,
    }

    @override
    def choose_state(self, entity : Entity) -> str:
        state = entity.state
        if state in self.graphics:
            return state
        return self.FALLBACKS.get(state, MovementState.IDLE)


class Player(Entity):
    '''El jugador: ``Entity`` armada con cuerpo, cerebro (``PlayerController``) y visual (``PlayerVisual``).

    Los ``graphics`` se inyectan desde afuera (dibujados en código o cargados de una hoja de sprites)
    y deben tener un ``Graphic`` por cada estado de ``STATES``. Se dibujan mirando a la derecha y
    centrados sobre la hitbox, apoyados en su borde inferior.

    ``input_state`` es el que actualiza ``Game`` en cada paso fijo.
    '''

    BODY_WIDTH : int = 24
    BODY_HEIGHT : int = 54
    STATES : tuple[str, ...] = (MovementState.IDLE, MovementState.RUN, MovementState.JUMP, MovementState.FALL)

    controller : PlayerController

    def __init__(
            self,
            position : Vector2,
            graphics : dict[str, Graphic],
            input_state : InputState,
            params : MovementParams | None = None
        ) -> None:
        missing = [state for state in self.STATES if state not in graphics]
        if missing:
            raise ValueError(f"[Player]: faltan gráficos para los estados {missing}")

        body = Body(size=Vector2(self.BODY_WIDTH, self.BODY_HEIGHT))
        # Alinea el sprite con el centro y el borde inferior de la hitbox
        first = graphics[MovementState.IDLE].frame_at(0.0)
        offset = Vector2((self.BODY_WIDTH - first.get_width()) / 2, self.BODY_HEIGHT - first.get_height())
        self.controller = PlayerController(input_state, params)
        super().__init__(
            position,
            body=body,
            brain=self.controller,
            visual=PlayerVisual(graphics, MovementState.IDLE, offset)
        )
