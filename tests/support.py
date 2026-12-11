'''Ayudas para probar al jugador sin nivel: un mundo falso y pasos de simulación integrados a mano.'''
from __future__ import annotations

import pygame
from pygame import Vector2

from distortium.entities.base import Entity
from distortium.entities.player import Player
from distortium.entities.player_controller import PlayerController
from distortium.input.input_state import InputState
from distortium.levels.professor_appearance import ProfessorAppearance
from distortium.physics.body import Body
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config

DT = Config.FIXED_DT


class FakeVfx:
    '''Imágenes vacías para cualquier efecto (las pruebas miran la lógica, no el dibujo).'''

    def blob(self, radius, squash=1.0):
        return pygame.Surface((max(1, radius * 2), max(1, radius * 2)))

    def __getattr__(self, name):
        return lambda *a, **k: [pygame.Surface((4, 4)) for _ in range(8)]


class FakeBursts:
    '''Anota las ráfagas de partículas pedidas: (spec, punto, tinte).'''

    def __init__(self) -> None:
        self.bursts = []

    def burst(self, spec, point, tint=None) -> None:
        self.bursts.append((spec, Vector2(point), tint))


class FakeWorld:
    '''Lo que el jugador le pide al mundo, sin suelo ni dibujo.'''

    def __init__(self) -> None:
        self.entities = []
        self.added = []
        self.vfx = FakeVfx()
        self.particles = FakeBursts()
        self.frozen = self.slowed = self.trauma = 0.0
        self.zoom = self.quaking = 0.0
        self.impacts = []

    def add(self, entity) -> None:
        self.added.append(entity)

    def shake(self, amount) -> None:
        self.trauma += amount

    def freeze(self, duration) -> None:
        self.frozen = max(self.frozen, duration)

    def slow(self, duration, factor) -> None:
        self.slowed = duration

    def zoom_punch(self, amount) -> None:
        self.zoom += amount

    def quake(self, duration) -> None:
        self.quaking = max(self.quaking, duration)

    def impact(self, preset, point, facing=1) -> None:
        self.impacts.append((preset, Vector2(point), facing))


def quiet_input() -> InputState:
    return InputState(source=lambda: [False] * 512)


def make_controller():
    '''Un controlador sobre una entidad simple, apoyada en el suelo.'''
    inp = quiet_input()
    ctrl = PlayerController(inp)
    body = Body(size=Vector2(24, 54))
    body.contacts.down = True
    entity = Entity(Vector2(500, 300), body=body, brain=ctrl, facing=1)
    return inp, ctrl, body, entity, FakeWorld()


def make_player(assets : AssetManager, sounds=None, facing : int = 1):
    '''Un ``Player`` real (con su aspecto), apoyado en el suelo, con efectos de sonido ``sounds``.'''
    inp = quiet_input()
    player = Player(Vector2(500, 300), ProfessorAppearance.load(assets), inp, sounds=sounds)
    player.facing = facing
    player.body.contacts.down = True
    return inp, player


def step(inp : InputState, entity : Entity, world, held=(), pressed=()) -> None:
    '''Un paso del cerebro de ``entity`` con esas teclas; en el suelo solo se mueve en x.'''
    inp.held = set(held) | set(pressed)
    inp.pressed = set(pressed)
    entity.brain.update(DT, entity, world)
    entity.position.x += entity.body.velocity.x * DT
