import math
import random

import pygame
from pygame import Rect, Surface

from distortium.world.backdrops.backdrop_tuning import BackdropTuning as T

WHITE_MASK: tuple[int, int, int, int] = (255, 255, 255, 255)


def _punch_cutouts(base: Surface, cutouts: Surface) -> None:
    base.blit(cutouts, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)


def build_starry_sky(floor_id: int, strip_w: int, height: int) -> Surface:
    '''Genera una tira transparente con estrellas puntuales para el cielo del piso 3 o el final.'''
    band_h = max(32, round(height * T.STAR_BAND_RATIO))
    surface = Surface((strip_w, band_h), pygame.SRCALPHA)
    rng = random.Random(floor_id * 9973 + strip_w * 31 + height)
    count = max(24, round(strip_w * T.STAR_COUNT_PER_1000_PX / 1000))
    for idx in range(count):
        x = rng.randrange(2, strip_w - 2)
        y = rng.randrange(2, band_h - 2)
        alpha = rng.randint(T.STAR_MIN_ALPHA, T.STAR_MAX_ALPHA)
        color = (255, 255, 255, alpha)
        if idx % 7 == 0:
            pygame.draw.line(surface, color, (x - 2, y), (x + 2, y), 1)
            pygame.draw.line(surface, color, (x, y - 2), (x, y + 2), 1)
        else:
            radius = 2 if idx % 5 == 0 else 1
            pygame.draw.circle(surface, color, (x, y), radius)
    return surface


def build_floor_silhouettes(
    floor_id: int,
    w: int,
    l4_h: int,
    l3_h: int,
    l2_h: int,
    l0_h: int,
) -> tuple[Surface, Surface, Surface, Surface]:
    '''Construye las máscaras blancas L4, L3, L2 y L0 características de cada piso.'''
    if floor_id == 1:
        return (_f1_l4(w, l4_h), _f1_l3(w, l3_h), _f1_l2(w, l2_h), _f1_l0(w, l0_h))
    if floor_id == 2:
        return (_f2_l4(w, l4_h), _f2_l3(w, l3_h), _f2_l2(w, l2_h), _f2_l0(w, l0_h))
    return (_f3_l4(w, l4_h), _f3_l3(w, l3_h), _f3_l2(w, l2_h), _f3_l0(w, l0_h))


def _f1_l4(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = w // T.FLOOR_1_MODULES
    for i in range(T.FLOOR_1_MODULES + 1):
        x = i * step
        tower_w = max(24, round(step * 0.68))
        tower_h = round(h * (0.58 + 0.34 * ((i * 3) % 4) / 3))
        top = h - tower_h
        pygame.draw.rect(surf, WHITE_MASK, Rect(x, top, tower_w, tower_h))
        slit_w = max(6, tower_w // 3)
        slit_h = max(4, h // 22)
        for row in range(3):
            slit_y = top + 12 + row * (slit_h + 6)
            pygame.draw.rect(cut, WHITE_MASK, Rect(x + (tower_w - slit_w) // 2, slit_y, slit_w, slit_h))
    _punch_cutouts(surf, cut)
    return surf


def _f1_l3(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = max(48, w // (T.FLOOR_1_MODULES * 2))
    points: list[tuple[int, int]] = [(0, h)]
    for x in range(0, w + step, step // 2):
        wave = math.sin(2.0 * math.pi * x / w) * 0.14
        points.append((x, round(h * (0.28 + wave))))
    points.append((w, h))
    pygame.draw.polygon(surf, WHITE_MASK, points)
    for x in range(step // 4, w, step):
        door_w = max(14, step // 3)
        door_h = round(h * 0.42)
        pygame.draw.rect(cut, WHITE_MASK, Rect(x, h - door_h - 14, door_w, door_h))
    _punch_cutouts(surf, cut)
    return surf


def _f1_l2(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = max(64, w // T.FLOOR_1_MODULES)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, round(h * 0.12), w, h))
    for i in range(T.FLOOR_1_MODULES + 1):
        x = i * step + step // 5
        door_w = round(step * 0.48)
        door_h = round(h * 0.72)
        pygame.draw.rect(cut, WHITE_MASK, Rect(x, h - door_h, door_w, door_h))
    _punch_cutouts(surf, cut)
    return surf


def _f1_l0(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, 0, w, max(10, round(h * 0.16))))
    step = max(64, w // T.FLOOR_1_MODULES)
    for i in range(T.FLOOR_1_MODULES + 1):
        x = i * step + step // 3
        drop = round(h * (0.45 + 0.35 * (i % 2)))
        pygame.draw.line(surf, WHITE_MASK, (x, 0), (x, drop), 3)
        lamp_w = max(18, step // 4)
        pygame.draw.rect(surf, WHITE_MASK, Rect(x - lamp_w // 2, drop, lamp_w, max(8, h // 16)))
    return surf


def _f2_l4(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = w // T.FLOOR_2_MODULES
    for i in range(T.FLOOR_2_MODULES + 1):
        cx = i * step + step // 2
        spire_h = round(h * (0.64 + 0.24 * ((i + 1) % 2)))
        base_w = round(step * 0.72)
        pygame.draw.rect(surf, WHITE_MASK, Rect(cx - base_w // 2, h - spire_h, base_w, spire_h))
        cap_w = round(base_w * 0.52)
        cap_h = round(h * 0.14)
        pygame.draw.rect(surf, WHITE_MASK, Rect(cx - cap_w // 2, h - spire_h - round(h * 0.12), cap_w, cap_h))
        arch_w = max(12, base_w // 3)
        arch_h = round(spire_h * 0.48)
        pygame.draw.rect(cut, WHITE_MASK, Rect(cx - arch_w // 2, h - arch_h, arch_w, arch_h))
    _punch_cutouts(surf, cut)
    return surf


def _f2_l3(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = max(64, w // T.FLOOR_2_MODULES)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, round(h * 0.22), w, h))
    for i in range(T.FLOOR_2_MODULES + 1):
        cx = i * step + step // 2
        arch_w = round(step * 0.44)
        arch_h = round(h * 0.54)
        top = h - arch_h - 10
        pygame.draw.rect(cut, WHITE_MASK, Rect(cx - arch_w // 2, top + arch_w // 2, arch_w, arch_h - arch_w // 2))
        pygame.draw.ellipse(cut, WHITE_MASK, Rect(cx - arch_w // 2, top, arch_w, arch_w))
        if i % 2 == 1:
            pygame.draw.rect(surf, WHITE_MASK, Rect(cx - 4, top, 8, arch_h))
    _punch_cutouts(surf, cut)
    return surf


def _f2_l2(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    step = max(72, w // T.FLOOR_2_MODULES)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, round(h * 0.08), w, h))
    for i in range(T.FLOOR_2_MODULES + 1):
        cx = i * step + step // 2
        opening_w = round(step * 0.62)
        opening_h = round(h * 0.78)
        rect = Rect(cx - opening_w // 2, h - opening_h, opening_w, opening_h)
        pygame.draw.rect(cut, WHITE_MASK, rect)
        pygame.draw.ellipse(cut, WHITE_MASK, Rect(rect.x, rect.y - opening_w // 3, opening_w, opening_w))
    _punch_cutouts(surf, cut)
    return surf


def _f2_l0(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, 0, w, round(h * 0.42)))
    step = max(72, w // T.FLOOR_2_MODULES)
    for i in range(T.FLOOR_2_MODULES + 1):
        cx = i * step + step // 2
        span = round(step * 0.7)
        pygame.draw.ellipse(cut, WHITE_MASK, Rect(cx - span // 2, round(h * 0.14), span, round(h * 0.6)))
        pygame.draw.rect(surf, WHITE_MASK, Rect(cx - 3, 0, 6, round(h * 0.56)))
        pygame.draw.polygon(
            surf,
            WHITE_MASK,
            [(cx, round(h * 0.72)), (cx - 10, round(h * 0.56)), (cx + 10, round(h * 0.56))],
        )
    _punch_cutouts(surf, cut)
    return surf


def _f3_l4(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    points: list[tuple[int, int]] = [(0, h)]
    for idx in range(T.FLOOR_3_SAMPLES + 1):
        t = idx / T.FLOOR_3_SAMPLES
        enclosure = 0.5 + 0.5 * math.cos(2.0 * math.pi * t)
        points.append((round(w * t), round(h * (0.72 - 0.60 * (enclosure ** 1.35)))))
    points.append((w, h))
    pygame.draw.polygon(surf, WHITE_MASK, points)
    return surf


def _f3_l3(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    points: list[tuple[int, int]] = [(0, h)]
    for idx in range(T.FLOOR_3_SAMPLES + 1):
        t = idx / T.FLOOR_3_SAMPLES
        enclosure = 0.5 + 0.5 * math.cos(2.0 * math.pi * t)
        points.append((round(w * t), round(h * (0.82 - 0.74 * (enclosure ** 1.15)))))
    points.append((w, h))
    pygame.draw.polygon(surf, WHITE_MASK, points)
    for i in range(6):
        rx = round(w * (0.06 + i * 0.04))
        pygame.draw.rect(cut, WHITE_MASK, Rect(rx, round(h * 0.42) + i * 12, 16, 22))
        pygame.draw.rect(cut, WHITE_MASK, Rect(w - rx - 16, round(h * 0.42) + i * 12, 16, 22))
    _punch_cutouts(surf, cut)
    return surf


def _f3_l2(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    left_wall: list[tuple[int, int]] = [(0, 0), (round(w * 0.26), 0)]
    right_wall: list[tuple[int, int]] = [(w, 0), (round(w * 0.74), 0)]
    steps = 12
    for i in range(steps + 1):
        frac = i / steps
        curve = round(w * (0.26 - 0.14 * math.sin(frac * math.pi * 0.5)))
        y = round(h * frac)
        left_wall.append((curve, y))
        right_wall.append((w - curve, y))
    left_wall.append((0, h))
    right_wall.append((w, h))
    pygame.draw.polygon(surf, WHITE_MASK, left_wall)
    pygame.draw.polygon(surf, WHITE_MASK, right_wall)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, round(h * 0.84), w, h))
    return surf


def _f3_l0(w: int, h: int) -> Surface:
    surf = Surface((w, h), pygame.SRCALPHA)
    cut = Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(surf, WHITE_MASK, Rect(0, 0, w, round(h * 0.85)))
    aperture_w = round(w * 0.46)
    aperture_h = round(h * 1.45)
    cx = w // 2
    pygame.draw.ellipse(cut, WHITE_MASK, Rect(cx - aperture_w // 2, -round(h * 0.18), aperture_w, aperture_h))
    _punch_cutouts(surf, cut)
    return surf
