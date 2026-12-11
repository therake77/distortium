from enum import StrEnum


class SoundCue(StrEnum):
    '''Los efectos de sonido del juego, por lo que significan (no por cómo suenan).

    Cada uno es un archivo en ``assets/sounds/``: ``<valor>.wav``, salvo ``PARRY``, que es nuestro mp3
    (``Config.PARRY_SOUND``). Los WAV se grabaron una vez a partir de los efectos de la rama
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
