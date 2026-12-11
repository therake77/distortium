from __future__ import annotations

from distortium.entities.movement_state import MovementState
from distortium.render.renderer import Color
from distortium.scenes.cinematics.cinematic_layer import GlowSpec, LayerMotion
from distortium.scenes.cinematics.cinematic_shot import LayeredShot
from distortium.scenes.cinematics.effect_layers import (
    ConeLayer,
    GlowLayer,
    LetterboxLayer,
    LightRowLayer,
    ProfessorLayer,
    ShadeLayer,
)
from distortium.scenes.cinematics.image_layers import (
    BackgroundLayer,
    CharacterLayer,
    ForegroundLayer,
    MistLayer,
    PropLayer,
    TiledLayer,
)


class StoryShots:
    '''Los planos de la historia: cada uno arma sus capas (``LayeredShot``) con los PNG de
    ``assets/vignettes/story/``. Los movimientos de cámara (desplazamiento, zoom, respiración) son los
    de la rama feat/release de Diego Roman; aquí cada plano es un objeto y las capas son comunes.

    Intro: ``office``, ``monitor``, ``door``, ``hallway``, ``mist``, ``other_side``. Final: ``office``
    (despierta), ``desk_fork`` y ``ending_sky`` (el cielo del pozo, de ``EndingScene``).
    '''

    INTRO : str = "vignettes/story/intro/"
    ENDING : str = "vignettes/story/ending/"
    FLAT : str = "vignettes/"                       # las imágenes fijas de siempre (el arte viejo)
    PARALLAX_LAYERS : str = "layers/piso1/"

    LIGHT_WARM : Color = (242, 222, 168)
    LIGHT_COLD : Color = (182, 206, 224)
    STARLIGHT : Color = (255, 246, 216)

    @classmethod
    def office(cls, awake : bool) -> LayeredShot:
        '''La oficina de noche (``awake`` False: el profesor trabajando) y un minuto después (``awake`` True:
        se despierta en la misma silla). El fondo y el reloj van hacia un lado y el profesor y el monitor del
        primer plano hacia el otro.'''
        bg = 10.0 if awake else -12.0                       # px que recorre el fondo
        fg = -12.0 if awake else 14.0                       # px que recorre el primer plano
        body = LayerMotion(end=(-6.0 if awake else 10.0, -6.0), scale_to=1.03 if awake else 1.04)
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_01_oficina_bg.png", 1.12, at=(0.0, -0.05), pan=0.5,
                            tint=(186, 184, 198), motion=LayerMotion(end=(bg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_reloj_2340.png", 0.15, at=(1.0, 0.0), offset=(-148.0, 48.0),
                      tint=(172, 170, 182), motion=LayerMotion(end=(bg * 1.05, 0.0))),
            GlowLayer(GlowSpec(210, cls.LIGHT_WARM, 52), at=(0.24, 1.0), offset=(105.0, -85.0), motion=LayerMotion(end=(bg, 0.0))),
            ShadeLayer.floor(38),
            CharacterLayer((cls.ENDING + "final_01_profesor.png") if awake else (cls.INTRO + "intro_01_profesor.png"), 0.88,
                           at=(0.28, 1.0), offset=(0.0, 12.0), motion=body),
            GlowLayer(GlowSpec(240, cls.LIGHT_COLD, 48), at=(1.0, 1.0), offset=(-222.0, -160.0), motion=LayerMotion(end=(fg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_monitor.png", 0.58, at=(1.0, 1.0), pivot=(1.0, 1.0), offset=(52.0, 26.0),
                      tint=(198, 206, 220), motion=LayerMotion(end=(fg, 0.0))),
        ), duration=5.5)

    @classmethod
    def monitor(cls) -> LayeredShot:
        '''La pantalla con las noticias: el profesor en primer plano, de cerca, y la luz fría del monitor.'''
        pan = LayerMotion(end=(-16.0, 0.0))
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_02_pantalla_bg.png", 1.12, at=(0.0, -0.05), pan=0.72, motion=pan),
            ConeLayer((420, 310), cls.LIGHT_COLD, 54, at=(0.5, 0.0), offset=(0.0, 42.0), motion=pan),
            CharacterLayer(cls.INTRO + "intro_02_profesor.png", 0.94, at=(0.08, 1.0), offset=(0.0, 10.0),
                           motion=LayerMotion(end=(14.0, -8.0), scale_to=1.06)),
            LetterboxLayer((16, 185), (16, 200)),
        ), duration=5.0)

    @classmethod
    def door(cls) -> LayeredShot:
        '''La puerta del despacho: el profesor sale, con un leve rebote al caminar, y pasa una sombra por delante.'''
        pan = LayerMotion(end=(-12.0, 0.0))
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_03_puerta_bg.png", 1.08, at=(0.0, -0.04), pan=0.65, motion=pan),
            ConeLayer((320, 420), cls.LIGHT_COLD, 40, at=(1.0, 0.0), offset=(-340.0, 30.0), motion=pan),
            ShadeLayer.floor(44),
            CharacterLayer(cls.INTRO + "intro_03_profesor.png", 0.72, at=(0.30, 1.0), offset=(0.0, -34.0),
                           motion=LayerMotion(end=(52.0, 0.0), scale_from=0.96, scale_to=1.03, bounce=(3.0, 4.2))),
            ShadeLayer(ShadeLayer.SIDE, (64, 0), offset=(-24.0, 0.0), motion=LayerMotion(end=(-34.0, 0.0))),
        ), duration=5.0)

    @classmethod
    def hallway(cls) -> LayeredShot:
        '''El pasillo: el muro y las luces del techo pasan de largo, las columnas más rápido, y el profesor
        camina en silueta con su esqueleto (``ProfessorRig``) y el clip de correr, a paso lento.'''
        return LayeredShot((
            TiledLayer(cls.INTRO + "intro_04_pasillo_bg.png", 1.04, at=(0.0, -0.02), tint=(188, 192, 206), speed=54.0),
            LightRowLayer(ConeLayer((180, 230), cls.LIGHT_COLD, 55, offset=(0.0, 42.0)), spacing=340.0, speed=68.0),
            ShadeLayer.floor(52),
            ProfessorLayer(MovementState.RUN, 175.0, at=(0.43, 1.0), offset=(0.0, -52.0),
                           motion=LayerMotion(end=(58.0, 0.0), eased=False), clip_speed=0.7),
            ForegroundLayer(cls.INTRO + "intro_04_columna_fg.png", 1.06, offset=(0.0, -12.0), tint=(145, 152, 168),
                            speed=168.0, period=680.0),
        ), duration=6.0)

    @classmethod
    def mist(cls) -> LayeredShot:
        '''La niebla sube por el pasillo: una banda detrás del profesor y otra delante, que se desliza
        distinto; él respira quieto en el centro.'''
        mist = cls.INTRO + "intro_05_niebla_layer.png"
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_04_pasillo_bg.png", 1.04, at=(0.0, -0.02), pan=0.5, tint=(142, 140, 154),
                            motion=LayerMotion(end=(-10.0, 0.0))),
            MistLayer(mist, 1.12, at=(0.0, 1.0), pivot=(0.0, 1.0), alpha=210, speed=18.0, motion=LayerMotion(start=(0.0, 34.0))),
            CharacterLayer(cls.INTRO + "intro_05_profesor.png", 0.90, at=(0.5, 1.0), pivot=(0.5, 1.0), offset=(0.0, 12.0),
                           motion=LayerMotion(end=(0.0, -6.0), scale_to=1.06, breath=(2.0, 1.6))),
            MistLayer(mist, 1.12, at=(0.0, 1.0), pivot=(0.0, 1.0), alpha=175, speed=28.0, flip=True,
                      motion=LayerMotion(start=(0.0, 68.0), end=(0.0, 20.4))),
        ), duration=5.5)

    @classmethod
    def other_side(cls) -> LayeredShot:
        '''El otro lado: el edificio y el muro del piso 1 en sombra, la niebla al ras del suelo, el profesor
        y el diapasón con su resplandor latiendo. El cielo es la imagen fija lisa de la niebla.'''
        height = 0.898                                      # el alto de la escena sobre el piso (458 de 510 px)
        return LayeredShot((
            BackgroundLayer(cls.FLAT + "intro_05_niebla.png", 1.0),
            BackgroundLayer(cls.PARALLAX_LAYERS + "n1_l3_edificio.png", height, tint=(74, 68, 82), alpha=170,
                            motion=LayerMotion(end=(-5.0, 0.0))),
            TiledLayer(cls.PARALLAX_LAYERS + "n1_l2_pared.png", height, offset=(0.0, 12.0), tint=(44, 40, 52), alpha=215,
                       motion=LayerMotion(end=(-10.0, 0.0))),
            MistLayer(cls.INTRO + "intro_05_niebla_layer.png", 0.72, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, -4.0),
                      alpha=155, speed=14.0),
            ShadeLayer.floor(52),
            CharacterLayer(cls.INTRO + "intro_06_profesor.png", 0.72, at=(0.30, 1.0), offset=(0.0, -44.0),
                           motion=LayerMotion(end=(6.0, 0.0), scale_to=1.04)),
            PropLayer(cls.INTRO + "intro_06_diapason.png", 0.44, at=(0.52, 1.0), pivot=(0.0, 0.62), offset=(0.0, -52.0),
                      angle=-62.0, motion=LayerMotion(end=(10.0, 0.0), scale_to=1.06),
                      glow=GlowSpec(96, cls.LIGHT_WARM, 120, 65.0, 2.6), glow_at=(0.64, 0.04)),
        ), duration=6.0, particle_area=(480, 250, 340, 220))

    @classmethod
    def desk_fork(cls) -> LayeredShot:
        '''El diapasón sobre el escritorio, en primer plano sobre el monitor muy ampliado.'''
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_02_pantalla_bg.png", 2.15, at=(0.0, 1.0), pivot=(0.0, 1.0), pan=1.0,
                            offset=(24.0, 18.0), tint=(122, 126, 144), motion=LayerMotion(end=(-10.0, 0.0))),
            PropLayer(cls.INTRO + "intro_06_diapason.png", 0.40, at=(0.5, 1.0), pivot=(0.0, 1.0), offset=(26.0, -48.0),
                      angle=-74.0, motion=LayerMotion(end=(6.0, 0.0), scale_to=1.05),
                      glow=GlowSpec(118, cls.LIGHT_WARM, 120, 65.0, 2.2), glow_at=(0.62, 0.14)),
            LetterboxLayer((18, 195), (18, 210)),
        ), duration=6.0, particle_area=(480, 220, 300, 200))

    @classmethod
    def ending_sky(cls, duration : float) -> LayeredShot:
        '''El cielo del final, a pantalla completa: el pozo con un zoom lento que se aleja y el profesor
        mirando arriba, con un resplandor de estrellas detrás. ``duration`` es lo que dura la escena.'''
        return LayeredShot((
            BackgroundLayer(cls.ENDING + "final_00_cielo_pozo_bg.png", 1.0, motion=LayerMotion(scale_from=1.05, scale_to=1.0, eased=False)),
            GlowLayer(GlowSpec(140, cls.STARLIGHT, 65), at=(0.46, 0.96), offset=(14.0, -271.0)),
            CharacterLayer(cls.ENDING + "final_00_profesor_cielo.png", 0.44, at=(0.46, 0.96), pivot=(0.5, 1.0),
                           motion=LayerMotion(start=(0.0, 4.0), scale_to=1.03, eased=False)),
        ), duration=duration)
