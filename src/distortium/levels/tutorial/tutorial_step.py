from __future__ import annotations

from dataclasses import dataclass

from distortium.input.action import Action
from distortium.levels.tutorial.tutorial_signal import TutorialSignal
from distortium.shared.config import Config


@dataclass(frozen=True)
class TutorialStep:
    '''Un paso del tutorial: qué decir (``text``), qué teclas mostrar (``actions``, que se leen de
    ``KeyBindings``) y con qué señal se completa (``signal``).

    ``provoke``: el atril lanza sus pulsos mientras el paso está activo. ``timeout``: si no es ``None``, el
    paso se da por completado solo pasado ese tiempo (un aviso que se descarta).
    '''

    text : str
    actions : tuple[Action, ...]
    signal : TutorialSignal
    provoke : bool = False
    timeout : float | None = None
    detail : str = ""


class TutorialSteps:
    '''La cadena de pasos del tutorial, en orden.'''

    @staticmethod
    def default() -> tuple[TutorialStep, ...]:
        return (
            TutorialStep("Muévete", (Action.LEFT, Action.RIGHT), TutorialSignal.MOVED,
                         detail="Recorre el pasillo y toma distancia"),
            TutorialStep("Salta", (Action.JUMP,), TutorialSignal.JUMPED,
                         detail="Supera ataques bajos y trepa pilares"),
            TutorialStep("Golpea el atril", (Action.ATTACK,), TutorialSignal.STRUCK,
                         detail="Encadena 4 golpes para afinar tu arma (x2 daño)"),
            TutorialStep("Lanza el arma: vuelve a tu mano", (Action.THROW,), TutorialSignal.THROWN,
                         detail="Daña a distancia y regresa como boomerang"),
            TutorialStep("Rebate el pulso cuando brille dorado", (Action.PARRY,), TutorialSignal.PARRIED, provoke=True,
                         detail="Destello dorado: parry cura +1 y aturde"),
            TutorialStep("Esquiva con un dash", (Action.DASH,), TutorialSignal.DASHED,
                         detail="Destello rojo: sal del alcance con dash"),
            TutorialStep("Mantén atacar y suelta: la onda sonora", (Action.ATTACK,), TutorialSignal.WAVED,
                         detail="Golpea a distancia y rompe proyectiles"),
            TutorialStep("Acorde perfecto cuando la Armonía esté llena", (Action.CHORD,), TutorialSignal.CHORDED,
                         timeout=Config.TUTORIAL_NOTICE_TIME,
                         detail="Limpia el área, aturde y te protege un instante"),
        )
