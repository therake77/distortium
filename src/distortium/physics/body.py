from __future__ import annotations

from dataclasses import dataclass, field

from pygame import Vector2

from distortium.world.ground.material import Material


@dataclass
class Contacts:
    down: bool = False
    up: bool = False
    left: bool = False
    right: bool = False
    floor: Material | None = None   # material sobre el que está parado (si down); prioriza los sólidos

@dataclass
class Body:
    size: Vector2                                   # tamaño de la hitbox
    velocity: Vector2 = field(default_factory=Vector2)
    gravity_scale: float = 1.0                      # 0 = vuela, 1 = normal
    max_fall: float = 900.0
    contacts: Contacts = field(default_factory=Contacts)
    drop_through: bool = False                      # True = atraviesa las plataformas one-way
