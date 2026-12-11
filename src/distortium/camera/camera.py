import math
from typing import Protocol

from pygame import Rect, Vector2

from distortium.camera.behaviors import (
    CameraBounds, CameraPan, CameraZoom, DeadZone, FramePair, LookAhead, Quake, ScreenShake,
)
from distortium.shared.config import Config


class CameraTarget(Protocol):
    '''Lo mínimo que la cámara necesita de lo que sigue (``Entity`` lo cumple).'''

    facing: int

    @property
    def center(self) -> Vector2: ...


class Camera:
    '''Vista 2D que sigue a un objetivo con zona muerta, look-ahead, suavizado, límites, zoom y temblor.

    ``viewport`` es el tamaño de la pantalla; lo que se ve del mundo (``view_size``) es ``viewport / zoom``.
    ``position`` y ``offset`` están en esa vista lógica: la escena aplica el zoom al dibujar con
    ``Renderer.view``. La zona muerta y el adelanto se miden en píxeles de pantalla (con zoom se acortan) y los
    límites usan la vista lógica. Si el zoom cambia (tween o golpe) la vista sigue centrada.

    Con un ``FramePair`` (``frame_pair``) la cámara encuadra dos rectángulos en vez de seguir al objetivo: el
    zoom va hacia el que los deja en pantalla y nunca salen de la vista. ``quake`` es el temblor vertical
    sostenido y ``shake`` el de trauma.
    '''

    position: Vector2          # esquina superior izquierda de la vista, en coordenadas del mundo
    viewport: Vector2
    target: CameraTarget | None
    smoothing: float           # 0 = sin suavizado; mayor = alcanza el destino más rápido
    dead_zone: DeadZone
    look_ahead: LookAhead
    bounds: CameraBounds | None
    shake: ScreenShake
    zoom: CameraZoom
    quake: Quake
    frame: FramePair | None
    pan: CameraPan | None      # paneo en curso tras cambiar los límites (``change_bounds``)

    def __init__(
            self,
            viewport: Vector2,
            smoothing: float = 8.0,
            dead_zone: DeadZone | None = None,
            look_ahead: LookAhead | None = None,
            bounds: CameraBounds | None = None,
            shake: ScreenShake | None = None,
            zoom: CameraZoom | None = None,
            quake: Quake | None = None,
        ) -> None:
        self.position = Vector2(0, 0)
        self.viewport = Vector2(viewport)
        self.target = None
        self.smoothing = smoothing
        self.dead_zone = dead_zone if dead_zone is not None else DeadZone(Vector2(48, 32))
        self.look_ahead = look_ahead if look_ahead is not None else LookAhead()
        self.bounds = bounds
        self.shake = shake if shake is not None else ScreenShake()
        self.zoom = zoom if zoom is not None else CameraZoom()
        self.quake = quake if quake is not None else Quake()
        self.frame = None
        self.pan = None

    @staticmethod
    def reach_below(bounds: Rect, viewport_height: float = Config.W_HEIGHT) -> int:
        '''Cuántos píxeles del mundo puede mostrar la cámara por debajo de ``bounds`` en el peor caso: con el
        zoom más alejado (``FramePair.ZOOM_FLOOR``) la vista es más alta que un nivel bajo y se centra, y los
        temblores la corren un poco más. Sirve para que el suelo dibujado llegue siempre al pie de la vista.'''
        tallest = viewport_height / FramePair.ZOOM_FLOOR
        centered = max(0.0, (tallest - bounds.height) / 2)
        shaking = ScreenShake().max_offset.y + Config.CAMERA_QUAKE_AMPLITUDE
        return math.ceil(centered + shaking)

    @property
    def view_size(self) -> Vector2:
        '''Lo que la cámara muestra del mundo, en píxeles del mundo: ``viewport / zoom``.'''
        return self.viewport / self.zoom.current

    def follow(self, target: CameraTarget | None, snap: bool = True) -> None:
        '''Cambia el objetivo. Con ``snap`` la cámara salta a él en vez de viajar.'''
        self.target = target
        if snap:
            self.snap_to_target()

    def snap_to_target(self) -> None:
        '''Coloca la cámara en el objetivo sin suavizado (al iniciar un nivel o tras un teletransporte).'''
        if self.target is None:
            return
        self.position = self._clamp(self._focus_point() - self.view_size / 2)

    def frame_pair(self, frame: FramePair, instant: bool = False) -> None:
        '''Pasa a encuadrar los rectángulos de ``frame``: el zoom viaja con el tween de ``CameraZoom`` o, con
        ``instant``, salta al encuadre.'''
        self.frame = frame
        desired = frame.desired_zoom(self.viewport)
        if instant and desired is not None:
            self.zoom.jump_to(desired)

    def release_frame(self) -> None:
        '''Deja de encuadrar: vuelve al zoom base y a seguir al objetivo.'''
        self.frame = None
        self.zoom.ceiling = None
        self.zoom.reset()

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
        previous = self.view_size
        self._update_zoom(dt)
        self.position += (previous - self.view_size) / 2
        if self.target is not None:
            self.look_ahead.update(dt, self.target.facing)
            desired = self._clamp(self._desired_position())
            if self.pan is not None:
                self.position = self.pan.step(dt, desired)
                if not self.pan.active:
                    self.pan = None
            elif self.smoothing <= 0:
                self.position = desired
            else:
                self.position += (desired - self.position) * (1 - math.exp(-self.smoothing * dt))
        if self.frame is not None:
            self.position = self.frame.contain(self.position, self.view_size)
        self.shake.update(dt)
        self.quake.update(dt)

    @property
    def offset(self) -> Vector2:
        '''Lo que reciben los ``draw``: posición + temblores, redondeada a píxeles enteros.'''
        shaken = self.position + self.shake.offset + self.quake.offset
        return Vector2(math.floor(shaken.x + 0.5), math.floor(shaken.y + 0.5))

    def _update_zoom(self, dt: float) -> None:
        if self.frame is not None:
            desired = self.frame.desired_zoom(self.viewport)
            if desired is not None:
                self.zoom.zoom_to(desired)
            self.zoom.ceiling = self.frame.ceiling(self.viewport)
        self.zoom.update(dt)

    def _desired_position(self) -> Vector2:
        if self.frame is not None:
            center = self.frame.center()
            if center is not None:
                return center - self.view_size / 2
        return self.dead_zone.apply(self.position, self._focus_point(), self.view_size, self.zoom.current)

    def _focus_point(self) -> Vector2:
        '''Punto que la cámara intenta mantener a la vista: centro del objetivo + adelanto.'''
        assert self.target is not None
        return Vector2(self.target.center) + self.look_ahead.offset_at(self.zoom.current)

    def _clamp(self, position: Vector2) -> Vector2:
        if self.bounds is None:
            return Vector2(position)
        return self.bounds.clamp(position, self.view_size)
