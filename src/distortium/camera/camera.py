import math
from typing import Protocol

from pygame import Vector2

from distortium.camera.behaviors import (
    CameraBounds,
    CameraPan,
    DeadZone,
    LookAhead,
    ScreenShake,
)


class CameraTarget(Protocol):
    '''Lo mínimo que la cámara necesita de lo que sigue (``Entity`` lo cumple).'''

    facing: int

    @property
    def center(self) -> Vector2: ...


class Camera:
    '''Vista 2D que sigue a un objetivo con zona muerta, look-ahead, suavizado, límites y temblor.'''

    position: Vector2          # esquina superior izquierda de la vista, en coordenadas del mundo
    viewport: Vector2          # tamaño de la vista en píxeles
    target: CameraTarget | None
    smoothing: float           # 0 = sin suavizado; mayor = alcanza el destino más rápido
    dead_zone: DeadZone
    look_ahead: LookAhead
    bounds: CameraBounds | None
    shake: ScreenShake
    pan: CameraPan | None      # paneo en curso tras cambiar los límites (``change_bounds``)

    def __init__(
            self,
            viewport: Vector2,
            smoothing: float = 8.0,
            dead_zone: DeadZone | None = None,
            look_ahead: LookAhead | None = None,
            bounds: CameraBounds | None = None,
            shake: ScreenShake | None = None,
        ) -> None:
        self.position = Vector2(0, 0)
        self.viewport = Vector2(viewport)
        self.target = None
        self.smoothing = smoothing
        self.dead_zone = dead_zone if dead_zone is not None else DeadZone(Vector2(48, 32))
        self.look_ahead = look_ahead if look_ahead is not None else LookAhead()
        self.bounds = bounds
        self.shake = shake if shake is not None else ScreenShake()
        self.pan = None

    def follow(self, target: CameraTarget | None, snap: bool = True) -> None:
        '''Cambia el objetivo. Con ``snap`` la cámara salta a él en vez de viajar.'''
        self.target = target
        if snap:
            self.snap_to_target()

    def snap_to_target(self) -> None:
        '''Coloca la cámara en el objetivo sin suavizado (al iniciar un nivel o tras un teletransporte).'''
        if self.target is None:
            return
        self.position = self._clamp(self._focus_point() - self.viewport / 2)

    def change_bounds(self, bounds: CameraBounds | None, pan_time: float = 0.0) -> None:
        '''Cambia los límites (encerrarse en una arena, pasar de sala). Con ``pan_time`` la cámara
        viaja a su nuevo lugar con un paneo suave de esa duración; sin él, salta.'''
        self.bounds = bounds
        if pan_time > 0:
            self.pan = CameraPan(self.position, pan_time)
        else:
            self.pan = None
            self.snap_to_target()

    def update(self, dt: float) -> None:
        if self.target is not None:
            self.look_ahead.update(dt, self.target.facing)
            desired = self.dead_zone.apply(self.position, self._focus_point(), self.viewport)
            desired = self._clamp(desired)   # antes de suavizar: los cambios de sala se ven graduales
            if self.pan is not None:
                self.position = self.pan.step(dt, desired)
                if not self.pan.active:
                    self.pan = None
            elif self.smoothing <= 0:
                self.position = desired
            else:
                self.position += (desired - self.position) * (1 - math.exp(-self.smoothing * dt))
        self.shake.update(dt)

    @property
    def offset(self) -> Vector2:
        '''Lo que reciben los ``draw``: posición + temblor, redondeada a píxeles enteros.'''
        shaken = self.position + self.shake.offset
        return Vector2(math.floor(shaken.x + 0.5), math.floor(shaken.y + 0.5))

    def _focus_point(self) -> Vector2:
        '''Punto que la cámara intenta mantener a la vista: centro del objetivo + adelanto.'''
        assert self.target is not None
        return Vector2(self.target.center) + self.look_ahead.offset

    def _clamp(self, position: Vector2) -> Vector2:
        if self.bounds is None:
            return Vector2(position)
        return self.bounds.clamp(position, self.viewport)
