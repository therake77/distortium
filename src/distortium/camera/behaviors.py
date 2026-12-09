import math
import random

from pygame import Rect, Vector2


class DeadZone:
    '''Rectángulo centrado en la vista dentro del cual el foco puede moverse sin que la cámara reaccione.'''

    size: Vector2

    def __init__(self, size: Vector2 | None = None) -> None:
        # Tamaño (0, 0) = sin zona muerta: la cámara sigue cada movimiento
        self.size = Vector2(size) if size is not None else Vector2(0, 0)

    def apply(self, current: Vector2, focus: Vector2, viewport: Vector2) -> Vector2:
        '''Devuelve la posición deseada: solo se mueve lo que el foco sobresale de la zona.'''
        center = current + viewport / 2
        half = self.size / 2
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
