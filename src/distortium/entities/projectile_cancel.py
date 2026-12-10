from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from pygame import Rect, Vector2

from distortium.entities.effects import RingEffect

if TYPE_CHECKING:
    from distortium.entities.base import Entity
    from distortium.world.base import World


def cancel_projectile(entity : Entity, source : Entity, world : World, reaches : Callable[[Vector2, Rect | None], bool]) -> bool:
    '''Borra o desvía un proyectil enemigo que ``reaches`` alcanza. Devuelve si lo tomó.

    Un proyectil se deja cancelar si es un susurro (``cancelable_by_wave``) o define ``cancel_by_wave``
    / ``deflects_wave``. ``reaches(punto, caja)`` dice si el área del ataque (cono, círculo) lo cubre.
    '''
    cancel_fn = getattr(entity, "cancel_by_wave", None)
    deflect_fn = getattr(entity, "deflects_wave", None)
    cancelable = bool(getattr(entity, "cancelable_by_wave", False))
    if not cancelable and not callable(cancel_fn) and not callable(deflect_fn):
        return False
    box = getattr(entity, "area", None)
    if box is None:
        box = entity.hurtbox or entity.rect
    point = Vector2(box.center) if box.width > 0 and box.height > 0 else entity.center
    if not reaches(point, box if box.width > 0 else None):
        return False
    if callable(cancel_fn):
        cancel_fn(source, world)
    elif callable(deflect_fn):
        deflect_fn(source, world)
    else:
        world.add(RingEffect(world.vfx, Vector2(entity.position), 6, 30, 0.25, entity.COLOR, width=2, frames=6))
        entity.kill()
    return True
