import math
import random
from collections.abc import Callable, Sequence

from pygame import Rect, Vector2

from distortium.shared.config import Config


class DeadZone:
    '''Rectángulo centrado en la vista dentro del cual el foco puede moverse sin que la cámara reaccione.'''

    size: Vector2

    def __init__(self, size: Vector2 | None = None) -> None:
        # Tamaño (0, 0) = sin zona muerta: la cámara sigue cada movimiento
        self.size = Vector2(size) if size is not None else Vector2(0, 0)

    def apply(self, current: Vector2, focus: Vector2, viewport: Vector2, zoom: float = 1.0) -> Vector2:
        '''Devuelve la posición deseada: solo se mueve lo que el foco sobresale de la zona. ``size`` está en
        píxeles de pantalla: con zoom la zona ocupa ``size / zoom`` en el mundo.'''
        center = current + viewport / 2
        half = self.size / 2 / zoom
        shift = Vector2(
            DeadZone._excess(focus.x, center.x, half.x),
            DeadZone._excess(focus.y, center.y, half.y),
        )
        return current + shift

    @staticmethod
    def _excess(focus: float, center: float, half: float) -> float:
        '''Cuánto se sale ``focus`` del intervalo [center - half, center + half] (0 si está dentro).'''
        if focus > center + half:
            return focus - (center + half)
        if focus < center - half:
            return focus - (center - half)
        return 0.0


class LookAhead:
    '''Adelanta la cámara horizontalmente hacia donde mira el objetivo.'''

    distance: float
    speed: float
    current: float

    def __init__(self, distance: float = 48.0, speed: float = 3.0) -> None:
        self.distance = distance   # px de adelanto máximo
        self.speed = speed         # qué tan rápido se reacomoda al girar
        self.current = 0.0

    def update(self, dt: float, facing: float) -> None:
        direction = math.copysign(1.0, facing) if facing != 0 else 0.0
        goal = direction * self.distance
        self.current += (goal - self.current) * (1 - math.exp(-self.speed * dt))

    @property
    def offset(self) -> Vector2:
        return Vector2(self.current, 0)

    def offset_at(self, zoom: float) -> Vector2:
        '''El adelanto en el mundo: ``distance`` es en píxeles de pantalla, así que con zoom se acorta.'''
        return Vector2(self.current / zoom, 0)


class CameraBounds:
    '''Límites que la vista no puede sobrepasar (el nivel o la sala actual).'''

    rect: Rect

    def __init__(self, rect: Rect) -> None:
        self.rect = Rect(rect)

    def clamp(self, position: Vector2, viewport: Vector2) -> Vector2:
        return Vector2(
            CameraBounds._clamp_axis(position.x, viewport.x, self.rect.left, self.rect.width),
            CameraBounds._clamp_axis(position.y, viewport.y, self.rect.top, self.rect.height),
        )

    @staticmethod
    def _clamp_axis(pos: float, view: float, start: float, length: float) -> float:
        if length <= view:
            # La zona es más chica que la vista: se centra
            return start + (length - view) / 2
        return max(start, min(pos, start + length - view))


class CameraPan:
    '''Paneo suave de la cámara hacia un destino que puede moverse (al cambiar los límites, p. ej. al
    encerrarse en una arena). Arranca en ``start`` y llega al destino en ``duration`` s, con una curva
    suave (smoothstep) en vez del seguimiento normal, que con saltos grandes resulta brusco.'''

    start: Vector2
    duration: float
    elapsed: float

    def __init__(self, start: Vector2, duration: float) -> None:
        self.start = Vector2(start)
        self.duration = max(duration, 1e-6)
        self.elapsed = 0.0

    @property
    def active(self) -> bool:
        return self.elapsed < self.duration

    def step(self, dt: float, destination: Vector2) -> Vector2:
        '''Avanza ``dt`` y devuelve la posición de la cámara camino a ``destination``.'''
        self.elapsed = min(self.elapsed + dt, self.duration)
        k = self.elapsed / self.duration
        k = k * k * (3 - 2 * k)
        return self.start + (Vector2(destination) - self.start) * k


class ScreenShake:
    '''Temblor de pantalla basado en "trauma": se acumula con los golpes y decae con el tiempo.'''

    trauma: float
    max_offset: Vector2
    decay: float
    offset: Vector2

    def __init__(self, max_offset: Vector2 | None = None, decay: float = 1.5, seed: int | None = None) -> None:
        self.trauma = 0.0
        self.max_offset = Vector2(max_offset) if max_offset is not None else Vector2(8, 6)
        self.decay = decay         # trauma que se pierde por segundo
        self.offset = Vector2(0, 0)
        self._rng = random.Random(seed)

    def add(self, amount: float) -> None:
        self.trauma = min(1.0, self.trauma + amount)

    def update(self, dt: float) -> None:
        self.trauma = max(0.0, self.trauma - self.decay * dt)
        intensity = self.trauma ** 2   # golpes chicos casi no se notan, los grandes sí
        self.offset = Vector2(
            self.max_offset.x * intensity * self._rng.uniform(-1, 1),
            self.max_offset.y * intensity * self._rng.uniform(-1, 1),
        )


class CameraZoom:
    '''Zoom de la cámara: un valor base que viaja hacia un objetivo y un golpe que se disipa.

    ``zoom_to`` cambia el objetivo: ``value`` lo alcanza con un tween exponencial que cubre casi todo el trayecto
    en ``tween`` s (sirve igual si el objetivo cambia a cada paso, como al encuadrar a un jefe que se mueve).
    ``add_punch`` suma un golpe relativo (``+0.1`` acerca un 10 %, negativo aleja) que decae exponencialmente.
    ``ceiling`` es un tope duro del zoom final: lo usa ``FramePair`` para que nada salga de la vista mientras el
    tween todavía no llegó.
    '''

    PUNCH_LIMIT = 0.3
    SETTLE = 3.0                # el tween exponencial cubre ``1 - e^-SETTLE`` (95 %) del trayecto en ``tween`` s
    EPSILON = 1e-4

    base: float
    target: float
    value: float
    punch: float
    tween: float
    punch_decay: float
    ceiling: float | None

    def __init__(
            self,
            base: float = Config.CAMERA_ZOOM_EXPLORE,
            tween: float = Config.CAMERA_ZOOM_TWEEN,
            punch_decay: float = Config.CAMERA_ZOOM_PUNCH_DECAY,
        ) -> None:
        self.base = base
        self.target = base
        self.value = base
        self.punch = 0.0
        self.tween = max(tween, 1e-6)
        self.punch_decay = punch_decay
        self.ceiling = None

    def zoom_to(self, target: float, tween: float | None = None) -> None:
        self.target = target
        if tween is not None:
            self.tween = max(tween, 1e-6)

    def jump_to(self, target: float) -> None:
        '''Salta al zoom ``target`` sin tween.'''
        self.target = target
        self.value = target

    def reset(self, tween: float | None = None) -> None:
        '''Vuelve a apuntar al zoom base.'''
        self.zoom_to(self.base, tween)

    def add_punch(self, amount: float) -> None:
        self.punch = max(-self.PUNCH_LIMIT, min(self.PUNCH_LIMIT, self.punch + amount))

    def update(self, dt: float) -> None:
        self.value += (self.target - self.value) * (1 - math.exp(-self.SETTLE / self.tween * dt))
        if abs(self.target - self.value) < self.EPSILON:
            self.value = self.target
        self.punch *= math.exp(-self.punch_decay * dt)
        if abs(self.punch) < self.EPSILON:
            self.punch = 0.0

    @property
    def current(self) -> float:
        zoom = self.value * (1.0 + self.punch)
        return zoom if self.ceiling is None else min(zoom, self.ceiling)


class FramePair:
    '''Encuadra dos rectángulos (el jugador y el jefe) en una arena.

    ``rects`` devuelve los rectángulos a encuadrar en este momento (los que ya no existen, se omiten). El
    zoom deseado deja ``margin`` px de aire alrededor de los dos y se mantiene entre ``zoom_min`` y
    ``zoom_max``. El tope duro (``ceiling``) manda sobre ese rango: es el zoom con el que los dos caben con
    ``HARD_PADDING`` px de holgura, así que si están tan lejos que el rango no alcanza, el zoom baja de
    ``zoom_min`` antes que dejar a uno fuera, hasta ``ZOOM_FLOOR`` (lo más que alejan los backends: el lienzo
    del backend pygame, ``ViewCanvas.OVERSCAN``, mide 1 / ``ZOOM_FLOOR`` veces la pantalla; con ese suelo cabe
    cualquier arena). ``contain`` corrige la posición de la cámara por si el suavizado todavía la tiene atrasada.
    '''

    HARD_PADDING = 32.0
    ZOOM_FLOOR = 0.8

    rects: Callable[[], Sequence[Rect]]
    margin: float
    zoom_min: float
    zoom_max: float

    def __init__(
            self,
            rects: Callable[[], Sequence[Rect]],
            margin: float = Config.CAMERA_ZOOM_FRAME_MARGIN,
            zoom_min: float = Config.CAMERA_ZOOM_ARENA_MIN,
            zoom_max: float = Config.CAMERA_ZOOM_ARENA_MAX,
        ) -> None:
        self.rects = rects
        self.margin = margin
        self.zoom_min = zoom_min
        self.zoom_max = zoom_max

    def union(self) -> Rect | None:
        rects = self.rects()
        return Rect(rects[0]).unionall(list(rects[1:])) if rects else None

    def center(self) -> Vector2 | None:
        union = self.union()
        return Vector2(union.center) if union is not None else None

    def desired_zoom(self, viewport: Vector2) -> float | None:
        union = self.union()
        if union is None:
            return None
        fit = FramePair._fit(union, viewport, self.margin)
        return max(self.zoom_min, min(self.zoom_max, fit))

    def ceiling(self, viewport: Vector2) -> float | None:
        union = self.union()
        if union is None:
            return None
        return max(self.ZOOM_FLOOR, FramePair._fit(union, viewport, self.HARD_PADDING))

    def contain(self, position: Vector2, view: Vector2) -> Vector2:
        '''``position`` corrida lo mínimo para que los dos rectángulos (con ``HARD_PADDING``) queden en la vista.'''
        union = self.union()
        if union is None:
            return Vector2(position)
        pad = self.HARD_PADDING
        return Vector2(
            FramePair._shift(position.x, view.x, union.left - pad, union.right + pad),
            FramePair._shift(position.y, view.y, union.top - pad, union.bottom + pad),
        )

    @staticmethod
    def _fit(union: Rect, viewport: Vector2, margin: float) -> float:
        return min(viewport.x / (union.width + 2 * margin), viewport.y / (union.height + 2 * margin))

    @staticmethod
    def _shift(pos: float, view: float, low: float, high: float) -> float:
        if high - low >= view:
            return (low + high - view) / 2
        return max(high - view, min(pos, low))


class Quake:
    '''Temblor vertical sostenido (una lluvia de gemas, un aplastamiento): oscila con una frecuencia fija y se
    apaga con un último tramo suave. ``start`` pide segundos: manda el pedido más largo, no se suman.'''

    FADE_OUT = 0.2          # s finales en que la amplitud baja a cero

    amplitude: float
    frequency: float
    remaining: float
    phase: float
    offset: Vector2

    def __init__(
            self,
            amplitude: float = Config.CAMERA_QUAKE_AMPLITUDE,
            frequency: float = Config.CAMERA_QUAKE_FREQUENCY,
        ) -> None:
        self.amplitude = amplitude
        self.frequency = frequency
        self.remaining = 0.0
        self.phase = 0.0
        self.offset = Vector2(0, 0)

    @property
    def active(self) -> bool:
        return self.remaining > 0.0

    def start(self, duration: float) -> None:
        self.remaining = max(self.remaining, duration)

    def update(self, dt: float) -> None:
        if not self.active:
            self.offset = Vector2(0, 0)
            return
        self.remaining = max(0.0, self.remaining - dt)
        self.phase += 2 * math.pi * self.frequency * dt
        envelope = min(1.0, self.remaining / self.FADE_OUT)
        self.offset = Vector2(0, self.amplitude * envelope * math.sin(self.phase))
