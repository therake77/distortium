from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, override

from pygame import Vector2

from distortium.entities.action_buffer import ActionBuffer
from distortium.entities.brain import Brain
from distortium.entities.combat import Team
from distortium.entities.damage_modifier import ParryBonus, TunedMultiplier
from distortium.entities.effects import MistEffect
from distortium.entities.harmony import Harmony
from distortium.entities.movement_event import MovementEvent
from distortium.entities.movement_params import MovementParams
from distortium.entities.movement_state import MovementState
from distortium.entities.parry import Parry, ParryEvent, ParryParams
from distortium.entities.perfect_chord import PerfectChord
from distortium.entities.resonance import Resonance
from distortium.entities.thrown_fork import ThrownFork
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

    Retroceso del parry (``recoil``): al rebatir, el impacto empuja al profesor ``PARRY_RECOIL_DISTANCE``
    px lejos del golpe en ``PARRY_RECOIL_TIME`` s, frenando. A diferencia de ``push`` no es un golpe
    recibido: no cambia la animación, no corta nada ni bloquea el contragolpe. En el aire empuja igual en
    horizontal y no toca la vertical.

    Dash (``Action.DASH``): un desplazamiento corto y rápido hacia donde apuntan las flechas (sin
    dirección, un paso atrás, sin girarse). No da invulnerabilidad: sirve para salir del alcance de un
    golpe, no para atravesarlo. Corta la recuperación de un golpe propio y la carga de la onda; mientras
    dura no se ataca, rebate ni salta (esos toques se recuerdan y salen al terminar).

    Acorde perfecto (``Action.CHORD``): con la Armonía llena (``harmony``) suelta un ``PerfectChord``
    alrededor del profesor y lo protege ``CHORD_SHIELD`` s. Como el parry, corta la recuperación de un golpe
    propio y la carga de la onda; si el golpe todavía sale, espera.

    Buffers (``buffers``, un ``ActionBuffer``): atacar, rebatir, el dash y el acorde se recuerdan un rato si
    se aprietan cuando todavía no pueden salir (un golpe propio dañando, la recuperación del parry, un dash
    en curso) y salen apenas se puede. Un toque más viejo que su ventana se olvida.

    Daño del diapasón: el arma lleva dos ``DamageModifier`` que arma el controlador: ``parry_bonus`` (lo
    carga ``ParryRewards`` al rebatir) y un ``TunedMultiplier`` (con el diapasón afinado, x2).

    Diapasón lanzado (``Action.THROW``): suelta un ``ThrownFork`` (``fork``) que vuelve solo a la mano.
    Mientras anda fuera (``fork_out``) no se puede combatir con él: el combo, el parry y la onda quedan
    bloqueados; el dash sigue disponible y recibir daño no lo cancela. Al atraparlo empieza la recarga
    (``throw_cooldown``). Como los demás, el lanzamiento se recuerda un rato (``buffers``) y corta la
    recuperación de un golpe propio o la carga de la onda.

    Pasos: corriendo en el suelo, cada ``Config.STEP_DISTANCE`` px recorridos avisa ``MovementEvent.STEPPED``.

    Eventos (patrón Observer): ``subscribe`` recibe un ``MovementEvent`` al saltar, aterrizar y arrancar
    un dash, apoyar un pie, lanzar el diapasón y atraparlo. El sonido y los efectos se enganchan ahí; el controlador no sabe de ellos.
    '''

    RIPOSTE_POSE : float = 0.22     # s que se ve el contragolpe del parry (si no hace otra cosa)
    DASH_PUFF : tuple[int, int, int, int] = (210, 204, 198, 150)     # niebla que levanta el dash al arrancar
    THREAT_RANGE : float = 360.0    # px: hasta dónde busca una amenaza hacia la cual girarse al rebatir
    THROW_POSE : float = 0.25       # s que se ve el lanzamiento (= ProfessorClips.THROW_END)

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
    harmony : Harmony          # se llena golpeando, rebatiendo y recibiendo daño; llena, habilita el acorde
    parry_bonus : ParryBonus   # el daño extra del golpe que sigue a un parry (modificador del arma)
    buffers : ActionBuffer     # acciones apretadas que esperan a poder salir
    fork_out : bool            # el diapasón anda lanzado (``ThrownFork``): no está en la mano
    fork : ThrownFork | None   # el diapasón en vuelo
    throw_cooldown : Timer     # espera desde que se atrapa el diapasón hasta poder lanzarlo otra vez
    throw_pose : Timer         # el lanzamiento se ve aunque el diapasón ya haya salido
    stride : float             # px corridos desde el último paso
    push_timer : Timer         # mientras está activo, ``push_velocity.x`` manda sobre el input horizontal
    recoil_timer : Timer       # retroceso del parry: mientras está activo, el cuerpo se aleja del golpe frenando
    recoil_direction : int     # -1 o 1: hacia dónde empuja el retroceso en curso
    riposte_pose : Timer       # tras rebatir, la pose del contragolpe se ve aunque la recuperación sea corta
    dash : Timer               # mientras está activo, el cuerpo va a ``params.dash_speed`` sin caer
    dash_cooldown : Timer      # espera desde que termina un dash hasta poder hacer otro
    dash_direction : int       # -1 o 1: hacia dónde va el dash en curso
    air_dashes : int           # dashes que le quedan antes de volver a tocar el suelo
    dashes : int               # dashes dados desde que se creó (estadísticas del modo desafío)
    push_velocity : Vector2
    enabled : bool
    jumping : bool            # subiendo por un salto propio (para el salto variable)
    wall_sliding : bool
    normal_max_fall : float | None   # max_fall original del body; el wall slide lo baja temporalmente
    state : MovementState
    airborne : bool                  # en el aire en el paso anterior (para avisar ``LANDED`` al tocar el suelo)
    listeners : list[Callable[[MovementEvent], None]]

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
        self.resonance = Resonance(self.weapon)
        self.parry_bonus = ParryBonus()
        self.weapon.add_modifier(self.parry_bonus)
        self.weapon.add_modifier(TunedMultiplier(self.resonance))
        self.harmony = Harmony(self.weapon, self.parry)
        self.buffers = ActionBuffer.from_config()
        self.charge = WaveCharge(self.resonance, self.weapon.impact_color)
        self.push_timer = Timer(0.0)
        self.recoil_timer = Timer(Config.PARRY_RECOIL_TIME)
        self.recoil_direction = -1
        self.riposte_pose = Timer(self.RIPOSTE_POSE)
        self.dash = Timer(self.params.dash_time)
        self.dash_cooldown = Timer(self.params.dash_cooldown)
        self.dash_direction = 1
        self.air_dashes = self.params.air_dashes
        self.dashes = 0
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
        self.airborne = False
        self.fork_out = False
        self.fork = None
        self.throw_cooldown = Timer(Config.THROW_COOLDOWN)
        self.throw_pose = Timer(self.THROW_POSE)
        self.stride = 0.0
        self.listeners = []

    def subscribe(self, listener : Callable[[MovementEvent], None]) -> None:
        self.listeners.append(listener)

    def _emit(self, event : MovementEvent) -> None:
        for listener in list(self.listeners):
            listener(event)

    @override
    def update(self, dt : float, entity : Entity, world : World) -> None:
        body = entity.body
        if body is None:
            return
        self._tick_timers(dt, body)
        self._tick_dash(dt, body)
        self._parry(dt, entity, world)
        self._dash(entity, body, world)
        self._chord(entity, world)
        self._throw(dt, entity, world)
        self._attack(dt, entity, body, world)
        self._horizontal(dt, entity, body)
        self._stride(dt, body)
        self._jump(entity, body, world)
        self._jump_cut(body)
        self._gravity(body)
        self._wall_slide(entity, body, world)
        self._update_state(entity, body)

    # ------------------------------------------------------------------ pasos

    def _tick_timers(self, dt : float, body : Body) -> None:
        for timer in (self.coyote, self.jump_buffer, self.drop_through, self.wall_jump_lock, self.push_timer,
                      self.recoil_timer, self.throw_cooldown, self.throw_pose):
            timer.update(dt)
        self.buffers.update(dt)
        if body.contacts.down:
            self.coyote.start()
            self.air_dashes = self.params.air_dashes
            if self.airborne:
                self._emit(MovementEvent.LANDED)
        self.airborne = not body.contacts.down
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
        Si el golpe todavía está saliendo (anticipación o daño), el parry se recuerda (``buffers``,
        ``PARRY_BUFFER`` s) y sale apenas termina esa parte. Al levantar la guardia se gira hacia la amenaza más cercana
        (``_face_threat``): el parry cubre solo el frente y así no falla por estar de espaldas.'''
        self.riposte_pose.update(dt)
        self.parry.update(dt)
        if self.fork_out:
            self.buffers.consume(Action.PARRY)
        elif self._pressed(Action.PARRY):
            self.buffers.press(Action.PARRY)
        if (not self.buffers.pending(Action.PARRY) or self.push_timer.active or self.dash.active
                or self.charge.phase == ChargePhase.RELEASING):
            return
        if self.weapon.busy:
            if self.weapon.phase != WeaponPhase.RECOVERY:
                return                          # el golpe todavía sale: espera
            self.weapon.cancel()
            self.combo.reset()
        if self.charge.charging:
            self.charge.cancel()                # suelta la carga para cubrirse
        if self.parry.start():
            self.buffers.consume(Action.PARRY)
            self._face_threat(entity, world)

    def _tick_dash(self, dt : float, body : Body) -> None:
        '''Avanza los timers del dash y lo termina (por tiempo o al chocar con una pared del lado hacia el
        que va). Corre antes de ``_parry`` y ``_attack``: un parry o un ataque recordados durante el dash
        salen en el mismo paso en que termina.'''
        was_dashing = self.dash.active
        self.dash.update(dt)
        self.dash_cooldown.update(dt)
        if self.dash.active and self._dash_blocked(body, self.dash_direction):
            self.dash.stop()
        if was_dashing and not self.dash.active:
            self._end_dash(body)

    def _dash(self, entity : Entity, body : Body, world : World) -> None:
        '''Dash: arranca si puede (``_can_dash``) y, si no, se recuerda ``PLAYER_DASH_BUFFER`` s (así un
        dash apretado mientras el golpe propio todavía sale arranca apenas entra la recuperación).'''
        if self._pressed(Action.DASH):
            self.buffers.press(Action.DASH)
        if not self.buffers.pending(Action.DASH):
            return
        direction = self._axis() or -entity.facing
        if self._can_dash(body, direction):
            self._start_dash(entity, body, world, direction)

    def _can_dash(self, body : Body, direction : int) -> bool:
        '''No sale rebatiendo (ni en su recuperación), empujado, con el pomo clavando la onda, mientras el
        golpe propio todavía sale (anticipación o daño), en espera, sin dashes de aire o contra una pared.'''
        if self.dash.active or self.dash_cooldown.active or self.push_timer.active or self.parry.busy:
            return False
        if self.charge.phase == ChargePhase.RELEASING:
            return False
        if self.weapon.busy and self.weapon.phase != WeaponPhase.RECOVERY:
            return False
        if not body.contacts.down and self.air_dashes <= 0:
            return False
        return not self._dash_blocked(body, direction)

    @staticmethod
    def _dash_blocked(body : Body, direction : int) -> bool:
        '''¿Hay una pared pegada del lado hacia el que va?'''
        return body.contacts.right if direction > 0 else body.contacts.left

    def _start_dash(self, entity : Entity, body : Body, world : World, direction : int) -> None:
        '''Corta la recuperación del golpe y la carga de la onda, y sale disparado sin caer.'''
        if self.weapon.busy:
            self.weapon.cancel()
            self.combo.reset()
        if self.charge.charging:
            self.charge.cancel()
        self.riposte_pose.stop()
        self.recoil_timer.stop()
        self.buffers.consume(Action.DASH)
        self.dash_direction = direction
        self.dash.start()
        self.dashes += 1
        if not body.contacts.down:
            self.air_dashes -= 1
        self.jumping = False
        body.velocity.x = direction * self.params.dash_speed
        body.velocity.y = 0.0
        box = entity.rect
        world.add(MistEffect(world.vfx, Vector2(box.centerx - direction * 6, box.bottom - 4), 6, 24, 0.35,
                             self.DASH_PUFF, velocity=Vector2(-direction * 70, -10), squash=0.45))
        self._emit(MovementEvent.DASHED)

    def _end_dash(self, body : Body) -> None:
        '''Al terminar baja a la velocidad de correr (si no, seguiría deslizando) y empieza la espera.'''
        limit = self.params.run_speed
        body.velocity.x = max(-limit, min(limit, body.velocity.x))
        self.dash_cooldown.start()

    def _chord(self, entity : Entity, world : World) -> None:
        '''Acorde perfecto: con la Armonía llena suelta un ``PerfectChord`` desde el centro del profesor y lo
        protege ``CHORD_SHIELD`` s (sin parpadeo). Corta la recuperación de un golpe propio y la carga de la
        onda. Mientras rebate, está empujado, en un dash, clavando la onda o con el golpe propio saliendo, se
        recuerda (``CHORD_BUFFER``). Sin la Armonía llena el toque no hace nada.'''
        if self._pressed(Action.CHORD):
            self.buffers.press(Action.CHORD)
        if not self.buffers.pending(Action.CHORD):
            return
        if not self.harmony.full:
            self.buffers.consume(Action.CHORD)
            return
        if self.push_timer.active or self.dash.active or self.parry.busy or self.charge.phase == ChargePhase.RELEASING:
            return
        if self.weapon.busy and self.weapon.phase != WeaponPhase.RECOVERY:
            return
        if self.weapon.busy:
            self.weapon.cancel()
            self.combo.reset()
        if self.charge.charging:
            self.charge.cancel()
        self.buffers.consume(Action.CHORD)
        self.harmony.consume()
        if entity.health is not None:
            entity.health.shield_for(Config.CHORD_SHIELD)
        world.add(PerfectChord(Vector2(entity.center), entity))

    def _throw(self, dt : float, entity : Entity, world : World) -> None:
        '''Lanzar el diapasón: avisa ``CAUGHT`` cuando el ``ThrownFork`` vuelve y lanza uno nuevo si se puede.
        Mientras anda fuera no sale otro; en la recarga, empujado, en un dash o rebatiendo se recuerda un
        momento (``THROW_BUFFER``). Corta la recuperación de un golpe propio y la carga de la onda.'''
        if self.fork is not None and not self.fork.alive:
            self.fork = None
            self.fork_out = False
            self.throw_cooldown.start()
            self._emit(MovementEvent.CAUGHT)
        if self._pressed(Action.THROW):
            self.buffers.press(Action.THROW)
        if not self.buffers.pending(Action.THROW):
            return
        if self.fork_out:
            self.buffers.consume(Action.THROW)
            return
        if self.throw_cooldown.active or self.push_timer.active or self.dash.active or self.parry.busy:
            return
        if self.charge.phase == ChargePhase.RELEASING:
            return
        if self.weapon.busy and self.weapon.phase != WeaponPhase.RECOVERY:
            return
        if self.weapon.busy:
            self.weapon.cancel()
            self.combo.reset()
        if self.charge.charging:
            self.charge.cancel()
        self.buffers.consume(Action.THROW)
        self.riposte_pose.stop()
        self.throw_pose.start()
        self.fork = ThrownFork(entity, self.weapon, world)
        self.fork_out = True
        world.add(self.fork)
        self._emit(MovementEvent.THROWN)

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
        apenas el arma queda libre.

        Un toque que no puede salir todavía (el golpe anterior terminando, la recuperación del parry, un
        dash en curso) se recuerda ``WEAPON_BUFFER`` s como el siguiente golpe del combo. Empujado, el toque
        se pierde.'''
        self.resonance.update(dt)
        allowed = (not self.parry.busy and not self.push_timer.active and not self.charge.busy and not self.dash.active
                   and not self.fork_out)
        if self._pressed(Action.ATTACK) and not self.push_timer.active and not self.fork_out:
            if allowed and self._held(Action.UP):
                if self.weapon.start("thrust_up"):
                    self.combo.reset()
            elif allowed and self._held(Action.DOWN) and not body.contacts.down:
                if self.weapon.start("thrust_down"):
                    self.combo.reset()
            else:
                self.buffers.press(Action.ATTACK)
        self.combo.update(dt, self.weapon)
        if allowed and self.buffers.pending(Action.ATTACK) and self.combo.advance(self.weapon):
            self.buffers.consume(Action.ATTACK)
        self.weapon.update(dt, entity, world)
        can_charge = (not self.weapon.busy and not self.parry.busy and not self.push_timer.active and not self.dash.active
                      and not self.fork_out)
        self.charge.update(dt, world, self._held(Action.ATTACK), can_charge, self._aim(entity),
                           body.contacts.down, entity.rect.bottom)
        if self.charge.busy:
            self.combo.reset()
            self.buffers.consume(Action.ATTACK)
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
        if self.dash.active:
            body.velocity.x = self.dash_direction * self.params.dash_speed     # sin girarse: el paso atrás sigue mirando al frente
            return
        if self.recoil_timer.active:
            body.velocity.x = self.recoil_direction * self._recoil_speed()     # el impacto del parry, sin girarse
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

    def _stride(self, dt : float, body : Body) -> None:
        '''Cuenta lo corrido en el suelo y avisa ``STEPPED`` cada ``Config.STEP_DISTANCE`` px.'''
        if not body.contacts.down or self.dash.active or self.push_timer.active:
            self.stride = 0.0
            return
        self.stride += abs(body.velocity.x) * dt
        if self.stride >= Config.STEP_DISTANCE:
            self.stride -= Config.STEP_DISTANCE
            self._emit(MovementEvent.STEPPED)

    def _jump(self, entity : Entity, body : Body, world : World) -> None:
        if not self.jump_buffer.active or self._parry_locks(body) or self.push_timer.active or self.dash.active:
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
        '''Gravedad asimétrica: sube con la normal, cae con más. Durante el dash no cae.'''
        if self.dash.active:
            body.gravity_scale = 0.0
            body.velocity.y = 0.0
            return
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
        elif abs(body.velocity.x) > 1.0 and not self.recoil_timer.active:
            self.state = MovementState.RUN      # el retroceso del parry no es correr: sigue la pose del contragolpe
        else:
            self.state = MovementState.IDLE
        if self.weapon.busy and self.weapon.current is not None:
            self.state = MovementState(self.weapon.current.state)
        if self.charge.charging:
            self.state = MovementState.WAVE_CHARGE
        elif self.charge.busy:
            self.state = MovementState.WAVE_RELEASE
        if self.throw_pose.active:
            self.state = MovementState.THROW
        if self.dash.active:
            self.state = MovementState.DASH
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
        self.recoil_timer.stop()
        self.dash.stop()
        for action in (Action.ATTACK, Action.DASH, Action.CHORD):
            self.buffers.consume(action)
        self.weapon.cancel()
        self.combo.reset()
        self.charge.cancel()
        self.riposte_pose.stop()
        self.jumping = False
        body.velocity.x = velocity.x
        if velocity.y != 0:
            body.velocity.y = velocity.y

    def recoil(self, origin : Vector2 | None, center : Vector2, facing : int) -> None:
        '''Retroceso al rebatir: lejos de ``origin`` (de donde vino el golpe); sin origen, hacia atrás de
        ``facing``. Un empuje (``push``) o un dash lo cortan.'''
        if origin is not None and abs(origin.x - center.x) > 1:
            self.recoil_direction = 1 if center.x > origin.x else -1
        else:
            self.recoil_direction = -facing
        self.recoil_timer.start()

    def _recoil_speed(self) -> float:
        '''Velocidad del retroceso: arranca en ``2 * distancia / tiempo`` y baja en línea recta hasta 0, así
        recorre ``PARRY_RECOIL_DISTANCE`` px en ``PARRY_RECOIL_TIME`` s.'''
        duration = self.recoil_timer.duration
        if duration <= 0:
            return 0.0
        peak = 2 * Config.PARRY_RECOIL_DISTANCE / duration
        return peak * self.recoil_timer.remaining / duration

    def reset(self) -> None:
        '''Vuelve al estado inicial (al reaparecer): sin timers, sin empuje, con control.'''
        for timer in (self.coyote, self.jump_buffer, self.drop_through, self.wall_jump_lock, self.push_timer,
                      self.recoil_timer, self.throw_cooldown, self.throw_pose):
            timer.stop()
        self.parry.window.stop()        # se conserva el objeto: la UI puede estar suscrita a sus eventos
        self.parry.recovery.stop()
        self.buffers.clear()
        self.riposte_pose.stop()
        for timer in (self.dash, self.dash_cooldown):
            timer.stop()
        self.air_dashes = self.params.air_dashes
        self.weapon.cancel()
        self.combo.reset()
        self.charge.cancel()
        self.resonance.reset()
        self.harmony.reset()
        self.parry_bonus.clear()
        self.jumping = False
        self.wall_sliding = False
        self.airborne = False
        if self.fork is not None:
            self.fork.kill()
        self.fork = None
        self.fork_out = False
        self.stride = 0.0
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
        self._emit(MovementEvent.JUMPED)

    @staticmethod
    def _approach(current : float, target : float, step : float) -> float:
        '''Mueve ``current`` hacia ``target`` como máximo ``step``, sin pasarse.'''
        if current < target:
            return min(current + step, target)
        return max(current - step, target)
