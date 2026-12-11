from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from pygame import Rect, Vector2

from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import MistEffect, RingEffect
from distortium.entities.movement_state import MovementState
from distortium.entities.stab_trail import StabTrail
from distortium.entities.sweep_trail import SweepTrail
from distortium.render.renderer import Color
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.entities.damage_modifier import DamageModifier
    from distortium.world.base import World


class TrailKind(StrEnum):
    STAB = "stab"              # dos trazos rectos (``StabTrail``)
    SWEEP = "sweep"            # dos arcos alrededor del hombro (``SweepTrail``)


class WeaponPhase(StrEnum):
    READY = "ready"
    WINDUP = "windup"          # recoge el brazo: todavía no daña
    ACTIVE = "active"          # la punta está afuera: daña lo que toque
    RECOVERY = "recovery"      # vuelve a la guardia; no puede volver a atacar


@dataclass(frozen=True)
class WeaponMove:
    '''Un ataque del diapasón, solo datos: hacia dónde, cuánto tarda cada fase, alcance y daño.

    ``direction`` es relativa a donde mira el jugador: ``(1, 0)`` adelante, ``(0, -1)`` arriba,
    ``(0, 1)`` abajo. Para sumar un ataque nuevo basta con otro ``WeaponMove`` en ``TuningFork.moves``,
    su clip en ``ProfessorClips`` y decidir en ``PlayerController`` qué input lo dispara (o sumarlo a
    ``Config.WEAPON_COMBO``). Las reacciones especiales (el rebote de la estocada abajo, la resonancia)
    se enganchan con ``TuningFork.subscribe``.

    El área de golpe es siempre un rectángulo (``hitbox``); lo que cambia es la estela (``trail``). Los
    barridos (``TrailKind.SWEEP``) la acomodan con ``arc_rotation`` y ``arc_rising`` (ver ``SweepTrail``).
    '''

    name : str
    direction : tuple[int, int]
    windup : float
    active : float
    recovery : float
    reach : float               # px que la punta pasa del borde de la hitbox, en ``direction``
    width : int                 # grosor del área de golpe
    line : float                # adelante: px desde el borde superior de la hitbox hasta la línea del golpe
    damage : int
    knockback : float           # empuje a lo golpeado (px/s)
    move_factor : float         # en el suelo, la velocidad se multiplica por esto mientras ataca
    state : str = MovementState.ATTACK      # estado (animación) del jugador mientras dura
    bounce : bool = False       # al tocar algo, el jugador rebota hacia arriba (pogo)
    trail : TrailKind = TrailKind.STAB
    trail_fade : float = Config.WEAPON_TRAIL_TIME   # s que tarda en apagarse la estela tras el golpe
    arc_rotation : float = 0.0  # barridos: grados que se gira el arco hacia atrás
    arc_rising : bool = False   # barridos: el arco se recorre de abajo hacia arriba
    lunge : float = 0.0         # px/s hacia adelante mientras daña (en el suelo)
    quake : float = 0.0         # temblor y polvo al dar contra el suelo al empezar a dañar (en el suelo)

    @property
    def duration(self) -> float:
        return self.windup + self.active + self.recovery

    @classmethod
    def sweep(cls) -> WeaponMove:
        '''Combo 1, barrido: el asta baja de arriba-atrás hacia adelante-abajo. Largo y rápido.'''
        return cls(
            name="sweep", direction=(1, 0),
            windup=Config.WEAPON_SWEEP_WINDUP, active=Config.WEAPON_SWEEP_ACTIVE,
            recovery=Config.WEAPON_SWEEP_RECOVERY, reach=Config.WEAPON_SWEEP_REACH,
            width=Config.WEAPON_SWEEP_WIDTH, line=Config.WEAPON_SWEEP_LINE, damage=Config.WEAPON_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.SWEEP, trail=TrailKind.SWEEP, trail_fade=Config.WEAPON_SWEEP_FADE,
            arc_rotation=35.0,
        )

    @classmethod
    def counter_sweep(cls) -> WeaponMove:
        '''Combo 2, contrabarrido: vuelve por el lado opuesto, de adelante-abajo hacia arriba-atrás.'''
        return cls(
            name="counter_sweep", direction=(1, 0),
            windup=Config.WEAPON_SWEEP_WINDUP, active=Config.WEAPON_SWEEP_ACTIVE,
            recovery=Config.WEAPON_SWEEP_RECOVERY, reach=Config.WEAPON_SWEEP_REACH,
            width=Config.WEAPON_SWEEP_WIDTH, line=Config.WEAPON_SWEEP_LINE, damage=Config.WEAPON_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.COUNTER_SWEEP, trail=TrailKind.SWEEP, trail_fade=Config.WEAPON_SWEEP_FADE,
            arc_rotation=35.0, arc_rising=True,
        )

    @classmethod
    def slam(cls) -> WeaponMove:
        '''Combo 3, golpe descendente: el asta sube por detrás de la cabeza y cae con todo su peso al
        frente, hasta el suelo. Lento de cargar y de recuperar; al tocar el suelo levanta polvo.'''
        return cls(
            name="slam", direction=(1, 0),
            windup=Config.WEAPON_SLAM_WINDUP, active=Config.WEAPON_SLAM_ACTIVE,
            recovery=Config.WEAPON_SLAM_RECOVERY, reach=Config.WEAPON_SLAM_REACH,
            width=Config.WEAPON_SLAM_WIDTH, line=Config.WEAPON_SLAM_LINE, damage=Config.WEAPON_SLAM_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=0.25,
            state=MovementState.SLAM, trail=TrailKind.SWEEP, trail_fade=Config.WEAPON_SLAM_FADE,
            arc_rotation=50.0, quake=Config.WEAPON_SLAM_SHAKE,
        )

    @classmethod
    def thrust(cls) -> WeaponMove:
        '''Combo 4, estocada final: la de más alcance y más daño, con un paso adelante.'''
        return cls(
            name="thrust", direction=(1, 0),
            windup=Config.WEAPON_FINISH_WINDUP, active=Config.WEAPON_FINISH_ACTIVE,
            recovery=Config.WEAPON_FINISH_RECOVERY, reach=Config.WEAPON_FINISH_REACH,
            width=Config.WEAPON_THRUST_WIDTH, line=Config.WEAPON_THRUST_LINE, damage=Config.WEAPON_FINISH_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            lunge=Config.WEAPON_FINISH_LUNGE,
        )

    @classmethod
    def thrust_up(cls) -> WeaponMove:
        '''Estocada hacia arriba: para lo que viene del aire o está arriba (las figuras en los pilares).'''
        return cls(
            name="thrust_up", direction=(0, -1),
            windup=Config.WEAPON_THRUST_WINDUP, active=Config.WEAPON_THRUST_ACTIVE,
            recovery=Config.WEAPON_THRUST_RECOVERY, reach=Config.WEAPON_UP_REACH,
            width=Config.WEAPON_VERTICAL_WIDTH, line=0.0, damage=Config.WEAPON_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.ATTACK_UP,
        )

    @classmethod
    def thrust_down(cls) -> WeaponMove:
        '''Estocada hacia abajo en el aire: al tocar algo, el profesor rebota hacia arriba.'''
        return cls(
            name="thrust_down", direction=(0, 1),
            windup=Config.WEAPON_THRUST_WINDUP, active=Config.WEAPON_DOWN_ACTIVE,
            recovery=Config.WEAPON_THRUST_RECOVERY, reach=Config.WEAPON_DOWN_REACH,
            width=Config.WEAPON_VERTICAL_WIDTH, line=0.0, damage=Config.WEAPON_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=1.0,
            state=MovementState.ATTACK_DOWN, bounce=True,
        )

    @classmethod
    def defaults(cls) -> list[WeaponMove]:
        return [cls.sweep(), cls.counter_sweep(), cls.slam(), cls.thrust(), cls.thrust_up(), cls.thrust_down()]


@dataclass(frozen=True)
class WeaponHit:
    '''Lo que ``TuningFork`` avisa al alcanzar algo (sonido, rebote, resonancia, hit stop...).'''

    move : WeaponMove
    attacker : Entity
    target : Entity
    result : HitResult
    point : Vector2
    world : World


class TuningFork:
    '''El arma del jugador: el diapasón. Ejecuta un ``WeaponMove`` a la vez.

    Fases: ``READY`` -> ``WINDUP`` -> ``ACTIVE`` (daña con un ``Strike``) -> ``RECOVERY`` -> ``READY``.
    Un toque durante otro ataque se ignora (no se encola). Al impactar suelta anillos de vibración del
    color de acento del piso (``impact_color``) y avisa a los suscriptores con un ``WeaponHit``.

    El daño de cada golpe pasa por ``modifiers`` (``DamageModifier``, patrón Strategy encadenado): primero
    los que suman (el bonus del parry) y después los que multiplican (el diapasón afinado). El arma no
    sabe de dónde vienen: el controlador los agrega con ``add_modifier``.

    El golpe se ve como una estela que aparece al entrar en ``ACTIVE``: recta para las estocadas
    (``StabTrail``) o un arco para los barridos (``SweepTrail``). El arma no se dibuja mientras ataca
    (``busy``; el aspecto del jugador oculta su hueso). La estela se vuelve gris si el golpe suena opaco
    y la resonancia la hace más brillante (``trail``).

    No sabe de teclas ni de dibujo: ``PlayerController`` elige el movimiento.
    '''

    moves : dict[str, WeaponMove]
    current : WeaponMove | None
    phase : WeaponPhase
    timer : Timer
    strike : Strike
    impact_color : Color
    modifiers : list[DamageModifier]    # en orden de aplicación (``ModifierStage``)
    SWEEP_TRAIL_RADIUS : float = 0.85      # radio del arco respecto del alcance del área de golpe

    listeners : list[Callable[[WeaponHit], None]]
    trail : StabTrail | SweepTrail | None   # la estela del golpe en curso (desde que entra en ACTIVE)
    _owner : Entity | None

    def __init__(self, moves : list[WeaponMove] | None = None, impact_color : Color = (200, 40, 40, 230)) -> None:
        self.moves = {move.name: move for move in (moves if moves is not None else WeaponMove.defaults())}
        self.current = None
        self.phase = WeaponPhase.READY
        self.timer = Timer(0.0)
        self.strike = Strike(Team.PLAYER, self._attack)
        self.impact_color = impact_color
        self.modifiers = []
        self.listeners = []
        self.trail = None
        self._owner = None

    @property
    def busy(self) -> bool:
        return self.phase != WeaponPhase.READY

    @property
    def lunging(self) -> float:
        '''px/s hacia adelante que pide el golpe en este momento (0 si no avanza).'''
        if self.current is None or self.phase != WeaponPhase.ACTIVE:
            return 0.0
        return self.current.lunge

    @property
    def move_factor(self) -> float:
        return self.current.move_factor if self.current is not None and self.busy else 1.0

    def subscribe(self, listener : Callable[[WeaponHit], None]) -> None:
        self.listeners.append(listener)

    def add_modifier(self, modifier : DamageModifier) -> None:
        '''Suma un modificador de daño; quedan ordenados por etapa (los que suman antes que los que multiplican).'''
        self.modifiers.append(modifier)
        self.modifiers.sort(key=lambda m: m.STAGE)

    def damage_of(self, move : WeaponMove) -> int:
        '''El daño de ``move`` con todos los modificadores aplicados en orden.'''
        damage = move.damage
        for modifier in self.modifiers:
            damage = modifier.apply(move, damage)
        return damage

    def start(self, name : str = "thrust") -> bool:
        '''Empieza el ataque ``name`` si está libre. Devuelve si arrancó.'''
        if self.busy or name not in self.moves:
            return False
        self.current = self.moves[name]
        self.phase = WeaponPhase.WINDUP
        self.timer.start(self.current.windup)
        self.strike.reset()
        self.trail = None
        return True

    def cancel(self) -> None:
        self.phase = WeaponPhase.READY
        self.timer.stop()

    def update(self, dt : float, entity : Entity, world : World) -> None:
        self._owner = entity
        move = self.current
        if move is None or not self.busy:
            return
        self.timer.update(dt)
        if self.phase == WeaponPhase.WINDUP and not self.timer.active:
            self.phase = WeaponPhase.ACTIVE
            self.timer.start(move.active)
            if move.quake > 0:
                self._quake(move, entity, world)
        elif self.phase == WeaponPhase.ACTIVE and not self.timer.active:
            self.phase = WeaponPhase.RECOVERY
            self.timer.start(move.recovery)
        elif self.phase == WeaponPhase.RECOVERY and not self.timer.active:
            self.phase = WeaponPhase.READY
        if self.phase == WeaponPhase.ACTIVE:
            if self.trail is None:
                self.trail = self._leave_trail(move, entity, world)
            self._sweep(move, entity, world)

    # ------------------------------------------------------------------ geometría

    @staticmethod
    def axis(entity : Entity, move : WeaponMove) -> Vector2:
        '''Dirección del ataque en el mundo (con el lado al que mira el jugador).'''
        return Vector2(move.direction[0] * entity.facing, move.direction[1])

    @staticmethod
    def hitbox(entity : Entity, move : WeaponMove) -> Rect:
        '''Área del golpe: desde el centro del jugador hasta la punta, con el grosor del movimiento.'''
        box = entity.rect
        axis = TuningFork.axis(entity, move)
        if axis.x != 0:
            length = round(box.width / 2 + move.reach)
            y = round(box.top + move.line - move.width / 2)
            x = box.centerx if axis.x > 0 else box.centerx - length
            return Rect(x, y, length, move.width)
        length = round(box.height / 2 + move.reach)
        x = round(box.centerx - move.width / 2)
        y = box.centery if axis.y > 0 else box.centery - length
        return Rect(x, y, move.width, length)

    # ------------------------------------------------------------------ golpe

    @staticmethod
    def shoulder(entity : Entity) -> Vector2:
        '''De dónde salen los arcos de los barridos: el hombro, a la altura de la línea de la estocada.'''
        box = entity.rect
        return Vector2(box.centerx, box.top + Config.WEAPON_THRUST_LINE)

    @staticmethod
    def _leave_trail(move : WeaponMove, entity : Entity, world : World) -> StabTrail | SweepTrail:
        '''La estela del golpe; la sigue si el jugador se mueve. La recta mide lo mismo que el área que
        golpea; el arco llega algo menos lejos (``SWEEP_TRAIL_RADIUS``) para no hundirse en el suelo.'''
        trail : StabTrail | SweepTrail
        if move.trail is TrailKind.SWEEP:
            radius = (entity.rect.width / 2 + move.reach) * TuningFork.SWEEP_TRAIL_RADIUS
            trail = SweepTrail(world.vfx, lambda: TuningFork.shoulder(entity), radius, move.arc_rotation,
                               move.arc_rising, entity.facing, move.active, move.trail_fade)
        else:
            trail = StabTrail(world.vfx, lambda: TuningFork.hitbox(entity, move), TuningFork.axis(entity, move))
        world.add(trail)
        return trail

    @staticmethod
    def _quake(move : WeaponMove, entity : Entity, world : World) -> None:
        '''El asta da contra el suelo delante del jugador: polvo de niebla a los lados y un temblor.'''
        if entity.body is None or not entity.body.contacts.down:
            return
        box = entity.rect
        x = box.centerx + entity.facing * (box.width / 2 + move.reach * 0.8)
        for side in (-1, 1):
            world.add(MistEffect(world.vfx, Vector2(x + side * 8, box.bottom - 4), 8, 30, 0.45,
                                 (210, 204, 198, 170), velocity=Vector2(side * 60, -14), squash=0.45))
        world.shake(move.quake)

    def _attack(self) -> Attack:
        owner = self._owner
        move = self.current
        assert move is not None
        return Attack(
            origin=owner.center if owner is not None else None,
            source=owner,
            damage=self.damage_of(move),
            knockback=Vector2(move.knockback, 0),
        )

    def _sweep(self, move : WeaponMove, entity : Entity, world : World) -> None:
        area = TuningFork.hitbox(entity, move)
        for target, result in self.strike.sweep(area, world):
            point = TuningFork._contact(area, target, TuningFork.axis(entity, move))
            if result.landed:
                for modifier in self.modifiers:
                    modifier.landed()
                for ring in RingEffect.impact(world.vfx, point, self.impact_color):
                    world.add(ring)
            elif result is HitResult.IGNORED:
                # Lo falso suena opaco: un anillo pálido y chico, sin acento, y la estela corta y gris
                world.add(RingEffect(world.vfx, point, 3, 12, 0.2, (180, 176, 170, 160), width=2, frames=5))
                if self.trail is not None:
                    self.trail.dull()
            hit = WeaponHit(move, entity, target, result, point, world)
            for listener in list(self.listeners):
                listener(hit)

    @staticmethod
    def _contact(area : Rect, target : Entity, axis : Vector2) -> Vector2:
        '''Punto de impacto: donde el área del golpe entra en la hurtbox del objetivo.'''
        box = target.hurtbox or target.rect
        overlap = area.clip(box)
        if overlap.width == 0:
            return Vector2(area.center)
        if axis.x > 0:
            return Vector2(overlap.left, overlap.centery)
        if axis.x < 0:
            return Vector2(overlap.right, overlap.centery)
        return Vector2(overlap.centerx, overlap.top if axis.y > 0 else overlap.bottom)
