from dataclasses import dataclass, field

from pygame import Vector2


@dataclass
class Contacts:
    down: bool = False    
    up: bool = False      
    left: bool = False 
    right: bool = False

@dataclass
class Body:
    size: Vector2                                   # tamaño de la hitbox
    velocity: Vector2 = field(default_factory=Vector2)
    gravity_scale: float = 1.0                      # 0 = vuela, 1 = normal
    max_fall: float = 900.0
    contacts: Contacts = field(default_factory=Contacts)