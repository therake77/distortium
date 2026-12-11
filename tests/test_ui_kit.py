'''Las piezas de la interfaz: el marco que se estira (``NineSlice``), el arte (``UiSkin``), las ayudas de teclas
(``KeyHint``) y la fuente de respaldo para los proverbios (``TextCache``).'''
import pygame
from pygame import Surface, Vector2

from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.ui.key_hint import KeyCap, KeyHint, MouseCap
from distortium.ui.nine_slice import NineSlice
from distortium.ui.ui_skin import Icon, MouseButton, UiSkin


def _frame() -> Surface:
    '''Un marco de 12x12: esquinas rojas de 4x4, lados verdes y centro azul.'''
    image = Surface((12, 12), pygame.SRCALPHA)
    image.fill((0, 0, 255, 255))
    for x in range(12):
        for y in range(12):
            corner = (x < 4 or x >= 8) and (y < 4 or y >= 8)
            side = (x < 4 or x >= 8 or y < 4 or y >= 8) and not corner
            if corner:
                image.set_at((x, y), (255, 0, 0, 255))
            elif side:
                image.set_at((x, y), (0, 255, 0, 255))
    return image


def test_nine_slice_keeps_corners_and_caches(display):
    nine = NineSlice(_frame(), 4)
    built = nine.surface(100, 40)
    assert built.get_size() == (100, 40)
    assert built.get_at((1, 1))[:3] == (255, 0, 0)          # esquina tal cual
    assert built.get_at((98, 38))[:3] == (255, 0, 0)
    assert built.get_at((50, 1))[:3] == (0, 255, 0)         # lado estirado
    assert built.get_at((50, 20))[:3] == (0, 0, 255)        # centro estirado
    assert nine.surface(100, 40) is built                   # el mismo tamaño no arma otra imagen
    assert nine.surface(6, 6).get_size() == (6, 6)          # más chico que los bordes: escalado entero


def test_skin_loads_everything_once(assets):
    skin = UiSkin.shared(assets)
    assert UiSkin.shared(assets) is skin
    assert set(skin.icons) == set(Icon) and set(skin.mice) == set(MouseButton)
    assert skin.scaled(skin.separator, 200).get_width() == 200
    assert skin.scaled(skin.separator, 200) is skin.scaled(skin.separator, 200)


def test_key_hints_read_the_config_keys(assets):
    jump = KeyHint.of("saltar", Config.KEYS_JUMP)
    assert jump.caps == (KeyCap("Espacio"), KeyCap("Z")) and jump.joiner == "/"
    confirm = KeyHint.of("aceptar", Config.KEYS_CONFIRM, Config.MOUSE_CONFIRM)
    assert confirm.caps.count(KeyCap("Enter")) == 1                     # Enter y el del numérico, una vez
    assert confirm.caps[-1] == MouseCap(MouseButton.LEFT)
    combo = KeyHint.combo("estocada hacia arriba", pygame.K_UP, pygame.K_x)
    assert combo.caps == (KeyCap("↑"), KeyCap("X")) and combo.joiner == "+"
    text, skin = TextCache.from_config(), UiSkin.shared(assets)
    plain = KeyHint.text("solo texto")
    assert plain.width(skin, text, 18) == round(text.measure("solo texto", 18).x)
    assert jump.width(skin, text, 18) > text.measure("saltar", 18).x


def test_proverbs_use_the_fallback_font(display):
    text = TextCache.from_config()
    assert text.fallback is not None
    assert text.renders("三人成虎", 20) and not text._covers("三人成虎")
    assert text.image("三人成虎", 20) is text.fallback.image("三人成虎", 20)     # la misma, sin copiar
    assert not TextCache(Config.ASSETS_DIR / Config.UI_FONT).renders("三人成虎", 20)


def test_key_hint_draws_caps_then_label(assets):
    class Recorder:
        size = Vector2(1280, 720)

        def __init__(self) -> None:
            self.images = []

        def draw(self, image, position, **kwargs) -> None:
            self.images.append((image, Vector2(position)))

        def fill_rect(self, rect, color) -> None:
            pass

    recorder, skin, text = Recorder(), UiSkin.shared(assets), TextCache.from_config()
    hint = KeyHint.of("rebatir", Config.KEYS_PARRY, Config.MOUSE_PARRY)
    hint.draw(recorder, skin, text, 18, Vector2(100, 50))
    body, accent = skin.mice[MouseButton.RIGHT]
    drawn = [image for image, _ in recorder.images]
    assert body in drawn and accent in drawn
    label = text.image("rebatir", 18)
    assert recorder.images[-1][0] is label and recorder.images[-1][1].x > 100
