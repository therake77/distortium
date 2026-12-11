from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from pygame import Vector2

from distortium.entities.base import Entity
from distortium.render.renderer import Renderer
from distortium.vfx.impact import ImpactPreset
from distortium.vfx.particles.burst_layer import BurstLayer
from distortium.world.background.base import Background
from distortium.world.ground.ground import Ground

if TYPE_CHECKING:
    from distortium.vfx.vfx_library import VfxLibrary


class WorldSystem(ABC):
    '''Lógica de escena que no es una entidad: el director de una pelea de jefe, un evento scripteado...

    El ``World`` la actualiza en cada paso, después de las entidades. Puede agregar o quitar entidades
    y cambiar el suelo (activar la colisión de un pilar, por ejemplo).
    '''

    @abstractmethod
    def update(self, dt : float, world : World) -> None:
        pass


class World:
    '''Un nivel jugable: fondo, suelo y entidades.

    ``update`` avanza la simulación un paso (el que llama decide el ``dt``, normalmente fijo).
    ``draw`` pinta en orden: fondo -> suelo -> entidades (por ``Entity.DRAW_LAYER``) -> primer plano -> hud.
    ``foreground``: capas que tapan a las entidades (siluetas negras cercanas, L0); opcional.
    ``hud``: capas de interfaz en coordenadas de pantalla (ignoran la cámara); opcional.
    ``systems``: lógica de escena (``WorldSystem``) que corre después de las entidades.
    ``trauma``: temblor de pantalla pedido por lo que pasa en el mundo (un rugido, un aterrizaje); el
    juego lo pasa a la cámara con ``take_trauma``.
    ``zoom_punch`` y ``quake``: pedidos a la cámara (un golpe de zoom, un temblor vertical sostenido), que
    el juego recoge con ``take_zoom_punch`` y ``take_quake``. ``impact`` los pide junto con el resto del
    feedback de un golpe (``ImpactPreset``).
    ``freeze``: congela la simulación un instante (*hit stop* al acertar un golpe); el dibujo sigue.
    ``vfx``: las imágenes de los efectos visuales (``VfxLibrary``), cargadas una vez por el nivel que
    arma el mundo. Quien crea un efecto desde ``update`` las toma de aquí (``world.vfx``).
    ``particles``: las ráfagas de partículas de impacto (``BurstLayer``), un servicio del mundo como
    ``shake`` o ``freeze``: quien quiera una ráfaga la pide con ``world.particles.burst(...)``. Se arma la
    primera vez que se pide y queda como última capa del primer plano.
    '''

    background : Background
    ground : Ground
    entities : list[Entity]
    foreground : Background
    hud : Background
    systems : list[WorldSystem]
    trauma : float
    zoom_kick : float       # golpe de zoom pedido (positivo acerca, negativo aleja)
    quaking : float         # s de temblor sostenido pedidos
    frozen : float          # s que quedan de congelamiento
    slowed : float          # s que quedan de cámara lenta
    slow_factor : float     # a qué fracción corre el tiempo mientras ``slowed`` > 0
    vfx : VfxLibrary
    _particles : BurstLayer | None

    def __init__(
            self,
            background : Background,
            ground : Ground,
            entities : list[Entity] | None = None,
            foreground : Background | None = None,
            hud : Background | None = None,
            *,
            vfx : VfxLibrary
        ) -> None:
        self.vfx = vfx
        self.background = background
        self.ground = ground
        self.foreground = foreground if foreground is not None else Background([])
        self.hud = hud if hud is not None else Background([])
        # Lista propia: no comparte la que pasó quien construye el mundo
        self.entities = list(entities) if entities is not None else []
        self.systems = []
        self.trauma = 0.0
        self.zoom_kick = 0.0
        self.quaking = 0.0
        self.frozen = 0.0
        self.slowed = 0.0
        self.slow_factor = 1.0
        self._particles = None

    @property
    def particles(self) -> BurstLayer:
        if self._particles is None:
            self._particles = BurstLayer(self.vfx)
            self.foreground.layers.append(self._particles)
        return self._particles

    def add(self, entity : Entity) -> None:
        self.entities.append(entity)

    def add_system(self, system : WorldSystem) -> None:
        self.systems.append(system)

    def freeze(self, duration : float) -> None:
        '''Congela entidades, sistemas y capas durante ``duration`` s (no se acumula: manda el más largo).'''
        self.frozen = max(self.frozen, duration)

    def slow(self, duration : float, factor : float) -> None:
        '''Cámara lenta: durante ``duration`` s (de tiempo real) el mundo corre a ``factor`` de velocidad.'''
        if duration >= self.slowed:
            self.slowed = duration
            self.slow_factor = factor

    def shake(self, amount : float) -> None:
        '''Pide temblor de pantalla (0..1, se acumula).'''
        self.trauma += amount

    def take_trauma(self) -> float:
        '''El temblor pedido desde la última vez (y lo deja en 0).'''
        amount, self.trauma = self.trauma, 0.0
        return amount

    def zoom_punch(self, amount : float) -> None:
        '''Pide un golpe de zoom a la cámara (se acumula): positivo acerca un instante, negativo aleja.'''
        self.zoom_kick += amount

    def take_zoom_punch(self) -> float:
        '''El golpe de zoom pedido desde la última vez (y lo deja en 0).'''
        amount, self.zoom_kick = self.zoom_kick, 0.0
        return amount

    def quake(self, duration : float) -> None:
        '''Pide un temblor vertical sostenido de ``duration`` s (no se acumula: manda el más largo).'''
        self.quaking = max(self.quaking, duration)

    def take_quake(self) -> float:
        '''Los segundos de temblor pedidos desde la última vez (y los deja en 0).'''
        duration, self.quaking = self.quaking, 0.0
        return duration

    def impact(self, preset : ImpactPreset, point : Vector2, facing : int = 1) -> None:
        '''Aplica el feedback visual y de cámara de un golpe en ``point``: temblor, quake, hit-stop, golpe de
        zoom, ráfaga de partículas y la entidad de efecto (el sonido lo ponen los observadores, no el mundo).'''
        if preset.shake:
            self.shake(preset.shake)
        if preset.quake:
            self.quake(preset.quake)
        if preset.freeze:
            self.freeze(preset.freeze)
        if preset.zoom_punch:
            self.zoom_punch(preset.zoom_punch)
        if preset.burst is not None:
            self.particles.burst(preset.burst, point, preset.tint)
        if preset.effect is not None:
            effect = preset.effect(self.vfx, Vector2(point), facing)
            if effect is not None:
                self.add(effect)

    def update(self, dt : float) -> None:
        if self.frozen > 0:
            self.frozen = max(0.0, self.frozen - dt)
            return
        if self.slowed > 0:
            self.slowed = max(0.0, self.slowed - dt)
            dt *= self.slow_factor
        self.background.update(dt)
        self.ground.update(dt)
        self.foreground.update(dt)
        self.hud.update(dt)
        # Se itera sobre una copia: una entidad puede sumar o matar otras durante su update
        for entity in list(self.entities):
            if entity.alive:
                entity.update(dt, self)
        for system in list(self.systems):
            system.update(dt, self)
        self.entities = [entity for entity in self.entities if entity.alive]

    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        self.background.draw(renderer, camera_offset)
        self.ground.draw(renderer, camera_offset)
        # sorted es estable: a igual capa se respeta el orden en que se agregaron
        for entity in sorted(self.entities, key=lambda e: e.DRAW_LAYER):
            entity.draw(renderer, camera_offset)
        self.foreground.draw(renderer, camera_offset)
        self.hud.draw(renderer, camera_offset)
