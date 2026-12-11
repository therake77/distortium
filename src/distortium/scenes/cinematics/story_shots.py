from __future__ import annotations

from distortium.render.renderer import Color
from distortium.scenes.cinematics.cinematic_layer import CameraMove, CinematicLayer, GlowSpec
from distortium.scenes.cinematics.cinematic_shot import LayeredShot
from distortium.scenes.cinematics.effect_layers import FlashLayer, GlowLayer
from distortium.scenes.cinematics.image_layers import BackgroundLayer, MistLayer


class StoryShots:
    '''Los planos de la historia: cada uno arma sus capas (``LayeredShot``).

    Una ilustración por viñeta, a pantalla completa, con un movimiento de cámara (``CameraMove``: acercarse
    o deslizarse) y lo que se mueve encima: los brillos de las luces, que siguen a la cámara, la niebla, el
    destello del arma. Intro (``office_night`` ... ``weapon``, ``assets/vignettes/intro/``): la noche. Final
    (``morning``, ``colleague``, ``the_object``, ``assets/vignettes/final/``): la mañana siguiente.
    '''

    INTRO_DIR : str = "vignettes/intro/"
    FINAL_DIR : str = "vignettes/final/"
    MIST : str = "vignettes/efectos/niebla.png"
    INTERLUDE_DIR : str = "vignettes/interludes/"

    LIGHT_WARM : Color = (242, 222, 168)
    LIGHT_COLD : Color = (182, 206, 224)
    LIGHT_PALE : Color = (238, 234, 226)            # la luz del objeto y del arma
    LIGHT_SICK : Color = (176, 222, 168)            # el fluorescente enfermizo
    LIGHT_SUN : Color = (255, 214, 150)             # el sol de la mañana

    # ------------------------------------------------------------------ intro

    @classmethod
    def office_night(cls) -> LayeredShot:
        '''La oficina de noche: la cámara se acerca despacio al profesor; el monitor y la lámpara brillan.'''
        camera = CameraMove.push((0.62, 0.5), 1.07)
        return cls._illustration(cls.INTRO_DIR + "v1_oficina.png", camera, (
            GlowLayer(GlowSpec(230, cls.LIGHT_COLD, 40, 12.0, 1.3), at=(0.71, 0.50), motion=camera.track((0.71, 0.50))),
            GlowLayer(GlowSpec(150, cls.LIGHT_WARM, 30), at=(0.78, 0.45), motion=camera.track((0.78, 0.45))),
        ), duration=11.5)

    @classmethod
    def notice(cls) -> LayeredShot:
        '''El aviso en la pantalla: la cámara se acerca al aviso, que late con la luz fría del monitor.'''
        camera = CameraMove.push((0.72, 0.52), 1.08)
        return cls._illustration(cls.INTRO_DIR + "v2_pantalla.png", camera, (
            GlowLayer(GlowSpec(300, cls.LIGHT_COLD, 38, 24.0, 2.2), at=(0.75, 0.53), motion=camera.track((0.75, 0.53))),
        ), duration=15.0)

    @classmethod
    def leaving(cls) -> LayeredShot:
        '''Se levanta: la cámara se desliza hacia la puerta abierta y su luz.'''
        camera = CameraMove.pan(60.0, 1.06)
        return cls._illustration(cls.INTRO_DIR + "v3_puerta.png", camera, (
            GlowLayer(GlowSpec(260, cls.LIGHT_COLD, 36), at=(0.91, 0.42), motion=camera.track((0.91, 0.42))),
        ), duration=13.5)

    @classmethod
    def wandering(cls) -> LayeredShot:
        '''El pasillo: la cámara lo acompaña a paso parejo y el tubo del medio parpadea.'''
        camera = CameraMove.pan(70.0, 1.06, eased=False)
        return cls._illustration(cls.INTRO_DIR + "v4_pasillo.png", camera, (
            GlowLayer(GlowSpec(170, cls.LIGHT_COLD, 8, 70.0, 19.0), at=(0.55, 0.21), motion=camera.track((0.55, 0.21))),
        ), duration=20.5)

    @classmethod
    def mist_walk(cls) -> LayeredShot:
        '''La niebla: la cámara lo sigue, el tubo enfermizo late y una banda de niebla se arrastra por el piso.'''
        camera = CameraMove.pan(70.0, 1.06, eased=False)
        return cls._illustration(cls.INTRO_DIR + "v5_niebla.png", camera, (
            GlowLayer(GlowSpec(170, cls.LIGHT_SICK, 26, 18.0, 2.4), at=(0.50, 0.21), motion=camera.track((0.50, 0.21))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=110, speed=22.0),
        ), duration=17.7, particle_area=(0, 420, 1280, 220))

    @classmethod
    def object_found(cls) -> LayeredShot:
        '''El objeto en el suelo: la cámara baja hacia él, que late y suelta chispas.'''
        camera = CameraMove.push((0.62, 0.72), 1.08)
        return cls._illustration(cls.INTRO_DIR + "v6_objeto.png", camera, (
            GlowLayer(GlowSpec(150, cls.LIGHT_PALE, 100, 90.0, 2.6), at=(0.643, 0.846), motion=camera.track((0.643, 0.846))),
        ), duration=13.8, particle_area=(760, 560, 170, 90))

    @classmethod
    def weapon(cls) -> LayeredShot:
        '''El arma: un destello llena la pantalla y se apaga, y las púas siguen brillando con la nota.'''
        camera = CameraMove.push((0.6, 0.55), 1.06)
        return cls._illustration(cls.INTRO_DIR + "v7_arma.png", camera, (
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
            particle_area : tuple[int, int, int, int] | None = None
        ) -> LayeredShot:
        '''Un plano: la ilustración ``image`` (ruta en ``assets/``) llenando el cuadro con el movimiento
        ``camera`` y, encima, ``effects``.'''
        background = BackgroundLayer(image, 1.0, motion=camera.image)
        return LayeredShot((background, *effects), duration=duration, particle_area=particle_area)

    # ------------------------------------------------------------------ interludios (entre pisos)

    @classmethod
    def interlude_1a(cls) -> LayeredShot:
        '''Interludio 1A: el profesor bajo la luz del pasillo con la llave y los borradores.'''
        camera = CameraMove.push((0.50, 0.48), 1.07)
        return cls._illustration(cls.INTERLUDE_DIR + "i1a_borradores.png", camera, (
            GlowLayer(GlowSpec(220, cls.LIGHT_COLD, 40), at=(0.50, 0.08), motion=camera.track((0.50, 0.08))),
            GlowLayer(GlowSpec(110, cls.LIGHT_WARM, 55, 45.0, 2.0), at=(0.467, 0.625), motion=camera.track((0.467, 0.625))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=85, speed=18.0),
        ), duration=12.0)

    @classmethod
    def interlude_1b(cls) -> LayeredShot:
        '''Interludio 1B: avanza hacia la puerta iluminada dejando atrás la niebla.'''
        camera = CameraMove.pan(60.0, 1.06)
        return cls._illustration(cls.INTERLUDE_DIR + "i1b_sin_escudo.png", camera, (
            GlowLayer(GlowSpec(280, cls.LIGHT_WARM, 44), at=(0.81, 0.42), motion=camera.track((0.81, 0.42))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 40.0), alpha=95, speed=20.0),
        ), duration=12.0)

    @classmethod
    def interlude_2a(cls) -> LayeredShot:
        '''Interludio 2A: arrodillado entre marcos rotos con la perla luminosa en la mano.'''
        camera = CameraMove.push((0.54, 0.50), 1.07)
        return cls._illustration(cls.INTERLUDE_DIR + "i2a_estuche.png", camera, (
            GlowLayer(GlowSpec(140, cls.LIGHT_WARM, 75, 55.0, 2.2), at=(0.568, 0.487), motion=camera.track((0.568, 0.487))),
            GlowLayer(GlowSpec(260, cls.LIGHT_PALE, 34), at=(0.72, 0.12), motion=camera.track((0.72, 0.12))),
        ), duration=12.0)

    @classmethod
    def interlude_2b(cls) -> LayeredShot:
        '''Interludio 2B: frente al espejo agrietado en la sala de la escalera.'''
        camera = CameraMove.push((0.70, 0.48), 1.06)
        return cls._illustration(cls.INTERLUDE_DIR + "i2b_perla.png", camera, (
            GlowLayer(GlowSpec(240, cls.LIGHT_COLD, 32), at=(0.79, 0.36), motion=camera.track((0.79, 0.36))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 45.0), alpha=80, speed=16.0),
        ), duration=12.0)

    @classmethod
    def interlude_3a(cls) -> LayeredShot:
        '''Interludio 3A: al fondo del pozo mirando hacia la abertura de luz.'''
        camera = CameraMove.push((0.50, 0.45), 1.07)
        return cls._illustration(cls.INTERLUDE_DIR + "i3a_pozo.png", camera, (
            GlowLayer(GlowSpec(320, cls.LIGHT_WARM, 55, 30.0, 1.8), at=(0.50, 0.08), motion=camera.track((0.50, 0.08))),
            MistLayer(cls.MIST, 0.5, at=(0.0, 1.0), pivot=(0.0, 1.0), offset=(0.0, 35.0), alpha=90, speed=18.0),
        ), duration=12.0)

    @classmethod
    def interlude_3b(cls) -> LayeredShot:
        '''Interludio 3B: plano cercano mirando la luz clara que entra desde arriba.'''
        camera = CameraMove.push((0.53, 0.40), 1.07)
        return cls._illustration(cls.INTERLUDE_DIR + "i3b_reconocerse.png", camera, (
            GlowLayer(GlowSpec(300, cls.LIGHT_WARM, 50, 28.0, 1.6), at=(0.76, 0.12), motion=camera.track((0.76, 0.12))),
        ), duration=12.0)

    # ------------------------------------------------------------------ final

    @classmethod
    def morning(cls) -> LayeredShot:
        '''La mañana: la cámara se acerca al profesor que despierta; el sol entra por la ventana.'''
        camera = CameraMove.push((0.6, 0.55), 1.07)
        return cls._illustration(cls.FINAL_DIR + "f1_manana.png", camera, (
            GlowLayer(GlowSpec(380, cls.LIGHT_SUN, 46, 14.0, 0.9), at=(0.27, 0.22), motion=camera.track((0.27, 0.22))),
            GlowLayer(GlowSpec(170, cls.LIGHT_COLD, 18), at=(0.72, 0.48), motion=camera.track((0.72, 0.48))),
        ), duration=7.0)

    @classmethod
    def colleague(cls) -> LayeredShot:
        '''El colega en la puerta: la cámara se desliza hacia la puerta iluminada.'''
        camera = CameraMove.pan(60.0, 1.06)
        return cls._illustration(cls.FINAL_DIR + "f2_colega.png", camera, (
            GlowLayer(GlowSpec(340, cls.LIGHT_SUN, 40, 12.0, 0.8), at=(0.14, 0.22), motion=camera.track((0.14, 0.22))),
            GlowLayer(GlowSpec(260, cls.LIGHT_SUN, 30), at=(0.9, 0.45), motion=camera.track((0.9, 0.45))),
        ), duration=7.0)

    @classmethod
    def the_object(cls) -> LayeredShot:
        '''El objeto sobre el escritorio: la cámara se acerca despacio y las púas laten con la nota.'''
        camera = CameraMove.push((0.55, 0.52), 1.08)
        return cls._illustration(cls.FINAL_DIR + "f3_objeto.png", camera, (
            GlowLayer(GlowSpec(170, cls.LIGHT_PALE, 90, 80.0, 2.6), at=(0.6, 0.5), motion=camera.track((0.6, 0.5))),
        ), duration=8.0, particle_area=(690, 300, 170, 120))
