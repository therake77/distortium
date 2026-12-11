from __future__ import annotations

from typing import override

from pygame import Rect, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.render.text import TextCache
from distortium.shared.config import Config
from distortium.ui.key_hint import KeyCap, KeyLabels
from distortium.ui.readouts import PlayerReadout
from distortium.ui.ui_skin import Icon, UiSkin
from distortium.ui.widgets.hud_widget import Gauge, HudPulse, HudWidget


BONE : Color = (232, 226, 214)
GOLD : Color = (242, 206, 116)
DIM : Color = (130, 124, 136)


class HudBackdrop(HudWidget):
    '''La sombra suave detrás de lo del profesor (``hud_fondo.png``), desde la esquina de arriba a la
    izquierda: los iconos se leen sobre el techo negro y sobre la niebla clara.'''

    skin : UiSkin

    def __init__(self, skin : UiSkin) -> None:
        self.skin = skin

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.draw(self.skin.hud_backdrop, Vector2(0, 0))


class HealthRow(HudWidget):
    '''La vida: un diapasón por punto (``Icon.LIFE``); los perdidos, partidos (``Icon.LIFE_LOST``) y tenues.
    Con ``Config.LOW_HEALTH_THRESHOLD`` o menos, los que quedan laten en rojo.'''

    GAP : int = 6
    LOW : Color = (214, 52, 52)
    LOST_ALPHA : int = 120

    player : PlayerReadout
    skin : UiSkin
    pulse : HudPulse
    origin : Vector2

    def __init__(self, player : PlayerReadout, skin : UiSkin, pulse : HudPulse, origin : Vector2) -> None:
        self.player = player
        self.skin = skin
        self.pulse = pulse
        self.origin = Vector2(origin)

    @property
    def height(self) -> int:
        return self.skin.icons[Icon.LIFE].get_height()

    @property
    def width(self) -> int:
        '''Ancho de la fila con la vida máxima (sin el espacio después del último).'''
        icon = self.skin.icons[Icon.LIFE].get_width()
        count = round(self.player.health.maximum)
        return count * icon + max(0, count - 1) * self.GAP

    @override
    def draw(self, renderer : Renderer) -> None:
        health = self.player.health
        low = health.alive and health.current <= Config.LOW_HEALTH_THRESHOLD
        full, lost = self.skin.icons[Icon.LIFE], self.skin.icons[Icon.LIFE_LOST]
        step = full.get_width() + self.GAP
        for index in range(round(health.maximum)):
            position = Vector2(self.origin.x + index * step, self.origin.y)
            if index >= health.current:
                renderer.draw(lost, position, tint=DIM, alpha=self.LOST_ALPHA)
            elif low:
                renderer.draw(full, position, tint=self.LOW, alpha=self.pulse.alpha(140, 255))
            else:
                renderer.draw(full, position, tint=BONE)


class ResonanceStaff(HudWidget):
    '''La resonancia: un pentagrama corto con las cuatro notas del acorde (La, Si, Do#, Mi) subiendo. Cada
    golpe encadenado enciende la siguiente; con el diapasón afinado, todas en dorado.'''

    # Altura de cada nota sobre el pentagrama (px desde la línea de arriba; las líneas van cada 6 px):
    # La en el segundo espacio, Si en la tercera línea, Do# en el tercer espacio y Mi en el cuarto.
    NOTE_Y : tuple[float, ...] = (15.5, 12.5, 9.5, 3.5)
    NOTE_X : tuple[int, ...] = (22, 50, 78, 106)
    NOTE_HEAD : tuple[float, float] = (0.42, 0.78)     # centro de la cabeza en ``nota.png`` (la plica sube a la derecha)
    STAFF_ALPHA : int = 190
    OFF_ALPHA : int = 150

    player : PlayerReadout
    skin : UiSkin
    origin : Vector2

    def __init__(self, player : PlayerReadout, skin : UiSkin, origin : Vector2) -> None:
        self.player = player
        self.skin = skin
        self.origin = Vector2(origin)

    @property
    def height(self) -> int:
        return self.skin.staff.get_height()

    @override
    def draw(self, renderer : Renderer) -> None:
        renderer.draw(self.skin.staff, self.origin, tint=DIM, alpha=self.STAFF_ALPHA)
        tuned = self.player.tuned
        count = len(self.NOTE_X)
        lit = count if tuned else min(self.player.chain, count)
        note = self.skin.icons[Icon.NOTE]
        head = Vector2(note.get_width() * self.NOTE_HEAD[0], note.get_height() * self.NOTE_HEAD[1])
        for index, (x, y) in enumerate(zip(self.NOTE_X, self.NOTE_Y)):
            position = self.origin + Vector2(x, y) - head
            if index < lit:
                renderer.draw(note, position, tint=GOLD if tuned else BONE)
            else:
                renderer.draw(note, position, tint=DIM, alpha=self.OFF_ALPHA)


class HarmonyGauge(HudWidget):
    '''La Armonía: el icono del acorde y su barra. Llena, todo late en dorado y aparece la tecla del acorde
    perfecto (la primera de ``Config.KEYS_CHORD``).'''

    BAR : tuple[int, int] = (132, 6)
    ICON_GAP : int = 8
    KEY_GAP : int = 10
    KEY_TEXT : int = 14

    player : PlayerReadout
    skin : UiSkin
    text : TextCache
    pulse : HudPulse
    origin : Vector2
    key : KeyCap

    def __init__(self, player : PlayerReadout, skin : UiSkin, text : TextCache, pulse : HudPulse, origin : Vector2) -> None:
        self.player = player
        self.skin = skin
        self.text = text
        self.pulse = pulse
        self.origin = Vector2(origin)
        self.key = KeyCap(KeyLabels.of(Config.KEYS_CHORD[0]))

    @property
    def height(self) -> int:
        return self.skin.icons[Icon.CHORD].get_height()

    @property
    def bar_rect(self) -> Rect:
        icon = self.skin.icons[Icon.CHORD]
        width, height = self.BAR
        return Rect(round(self.origin.x + icon.get_width() + self.ICON_GAP),
                    round(self.origin.y + (icon.get_height() - height) / 2), width, height)

    @override
    def draw(self, renderer : Renderer) -> None:
        harmony = self.player.harmony
        full = harmony >= 1.0
        icon = self.skin.icons[Icon.CHORD]
        bar = self.bar_rect
        if full:
            alpha = self.pulse.alpha(150, 255)
            renderer.draw(icon, self.origin, tint=GOLD, alpha=alpha)
            renderer.fill_rect(bar.inflate(6, 6), (*GOLD, self.pulse.alpha(30, 90)))
        else:
            renderer.draw(icon, self.origin, tint=BONE if harmony > 0 else DIM)
        Gauge.draw(renderer, bar, harmony, GOLD if full else BONE)
        if full:
            self.key.draw(renderer, self.skin, self.text, self.KEY_TEXT, Vector2(bar.right + self.KEY_GAP, bar.centery), 255)


class DashIndicator(HudWidget):
    '''El dash: su icono claro si está listo, tenue mientras se recarga.'''

    READY_ALPHA : int = 255
    COOLDOWN_ALPHA : int = 90

    player : PlayerReadout
    skin : UiSkin
    origin : Vector2

    def __init__(self, player : PlayerReadout, skin : UiSkin, origin : Vector2) -> None:
        self.player = player
        self.skin = skin
        self.origin = Vector2(origin)

    @override
    def draw(self, renderer : Renderer) -> None:
        ready = self.player.dash_ready
        renderer.draw(self.skin.icons[Icon.DASH], self.origin, tint=BONE if ready else DIM,
                      alpha=self.READY_ALPHA if ready else self.COOLDOWN_ALPHA)


class WaveGauge(HudWidget):
    '''La carga de la onda: solo se ve mientras se carga; llena, en dorado.'''

    BAR : tuple[int, int] = (132, 4)
    ICON_GAP : int = 8

    player : PlayerReadout
    skin : UiSkin
    origin : Vector2

    def __init__(self, player : PlayerReadout, skin : UiSkin, origin : Vector2) -> None:
        self.player = player
        self.skin = skin
        self.origin = Vector2(origin)

    @override
    def draw(self, renderer : Renderer) -> None:
        charge = self.player.wave_charge
        if charge <= 0:
            return
        icon = self.skin.icons[Icon.WAVE]
        color = GOLD if charge >= 1.0 else BONE
        renderer.draw(icon, self.origin, tint=color)
        width, height = self.BAR
        bar = Rect(round(self.origin.x + icon.get_width() + self.ICON_GAP),
                   round(self.origin.y + (icon.get_height() - height) / 2), width, height)
        Gauge.draw(renderer, bar, charge, color)


class HurtVignette(HudWidget):
    '''Al recibir daño, los bordes de la pantalla se tiñen de rojo y se apagan (``hurt_flash``): un
    degradado (``vineta_dano.png``) estirado a la pantalla, sin bordes duros.'''

    COLOR : tuple[int, int, int] = (190, 20, 20)
    MAX_ALPHA : int = 170

    player : PlayerReadout
    skin : UiSkin

    def __init__(self, player : PlayerReadout, skin : UiSkin) -> None:
        self.player = player
        self.skin = skin

    @override
    def draw(self, renderer : Renderer) -> None:
        alpha = round(self.MAX_ALPHA * max(0.0, min(1.0, self.player.hurt_flash)) / 15) * 15
        if alpha <= 0:
            return
        image = self.skin.hurt_vignette
        size = Vector2(image.get_size())
        scale = max(renderer.size.x / size.x, renderer.size.y / size.y)
        # draw escala alrededor del centro: la imagen sin escalar se centra en la pantalla
        renderer.draw(image, renderer.size / 2 - size / 2, scale=scale, tint=(*self.COLOR, alpha))
