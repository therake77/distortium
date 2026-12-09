from __future__ import annotations

from typing import TYPE_CHECKING, override

from distortium.entities.brain import Brain
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryParams
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.physics.body import Body
from distortium.physics.solver import PhysicsSolver
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class PlayerController(Brain):
    '''Controlador del jugador: traduce el input en velocidad, con el game feel estilo metroidvania.

    No mueve nada: escribe ``body.velocity``, ``body.gravity_scale``, ``body.drop_through``,
    ``entity.facing`` y ``entity.state``. La física hace el resto.

    Los ``contacts`` que lee son los del paso de física anterior (el brain corre antes que la física).
    '''

    input : InputState
    params : MovementParams
    coyote : Timer             # se puede saltar aunque se haya dejado el suelo hace un instante
    jump_buffer : Timer        # un salto apretado justo antes de aterrizar se ejecuta al aterrizar
    drop_through : Timer       # mientras está activo se atraviesan las one-way
    wall_jump_lock : Timer     # tras un wall jump el input horizontal se ignora un momento
    parry : Parry              # rebatir: la mecánica vive en ``Parry``; aquí solo se inicia y se decide qué bloquea
    jumping : bool            # subiendo por un salto propio (para el salto variable)
    wall_sliding : bool
    normal_max_fall : float | None   # max_fall original del body; el wall slide lo baja temporalmente
    state : MovementState

    def __init__(
            self,
            input_state : InputState,
            params : MovementParams | None = None,
            parry_params : ParryParams | None = None
        ) -> None:
        self.input = input_state
        self.params = params if params is not None else MovementParams.from_config()
        self.parry = Parry(parry_params)
        self.coyote = Timer(self.params.coyote_time)
        self.jump_buffer = Timer(self.params.jump_buffer_time)
        self.drop_through = Timer(self.params.drop_through_time)
        self.wall_jump_lock = Timer(self.params.wall_jump_lock)
        self.jumping = False
        self.wall_sliding = False
        self.normal_max_fall = None
        self.state = MovementState.IDLE

    @override
    def update(self, dt : float, entity : Entity, world : World) -> None:
        body = entity.body
        if body is None:
            return
        self._tick_timers(dt, body)
        self._parry(dt)
        self._horizontal(dt, entity, body)
        self._jump(entity, body, world)
        self._jump_cut(body)
        self._gravity(body)
        self._wall_slide(entity, body, world)
        self._update_state(entity, body)

    # ------------------------------------------------------------------ pasos

    def _tick_timers(self, dt : float, body : Body) -> None:
        for timer in (self.coyote, self.jump_buffer, self.drop_through, self.wall_jump_lock):
            timer.update(dt)
        if body.contacts.down:
            self.coyote.start()
        if self.input.was_pressed(Action.JUMP):
            self.jump_buffer.start()
        body.drop_through = self.drop_through.active

    def _parry(self, dt : float) -> None:
        self.parry.update(dt)
        if self.input.was_pressed(Action.PARRY):
            self.parry.start()

    def _parry_locks(self, body : Body) -> bool:
        '''En el suelo, rebatir compromete al jugador: no se mueve ni salta hasta terminar.'''
        return self.parry.busy and self.parry.params.locks_on_ground and body.contacts.down

    def _horizontal(self, dt : float, entity : Entity, body : Body) -> None:
        if self.wall_jump_lock.active:
            return  # conserva el impulso del wall jump
        direction = self.input.axis_x()
        accel = self.params.ground_accel if body.contacts.down else self.params.air_accel
        target = 0.0 if self._parry_locks(body) else direction * self.params.run_speed
        body.velocity.x = PlayerController._approach(body.velocity.x, target, accel * dt)
        # Mientras rebate no cambia de lado: el parry solo cubre hacia donde mira
        if direction != 0 and not self.parry.busy:
            entity.facing = direction

    def _jump(self, entity : Entity, body : Body, world : World) -> None:
        if not self.jump_buffer.active or self._parry_locks(body):
            return

        # Abajo + saltar sobre una plataforma one-way: bajar a través de ella
        floor = body.contacts.floor
        if self.input.is_held(Action.DOWN) and body.contacts.down and floor is not None and floor.one_way:
            self.drop_through.start()
            body.drop_through = True
            self.jump_buffer.stop()
            self.coyote.stop()
            return

        # Salto normal: en el suelo o dentro del coyote time
        if self.coyote.active:
            body.velocity.y = -self.params.jump_speed
            self._consume_jump()
            return

        # Wall jump: en el aire, pegado a una pared
        if self.params.can_wall_jump and not body.contacts.down:
            side = PhysicsSolver.wall_side(entity.position, body, world.ground)
            if side != 0:
                body.velocity.x = -side * self.params.wall_jump_velocity.x
                body.velocity.y = -self.params.wall_jump_velocity.y
                entity.facing = -side
                self.wall_jump_lock.start()
                self._consume_jump()

    def _jump_cut(self, body : Body) -> None:
        '''Salto variable: si se suelta saltar mientras sube, se corta la subida (una sola vez).

        Usa ``is_held`` y no ``was_released`` para cubrir también el salto del buffer:
        si se apretó y soltó antes de aterrizar, el salto sale corto.
        '''
        if not self.jumping:
            return
        if body.velocity.y >= 0:
            self.jumping = False
        elif not self.input.is_held(Action.JUMP):
            body.velocity.y *= self.params.jump_cut
            self.jumping = False

    def _gravity(self, body : Body) -> None:
        '''Gravedad asimétrica: sube con la normal, cae con más.'''
        body.gravity_scale = self.params.fall_multiplier if body.velocity.y > 0 else 1.0

    def _wall_slide(self, entity : Entity, body : Body, world : World) -> None:
        '''Pegado a una pared, empujándola y cayendo: la caída se limita a ``wall_slide_speed``.

        Se hace bajando ``body.max_fall`` (el solver lo aplica después de la gravedad), así
        el tope se respeta exacto en vez de pasarse un paso de gravedad.
        '''
        if self.normal_max_fall is None:
            self.normal_max_fall = body.max_fall
        self.wall_sliding = False
        if self.params.can_wall_jump and not body.contacts.down and body.velocity.y > 0:
            side = PhysicsSolver.wall_side(entity.position, body, world.ground)
            self.wall_sliding = side != 0 and self.input.axis_x() == side
        body.max_fall = self.params.wall_slide_speed if self.wall_sliding else self.normal_max_fall

    def _update_state(self, entity : Entity, body : Body) -> None:
        # Al saltar, contacts.down todavía es del paso anterior: se mira también la velocidad
        grounded = body.contacts.down and body.velocity.y >= 0
        if self.wall_sliding:
            self.state = MovementState.WALL_SLIDE
        elif not grounded:
            self.state = MovementState.JUMP if body.velocity.y < 0 else MovementState.FALL
        elif abs(body.velocity.x) > 1.0:
            self.state = MovementState.RUN
        else:
            self.state = MovementState.IDLE
        if self.parry.busy:
            self.state = MovementState.PARRY    # pisa al resto; ``Parry.phase`` dice en qué fase está
        entity.state = self.state

    # ------------------------------------------------------------------ ayudas

    def _consume_jump(self) -> None:
        self.jump_buffer.stop()
        self.coyote.stop()
        self.jumping = True

    @staticmethod
    def _approach(current : float, target : float, step : float) -> float:
        '''Mueve ``current`` hacia ``target`` como máximo ``step``, sin pasarse.'''
        if current < target:
            return min(current + step, target)
        return max(current - step, target)
