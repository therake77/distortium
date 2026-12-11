from __future__ import annotations

from typing import TYPE_CHECKING, override

from pygame import Rect, Vector2

from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import Strike, WaveReaction
from distortium.entities.effects import RingEffect
from distortium.render.renderer import Color
from distortium.shared.config import Config
from distortium.shared.timer import Timer

if TYPE_CHECKING:
    from distortium.render.renderer import Renderer
    from distortium.world.base import World


class PerfectChord(Entity):
    '''El acorde perfecto: una onda en círculo de ``CHORD_RADIUS`` px que golpea una vez a todo lo que cubre.

    Sale del centro del profesor cuando lanza el acorde con la Armonía llena (``PlayerController``). En su
    primer paso recorre el mundo:

    - a cada entidad de otro bando le pregunta ``react_to_wave``: si reacciona (un susurro que se deshace,
      una moneda que rebota) no recibe además el golpe;
    - a las que cubre (su hurtbox toca el círculo) les pega con ``Strike`` un ``Attack`` resonante
      (``resonant``: atraviesa las defensas de los jefes que lo piden) que no se puede rebatir, de
      ``CHORD_DAMAGE``; a las que daña las aturde ``CHORD_STUN`` s (``Entity.stun``).

    Se ve como dos anillos que se abren (``RingEffect``, la imagen de ``assets/vfx/anillos.png``), con un
    congelado y un temblor. El sonido y las partículas los ponen ``CombatAudio`` y ``CombatParticles`` al
    gastarse la Armonía (``HarmonyEvent.SPENT``). Vive ``LIFETIME`` s y se retira.
    '''

    DRAW_LAYER : int = 40
    COLOR : Color = (242, 206, 116, 250)        # dorado: suena verdadero
    LIFETIME : float = 0.35
    RING_FRAMES : int = 8
    FREEZE : float = 0.1                        # s de congelado al sonar (el doble que un golpe)
    SHAKE : float = 0.36                        # temblor de cámara (el triple que un golpe)

    origin : Vector2
    source : Entity
    radius : float
    strike : Strike
    life : Timer
    fired : bool

    def __init__(self, origin : Vector2, source : Entity, radius : float = Config.CHORD_RADIUS) -> None:
        super().__init__(Vector2(origin), team=source.team)
        self.origin = Vector2(origin)
        self.source = source
        self.radius = radius
        self.strike = Strike(self.team, self._attack)
        self.life = Timer(self.LIFETIME)
        self.life.start()
        self.fired = False

    def reaches(self, point : Vector2, box : Rect | None = None) -> bool:
        '''¿El círculo cubre ``point`` (o alguna parte de ``box``, si se da)?'''
        if box is None:
            return (point - self.origin).length_squared() <= self.radius ** 2
        nearest = Vector2(max(box.left, min(self.origin.x, box.right)), max(box.top, min(self.origin.y, box.bottom)))
        return (nearest - self.origin).length_squared() <= self.radius ** 2

    @override
    def update(self, dt : float, world : World) -> None:
        if not self.fired:
            self.fired = True
            self._sound(world)
        self.life.update(dt)
        if not self.life.active:
            self.kill()

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        '''Se ve con los anillos que suelta al sonar (entidades aparte).'''

    def _sound(self, world : World) -> None:
        for entity in list(world.entities):
            if entity is self or not entity.alive or entity.team == self.team:
                continue
            box = entity.hurtbox
            if not self.reaches(Vector2(entity.center), box if box is not None else entity.rect):
                continue
            if entity.react_to_wave(self._attack(), world) is not WaveReaction.NONE:
                continue
            if box is not None and self.strike.hit(entity).landed:
                entity.stun(Config.CHORD_STUN)
        radius = round(self.radius)
        for start, end, width in ((20, radius, 4), (10, round(radius * 0.7), 2)):
            world.add(RingEffect(world.vfx, Vector2(self.origin), start, end, self.LIFETIME, self.COLOR,
                                 width=width, frames=self.RING_FRAMES))
        world.freeze(self.FREEZE)
        world.shake(self.SHAKE)

    def _attack(self) -> Attack:
        return Attack(origin=Vector2(self.origin), parryable=False, resonant=True, source=self.source,
                      damage=Config.CHORD_DAMAGE)
