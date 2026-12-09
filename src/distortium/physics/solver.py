import math

from pygame import Rect, Vector2

from distortium.physics.body import Body, Contacts
from distortium.shared.config import Config
from distortium.world.ground.ground import Ground


class PhysicsSolver:
    '''Física cinemática AABB: gravedad y movimiento con colisión contra el suelo.

    ``position`` es la esquina superior izquierda de la hitbox y se modifica en el lugar.
    '''

    WALL_PROBE_MARGIN : int = 2   # px que la detección de pared ignora arriba y abajo de la hitbox

    @staticmethod
    def hitbox(position: Vector2, body: Body) -> Rect:
        '''Rect entero que cubre por completo la hitbox (que puede estar en coordenadas no enteras).'''
        left, top = math.floor(position.x), math.floor(position.y)
        right = math.ceil(position.x + body.size.x)
        bottom = math.ceil(position.y + body.size.y)
        return Rect(left, top, right - left, bottom - top)

    @staticmethod
    def step(position: Vector2, body: Body, dt: float, ground: Ground) -> None:
        '''Un paso completo de gravedad y movimiento con colisiones.'''
        PhysicsSolver.apply_gravity(body, dt)
        PhysicsSolver.move_and_collide(position, body, dt, ground)

    @staticmethod
    def apply_gravity(body: Body, dt: float) -> None:
        if body.gravity_scale == 0:
            return
        body.velocity.y += Config.GRAVITY * body.gravity_scale * dt
        body.velocity.y = min(body.velocity.y, body.max_fall)

    @staticmethod
    def move_and_collide(position: Vector2, body: Body, dt: float, ground: Ground) -> None:
        '''Mueve un eje a la vez y corrige la posición contra los tiles sólidos.'''
        body.contacts = Contacts()
        PhysicsSolver._move_x(position, body, dt, ground)
        PhysicsSolver._move_y(position, body, dt, ground)

    @staticmethod
    def _move_x(position: Vector2, body: Body, dt: float, ground: Ground) -> None:
        position.x += body.velocity.x * dt
        hits = [
            tile_rect
            for tile_rect, tile in ground.solid_in(PhysicsSolver.hitbox(position, body))
            if tile.solid  # las plataformas one-way no bloquean de lado
        ]
        if not hits:
            return
        if body.velocity.x > 0:
            position.x = min(r.left for r in hits) - body.size.x
            body.contacts.right = True
        elif body.velocity.x < 0:
            position.x = max(r.right for r in hits)
            body.contacts.left = True
        body.velocity.x = 0

    @staticmethod
    def _move_y(position: Vector2, body: Body, dt: float, ground: Ground) -> None:
        prev_bottom = position.y + body.size.y
        position.y += body.velocity.y * dt
        hits = [
            (tile_rect, tile)
            for tile_rect, tile in ground.solid_in(PhysicsSolver.hitbox(position, body))
            if tile.solid or PhysicsSolver._lands_on_one_way(body, prev_bottom, tile_rect)
        ]
        if not hits:
            return
        if body.velocity.y > 0:
            top = min(r.top for r, _ in hits)
            position.y = top - body.size.y
            body.contacts.down = True
            # Si apoya a la vez en un sólido y en una one-way, el piso cuenta como sólido
            supporting = [tile for r, tile in hits if r.top == top]
            body.contacts.floor = next((t for t in supporting if t.solid), supporting[0])
        elif body.velocity.y < 0:
            position.y = max(r.bottom for r, _ in hits)
            body.contacts.up = True
        body.velocity.y = 0

    @staticmethod
    def _lands_on_one_way(body: Body, prev_bottom: float, tile_rect: Rect) -> bool:
        '''Una one-way solo bloquea si el cuerpo cae, venía de encima y no está bajando a propósito.'''
        return not body.drop_through and body.velocity.y > 0 and prev_bottom <= tile_rect.top

    @staticmethod
    def wall_side(position: Vector2, body: Body, ground: Ground) -> int:
        '''¿Hay una pared sólida pegada al cuerpo? 1 = a la derecha, -1 = a la izquierda, 0 = ninguna.

        A diferencia de ``contacts.left/right``, no requiere que el cuerpo empuje contra la pared.
        Revisa una franja de 1 px a cada lado, recortada arriba y abajo para no confundir
        el piso o el techo con una pared.
        '''
        box = PhysicsSolver.hitbox(position, body)
        height = max(1, box.height - 2 * PhysicsSolver.WALL_PROBE_MARGIN)
        top = box.top + PhysicsSolver.WALL_PROBE_MARGIN
        for side, x in ((1, box.right), (-1, box.left - 1)):
            probe = Rect(x, top, 1, height)
            if any(tile.solid and tile.grippable for _, tile in ground.solid_in(probe)):
                return side
        return 0
