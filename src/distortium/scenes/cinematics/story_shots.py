from __future__ import annotations

from distortium.render.renderer import Color
from distortium.scenes.cinematics.cinematic_layer import CameraMove, CinematicLayer, GlowSpec, LayerMotion
from distortium.scenes.cinematics.cinematic_shot import LayeredShot
from distortium.scenes.cinematics.effect_layers import FlashLayer, GlowLayer, LetterboxLayer, ShadeLayer
from distortium.scenes.cinematics.image_layers import BackgroundLayer, CharacterLayer, MistLayer, PropLayer


class StoryShots:
    '''Los planos de la historia: cada uno arma sus capas (``LayeredShot``).

    Intro (``office_night`` ... ``weapon``): una ilustración por viñeta, a pantalla completa
    (``assets/vignettes/intro/``), con un movimiento de cámara (``CameraMove``: acercarse o deslizarse) y lo
    que se mueve encima: los brillos de las luces, que siguen a la cámara, la niebla, el destello del arma.

    Final (``waking``, ``desk_fork``) y cielo (``ending_sky``, de ``EndingScene``): todavía con el arte viejo
    por capas (``assets/vignettes/story/``), hasta que se rehagan como la intro.
    '''

    INTRO_DIR : str = "vignettes/intro/"
    INTERLUDE_DIR : str = "vignettes/interludes/"
    INTRO : str = "vignettes/story/intro/"          # el arte viejo por capas que sigue usando el final
    ENDING : str = "vignettes/story/ending/"
    MIST : str = "vignettes/story/intro/intro_05_niebla_layer.png"

    LIGHT_WARM : Color = (242, 222, 168)
    LIGHT_COLD : Color = (182, 206, 224)
    LIGHT_PALE : Color = (238, 234, 226)            # la luz del objeto y del arma
    LIGHT_SICK : Color = (176, 222, 168)            # el fluorescente enfermizo
    STARLIGHT : Color = (255, 246, 216)

    # ------------------------------------------------------------------ intro

    @classmethod
    def office_night(cls) -> LayeredShot:
        '''La oficina de noche: la cámara se acerca despacio al profesor; el monitor y la lámpara brillan.'''
        camera = CameraMove.push((0.62, 0.5), 1.07)
        return cls._illustration("v1_oficina.png", camera, (
            GlowLayer(GlowSpec(230, cls.LIGHT_COLD, 40, 12.0, 1.3), at=(0.71, 0.50), motion=camera.track((0.71, 0.50))),
            GlowLayer(GlowSpec(150, cls.LIGHT_WARM, 30), at=(0.78, 0.45), motion=camera.track((0.78, 0.45))),
        ), duration=11.5)

    @classmethod
    def notice(cls) -> LayeredShot:
        '''El aviso en la pantalla: la cámara se acerca al aviso, que late con la luz fría del monitor.'''
        camera = CameraMove.push((0.72, 0.52), 1.08)
        return cls._illustration("v2_pantalla.png", camera, (
            GlowLayer(GlowSpec(300, cls.LIGHT_COLD, 38, 24.0, 2.2), at=(0.75, 0.53), motion=camera.track((0.75, 0.53))),
        ), duration=15.0)

    @classmethod
    def leaving(cls) -> LayeredShot:
        '''Se levanta: la cámara se desliza hacia la puerta abierta y su luz.'''
        camera = CameraMove.pan(60.0, 1.06)
        return cls._illustration("v3_puerta.png", camera, (
            GlowLayer(GlowSpec(260, cls.LIGHT_COLD, 36), at=(0.91, 0.42), motion=camera.track((0.91, 0.42))),
        ), duration=13.5)

    @classmethod
    def wandering(cls) -> LayeredShot:
        '''El pasillo: la cámara lo acompaña a paso parejo y el tubo del medio parpadea.'''
        camera = CameraMove.pan(70.0, 1.06, eased=False)
        return cls._illustration("v4_pasillo.png", camera, (
            GlowLayer(GlowSpec(170, cls.LIGHT_COLD, 8, 70.0, 19.0), at=(0.55, 0.21), motion=camera.track((0.55, 0.21))),
        ), duration=20.5)

    @classmethod
    def mist_walk(cls) -> LayeredShot:
        '''La niebla: la cámara lo sigue, el tubo enfermizo late y una banda de niebla se arrastra por el piso.'''
        camera = CameraMove.pan(70.0, 1.06, eased=False)
        return cls._illustration("v5_niebla.png", camera, (
            GlowLayer(GlowSpec(170, cls.LIGHT_SICK, 26, 18.0, 2.4), at=(0.50, 0.21), motion=camera.track((0.50, 0.21))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=110, speed=22.0),
        ), duration=17.7, particle_area=(0, 420, 1280, 220))

    @classmethod
    def object_found(cls) -> LayeredShot:
        '''El objeto en el suelo: la cámara baja hacia él, que late y suelta chispas.'''
        camera = CameraMove.push((0.62, 0.72), 1.08)
        return cls._illustration("v6_objeto.png", camera, (
            GlowLayer(GlowSpec(150, cls.LIGHT_PALE, 100, 90.0, 2.6), at=(0.643, 0.846), motion=camera.track((0.643, 0.846))),
        ), duration=13.8, particle_area=(760, 560, 170, 90))

    @classmethod
    def weapon(cls) -> LayeredShot:
        '''El arma: un destello llena la pantalla y se apaga, y las púas siguen brillando con la nota.'''
        camera = CameraMove.push((0.6, 0.55), 1.06)
        return cls._illustration("v7_arma.png", camera, (
            GlowLayer(GlowSpec(260, cls.LIGHT_PALE, 80, 80.0, 3.0), at=(0.64, 0.53), motion=camera.track((0.64, 0.53))),
            FlashLayer(cls.LIGHT_PALE, 235, 1.1),
        ), duration=13.5, particle_area=(760, 300, 170, 160))

    @classmethod
    def _illustration(
            cls,
            image : str,
            camera : CameraMove,
            effects : tuple[CinematicLayer, ...],
            duration : float,
            particle_area : tuple[int, int, int, int] | None = None,
            directory : str = INTRO_DIR
        ) -> LayeredShot:
        '''Un plano de ilustración a pantalla completa en ``directory`` con el movimiento ``camera`` y,
        encima, ``effects``.'''
        background = BackgroundLayer(directory + image, 1.0, motion=camera.image)
        return LayeredShot((background, *effects), duration=duration, particle_area=particle_area)

    @classmethod
    def interlude_1a(cls) -> LayeredShot:
        '''Interludio 1A: el profesor bajo la luz del pasillo con la llave y los borradores.'''
        camera = CameraMove.push((0.50, 0.48), 1.07)
        return cls._illustration("i1a_borradores.png", camera, (
            GlowLayer(GlowSpec(220, cls.LIGHT_COLD, 40), at=(0.50, 0.08), motion=camera.track((0.50, 0.08))),
            GlowLayer(GlowSpec(110, cls.LIGHT_WARM, 55, 45.0, 2.0), at=(0.467, 0.625), motion=camera.track((0.467, 0.625))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=85, speed=18.0),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    @classmethod
    def interlude_1b(cls) -> LayeredShot:
        '''Interludio 1B: avanza hacia la puerta iluminada dejando atrás la niebla.'''
        camera = CameraMove.pan(60.0, 1.06)
        return cls._illustration("i1b_sin_escudo.png", camera, (
            GlowLayer(GlowSpec(280, cls.LIGHT_WARM, 44), at=(0.81, 0.42), motion=camera.track((0.81, 0.42))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=95, speed=20.0),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    @classmethod
    def interlude_2a(cls) -> LayeredShot:
        '''Interludio 2A: arrodillado entre marcos rotos con la perla luminosa en la mano.'''
        camera = CameraMove.push((0.54, 0.50), 1.07)
        return cls._illustration("i2a_estuche.png", camera, (
            GlowLayer(GlowSpec(140, cls.LIGHT_WARM, 75, 55.0, 2.2), at=(0.568, 0.487), motion=camera.track((0.568, 0.487))),
            GlowLayer(GlowSpec(260, cls.LIGHT_PALE, 34), at=(0.72, 0.12), motion=camera.track((0.72, 0.12))),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    @classmethod
    def interlude_2b(cls) -> LayeredShot:
        '''Interludio 2B: frente al espejo agrietado en la sala de la escalera.'''
        camera = CameraMove.push((0.70, 0.48), 1.06)
        return cls._illustration("i2b_perla.png", camera, (
            GlowLayer(GlowSpec(240, cls.LIGHT_COLD, 32), at=(0.79, 0.36), motion=camera.track((0.79, 0.36))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 45.0), alpha=80, speed=16.0),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    @classmethod
    def interlude_3a(cls) -> LayeredShot:
        '''Interludio 3A: al fondo del pozo mirando hacia la abertura de luz.'''
        camera = CameraMove.push((0.50, 0.45), 1.07)
        return cls._illustration("i3a_pozo.png", camera, (
            GlowLayer(GlowSpec(320, cls.LIGHT_WARM, 55, 30.0, 1.8), at=(0.50, 0.08), motion=camera.track((0.50, 0.08))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 35.0), alpha=90, speed=18.0),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    @classmethod
    def interlude_3b(cls) -> LayeredShot:
        '''Interludio 3B: plano cercano mirando la luz clara que entra desde arriba.'''
        camera = CameraMove.push((0.53, 0.40), 1.07)
        return cls._illustration("i3b_reconocerse.png", camera, (
            GlowLayer(GlowSpec(300, cls.LIGHT_WARM, 50, 28.0, 1.6), at=(0.76, 0.12), motion=camera.track((0.76, 0.12))),
        ), duration=12.0, directory=cls.INTERLUDE_DIR)

    # ------------------------------------------------------------------ final (arte viejo)

    @classmethod
    def waking(cls) -> LayeredShot:
        '''La oficina un minuto después: se despierta en la misma silla. El fondo y el reloj van hacia un lado
        y el profesor y el monitor del primer plano hacia el otro.'''
        bg = 10.0                                           # px que recorre el fondo
        fg = -12.0                                          # px que recorre el primer plano
        body = LayerMotion(end=(-6.0, -6.0), scale_to=1.03)
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_01_oficina_bg.png", 1.12, at=(0.0, -0.05), pan=0.5,
                            tint=(186, 184, 198), motion=LayerMotion(end=(bg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_reloj_2340.png", 0.15, at=(1.0, 0.0), offset=(-148.0, 48.0),
                      tint=(172, 170, 182), motion=LayerMotion(end=(bg * 1.05, 0.0))),
            GlowLayer(GlowSpec(210, cls.LIGHT_WARM, 52), at=(0.24, 1.0), offset=(105.0, -85.0), motion=LayerMotion(end=(bg, 0.0))),
            ShadeLayer.floor(38),
            CharacterLayer(cls.ENDING + "final_01_profesor.png", 0.88,
                           at=(0.28, 1.0), offset=(0.0, 12.0), motion=body),
            GlowLayer(GlowSpec(240, cls.LIGHT_COLD, 48), at=(1.0, 1.0), offset=(-222.0, -160.0), motion=LayerMotion(end=(fg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_monitor.png", 0.58, at=(1.0, 1.0), pivot=(1.0, 1.0), offset=(52.0, 26.0),
                      tint=(198, 206, 220), motion=LayerMotion(end=(fg, 0.0))),
        ), duration=13.3)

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
        ), duration=6.5, particle_area=(480, 220, 300, 200))

    @classmethod
    def ending_resolve(cls) -> LayeredShot:
        '''La oficina al final: la cámara se aleja en calma mientras la luz tibia de la lámpara acompaña al profesor.'''
        bg = -12.0
        fg = 14.0
        return LayeredShot((
            BackgroundLayer(cls.INTRO + "intro_01_oficina_bg.png", 1.12, at=(0.0, -0.05), pan=0.5,
                            tint=(196, 194, 208), motion=LayerMotion(end=(bg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_reloj_2340.png", 0.15, at=(1.0, 0.0), offset=(-148.0, 48.0),
                      tint=(180, 178, 192), motion=LayerMotion(end=(bg * 1.05, 0.0))),
            GlowLayer(GlowSpec(220, cls.LIGHT_WARM, 56, 14.0, 1.4), at=(0.24, 1.0), offset=(105.0, -85.0),
                      motion=LayerMotion(end=(bg, 0.0))),
            ShadeLayer.floor(38),
            CharacterLayer(cls.ENDING + "final_01_profesor.png", 0.88,
                           at=(0.28, 1.0), offset=(0.0, 12.0),
                           motion=LayerMotion(start=(4.0, 0.0), end=(-8.0, -4.0), scale_from=1.04, scale_to=1.0)),
            GlowLayer(GlowSpec(200, cls.LIGHT_COLD, 36), at=(1.0, 1.0), offset=(-222.0, -160.0),
                      motion=LayerMotion(end=(fg, 0.0))),
            PropLayer(cls.INTRO + "intro_01_monitor.png", 0.58, at=(1.0, 1.0), pivot=(1.0, 1.0), offset=(52.0, 26.0),
                      tint=(186, 194, 210), motion=LayerMotion(end=(fg, 0.0))),
        ), duration=10.0)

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
