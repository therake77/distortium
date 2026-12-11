from __future__ import annotations

from dataclasses import replace
from typing import ClassVar

from distortium.render.renderer import Color
from distortium.vfx.impact import EffectFactory, ImpactPreset
from distortium.vfx.particles.particle_emitter import Burst, EmitterSpec
from distortium.vfx.particles.particle_kind import ParticleKind
from distortium.vfx.particles.particle_tuning import BurstSpec, ParticleTuning


class ImpactTuning:
    '''Los ``ImpactPreset`` del juego, juntos para ajustar el feedback (la tabla de ``plan.md``).

    Las fábricas de ``effect`` las asigna cada jefe en su ``*_feedback`` con ``with_effect``: aquí solo están
    los números (temblor, quake, hit-stop, zoom y partículas).
    '''

    RED : ClassVar[Color] = (214, 68, 52)
    STONE : ClassVar[Color] = (138, 126, 118)
    WATER : ClassVar[Color] = (170, 206, 214)
    MOON : ClassVar[Color] = (206, 196, 244)

    DUST_PUFF : ClassVar[BurstSpec] = BurstSpec((
        (EmitterSpec(ParticleKind.DUST, Burst((30.0, 90.0)), (0.35, 0.6), ParticleTuning.FLOOR_TINTS[1][1], peak=150, damping=3.0), 7),
    ))
    SHARDS : ClassVar[BurstSpec] = BurstSpec((
        (EmitterSpec(ParticleKind.SHARD, Burst((140.0, 280.0)), (0.35, 0.6), ParticleTuning.GOLD, damping=3.0), 9),
        (EmitterSpec(ParticleKind.DUST, Burst((20.0, 70.0)), (0.3, 0.5), ParticleTuning.FLOOR_TINTS[2][1], peak=130, damping=3.0), 4),
    ))
    GOLD_SPARKS : ClassVar[BurstSpec] = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((100.0, 220.0)), (0.2, 0.4), ParticleTuning.GOLD, damping=4.0), 7),
    ))
    DROPLETS : ClassVar[BurstSpec] = BurstSpec((
        (EmitterSpec(ParticleKind.SPARK, Burst((80.0, 200.0)), (0.25, 0.45), WATER, damping=4.0), 8),
    ))

    FORK_THROW : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=0.04)
    FORK_HIT : ClassVar[ImpactPreset] = ImpactPreset(freeze=0.04, burst=ParticleTuning.HIT)
    FORK_CATCH : ClassVar[ImpactPreset] = ImpactPreset(burst=ParticleTuning.PARRY)
    PARRY_PUNCH : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=0.06)
    PLAYER_HURT : ClassVar[ImpactPreset] = ImpactPreset(tint=RED, burst=ParticleTuning.HIT)
    PLAYER_DEATH : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=0.12, freeze=0.12)
    LANDING_DUST : ClassVar[ImpactPreset] = ImpactPreset(burst=DUST_PUFF)

    TIGER_SWIPE : ClassVar[ImpactPreset] = ImpactPreset()
    TIGER_CLAW_HIT : ClassVar[ImpactPreset] = ImpactPreset(shake=0.45, freeze=0.1, zoom_punch=0.08, tint=RED, burst=ParticleTuning.HIT)
    TIGER_CHARGE : ClassVar[ImpactPreset] = ImpactPreset()
    TIGER_CRASH : ClassVar[ImpactPreset] = ImpactPreset(quake=0.4, shake=0.3, zoom_punch=0.05, burst=DUST_PUFF)
    TIGER_LAND : ClassVar[ImpactPreset] = ImpactPreset(shake=0.35, zoom_punch=0.05, burst=DUST_PUFF)
    TIGER_ROAR : ClassVar[ImpactPreset] = ImpactPreset(shake=0.8, zoom_punch=-0.1)
    TIGER_PILLARS : ClassVar[ImpactPreset] = ImpactPreset(quake=1.2, burst=DUST_PUFF)

    GEM_RAIN : ClassVar[ImpactPreset] = ImpactPreset(quake=0.35)
    GEM_IMPACT : ClassVar[ImpactPreset] = ImpactPreset(shake=0.12, burst=SHARDS)
    CHEST_BITE : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=0.06, burst=ParticleTuning.HIT)
    COIN_HIT : ClassVar[ImpactPreset] = ImpactPreset(burst=GOLD_SPARKS)
    CHEST_PHASE_TWO : ClassVar[ImpactPreset] = ImpactPreset(shake=0.5, zoom_punch=-0.12)

    FROG_TONGUE : ClassVar[ImpactPreset] = ImpactPreset(burst=DROPLETS)
    FROG_SLAM : ClassVar[ImpactPreset] = ImpactPreset(quake=0.3, zoom_punch=0.06, burst=DROPLETS)
    FROG_CROAK : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=-0.03)
    TADPOLE_POP : ClassVar[ImpactPreset] = ImpactPreset(burst=DROPLETS)

    MOON_SHATTER : ClassVar[ImpactPreset] = ImpactPreset(shake=0.6, tint=MOON, burst=SHARDS)
    MOON_CRACK : ClassVar[ImpactPreset] = ImpactPreset(shake=0.08, tint=MOON, burst=SHARDS)
    MOON_FALL : ClassVar[ImpactPreset] = ImpactPreset(shake=0.22, tint=MOON, burst=DUST_PUFF)
    MOON_FLARE : ClassVar[ImpactPreset] = ImpactPreset(quake=1.4)

    BOSS_DEFEAT : ClassVar[ImpactPreset] = ImpactPreset(zoom_punch=0.1, freeze=0.15)

    @staticmethod
    def with_effect(preset : ImpactPreset, effect : EffectFactory) -> ImpactPreset:
        '''``preset`` con la fábrica de la entidad de efecto que le da cada jefe.'''
        return replace(preset, effect=effect)
