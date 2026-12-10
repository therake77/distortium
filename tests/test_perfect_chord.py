'''El acorde perfecto: radio, daño, aturdir, cancelar susurros, escudo, y cuándo lo lanza el controlador.'''
from pygame import Vector2

from distortium.audio.sound_cue import SoundCue
from distortium.bosses.tiger.whisperer import WhisperWave
from distortium.entities.attack import Attack
from distortium.entities.base import Entity
from distortium.entities.combat import HitResult, Team, WaveReaction
from distortium.entities.health import Health
from distortium.entities.perfect_chord import PerfectChord
from distortium.entities.sound_wave import SoundWave, WaveTier
from distortium.input.action import Action
from distortium.physics.body import Body
from distortium.shared.config import Config
from distortium.vfx.particles.particle_tuning import ParticleTuning
from tests.support import DT, FakeWorld, make_controller, make_player, step


class Dummy(Entity):
    '''Un enemigo con vida que anota si lo aturdieron.'''

    def __init__(self, center : Vector2, size=(40, 40)) -> None:
        super().__init__(center - Vector2(size) / 2, body=Body(size=Vector2(size)), health=Health(20), team=Team.ENEMY)
        self.stunned = 0.0

    def stun(self, duration : float) -> None:
        self.stunned = duration


def _sound(chord : PerfectChord, world : FakeWorld, *entities) -> None:
    world.entities = [chord, *entities]
    chord.update(DT, world)


def test_hits_and_stuns_what_it_covers_and_only_once():
    origin = Vector2(500, 300)
    source = Entity(origin, team=Team.PLAYER)
    near = Dummy(origin + Vector2(Config.CHORD_RADIUS - 10, 0))
    edge = Dummy(origin + Vector2(Config.CHORD_RADIUS + 15, 0))      # su caja toca el círculo
    far = Dummy(origin + Vector2(Config.CHORD_RADIUS + 60, 0))
    world = FakeWorld()
    chord = PerfectChord(origin, source)
    _sound(chord, world, near, edge, far)
    assert near.health.current == 20 - Config.CHORD_DAMAGE and near.stunned == Config.CHORD_STUN
    assert edge.health.current == 20 - Config.CHORD_DAMAGE
    assert far.health.current == 20 and far.stunned == 0
    near.health.invulnerability.stop()
    chord.update(DT, world)                                           # suena una sola vez
    assert near.health.current == 20 - Config.CHORD_DAMAGE
    assert world.frozen > 0 and world.trauma > 0
    assert len(world.added) == 2                                      # los dos anillos


def test_attack_is_resonant_and_not_parryable():
    chord = PerfectChord(Vector2(0, 0), Entity(Vector2(0, 0), team=Team.PLAYER))
    attack = chord._attack()
    assert attack.resonant and not attack.parryable and attack.damage == Config.CHORD_DAMAGE


def test_cancels_whispers_instead_of_hitting_them():
    origin = Vector2(500, 300)
    target = Entity(Vector2(900, 300), team=Team.PLAYER)
    world = FakeWorld()
    whisper = WhisperWave(world.vfx, origin + Vector2(60, 0), target)
    chord = PerfectChord(origin, Entity(origin, team=Team.PLAYER))
    _sound(chord, world, whisper)
    assert not whisper.alive


def test_default_reaction_is_none():
    entity = Entity(Vector2(0, 0))
    assert entity.react_to_wave(Attack(), FakeWorld()) is WaveReaction.NONE


def test_sound_wave_cancels_whispers_and_does_not_hit_them():
    origin = Vector2(100, 300)
    world = FakeWorld()
    target = Entity(Vector2(900, 300), team=Team.PLAYER)
    whisper = WhisperWave(world.vfx, origin + Vector2(80, 0), target)
    wave = SoundWave(world.vfx, origin, Vector2(1, 0), WaveTier.all()[1])
    world.entities = [wave, whisper]
    for _ in range(60):
        wave.update(DT, world)
    assert not whisper.alive and id(whisper) in wave.reacted


def test_tuned_wave_staggers_through_the_hook():
    origin = Vector2(100, 300)
    world = FakeWorld()
    staggered = []

    class Boss(Dummy):
        def stagger(self, duration):
            staggered.append(duration)

    boss = Boss(origin + Vector2(120, 0))
    wave = SoundWave(world.vfx, origin, Vector2(1, 0), WaveTier.all()[2])
    world.entities = [wave, boss]
    for _ in range(60):
        wave.update(DT, world)
    assert staggered == [Config.WAVE_STAGGER[2]]


# ---------------------------------------------------------------------- desde el controlador

def test_controller_does_nothing_without_full_harmony():
    inp, ctrl, body, entity, world = make_controller()
    step(inp, entity, world, pressed=[Action.CHORD])
    assert not any(isinstance(e, PerfectChord) for e in world.added)
    ctrl.harmony.add(Config.HARMONY_MAX)
    step(inp, entity, world)                            # el toque viejo no queda guardado
    assert not any(isinstance(e, PerfectChord) for e in world.added)


def test_player_launches_the_chord_with_a_shield(assets, sounds):
    inp, player = make_player(assets, sounds)
    world = FakeWorld()
    player.controller.harmony.add(Config.HARMONY_MAX)
    assert SoundCue.HARMONY_READY in sounds.played
    step(inp, player, world, pressed=[Action.CHORD])
    chords = [e for e in world.added if isinstance(e, PerfectChord)]
    assert len(chords) == 1 and chords[0].origin == player.center
    assert player.controller.harmony.value == 0
    assert player.health.shield.active and not player.health.invulnerability.active
    assert SoundCue.CHORD in sounds.played
    player.particles.update(world)
    assert any(spec is ParticleTuning.WAVE for spec, _, _ in world.particles.bursts)
    assert player.receive_hit(Attack(origin=player.center + Vector2(50, 0), damage=1)) is HitResult.IGNORED


def test_chord_waits_for_the_hit_to_finish_and_cuts_its_recovery():
    inp, ctrl, body, entity, world = make_controller()
    ctrl.harmony.add(Config.HARMONY_MAX)
    step(inp, entity, world, pressed=[Action.ATTACK])
    assert ctrl.weapon.busy
    step(inp, entity, world, pressed=[Action.CHORD])
    assert not any(isinstance(e, PerfectChord) for e in world.added)      # el golpe todavía sale
    for _ in range(60):
        if any(isinstance(e, PerfectChord) for e in world.added):
            break
        step(inp, entity, world)
    assert any(isinstance(e, PerfectChord) for e in world.added)
    assert not ctrl.weapon.busy                                           # cortó la recuperación
