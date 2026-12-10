from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from pygame import Rect, Vector2

from distortium.entities.attack import Attack
from distortium.entities.combat import HitResult, Strike, Team
from distortium.entities.effects import RingEffect
from distortium.entities.movement_state import MovementState
from distortium.entities.stab_trail import StabTrail
from distortium.render.renderer import Color
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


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
    su clip en ``ProfessorClips`` y decidir en ``PlayerController`` qué input lo dispara. Las reacciones
    especiales (el rebote de la estocada abajo, la resonancia) se enganchan con ``TuningFork.subscribe``.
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

    @property
    def duration(self) -> float:
        return self.windup + self.active + self.recovery

    @classmethod
    def thrust(cls) -> WeaponMove:
        '''Estocada horizontal: largo alcance, recuperación media.'''
        return cls(
            name="thrust", direction=(1, 0),
            windup=Config.WEAPON_THRUST_WINDUP, active=Config.WEAPON_THRUST_ACTIVE,
            recovery=Config.WEAPON_THRUST_RECOVERY, reach=Config.WEAPON_THRUST_REACH,
            width=Config.WEAPON_THRUST_WIDTH, line=Config.WEAPON_THRUST_LINE, damage=Config.WEAPON_DAMAGE,
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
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
    def combo_1(cls) -> WeaponMove:
        windup, active, recovery = Config.COMBO_TIMINGS[0]
        return cls(
            name="combo_1", direction=(1, 0),
            windup=windup, active=active, recovery=recovery,
            reach=Config.WEAPON_THRUST_REACH, width=Config.WEAPON_THRUST_WIDTH,
            line=Config.WEAPON_THRUST_LINE, damage=Config.COMBO_DAMAGES[0],
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.COMBO_1,
        )

    @classmethod
    def combo_2(cls) -> WeaponMove:
        windup, active, recovery = Config.COMBO_TIMINGS[1]
        return cls(
            name="combo_2", direction=(1, 0),
            windup=windup, active=active, recovery=recovery,
            reach=Config.WEAPON_THRUST_REACH, width=Config.WEAPON_THRUST_WIDTH,
            line=Config.WEAPON_THRUST_LINE, damage=Config.COMBO_DAMAGES[1],
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.COMBO_2,
        )

    @classmethod
    def combo_3(cls) -> WeaponMove:
        windup, active, recovery = Config.COMBO_TIMINGS[2]
        return cls(
            name="combo_3", direction=(1, 0),
            windup=windup, active=active, recovery=recovery,
            reach=Config.WEAPON_THRUST_REACH, width=Config.WEAPON_THRUST_WIDTH,
            line=Config.WEAPON_THRUST_LINE, damage=Config.COMBO_DAMAGES[2],
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.COMBO_3,
        )

    @classmethod
    def combo_4(cls) -> WeaponMove:
        windup, active, recovery = Config.COMBO_TIMINGS[3]
        return cls(
            name="combo_4", direction=(1, 0),
            windup=windup, active=active, recovery=recovery,
            reach=Config.WEAPON_THRUST_REACH + Config.COMBO_FINISHER_REACH_BONUS, width=Config.WEAPON_THRUST_WIDTH,
            line=Config.WEAPON_THRUST_LINE, damage=Config.COMBO_DAMAGES[3],
            knockback=Config.WEAPON_KNOCKBACK, move_factor=Config.WEAPON_MOVE_FACTOR,
            state=MovementState.COMBO_4,
        )

    @classmethod
    def defaults(cls) -> list[WeaponMove]:
        return [
            cls.thrust(),
            cls.thrust_up(),
            cls.thrust_down(),
            cls.combo_1(),
            cls.combo_2(),
            cls.combo_3(),
            cls.combo_4(),
        ]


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

    ``empower`` deja el próximo golpe con daño extra (lo pide el parry: rebatir carga la estocada).

    El golpe se ve como una estela (``StabTrail``) que aparece completa al entrar en ``ACTIVE``: el arma
    no se dibuja mientras ataca (``busy``; el aspecto del jugador oculta su hueso). La estela se vuelve
    corta y gris si el golpe suena opaco y la resonancia la hace más brillante (``trail``).

    No sabe de teclas ni de dibujo: ``PlayerController`` elige el movimiento.
    '''

    moves : dict[str, WeaponMove]
    current : WeaponMove | None
    phase : WeaponPhase
    timer : Timer
    strike : Strike
    impact_color : Color
    bonus : int                     # daño extra del próximo golpe que acierte
    tuned : bool
    melee_boost : bool              # el próximo golpe cuerpo a cuerpo que acierte multiplica su daño (tras afinar)
    listeners : list[Callable[[WeaponHit], None]]
    trail : StabTrail | None        # la estela del golpe en curso (desde que entra en ACTIVE)
    _owner : Entity | None

    def __init__(self, moves : list[WeaponMove] | None = None, impact_color : Color = (200, 40, 40, 230)) -> None:
        self.moves = {move.name: move for move in (moves if moves is not None else WeaponMove.defaults())}
        self.current = None
        self.phase = WeaponPhase.READY
        self.timer = Timer(0.0)
        self.strike = Strike(Team.PLAYER, self._attack)
        self.impact_color = impact_color
        self.bonus = 0
        self.tuned = False
        self.melee_boost = False
        self.listeners = []
        self.trail = None
        self._owner = None

    @property
    def busy(self) -> bool:
        return self.phase != WeaponPhase.READY

    @property
    def move_factor(self) -> float:
        return self.current.move_factor if self.current is not None and self.busy else 1.0

    def subscribe(self, listener : Callable[[WeaponHit], None]) -> None:
        self.listeners.append(listener)

    def empower(self, bonus : int) -> None:
        self.bonus = max(self.bonus, bonus)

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
    def _leave_trail(move : WeaponMove, entity : Entity, world : World) -> StabTrail:
        '''La estela del golpe: del tamaño exacto del área que golpea, y la sigue si el jugador se mueve.'''
        trail = StabTrail(world.vfx, lambda: TuningFork.hitbox(entity, move), TuningFork.axis(entity, move))
        world.add(trail)
        return trail

    def _attack(self) -> Attack:
        owner = self._owner
        move = self.current
        assert move is not None
        return Attack(
            origin=owner.center if owner is not None else None,
            source=owner,
            damage=(move.damage + self.bonus) * (Config.TUNED_MELEE_MULTIPLIER if self.melee_boost else 1),
            knockback=Vector2(move.knockback, 0),
        )

    def _sweep(self, move : WeaponMove, entity : Entity, world : World) -> None:
        area = TuningFork.hitbox(entity, move)
        for target, result in self.strike.sweep(area, world):
            point = TuningFork._contact(area, target, TuningFork.axis(entity, move))
            if result.landed:
                self.bonus = 0
                self.melee_boost = False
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
