from __future__ import annotations

from dataclasses import dataclass

from pygame import Vector2

from distortium.shared.config import Config


@dataclass
class MovementParams:
    '''Números del game feel. Por defecto salen de ``Config``, pero cada entidad puede tener
    los suyos (por ejemplo, bajo el agua o con una habilidad desbloqueada).'''

    run_speed : float
    ground_accel : float
    air_accel : float
    jump_speed : float
    jump_cut : float
    fall_multiplier : float
    coyote_time : float
    jump_buffer_time : float
    can_wall_jump : bool
    wall_slide_speed : float
    wall_jump_velocity : Vector2
    wall_jump_lock : float
    drop_through_time : float
    pogo_speed : float
    dash_speed : float
    dash_time : float
    dash_cooldown : float
    air_dashes : int

    @classmethod
    def from_config(cls) -> MovementParams:
        return cls(
            run_speed=Config.PLAYER_RUN_SPEED,
            ground_accel=Config.PLAYER_GROUND_ACCEL,
            air_accel=Config.PLAYER_AIR_ACCEL,
            jump_speed=Config.PLAYER_JUMP_SPEED,
            jump_cut=Config.PLAYER_JUMP_CUT,
            fall_multiplier=Config.PLAYER_FALL_MULTIPLIER,
            coyote_time=Config.PLAYER_COYOTE_TIME,
            jump_buffer_time=Config.PLAYER_JUMP_BUFFER_TIME,
            can_wall_jump=Config.PLAYER_CAN_WALL_JUMP,
            wall_slide_speed=Config.PLAYER_WALL_SLIDE_SPEED,
            wall_jump_velocity=Vector2(Config.PLAYER_WALL_JUMP_VELOCITY),
            wall_jump_lock=Config.PLAYER_WALL_JUMP_LOCK,
            drop_through_time=Config.PLAYER_DROP_THROUGH_TIME,
            pogo_speed=Config.WEAPON_POGO_SPEED,
            dash_speed=Config.PLAYER_DASH_SPEED,
            dash_time=Config.PLAYER_DASH_TIME,
            dash_cooldown=Config.PLAYER_DASH_COOLDOWN,
            air_dashes=Config.PLAYER_AIR_DASHES,
        )
