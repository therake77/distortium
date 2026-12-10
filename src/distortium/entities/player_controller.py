from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.entities.brain import Brain
from distortium.entities.combat import Team
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryEvent, ParryParams
from distortium.entities.resonance import Resonance
from distortium.entities.weapon import TuningFork, WeaponHit, WeaponPhase
from distortium.entities.wave_charge import ChargePhase, WaveCharge
from distortium.entities.weapon_combo import WeaponCombo
from distortium.input.action import Action
from distortium.input.input_state import InputState
from distortium.physics.body import Body
from distortium.physics.solver import PhysicsSolver
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


class PlayerController(Brain):
    '''Controlador del jugador: traduce el input en velocidad, con el game feel estilo metroidvania.

    No mueve nada: escribe ``body.velocity``, ``body.gravity_scale``, ``body.drop_through``,
    ``entity.facing`` y ``entity.state``. La física hace el resto.

    Los ``contacts`` que lee son los del paso de física anterior (el brain corre antes que la física).

    Combate: ``weapon`` (el diapasón, con ``Action.ATTACK``: sola, el combo horizontal de ``combo``
    (barrido, contrabarrido, golpe descendente, estocada final); con arriba, estocada hacia arriba; con
    abajo en el aire, estocada hacia abajo con rebote) y ``parry`` no se pisan: mientras uno está
    ocupado el otro no arranca. Mantener atacar carga la onda sonora (``charge``, ``WaveCharge``):
    apunta al cursor si se mantiene con el mouse, o con las flechas si es con el teclado.
    ``resonance`` sube una nota por golpe encadenado y, con un combo entero, afina el diapasón.
    ``push`` fuerza una velocidad durante un rato por encima del control (retroceso al recibir un
    golpe, el rugido del tigre). Con ``enabled`` en False se ignora el input
    (muerte, escenas): el cuerpo sigue cayendo y frenando.
    '''

    RIPOSTE_POSE : float = 0.22     # s que se ve el contragolpe del parry (si no hace otra cosa)
    THREAT_RANGE : float = 360.0    # px: hasta dónde busca una amenaza hacia la cual girarse al rebatir

    input : InputState
    params : MovementParams
    coyote : Timer             # se puede saltar aunque se haya dejado el suelo hace un instante
    jump_buffer : Timer        # un salto apretado justo antes de aterrizar se ejecuta al aterrizar
    drop_through : Timer       # mientras está activo se atraviesan las one-way
    wall_jump_lock : Timer     # tras un wall jump el input horizontal se ignora un momento
    parry : Parry              # rebatir: la mecánica vive en ``Parry``; aquí solo se inicia y se decide qué bloquea
    weapon : TuningFork        # el diapasón; ``_attack`` elige qué movimiento dispara cada input
    combo : WeaponCombo        # qué golpe horizontal sigue a cada toque
    charge : WaveCharge        # la onda sonora cargada
    resonance : Resonance
    push_timer : Timer         # mientras está activo, ``push_velocity.x`` manda sobre el input horizontal
    riposte_pose : Timer       # tras rebatir, la pose del contragolpe se ve aunque la recuperación sea corta
    parry_buffer : Timer       # un parry apretado mientras el golpe propio todavía daña: sale al terminar
    push_velocity : Vector2
    enabled : bool
    jumping : bool            # subiendo por un salto propio (para el salto variable)
    wall_sliding : bool
    normal_max_fall : float | None   # max_fall original del body; el wall slide lo baja temporalmente
    state : MovementState

    def __init__(
            self,
            input_state : InputState,
            params : MovementParams | None = None,
            parry_params : ParryParams | None = None,
            weapon : TuningFork | None = None
        ) -> None:
        self.input = input_state
        self.params = params if params is not None else MovementParams.from_config()
        self.parry = Parry(parry_params)
        self.weapon = weapon if weapon is not None else TuningFork()
        self.weapon.subscribe(self._on_weapon_hit)
        self.combo = WeaponCombo()
        self.resonance = Resonance(self.weapon, self.parry)
        self.charge = WaveCharge(self.resonance, self.weapon.impact_color)
        self.push_timer = Timer(0.0)
        self.riposte_pose = Timer(self.RIPOSTE_POSE)
        self.parry_buffer = Timer(Config.PARRY_BUFFER)
        self.parry.subscribe(self._on_parry)
        self.push_velocity = Vector2(0, 0)
        self.enabled = True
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
        self._parry(dt, entity, world)
        self._attack(dt, entity, body, world)
        self._horizontal(dt, entity, body)
        self._jump(entity, body, world)
        self._jump_cut(body)
        self._gravity(body)
        self._wall_slide(entity, body, world)
        self._update_state(entity, body)

    # ------------------------------------------------------------------ pasos

    def _tick_timers(self, dt : float, body : Body) -> None:
        for timer in (self.coyote, self.jump_buffer, self.drop_through, self.wall_jump_lock, self.push_timer):
            timer.update(dt)
        if body.contacts.down:
            self.coyote.start()
        if self._pressed(Action.JUMP):
            self.jump_buffer.start()
        body.drop_through = self.drop_through.active

    @property
    def guarding(self) -> bool:
        '''¿Tiene el diapasón en la mano para rebatir? (guardia, contragolpe o recuperación del parry).'''
        return (self.parry.busy or self.riposte_pose.active) and not self.weapon.busy and not self.push_timer.active

    @property
    def holds_fork(self) -> bool:
        '''¿Tiene el diapasón en la mano? (rebatiendo o con la onda sonora).'''
        return self.guarding or (self.charge.busy and not self.push_timer.active)

    def _on_parry(self, event : ParryEvent) -> None:
        if event == ParryEvent.SUCCEEDED:
            self.riposte_pose.start()

    def _parry(self, dt : float, entity : Entity, world : World) -> None:
        '''Rebatir tiene prioridad sobre atacar: corta la recuperación de un golpe y la carga de la onda.
        Si el golpe todavía está saliendo (anticipación o daño), el parry se recuerda ``PARRY_BUFFER`` s y
        sale apenas termina esa parte. Al levantar la guardia se gira hacia la amenaza más cercana
        (``_face_threat``): el parry cubre solo el frente y así no falla por estar de espaldas.'''
        self.riposte_pose.update(dt)
        self.parry_buffer.update(dt)
        self.parry.update(dt)
        if self._pressed(Action.PARRY):
            self.parry_buffer.start()
        if not self.parry_buffer.active or self.push_timer.active or self.charge.phase == ChargePhase.RELEASING:
            return
        if self.weapon.busy:
            if self.weapon.phase != WeaponPhase.RECOVERY:
                return                          # el golpe todavía sale: espera
            self.weapon.cancel()
            self.combo.reset()
        if self.charge.charging:
            self.charge.cancel()                # suelta la carga para cubrirse
        if self.parry.start():
            self.parry_buffer.stop()
            self._face_threat(entity, world)

    def _face_threat(self, entity : Entity, world : World) -> None:
        '''Mira hacia la entidad enemiga viva más cercana (un jefe, un susurro en el aire), si hay una cerca.'''
        nearest : Entity | None = None
        best = self.THREAT_RANGE
        for other in world.entities:
            if other.team != Team.ENEMY or not other.alive or other is entity:
                continue
            distance = (other.center - entity.center).length()
            if distance < best:
                nearest, best = other, distance
        if nearest is not None and abs(nearest.center.x - entity.center.x) > 1:
            entity.facing = 1 if nearest.center.x > entity.center.x else -1

    def _attack(self, dt : float, entity : Entity, body : Body, world : World) -> None:
        '''Elige el movimiento según la dirección: arriba o abajo (solo en el aire) son siempre la
        estocada; sin dirección, el siguiente golpe del combo. Mantener atacar carga la onda sonora
        apenas el arma queda libre.'''
        self.resonance.update(dt)
        allowed = not self.parry.busy and not self.push_timer.active and not self.charge.busy
        if self._pressed(Action.ATTACK) and allowed:
            if self._held(Action.UP):
                if self.weapon.start("thrust_up"):
                    self.combo.reset()
            elif self._held(Action.DOWN) and not body.contacts.down:
                if self.weapon.start("thrust_down"):
                    self.combo.reset()
            else:
                self.combo.request()
        self.combo.update(dt, self.weapon, allowed)
        self.weapon.update(dt, entity, world)
        can_charge = not self.weapon.busy and not self.parry.busy and not self.push_timer.active
        self.charge.update(dt, world, self._held(Action.ATTACK), can_charge, self._aim(entity),
                           body.contacts.down, entity.rect.bottom)
        if self.charge.busy:
            self.combo.reset()
            if self.charge.charging and self.charge.aim.x != 0:
                entity.facing = 1 if self.charge.aim.x > 0 else -1     # mira hacia donde apunta

    def _aim(self, entity : Entity) -> Vector2:
        '''Hacia dónde apunta la onda: al cursor si atacar se mantiene con el mouse; si no, con las flechas
        (sin dirección, adelante).'''
        if self.enabled and self.input.held_by_mouse(Action.ATTACK):
            return self.input.pointer_world() - Vector2(entity.center)
        x = self._axis()
        y = int(self._held(Action.DOWN)) - int(self._held(Action.UP))
        if x == 0 and y == 0:
            x = entity.facing
        return Vector2(x, y)

    def _on_weapon_hit(self, hit : WeaponHit) -> None:
        '''Pogo: la estocada abajo que toca algo hace rebotar al profesor (y deja volver a atacar).'''
        body = hit.attacker.body
        if not hit.move.bounce or body is None:
            return
        body.velocity.y = -self.params.pogo_speed
        self.jumping = False
        self.weapon.cancel()

    def _parry_locks(self, body : Body) -> bool:
        '''En el suelo, rebatir compromete al jugador: no se mueve ni salta hasta terminar.'''
        return self.parry.busy and self.parry.params.locks_on_ground and body.contacts.down

    def _horizontal(self, dt : float, entity : Entity, body : Body) -> None:
        if self.push_timer.active:
            body.velocity.x = self.push_velocity.x      # el empuje manda sobre el input
            return
        if self.weapon.lunging > 0 and body.contacts.down:
            body.velocity.x = entity.facing * self.weapon.lunging    # el paso adelante de la estocada final
            return
        if self.wall_jump_lock.active:
            return  # conserva el impulso del wall jump
        direction = self._axis()
        accel = self.params.ground_accel if body.contacts.down else self.params.air_accel
        target = 0.0 if self._parry_locks(body) else direction * self.params.run_speed
        if body.contacts.down:
            target *= self.weapon.move_factor * self.charge.move_factor
        body.velocity.x = PlayerController._approach(body.velocity.x, target, accel * dt)
        # Mientras rebate o ataca no cambia de lado: ambos cubren solo hacia donde mira (al cargar la
        # onda mira hacia donde apunta)
        if direction != 0 and not self.parry.busy and not self.weapon.busy and not self.charge.busy:
            entity.facing = direction

    def _jump(self, entity : Entity, body : Body, world : World) -> None:
        if not self.jump_buffer.active or self._parry_locks(body) or self.push_timer.active:
            return

        # Abajo + saltar sobre una plataforma one-way: bajar a través de ella
        floor = body.contacts.floor
        if self._held(Action.DOWN) and body.contacts.down and floor is not None and floor.one_way:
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
        elif not self._held(Action.JUMP):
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
            self.wall_sliding = side != 0 and self._axis() == side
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
        if self.weapon.busy and self.weapon.current is not None:
            self.state = MovementState(self.weapon.current.state)
        if self.charge.charging:
            self.state = MovementState.WAVE_CHARGE
        elif self.charge.busy:
            self.state = MovementState.WAVE_RELEASE
        if self.parry.window.active:
            self.state = MovementState.PARRY    # pisa al resto
        elif self.parry.busy:
            self.state = MovementState.PARRY_RIPOSTE if self.parry.succeeded else MovementState.PARRY_RECOVER
        elif self.riposte_pose.active and self.state == MovementState.IDLE:
            self.state = MovementState.PARRY_RIPOSTE    # el contragolpe termina de verse si se queda quieto
        if self.push_timer.active:
            self.state = MovementState.HURT
        entity.state = self.state

    # ------------------------------------------------------------------ desde afuera

    def push(self, body : Body, velocity : Vector2, duration : float) -> None:
        '''Empuje forzado: ``velocity.x`` se sostiene ``duration`` s por encima del input; ``velocity.y``
        se aplica una vez (0: no cambia la vertical). Corta la estocada y el salto en curso.'''
        self.push_velocity = Vector2(velocity)
        self.push_timer.start(duration)
        self.weapon.cancel()
        self.combo.reset()
        self.charge.cancel()
        self.riposte_pose.stop()
        self.jumping = False
        body.velocity.x = velocity.x
        if velocity.y != 0:
            body.velocity.y = velocity.y

    def reset(self) -> None:
        '''Vuelve al estado inicial (al reaparecer): sin timers, sin empuje, con control.'''
        for timer in (self.coyote, self.jump_buffer, self.drop_through, self.wall_jump_lock, self.push_timer):
            timer.stop()
        self.parry.window.stop()        # se conserva el objeto: la UI puede estar suscrita a sus eventos
        self.parry.recovery.stop()
        self.parry_buffer.stop()
        self.riposte_pose.stop()
        self.weapon.cancel()
        self.combo.reset()
        self.charge.cancel()
        self.resonance.reset()
        self.jumping = False
        self.wall_sliding = False
        self.enabled = True
        self.state = MovementState.IDLE

    # ------------------------------------------------------------------ input (neutro si está deshabilitado)

    def _axis(self) -> int:
        return self.input.axis_x() if self.enabled else 0

    def _pressed(self, action : Action) -> bool:
        return self.enabled and self.input.was_pressed(action)

    def _held(self, action : Action) -> bool:
        return self.enabled and self.input.is_held(action)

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
