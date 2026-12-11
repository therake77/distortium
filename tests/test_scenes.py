'''Escenas de la interfaz y el flujo de la historia, por separado: fondos de menú, viñetas, final, game
over, pausa, cartel de victoria, ``GameMode.begin``, ``GameOverPolicy`` y ``Progression``.

Las escenas reciben un ``GameFlow`` falso (``FakeFlow``) que anota qué se le pidió; la entrada viene de
teclas simuladas. Basado en las pruebas de escenas de feat/combate-rapido, adaptadas a nuestras clases.
'''
import math
import shutil
from pathlib import Path

import pygame
import pytest
from pygame import Vector2

from distortium.bosses.boss_info import BossInfo
from distortium.challenges.challenge import Challenge
from distortium.input.input_state import InputState
from distortium.levels.level_events import BossDefeated, LevelCompleted, LevelEvents
from distortium.render.renderer_factory import RendererFactory
from distortium.render.text import TextCache
from distortium.scenes.cinematics.cinematic_layer import CameraMove, CinematicLayer, LayerMotion, ShotView
from distortium.scenes.cinematics.cinematic_shot import CinematicShot
from distortium.scenes.cinematics.cinematic_stage import CinematicStage
from distortium.scenes.cinematics.effect_layers import FlashLayer, GlowLayer, ShadeLayer
from distortium.scenes.cinematics.image_layers import BackgroundLayer, CharacterLayer, MistLayer, PropLayer
from distortium.scenes.cinematics.story_shots import StoryShots
from distortium.scenes.death_policy import GameOverPolicy
from distortium.scenes.ending_scene import EndingScene
from distortium.scenes.game_mode import ChallengeMode, StoryMode
from distortium.scenes.game_over_scene import GameOverScene
from distortium.scenes.main_menu_scene import MainMenuScene
from distortium.scenes.menu_backdrop import AmbientBackdrop, IllustratedBackdrop, MistBands, PlainBackdrop
from distortium.scenes.pause_scene import PauseScene
from distortium.scenes.progression import Progression
from distortium.scenes.vignette_layout import FramedLayout, FullScreenLayout
from distortium.scenes.vignette_scene import VignetteScene
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.ui.victory_banner import VictoryBanner
from distortium.audio.sound_cue import SoundCue
from tests.support import make_player

DT = Config.FIXED_DT


class Keys:
    def __init__(self) -> None:
        self.down = set()

    def __getitem__(self, key) -> bool:
        return key in self.down


class FakeMusic:
    def __init__(self) -> None:
        self.ducked = False

    def duck(self) -> None:
        self.ducked = True

    def restore(self) -> None:
        self.ducked = False


class FakeFlow:
    '''Lo que las escenas le piden a ``GameFlow``: recursos reales y cada pedido anotado en ``calls``.'''

    def __init__(self, assets) -> None:
        self.assets = assets
        self.keys = Keys()
        self.mouse = [False, False, False]
        self.pointer = (0, 0)
        self.input = InputState(source=lambda: self.keys, mouse_source=lambda: self.mouse,
                                pointer_source=lambda: self.pointer)
        self.viewport = Vector2(Config.W_WIDTH, Config.W_HEIGHT)
        self.text = TextCache()
        self.music = FakeMusic()
        self.calls = []

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.calls.append((name, args))

    def called(self, name) -> bool:
        return any(call[0] == name for call in self.calls)


@pytest.fixture
def flow(assets) -> FakeFlow:
    return FakeFlow(assets)


@pytest.fixture
def renderer(display):
    renderer = RendererFactory.create("pygame", Config.W_WIDTH, Config.W_HEIGHT, "prueba")
    yield renderer
    renderer.close()


def tap(flow : FakeFlow, scene, key, steps : int = 2) -> None:
    flow.keys.down.add(key)
    scene.update(DT)
    flow.keys.down.discard(key)
    for _ in range(steps):
        scene.update(DT)


def render(renderer, scene) -> pygame.Surface:
    renderer.begin_frame((0, 0, 0))
    scene.draw(renderer)
    return renderer.screenshot()


# ---------------------------------------------------------------------- fondos de menú

def test_main_menu_has_ambient_backdrop_and_story_challenge_quit(flow, renderer):
    scene = MainMenuScene(flow)
    assert isinstance(scene.backdrop, IllustratedBackdrop) and scene.backdrop.ambient.color is None
    assert [button.label for button in scene.menu.buttons] == ["Historia", "Desafío", "Salir"]
    for _ in range(30):
        scene.update(DT)
    shot = render(renderer, scene)
    title_y = scene.TITLE_Y + 104                                   # el separador bajo el título
    assert shot.get_at((scene.COLUMN_X - 100, title_y))[:3] != Config.UI_BACKGROUND
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("start_story")


def test_mist_bands_follow_their_formula(assets):
    backdrop = AmbientBackdrop(assets, (0, 0, 0), MistBands.title())
    backdrop.update(1.0)
    bands = MistBands.title()
    layer = backdrop._layers[2]
    backdrop.draw(_NullRenderer(), pygame.Rect(0, 0, 1280, 720))
    expected = 720 * (bands.start + bands.step * 2) + math.sin(1.0 * bands.speed + bands.phase * 2) * bands.amplitude
    assert layer.top == pytest.approx(expected)
    assert layer.alpha == bands.alpha + bands.alpha_step * 2


def test_plain_backdrop_without_color_draws_nothing():
    renderer = _NullRenderer()
    PlainBackdrop(None).draw(renderer, pygame.Rect(0, 0, 10, 10))
    assert renderer.fills == 0


class _NullRenderer:
    size = Vector2(1280, 720)
    logical_size = size

    def __init__(self) -> None:
        self.fills = 0

    def fill_rect(self, rect, color) -> None:
        self.fills += 1

    def draw(self, *args, **kwargs) -> None:
        pass


# ---------------------------------------------------------------------- viñetas

def test_intro_frames_and_their_narrator():
    frames = VignetteScene.INTRO
    assert len(frames) == 7
    assert [frame.particles is not None for frame in frames] == [False, False, False, False, True, True, True]
    assert all(frame.line for frame in frames + VignetteScene.ENDING)     # el narrador habla en todas
    assert not any("diapasón" in frame.line for frame in frames + VignetteScene.ENDING)     # el arma no tiene nombre


def test_vignette_images_exist_at_frame_size(flow):
    intro = VignetteScene.intro(flow, lambda: None)
    assert isinstance(intro.layout, FullScreenLayout) and intro.frame_rect.size == (1280, 720)
    ending = VignetteScene.ending(flow, lambda: None)
    assert isinstance(ending.layout, FramedLayout) and ending.frame_rect.size == (1120, 510)
    for scene in (intro, ending):
        for frame in scene.frames:
            assert flow.assets.load_image(frame.image).get_size() == scene.frame_rect.size


def test_full_screen_text_sits_above_the_footer(flow):
    scene = VignetteScene.intro(flow, lambda: None)
    scene.index = 3                               # el texto más largo
    lines = flow.text.wrap(scene.frame.line, VignetteScene.LINE_SIZE, VignetteScene.LINE_WIDTH)
    assert len(lines) >= 2
    height = len(lines) * VignetteScene.LINE_SIZE * VignetteScene.LEADING
    top = scene.layout.text_top(scene.frame_rect, flow.viewport, height)
    assert top > flow.viewport.y / 2 and top + height < scene.skip_rect.top


def test_vignettes_advance_skip_and_finish_once(flow, renderer):
    done = []
    scene = VignetteScene.intro(flow, lambda: done.append(True))
    scene.enter()
    assert flow.music.ducked
    for index in range(len(scene.frames)):
        render(renderer, scene)                   # cada viñeta se dibuja (con su silueta, niebla y partículas)
        for _ in range(20):
            scene.update(DT)
        render(renderer, scene)
        if index < len(scene.frames) - 1:
            tap(flow, scene, pygame.K_SPACE)
            assert scene.index == index + 1
    tap(flow, scene, pygame.K_SPACE)
    assert done == [True]
    tap(flow, scene, pygame.K_SPACE)
    assert done == [True]                         # una sola vez
    scene.exit()
    assert not flow.music.ducked


def test_escape_and_skip_button_skip(flow):
    done = []
    scene = VignetteScene.intro(flow, lambda: done.append("esc"))
    tap(flow, scene, pygame.K_ESCAPE)
    assert done == ["esc"]
    clicked = []
    scene = VignetteScene.ending(flow, lambda: clicked.append("clic"))
    flow.pointer = scene.skip_rect.center
    flow.mouse[0] = True
    scene.update(DT)
    flow.mouse[0] = False
    assert clicked == ["clic"]


def test_particles_stay_inside_their_area(flow, renderer):
    scene = VignetteScene.intro(flow, lambda: None)
    scene.index = 5                               # el objeto: chispas a su alrededor
    render(renderer, scene)
    for _ in range(60):
        scene.update(DT)
    layer = scene._particles
    assert layer is not None
    shot = scene.active_shot
    assert shot is not None                       # el plano dice por dónde van
    area = shot.particle_area
    assert layer._view.topleft == (scene.frame_rect.left + area[0], scene.frame_rect.top + area[1])


def test_particles_use_the_frame_area_without_new_art(renderer, tmp_path):
    scene = VignetteScene.ending(FakeFlow(assets_without_story(tmp_path)), lambda: None)
    scene.index = 1                               # el escritorio, con el arte viejo por capas ausente
    render(renderer, scene)
    area = VignetteScene.ENDING[1].particle_area
    assert scene.active_shot is None
    assert scene._particles._view.topleft == (scene.frame_rect.left + area[0], scene.frame_rect.top + area[1])


# ---------------------------------------------------------------------- cinemáticas 2.5D

BOX = pygame.Rect(80, 56, 1120, 510)       # el cuadro de las viñetas


def assets_without_story(tmp_path : Path) -> AssetManager:
    '''Una carpeta de assets sin el arte nuevo (``vignettes/story``): solo las imágenes fijas de siempre.'''
    root = Config.ASSETS_DIR
    shutil.copytree(root / "vignettes", tmp_path / "vignettes", ignore=shutil.ignore_patterns("story"))
    shutil.copytree(root / "sprites" / "profesor", tmp_path / "sprites" / "profesor")
    shutil.copy(root / "sprites" / "diapason.png", tmp_path / "sprites" / "diapason.png")
    shutil.copytree(root / "vfx", tmp_path / "vfx")
    shutil.copytree(root / "ending", tmp_path / "ending")
    shutil.copytree(root / "ui", tmp_path / "ui")
    return AssetManager(tmp_path)


class RecordingRenderer:
    '''Un ``Renderer`` falso que anota cada imagen dibujada: (imagen, posición, argumentos).'''

    def __init__(self) -> None:
        self.draws = []

    def draw(self, image, position, **kwargs) -> None:
        self.draws.append((image, Vector2(position), kwargs))

    def fill_rect(self, rect, color) -> None:
        pass


def all_shots() -> list[tuple[str, CinematicShot]]:
    shots = [(f"intro {i + 1}", frame.shot) for i, frame in enumerate(VignetteScene.INTRO)]
    for level, frames in VignetteScene.INTERLUDES.items():
        shots += [(f"{level} {i + 1}", frame.shot) for i, frame in enumerate(frames)]
    shots += [(f"final {i + 1}", frame.shot) for i, frame in enumerate(VignetteScene.ENDING)]
    return shots + [("cielo", StoryShots.ending_sky(EndingScene.AUTO_ADVANCE_TIME))]


def test_every_vignette_has_a_shot_made_of_shared_layer_classes(assets):
    stage = CinematicStage(assets)
    for name, shot in all_shots():
        assert isinstance(shot, CinematicShot), name
        assert shot.available(stage), f"{name}: faltan {[file for file in shot.required if not stage.has(file)]}"
        assert all(isinstance(layer, CinematicLayer) for layer in shot.layers), name
    # las capas comunes son clases reutilizables: el fondo, los personajes y el piso no se repiten en cada plano
    used = {type(layer) for _, shot in all_shots() for layer in shot.layers}
    assert {BackgroundLayer, CharacterLayer, PropLayer, MistLayer, ShadeLayer, GlowLayer, FlashLayer} <= used


def test_each_shot_draws_and_moves(renderer, assets):
    stage = CinematicStage(assets)
    for name, shot in all_shots():
        frames = []
        for elapsed in (0.2, 2.5):
            renderer.begin_frame((0, 0, 0))
            shot.draw(renderer, stage, BOX, elapsed)
            frames.append(renderer.screenshot().copy())
        points = [(x, y) for x in range(BOX.left, BOX.right, 10) for y in range(BOX.top, BOX.bottom, 10)]
        assert any(frames[0].get_at(point)[:3] != (0, 0, 0) for point in points), f"{name}: no dibuja nada"
        assert any(frames[0].get_at(point) != frames[1].get_at(point) for point in points), f"{name}: la cámara no se mueve"


def test_vignette_scene_draws_the_shots_and_the_matte_covers_what_overflows(flow, renderer):
    intro = VignetteScene.intro(flow, lambda: None)
    for index in range(len(intro.frames)):
        intro.index = index
        intro.time = 3.0
        assert intro.active_shot is intro.frame.shot
        shot = render(renderer, intro)
        assert shot.get_at((20, 300))[:3] != VignetteScene.BACKGROUND      # la ilustración llena la pantalla
    ending = VignetteScene.ending(flow, lambda: None)
    for index in range(len(ending.frames)):
        ending.index = index
        ending.time = 3.0
        assert ending.active_shot is ending.frame.shot
        shot = render(renderer, ending)
        assert shot.get_at((20, 300))[:3] == VignetteScene.BACKGROUND      # fuera del cuadro


def test_camera_tracks_points_of_the_illustration():
    camera = CameraMove.push((0.62, 0.72), 1.08)
    width, height = CameraMove.FRAME
    center = Vector2(width / 2, height / 2)
    point = Vector2(0.643 * width, 0.846 * height)
    moved = center + (point - center) * camera.zoom_to + Vector2(camera.end)
    assert Vector2(camera.track((0.643, 0.846)).end) == moved - point      # el brillo sigue al objeto
    pan = CameraMove.pan(70.0, 1.06)
    assert pan.zoom_from == pan.zoom_to and abs(pan.end[0] - pan.start[0]) == 70.0
    assert abs(pan.start[0]) <= (pan.zoom_to - 1.0) * width / 2       # nunca se ve el borde


def test_weapon_flash_fades_out():
    flash = next(layer for layer in StoryShots.weapon().layers if isinstance(layer, FlashLayer))

    class Recorder:
        def __init__(self) -> None:
            self.rects = []

        def fill_rect(self, rect, color) -> None:
            self.rects.append(color)

    alphas = []
    for elapsed in (0.0, flash.fade / 2, flash.fade):
        recorder = Recorder()
        flash.draw(recorder, ShotView(BOX, elapsed, 0.0, None))
        alphas.append(recorder.rects[0][3] if recorder.rects else 0)
    assert alphas[0] == flash.alpha and 0 < alphas[1] < alphas[0] and alphas[2] == 0


def test_tiled_layer_covers_the_frame_and_mirrors_alternate_copies(assets):
    stage = CinematicStage(assets)
    layer = next(layer for layer in StoryShots.mist_walk().layers if isinstance(layer, MistLayer))
    for elapsed in (0.0, 2.3, 7.9):
        recorder = RecordingRenderer()
        layer.draw(recorder, ShotView(BOX, elapsed, 0.5, stage))
        copies = sorted(recorder.draws, key=lambda draw: draw[1].x)
        width = copies[0][0].get_width()
        assert copies[0][1].x <= BOX.left and copies[-1][1].x + width >= BOX.right
        assert all(b[1].x - a[1].x == pytest.approx(width) for a, b in zip(copies, copies[1:]))
        flips = [kwargs["flip_x"] for _, _, kwargs in copies]
        assert all(a != b for a, b in zip(flips, flips[1:]))


def test_layer_motion_goes_from_start_to_end_with_eased_progress(assets):
    stage = CinematicStage(assets)
    motion = LayerMotion(start=(0.0, 10.0), end=(20.0, 0.0), scale_to=1.06)
    first, last = ShotView(BOX, 0.0, 0.0, stage), ShotView(BOX, 9.0, 1.0, stage)
    assert motion.offset(first) == Vector2(0, 10) and motion.offset(last) == Vector2(20, 0)
    assert motion.scale(first) == 1.0 and motion.scale(last) == 1.06
    assert ShotView(BOX, 1.0, 0.25, stage).ease > 0.25        # arranca rápido y frena
    assert motion.scale(ShotView(BOX, 1.0, 0.31, stage)) == round(motion.scale(ShotView(BOX, 1.0, 0.31, stage)), 2)


def test_vignettes_without_the_new_art_keep_their_flat_image(renderer, tmp_path):
    flow = FakeFlow(assets_without_story(tmp_path))
    scene = VignetteScene.intro(flow, lambda: None)
    scene.index = 4                               # la niebla: sin su banda (arte por capas) queda la ilustración quieta
    scene.time = 3.0
    assert scene.active_shot is None
    render(renderer, scene)
    done = []
    scene = VignetteScene.ending(flow, lambda: done.append(True))
    for _ in scene.frames:
        assert scene.active_shot is None
        render(renderer, scene)
        tap(flow, scene, pygame.K_SPACE)
    assert done == [True]


def test_scenes_never_draw_with_pygame_draw():
    '''Nada de arte dibujado con código: en ``scenes/`` solo hay franjas de encuadre y rectángulos de interfaz.'''
    root = Path(__file__).resolve().parent.parent / "src" / "distortium" / "scenes"
    files = list(root.rglob("*.py"))
    assert any(file.name == "story_shots.py" for file in files)
    for file in files:
        code = file.read_text(encoding="utf-8")
        assert "pygame.draw" not in code, file.name
        assert "renderer.draw_text" not in code, file.name       # el texto va por ``TextCache``


# ---------------------------------------------------------------------- final

def test_ending_uses_the_story_sky_and_its_text(flow, renderer):
    scene = EndingScene(flow, lambda: None)
    assert scene.has_story_art
    first = render(renderer, scene).copy()
    for _ in range(int(2.0 / DT)):
        scene.update(DT)
    second = render(renderer, scene)
    assert any(first.get_at((x, y)) != second.get_at((x, y)) for x in range(0, 1280, 20) for y in range(0, 720, 20))    # el zoom lento
    lines = flow.text.wrap(EndingScene.LINE, EndingScene.STORY_LINE_SIZE, EndingScene.LINE_WIDTH)
    assert len(lines) > 1 and all((line, EndingScene.STORY_LINE_SIZE) in flow.text._images for line in lines)
    assert (EndingScene.STORY_HINT, EndingScene.STORY_HINT_SIZE) in flow.text._images


def test_ending_without_the_new_art_keeps_the_old_sky(renderer, tmp_path):
    flow = FakeFlow(assets_without_story(tmp_path))
    scene = EndingScene(flow, lambda: None)
    assert not scene.has_story_art
    render(renderer, scene)
    lines = flow.text.wrap(EndingScene.LINE, EndingScene.LINE_SIZE, EndingScene.LINE_WIDTH)
    assert all((line, EndingScene.LINE_SIZE) in flow.text._images for line in lines)
    assert (EndingScene.HINT, EndingScene.HINT_SIZE) in flow.text._images


def test_ending_is_deterministic_and_continues_once(flow, renderer):
    done = []
    scene = EndingScene(flow, lambda: done.append(True))
    other = EndingScene(flow, lambda: None)
    assert scene.stars == other.stars and len(scene.stars) == EndingScene.STAR_COUNT
    assert all(EndingScene.STAR_MIN_ALPHA <= scene.star_alpha(star) <= 255 for star in scene.stars)
    render(renderer, scene)
    tap(flow, scene, pygame.K_RETURN)
    assert done == [True]
    tap(flow, scene, pygame.K_RETURN)
    assert done == [True]


def test_ending_advances_by_itself(flow):
    done = []
    scene = EndingScene(flow, lambda: done.append(True))
    for _ in range(int(EndingScene.AUTO_ADVANCE_TIME / DT) + 2):
        scene.update(DT)
    assert done == [True]


# ---------------------------------------------------------------------- game over y pausa

def test_game_over_retry_is_default_and_esc_goes_to_menu(flow, renderer):
    scene = GameOverScene(flow)
    assert scene.menu.focused.label == "Reintentar"
    assert isinstance(scene.backdrop, IllustratedBackdrop)
    scene.enter()
    assert flow.music.ducked
    render(renderer, scene)
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("retry_from_game_over")
    scene = GameOverScene(flow)
    tap(flow, scene, pygame.K_ESCAPE)
    assert flow.called("main_menu")


def test_pause_is_translucent_and_esc_resumes(flow, renderer):
    scene = PauseScene(flow)
    assert not scene.OPAQUE
    assert isinstance(scene.backdrop, PlainBackdrop) and scene.backdrop.color is None
    render(renderer, scene)
    tap(flow, scene, pygame.K_ESCAPE)
    assert flow.called("resume")
    scene = PauseScene(flow)
    tap(flow, scene, pygame.K_DOWN)
    tap(flow, scene, pygame.K_RETURN)
    assert flow.called("abandon")


# ---------------------------------------------------------------------- modos y progresión

def test_story_begins_with_the_intro_and_challenge_goes_straight_in(flow):
    story = StoryMode(Progression(("piso1", "piso2")), GameOverPolicy())
    story.begin(flow)
    name, args = flow.calls[-1]
    assert name == "play_intro"
    args[0]()                                     # al terminar la intro
    assert flow.calls[-1] == ("advance_to", ("piso1",))
    challenge = ChallengeMode(Challenge("tigre", "Tigre", "jefe1"), records=None)
    challenge.begin(flow)
    assert flow.calls[-1] == ("advance_to", ("jefe1",))


def test_progression_ends_after_the_last_floor():
    progression = Progression(("piso1", "piso2"))
    assert progression.next_after("piso1") == "piso2"
    assert progression.next_after("piso2") is None
    assert progression.next_after("jefe1") == "piso1"       # fuera del orden: al primero


def test_story_completion_advances_or_ends(flow):
    story = StoryMode(Progression(("piso1", "piso2", "piso3")), GameOverPolicy())
    flow.session = type("Session", (), {"level": "piso1"})()
    story.on_level_completed(flow)
    name, args = flow.calls[-1]
    assert name == "play_interlude" and args[0] == "piso1"
    args[1]()
    assert flow.calls[-1] == ("advance_to", ("piso2",))

    flow.session.level = "piso2"
    story.on_level_completed(flow)
    name, args = flow.calls[-1]
    assert name == "play_interlude" and args[0] == "piso2"
    args[1]()
    assert flow.calls[-1] == ("advance_to", ("piso3",))

    flow.session.level = "piso3"
    story.on_level_completed(flow)
    name, args = flow.calls[-1]
    assert name == "play_interlude" and args[0] == "piso3"
    args[1]()
    assert flow.calls[-1] == ("play_ending", ())


def test_story_prepares_floor_keys_and_challenge_stays_isolated(flow):
    class FakeEncounter:
        def __init__(self) -> None:
            self.required : list[str] = []

        def require_key(self, key_id : str) -> None:
            self.required.append(key_id)

    class FakeLevel:
        def __init__(self) -> None:
            self.encounter = FakeEncounter()
            self.player = make_player(flow.assets)[1]
            self.events = LevelEvents()
            self.world = type("FakeLevelWorld", (), {"systems": [], "add_system": lambda self, s: self.systems.append(s)})()

    story = StoryMode(Progression(("piso1", "piso2", "piso3")), GameOverPolicy())
    flow.session = type("Session", (), {"level": "piso1", "tutorial_done": True})()
    for floor_id, expected_key in (("piso1", "llave_tigre"), ("piso2", "llave_cofre"), ("piso3", "llave_rana")):
        flow.session.level = floor_id
        lvl = FakeLevel()
        story.prepare(lvl, flow)
        assert lvl.encounter.required == [expected_key]

    challenge = ChallengeMode(Challenge("tigre", "Tigre", "jefe1"), records=None)
    challenge_level = FakeLevel()
    challenge.prepare(challenge_level, flow)
    assert challenge_level.encounter.required == []


def test_interlude_vignettes_work_with_and_without_pngs(flow, renderer, tmp_path):
    for level in ("piso1", "piso2", "piso3"):
        done = []
        scene = VignetteScene.interlude(flow, level, lambda: done.append(level))
        assert isinstance(scene.layout, FullScreenLayout)
        assert len(scene.frames) == 2
        for frame in scene.frames:
            assert flow.assets.load_image(frame.image).get_size() == scene.frame_rect.size
            render(renderer, scene)
            tap(flow, scene, pygame.K_SPACE)
        assert done == [level]

    root = Config.ASSETS_DIR
    shutil.copytree(root / "vignettes", tmp_path / "vignettes", ignore=shutil.ignore_patterns("interludes"))
    shutil.copytree(root / "ui", tmp_path / "ui")
    shutil.copytree(root / "fonts", tmp_path / "fonts")
    missing_flow = FakeFlow(AssetManager(tmp_path))
    done = []
    fallback_scene = VignetteScene.interlude(missing_flow, "piso1", lambda: done.append("ok"))
    fallback_scene.time = VignetteScene.CUT_FADE_TIME
    assert fallback_scene.active_shot is None
    shot = render(renderer, fallback_scene)
    assert shot.get_at(fallback_scene.frame_rect.center)[:3] == VignetteScene.FRAME_COLOR
    tap(missing_flow, fallback_scene, pygame.K_SPACE)
    assert fallback_scene.active_shot is None
    render(renderer, fallback_scene)
    tap(missing_flow, fallback_scene, pygame.K_SPACE)
    assert done == ["ok"]


def test_game_over_policy_opens_the_game_over(flow):
    GameOverPolicy().on_player_died(flow)
    assert flow.calls[-1] == ("game_over", ())


# ---------------------------------------------------------------------- cartel de victoria

INFO = BossInfo("El Tigre y los Tres que Susurran", "三人成虎", "Tres personas hacen un tigre")


def test_banner_shows_on_boss_defeated_with_victory_cue(display, sounds, renderer):
    events = LevelEvents()
    banner = VictoryBanner(TextCache(), sounds)
    events.subscribe(banner.on_event)
    assert not banner.visible
    events.emit(LevelCompleted())
    assert not banner.visible
    events.emit(BossDefeated(INFO))
    assert banner.visible
    assert sounds.played == [SoundCue.VICTORY]
    assert banner.lines[0] == INFO.name
    assert "«Tres personas hacen un tigre»" in banner.lines
    assert INFO.proverb not in banner.lines     # la fuente provisional no tiene glifos chinos
    renderer.begin_frame((0, 0, 0))
    banner.draw(renderer, Vector2(0, 0))
    banner.update(Config.VICTORY_BANNER_TIME + 0.1)
    assert not banner.visible


def test_encounter_reports_boss_defeated_before_completion():
    from distortium.levels.boss_encounter import ArenaCleared, BossEncounter

    class Fight:
        info = INFO
        cleared = True

    events = LevelEvents()
    seen = []
    events.subscribe(seen.append)
    encounter = BossEncounter.__new__(BossEncounter)
    encounter.events = events
    encounter.fight = Fight()
    machine = type("Machine", (), {"time": 0.0})()
    state = ArenaCleared()
    state.enter(encounter, machine)
    machine.time = BossEncounter.CLEAR_PAUSE
    state.update(encounter, machine, DT)
    assert [type(event) for event in seen] == [BossDefeated, LevelCompleted]


def test_story_voices_exist_and_fit_shot_durations(assets):
    for frame in VignetteScene.INTRO + VignetteScene.ENDING[:2]:
        assert frame.voice is not None
        assert (Config.ASSETS_DIR / frame.voice).is_file(), frame.voice
        sound = assets.load_sound(frame.voice)
        assert sound is not None and frame.shot is not None
        assert sound.get_length() <= frame.shot.duration, frame.voice
    assert VignetteScene.ENDING[2].voice is None
    for frames in VignetteScene.INTERLUDES.values():
        assert all(frame.voice is None for frame in frames)
    assert EndingScene.VOICE is not None
    assert (Config.ASSETS_DIR / EndingScene.VOICE).is_file()
    ending_sound = assets.load_sound(EndingScene.VOICE)
    assert ending_sound is not None
    assert ending_sound.get_length() <= EndingScene.AUTO_ADVANCE_TIME


def test_vignette_and_ending_play_and_stop_voice(flow):
    intro = VignetteScene.intro(flow, lambda: None)
    intro.enter()
    assert intro._voice.current == VignetteScene.INTRO[0].voice
    tap(flow, intro, pygame.K_SPACE)
    assert intro._voice.current == VignetteScene.INTRO[1].voice
    intro.skip()
    assert intro._voice.current is None
    intro.exit()
    assert intro._voice.current is None

    done = []
    ending = EndingScene(flow, lambda: done.append(True))
    ending.enter()
    assert flow.music.ducked
    assert ending._voice.current == EndingScene.VOICE
    tap(flow, ending, pygame.K_RETURN)
    assert done == [True] and ending._voice.current is None
    ending.exit()
    assert not flow.music.ducked and ending._voice.current is None
