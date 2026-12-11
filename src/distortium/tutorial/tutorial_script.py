from __future__ import annotations

from distortium.shared.config import Config
from distortium.tutorial.tutorial_sign import SignLine, TutorialSign
from distortium.ui.key_hint import KeyHint


class TutorialScript:
    '''Qué enseña cada cartel y dónde está (los datos del tutorial; ``TutorialLayer`` los dibuja).

    Las teclas salen de ``Config`` (``KEYS_*`` y ``MOUSE_*``): si cambian, los carteles cambian solos.
    '''

    SIGN_BOTTOM : float = 300       # px del mundo: el borde de abajo de los carteles, sobre la cabeza del profesor

    GOLD = Config.UI_HIGHLIGHT
    RED = Config.UI_ACCENT
    DIM = Config.UI_TEXT_DIM

    @classmethod
    def floor_one(cls) -> tuple[TutorialSign, ...]:
        '''El pasillo del piso 1, antes de la arena del tigre: un cartel por mecánica, en el orden en que
        conviene aprenderlas (de 430 a 2300 px; el pasillo termina en 2560).'''
        sign = cls._sign
        hint = KeyHint.of
        text = KeyHint.text
        return (
            sign(430, "Caminar", [
                (hint("moverse", (Config.KEYS_LEFT[0], Config.KEYS_RIGHT[0], Config.KEYS_LEFT[1], Config.KEYS_RIGHT[1])), None),
                (hint("saltar; suelta antes para un salto corto", Config.KEYS_JUMP), None),
                (hint("pausa", Config.KEYS_BACK), cls.DIM),
            ]),
            sign(820, "El arma", [
                (hint("atacar", Config.KEYS_ATTACK, Config.MOUSE_ATTACK), None),
                (KeyHint.combo("estocada hacia arriba", Config.KEYS_UP[0], Config.KEYS_ATTACK[0]), None),
                (text("Cada golpe encadenado enciende una nota. Con las cuatro, el arma queda afinada."), cls.DIM),
            ]),
            sign(1200, "La onda", [
                (hint("mantén para cargar la onda; apunta con las flechas o el mouse", Config.KEYS_ATTACK, Config.MOUSE_ATTACK), None),
                (KeyHint.combo("en el aire: estocada hacia abajo; si toca algo, rebotas", Config.KEYS_DOWN[0], Config.KEYS_ATTACK[0]), None),
            ]),
            sign(1580, "Dash", [
                (hint("un paso rápido hacia donde apuntas", Config.KEYS_DASH), None),
                (text("Te saca del alcance de un golpe, pero no lo atraviesa."), cls.DIM),
            ]),
            sign(1960, "Rebatir", [
                (hint("rebatir: cruza el arma justo antes del golpe", Config.KEYS_PARRY, Config.MOUSE_PARRY), None),
                (text("Destello dorado: se puede rebatir."), cls.GOLD),
                (text("Destello rojo: no se puede; apártate con el dash."), cls.RED),
                (text("Rebatir te devuelve vida."), cls.DIM),
            ]),
            sign(2300, "Armonía", [
                (text("Golpear, rebatir y recibir golpes llenan la Armonía."), None),
                (hint("con la Armonía llena: acorde perfecto", Config.KEYS_CHORD, Config.MOUSE_CHORD), cls.GOLD),
            ]),
        )

    @classmethod
    def floor_one_gate(cls) -> tuple[TutorialSign, ...]:
        text = KeyHint.text
        return (
            cls._sign(2200, "Antes de entrar", [
                (text("Destello DORADO → Parry (C / Clic der., cura +1)"), cls.GOLD),
                (text("Destello ROJO → Esquiva con Dash (Shift) o Salta (Espacio)"), cls.RED),
                (text("Armonía llena → Acorde Perfecto (E) · Boomerang (F)"), None),
            ]),
        )

    @classmethod
    def _sign(cls, x : float, title : str, lines : list[tuple[KeyHint, tuple[int, int, int] | None]]) -> TutorialSign:
        return TutorialSign(x, cls.SIGN_BOTTOM, title,
                            tuple(SignLine(hint, color if color is not None else Config.UI_TEXT) for hint, color in lines))
