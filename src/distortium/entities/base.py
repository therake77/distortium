from __future__ import annotations

from typing import TYPE_CHECKING

from pygame import Rect, Vector2

from distortium.entities.combat import HitResult, Team, WaveReaction
from distortium.physics.body import Body
from distortium.physics.solver import PhysicsSolver

if TYPE_CHECKING:
    from distortium.entities.attack import Attack
    from distortium.entities.brain import Brain
    from distortium.entities.health import Health
    from distortium.entities.visual import Visual
    from distortium.render.renderer import Renderer
    from distortium.world.base import World


class Entity:
    '''Entidad del mundo, armada por composición.

    La entidad guarda los datos compartidos (``position``, ``facing``, ``state``, ``alive``) y delega
    el resto en componentes opcionales. Cada componente se puede cambiar sin tocar los demás:

    - ``brain``: decide qué hacer. Escribe ``body.velocity``, ``facing`` y ``state``.
    - ``body``: física (hitbox, velocidad, contactos). La resuelve ``PhysicsSolver``.
    - ``health``: vida e invulnerabilidad (``Health``). Sin ella la entidad no recibe daño.
    - ``visual``: cómo se dibuja.

    Orden de ``update``: brain -> física -> vida -> visual.

    Para sumar más componentes (weapon, ...): un atributo ``X | None`` nuevo y
    un paso más en ``update``. No hace falta tocar los componentes que ya existen.

    Combate: ``team`` (los golpes no dañan a su propio bando), ``hurtbox`` (dónde se la puede
    golpear) y ``receive_hit`` (rebatir -> daño -> empuje). Las subclases ajustan ``deflects`` (el
    parry del jugador) y ``knock_back`` (cómo la mueve un empuje).

    Ganchos del combate (patrón Template Method: por defecto no hacen nada y cada entidad sobrescribe el
    que le corresponde): ``react_to_wave`` (cómo responde a una onda del jugador: un susurro se deshace,
    una moneda rebota), ``stun`` (lo aturde un golpe fuerte, como el acorde perfecto) y ``stagger`` (un
    aturdimiento breve, el de la onda afinada). Quien golpea los llama sin preguntar qué es la entidad.

    ``DRAW_LAYER``: orden de dibujo entre entidades (más alto, más adelante); a igual capa, en el orden
    en que se agregaron al mundo.
    '''

    DRAW_LAYER : int = 0

    position : Vector2      # esquina superior izquierda de la hitbox, en coordenadas del mundo
    facing : int            # -1 mira a la izquierda, 1 mira a la derecha
    state : str             # qué está haciendo ("idle", "run"...): lo escribe el brain, lo lee el visual
    alive : bool            # kill() lo apaga; el World retira las entidades muertas
    team : Team
    body : Body | None
    brain : Brain | None
    health : Health | None
    visual : Visual | None

    def __init__(
            self,
            position : Vector2,
            body : Body | None = None,
            brain : Brain | None = None,
            visual : Visual | None = None,
            facing : int = 1,
            health : Health | None = None,
            team : Team = Team.NEUTRAL
        ) -> None:
        # Copia propia: la física modifica ``position`` en el lugar y no debe afectar a quien la pasó
        self.position = Vector2(position)
        self.facing = facing
        self.state = "idle"
        self.alive = True
        self.team = team
        self.body = body
        self.brain = brain
        self.health = health
        self.visual = visual

    @property
    def rect(self) -> Rect:
        '''Hitbox entera en coordenadas del mundo (la misma que usa la física).'''
        if self.body is None:
            return Rect(int(self.position.x), int(self.position.y), 0, 0)
        return PhysicsSolver.hitbox(self.position, self.body)

    @property
    def center(self) -> Vector2:
        '''Centro de la hitbox en coordenadas del mundo.'''
        if self.body is None:
            return Vector2(self.position)
        return self.position + self.body.size / 2

    @property
    def hurtbox(self) -> Rect | None:
        '''Dónde se la puede golpear (``None``: no se la puede golpear). Por defecto, la hitbox si tiene vida.'''
        return self.rect if self.health is not None else None

    def update(self, dt : float, world : World) -> None:
        '''Un paso de simulación (dt fijo): brain -> física -> vida -> visual.'''
        if self.brain is not None:
            self.brain.update(dt, self, world)
        if self.body is not None:
            PhysicsSolver.step(self.position, self.body, dt, world.ground)
        if self.health is not None:
            self.health.update(dt)
        if self.visual is not None:
            self.visual.update(dt, self)

    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        if self.visual is None:
            return
        screen_pos = self.position - camera_offset
        # Posición entera en pantalla: evita que el sprite tiemble medio píxel respecto a los tiles
        self.visual.draw(renderer, Vector2(round(screen_pos.x), round(screen_pos.y)))

    def kill(self) -> None:
        '''Marca la entidad como muerta. El World la retira al terminar el paso de update.'''
        self.alive = False

    # ------------------------------------------------------------------ combate

    def deflects(self, attack : Attack) -> bool:
        '''¿Rebate este ataque? Por defecto no; el jugador lo resuelve con su parry.'''
        return False

    def receive_hit(self, attack : Attack) -> HitResult:
        '''Resuelve un golpe que llega: rebatir -> daño (si no es invulnerable) -> empuje.

        Un ataque con daño que no cuenta (invulnerable) tampoco empuja. Uno sin daño solo empuja.
        '''
        if not self.alive:
            return HitResult.IGNORED
        if self.deflects(attack):
            return HitResult.PARRIED
        damaged = False
        if attack.damage > 0:
            if self.health is None or not self.health.damage(attack.damage):
                return HitResult.IGNORED
            damaged = True
        pushed = self._push_from(attack)
        if damaged:
            assert self.health is not None
            return HitResult.DAMAGED if self.health.alive else HitResult.KILLED
        return HitResult.PUSHED if pushed else HitResult.IGNORED

    def react_to_wave(self, attack : Attack, world : World) -> WaveReaction:
        '''Una onda del jugador (``attack``) la alcanzó. Por defecto no reacciona (``NONE``): la onda la
        golpea como a cualquiera. Un proyectil que se deshace o rebota lo resuelve aquí y lo dice.'''
        return WaveReaction.NONE

    def stun(self, duration : float) -> None:
        '''Un golpe fuerte la aturde ``duration`` s. Por defecto no le hace nada.'''

    def stagger(self, duration : float) -> None:
        '''Un golpe de lejos la sacude un instante (``duration`` s). Por defecto no le hace nada.'''

    def knock_back(self, velocity : Vector2, duration : float) -> None:
        '''Un empuje: por defecto solo cambia la velocidad del cuerpo. Las entidades con control
        propio (el jugador) lo sostienen ``duration`` segundos por encima de su control.'''
        if self.body is not None:
            self.body.velocity = Vector2(velocity)

    def _push_from(self, attack : Attack) -> bool:
        if attack.knockback.length_squared() == 0:
            return False
        away = self.facing * -1
        if attack.origin is not None and attack.origin.x != self.center.x:
            away = 1 if self.center.x > attack.origin.x else -1
        self.knock_back(Vector2(away * attack.knockback.x, -attack.knockback.y), attack.knockback_time)
        return True
