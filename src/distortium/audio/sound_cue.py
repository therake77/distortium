from enum import StrEnum


class SoundCue(StrEnum):
    '''Los efectos de sonido del juego, por lo que significan (no por cómo suenan).

    Cada uno es un archivo en ``assets/sounds/``: ``<valor>.wav``, salvo ``PARRY``, que es nuestro mp3
    (``Config.PARRY_SOUND``), y los efectos de ``SoundTuning.EFFECTS``, que son ``sound-effects/<valor>.ogg``
    (capas físicas y de jefes, con valores en español iguales al nombre del archivo). Los WAV se grabaron una vez a partir de los efectos de la rama
    ``feat/combate-rapido``; los del mundo distorsionado (``RED_DISSONANCE``, ``DULL_HIT``, ``HURT``,
    ``JUMP``, ``LAND``, ``STEP``) ya vienen medio semitono abajo de La 440 (-50 cents): el mundo suena
    desafinado y lo verdadero (el diapasón, los avisos dorados) afinado. Ese desafinado vive en los
    archivos, no en el código.

    Los reproduce ``SoundLibrary``; quién toca cada uno lo deciden los observadores (``CombatAudio``, los
    menús, el director de cada pelea), nunca las mecánicas.
    '''

    PARRY = "parry"                     # rebatir (el golpe metálico del diapasón contra el ataque)
    GOLDEN_CHIME = "golden_chime"       # aviso dorado: el ataque que viene se puede rebatir
    RED_DISSONANCE = "red_dissonance"   # aviso rojo: no se puede rebatir, hay que salir
    CLEAN_HIT = "clean_hit"             # un golpe que suena verdadero (lo usan los jefes con puntos débiles)
    DULL_HIT = "dull_hit"               # un golpe que suena opaco: lo falso no resuena
    WAVE_CAST = "wave_cast"             # sale la onda sonora (corta o completa)
    TUNED_WAVE = "tuned_wave"           # sale la onda afinada
    CHORD = "chord"                     # el acorde perfecto
    HURT = "hurt"                       # el profesor recibe daño
    DASH = "dash"
    VICTORY = "victory"                 # el jefe cae
    HARMONY_READY = "harmony_ready"     # la armonía se llenó
    JUMP = "jump"
    LAND = "land"
    STEP = "step"
    UI_MOVE = "ui_move"                 # el foco de un menú cambia de botón
    UI_ACCEPT = "ui_accept"             # se elige un botón

    FORK_THROW = "diapason_lanzar"      # sale el diapasón como boomerang
    FORK_SPIN = "diapason_giro"         # el diapasón gira en el aire (en bucle mientras vuela)
    FORK_IMPACT = "diapason_impacto"    # el diapasón lanzado acierta
    FORK_CATCH = "diapason_atrapar"     # el diapasón vuelve a la mano
    SWING = "swing"                     # el diapasón corta el aire (combo)
    FLESH_HIT = "golpe_carne"           # un golpe a la carne de un jefe
    PARRY_METAL = "parry_metal"         # capa metálica del parry
    PAIN = "dolor"                      # el profesor se queja al recibir daño
    DEATH = "muerte"                    # el profesor cae
    JUMP_FOLEY = "salto"                # capa física del salto
    LAND_FOLEY = "aterrizaje"           # capa física del aterrizaje
    STEP_FOLEY = "paso"                 # capa física de un paso
    DASH_WHOOSH = "esquiva"             # capa del dash
    TIGER_GROWL = "tigre_grunido"       # el tigre se prepara a atacar
    TIGER_ROAR = "tigre_rugido"         # el rugido de la onda de choque
    CLAW_SWIPE = "zarpazo"              # el zarpazo del tigre
    TIGER_RUN = "tigre_carrera"         # la embestida del tigre
    HEAVY_CRASH = "choque_pesado"       # choque contra la pared
    HEAVY_LANDING = "aterrizaje_pesado" # aterrizaje de un jefe
    STONE_RUMBLE = "retumbe_piedra"     # suben los pilares
    WHISPER = "susurro"                 # un susurro
    GROUND_TREMOR = "temblor_suelo"     # la lluvia de gemas hace temblar el suelo (en bucle)
    GEM_WHISTLE = "gema_silbido"        # una gema cae
    CRYSTAL_BREAK = "cristal_romper"    # una gema se rompe contra el suelo
    CHEST_BITE = "cofre_mordida"        # la mordida del cofre
    COINS_THROW = "monedas_lanzar"      # el cofre lanza monedas
    COIN_BOUNCE = "moneda_rebote"       # una moneda rebota
    TRANSFORMATION = "transformacion"   # el cofre se corona
    FROG_CROAK = "rana_croar"           # la rana croa
    TONGUE = "lengua"                   # la lengua de la rana
    WATER_SPLASH = "agua_salpicar"      # agua que salpica
    BUBBLE = "burbuja"                  # nacen los renacuajos
    GATE_CLOSE = "reja_cerrar"          # la arena se sella
    BOSS_DEFEAT = "jefe_derrota"        # el jefe cae
    TUTORIAL_OK = "tutorial_ok"         # un paso del tutorial se completó
