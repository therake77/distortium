from __future__ import annotations

from dataclasses import dataclass

from distortium.render.renderer import Color
from distortium.vfx.particles.particle_emitter import (
    Burst,
    Drifting,
    EmitterSpec,
    Falling,
    Rising,
)
from distortium.vfx.particles.particle_kind import ParticleKind


@dataclass(frozen=True)
class AmbientLayerSpec:
    '''Un emisor continuo del ambiente: ``rate`` partículas por segundo.'''
    emitter : EmitterSpec
    rate : float


@dataclass(frozen=True)
class AmbientSpec:
    '''El ambiente de un piso: sus emisores continuos.'''
    layers : tuple[AmbientLayerSpec, ...]


@dataclass(frozen=True)
class BurstSpec:
    '''Una ráfaga: cada emisor con la cantidad de partículas que lanza de golpe.'''
    emitters : tuple[tuple[EmitterSpec, int], ...]


class ParticleTuning:
    '''Cantidades, velocidades, vidas y tintes de las partículas, todos juntos para ajustarlos.

    ``ambient`` da el ambiente de cada piso (1: copos que caen y motas en la niebla; 2: motas doradas que
    suben; 3: motas lavanda que derivan); ``TITLE`` y ``VIGNETTE_*`` son los de las pantallas fuera del
    juego; ``HIT``, ``PARRY`` y ``WAVE`` son las ráfagas de impacto (``BurstLayer``).
    '''

    AMBIENT_CAPACITY : int = 120
    BURST_CAPACITY : int = 128
    AMBIENT_FADE_IN : float = 0.2
    AMBIENT_FADE_OUT : float = 0.3
    BURST_FADE_IN : float = 0.0
    BURST_FADE_OUT : float = 1.0
    VIEW_MARGIN : int = 48
    SPAWN_BAND : int = 24

    GOLD : Color = (242, 206, 116)
    FLASH : Color = (255, 250, 224)
    LAVENDER : Color = (196, 176, 255)
    # Por piso: (polvo oscuro, niebla clara), los tonos de su paleta en temp/arte_y_estetica.md
    FLOOR_TINTS : dict[int, tuple[Color, Color]] = {
        1: ((0x2A, 0x24, 0x30), (0xE8, 0xE2, 0xD6)),
        2: ((22, 30, 26), (214, 206, 168)),
        3: ((18, 16, 36), (178, 168, 212)),
    }

    @classmethod
    def ambient(cls, floor_id : int) -> AmbientSpec:
        dust, fog = cls.FLOOR_TINTS.get(floor_id, cls.FLOOR_TINTS[1])
        if floor_id == 1:
            return AmbientSpec((
                AmbientLayerSpec(EmitterSpec(ParticleKind.FLAKE, Falling((26.0, 48.0), 14.0), (8.0, 11.0), dust, peak=176), 6.0),
                AmbientLayerSpec(EmitterSpec(ParticleKind.MOTE, Drifting((6.0, 16.0), 4.0), (7.0, 10.0), fog, peak=128), 7.0),
            ))
        if floor_id == 2:
            return AmbientSpec((
                AmbientLayerSpec(EmitterSpec(ParticleKind.MOTE, Rising((14.0, 30.0), 12.0), (7.0, 10.0), cls.GOLD, peak=192), 9.0),
                AmbientLayerSpec(EmitterSpec(ParticleKind.LIGHT, Rising((6.0, 12.0), 6.0), (8.0, 12.0), fog, peak=48), 1.2),
            ))
        return AmbientSpec((
            AmbientLayerSpec(EmitterSpec(ParticleKind.MOTE, Drifting((8.0, 20.0), 6.0), (8.0, 12.0), cls.LAVENDER, peak=160), 8.0),
            AmbientLayerSpec(EmitterSpec(ParticleKind.LIGHT, Drifting((4.0, 10.0), 4.0), (9.0, 13.0), fog, peak=40), 1.0),
        ))

    TITLE : AmbientSpec = AmbientSpec((
        AmbientLayerSpec(EmitterSpec(ParticleKind.MOTE, Rising((10.0, 24.0), 10.0), (6.0, 9.0), (232, 226, 214), peak=120), 6.0),
        AmbientLayerSpec(EmitterSpec(ParticleKind.FLAKE, Falling((18.0, 36.0), 10.0), (8.0, 11.0), (146, 138, 152), peak=110), 2.0),
    ))
    VIGNETTE_MIST : AmbientSpec = AmbientSpec((
        AmbientLayerSpec(EmitterSpec(ParticleKind.MOTE, Rising((12.0, 26.0), 8.0), (5.0, 8.0), (232, 226, 214), peak=150), 9.0),
    ))
    VIGNETTE_FORK : AmbientSpec = AmbientSpec((
        AmbientLayerSpec(EmitterSpec(ParticleKind.LIGHT, Drifting((4.0, 12.0), 8.0), (1.2, 2.2), FLASH, peak=170), 4.0),
        AmbientLayerSpec(EmitterSpec(ParticleKind.SPARK, Rising((10.0, 26.0), 6.0), (0.8, 1.6), GOLD, peak=190), 3.0),
    ))

    HIT : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((120.0, 260.0)), (0.18, 0.34), FLASH, damping=5.0), 8),
        (EmitterSpec(ParticleKind.LIGHT, Burst((0.0, 0.0)), (0.12, 0.12), FLASH, peak=176), 1),
    ))
    PARRY : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((160.0, 300.0)), (0.3, 0.5), GOLD, damping=4.0), 14),
        (EmitterSpec(ParticleKind.LIGHT, Burst((0.0, 0.0)), (0.2, 0.2), GOLD), 1),
    ))
    WAVE : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((90.0, 200.0)), (0.2, 0.4), FLASH, damping=4.0), 6),
    ))
    KEY_SPAWN : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((90.0, 210.0)), (0.35, 0.65), GOLD, damping=3.5), 14),
        (EmitterSpec(ParticleKind.LIGHT, Burst((0.0, 0.0)), (0.30, 0.30), FLASH, peak=200), 1),
    ))
    KEY_PICKUP : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((140.0, 280.0)), (0.35, 0.65), GOLD, damping=3.5), 22),
        (EmitterSpec(ParticleKind.LIGHT, Burst((0.0, 0.0)), (0.28, 0.28), FLASH, peak=230), 1),
    ))
    KEY_MOTE : BurstSpec = BurstSpec((
        (EmitterSpec(ParticleKind.MOTE, Rising((10.0, 24.0), 10.0), (0.6, 1.1), GOLD, peak=190), 1),
    ))
