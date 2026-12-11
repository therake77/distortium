from __future__ import annotations

from typing import ClassVar

from distortium.audio.sound_cue import SoundCue
from distortium.shared.config import Config


class SoundTuning:
    '''Qué archivo y a qué volumen suena cada ``SoundCue``, todo junto para nivelar el mezclador.

    ``EFFECTS`` son los efectos de ``assets/sound-effects/<valor>.ogg`` (capas físicas y de jefes); el resto
    son los WAV afinados de ``assets/sounds/``. ``VOLUMES`` pisa el volumen general (``Config.SFX_VOLUME``) de
    cada efecto que lo necesite: las capas nuevas van más bajas que los WAV para no taparlos.
    '''

    EFFECTS : ClassVar[frozenset[SoundCue]] = frozenset({
        SoundCue.FORK_THROW, SoundCue.FORK_SPIN, SoundCue.FORK_IMPACT, SoundCue.FORK_CATCH, SoundCue.SWING,
        SoundCue.FLESH_HIT, SoundCue.PARRY_METAL, SoundCue.PAIN, SoundCue.DEATH, SoundCue.JUMP_FOLEY,
        SoundCue.LAND_FOLEY, SoundCue.STEP_FOLEY, SoundCue.DASH_WHOOSH, SoundCue.TIGER_GROWL,
        SoundCue.TIGER_ROAR, SoundCue.CLAW_SWIPE, SoundCue.TIGER_RUN, SoundCue.HEAVY_CRASH,
        SoundCue.HEAVY_LANDING, SoundCue.STONE_RUMBLE, SoundCue.WHISPER, SoundCue.GROUND_TREMOR,
        SoundCue.GEM_WHISTLE, SoundCue.CRYSTAL_BREAK, SoundCue.CHEST_BITE, SoundCue.COINS_THROW,
        SoundCue.COIN_BOUNCE, SoundCue.TRANSFORMATION, SoundCue.FROG_CROAK, SoundCue.TONGUE,
        SoundCue.WATER_SPLASH, SoundCue.BUBBLE, SoundCue.GATE_CLOSE, SoundCue.BOSS_DEFEAT,
        SoundCue.TUTORIAL_OK,
    })
    EFFECTS_DIR : ClassVar[str] = "sound-effects/"
    VOLUMES : ClassVar[dict[SoundCue, float]] = {
        SoundCue.PARRY: Config.PARRY_SOUND_VOLUME,
        SoundCue.FORK_SPIN: 0.35,
        SoundCue.GROUND_TREMOR: 0.5,
        SoundCue.STEP_FOLEY: 0.5,
        SoundCue.JUMP_FOLEY: 0.6,
        SoundCue.LAND_FOLEY: 0.6,
        SoundCue.DASH_WHOOSH: 0.6,
        SoundCue.SWING: 0.7,
        SoundCue.PARRY_METAL: 0.7,
        SoundCue.PAIN: 0.8,
        SoundCue.WHISPER: 0.6,
        SoundCue.TIGER_RUN: 0.8,
        SoundCue.STONE_RUMBLE: 0.8,
        SoundCue.TRANSFORMATION: 0.8,
    }
