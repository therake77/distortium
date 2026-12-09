from __future__ import annotations

from dataclasses import dataclass

from distortium.animation.pose import Pose


@dataclass(frozen=True)
class Keyframe:
    '''Una pose en un instante del clip (segundos desde su inicio).'''

    time : float
    pose : Pose


class AnimationClip:
    '''Animación por keyframes: poses en el tiempo, interpoladas con una curva suave.

    Interpolación: spline cúbica de Hermite con tangentes de Catmull-Rom, canal por canal (el ángulo
    de cada hueso y las dos coordenadas del offset). Pasa exactamente por cada keyframe y no frena en
    ellos, así un ciclo de carrera fluye en vez de ir "de pose en pose". Los tiempos de los keyframes
    pueden estar espaciados como se quiera. ``grounded`` se interpola con una curva suave sin
    tangentes, para que nunca se salga de 0..1.

    - ``loop`` True: el clip se repite cada ``duration`` y después del último keyframe vuelve al primero
      (no hace falta repetir la pose inicial al final).
    - ``loop`` False: se reproduce una vez y se queda en la última pose. En los extremos la curva llega
      con velocidad cero (entra y sale suave).

    ``blend_in``: segundos de fundido desde la pose anterior cuando este clip empieza (ver ``Animator``).
    '''

    name : str
    duration : float
    loop : bool
    blend_in : float
    keyframes : list[Keyframe]
    _channels : list[str]           # nombres de huesos con ángulo en algún keyframe

    def __init__(
            self,
            name : str,
            keyframes : list[Keyframe],
            duration : float,
            loop : bool = True,
            blend_in : float = 0.1
        ) -> None:
        if not keyframes:
            raise ValueError(f"[AnimationClip {name}]: no tiene keyframes")
        if duration <= 0:
            raise ValueError(f"[AnimationClip {name}]: la duración debe ser positiva")
        times = [key.time for key in keyframes]
        if times != sorted(times) or len(set(times)) != len(times):
            raise ValueError(f"[AnimationClip {name}]: los keyframes deben estar en orden y sin tiempos repetidos")
        if times[0] < 0 or times[-1] > duration or (loop and times[-1] >= duration):
            raise ValueError(f"[AnimationClip {name}]: hay keyframes fuera de 0..duration")
        self.name = name
        self.keyframes = list(keyframes)
        self.duration = duration
        self.loop = loop
        self.blend_in = blend_in
        self._channels = sorted({bone for key in keyframes for bone in key.pose.angles})

    def sample(self, time : float) -> Pose:
        '''La pose en ``time`` segundos desde que empezó el clip.'''
        keys = self.keyframes
        if self.loop:
            time %= self.duration
        elif time <= keys[0].time:
            return keys[0].pose
        elif time >= keys[-1].time:
            return keys[-1].pose
        if len(keys) == 1:
            return keys[0].pose

        # Tramo i -> i + 1 que contiene ``time`` (en bucle, i = -1 es el último keyframe de la vuelta anterior)
        i = max((index for index, key in enumerate(keys) if key.time <= time), default=-1)
        t1, t2 = self._time_of(i), self._time_of(i + 1)
        h = t2 - t1
        u = (time - t1) / h
        p0, p1, p2, p3 = self._key(i - 1), self._key(i), self._key(i + 1), self._key(i + 2)
        assert p1 is not None and p2 is not None
        # Tangentes de Catmull-Rom con tiempos no uniformes; sin vecino (extremo sin bucle) valen 0
        span1 = self._time_of(i + 1) - self._time_of(i - 1)
        span2 = self._time_of(i + 2) - self._time_of(i)

        def channel(v0 : float | None, v1 : float, v2 : float, v3 : float | None) -> float:
            m1 = (v2 - v0) / span1 * h if v0 is not None else 0.0
            m2 = (v3 - v1) / span2 * h if v3 is not None else 0.0
            return AnimationClip._hermite(v1, v2, m1, m2, u)

        def angle(pose : Pose | None, bone : str) -> float | None:
            return pose.angle(bone) if pose is not None else None

        def offset(pose : Pose | None, axis : int) -> float | None:
            return pose.offset[axis] if pose is not None else None

        return Pose(
            {bone: channel(angle(p0, bone), p1.angle(bone), p2.angle(bone), angle(p3, bone)) for bone in self._channels},
            (
                channel(offset(p0, 0), p1.offset[0], p2.offset[0], offset(p3, 0)),
                channel(offset(p0, 1), p1.offset[1], p2.offset[1], offset(p3, 1)),
            ),
            # Sin tangentes: ``grounded`` va de 0 a 1 sin pasarse (una curva cúbica podría salirse del rango)
            p1.grounded + (p2.grounded - p1.grounded) * AnimationClip._smoothstep(u),
        )

    # ------------------------------------------------------------------ ayudas

    def _time_of(self, index : int) -> float:
        '''Tiempo del keyframe ``index``. En bucle los índices fuera de rango dan la vuelta y el tiempo
        se corre una duración por cada vuelta; sin bucle se recortan a los extremos.'''
        count = len(self.keyframes)
        if not self.loop:
            return self.keyframes[max(0, min(index, count - 1))].time
        laps, wrapped = divmod(index, count)
        return self.keyframes[wrapped].time + laps * self.duration

    def _key(self, index : int) -> Pose | None:
        '''Pose del keyframe ``index``; fuera de rango da la vuelta (en bucle) o ``None`` (sin bucle).'''
        count = len(self.keyframes)
        if self.loop:
            return self.keyframes[index % count].pose
        return self.keyframes[index].pose if 0 <= index < count else None

    @staticmethod
    def _smoothstep(u : float) -> float:
        return u * u * (3 - 2 * u)

    @staticmethod
    def _hermite(p1 : float, p2 : float, m1 : float, m2 : float, u : float) -> float:
        '''Spline cúbica de Hermite entre ``p1`` y ``p2`` con tangentes ``m1``, ``m2`` (ya escaladas al tramo).'''
        u2 = u * u
        u3 = u2 * u
        return (
            (2 * u3 - 3 * u2 + 1) * p1
            + (u3 - 2 * u2 + u) * m1
            + (-2 * u3 + 3 * u2) * p2
            + (u3 - u2) * m2
        )
