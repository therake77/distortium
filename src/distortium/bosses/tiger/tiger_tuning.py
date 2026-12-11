class TigerTuning:
    '''Números de balance del jefe 1 (三人成虎), todos juntos para ajustarlos sin buscar en el código.

    Tiempos en segundos, distancias en píxeles del mundo, velocidades en px/s. Duración objetivo de
    la pelea: 60-90 s (temp/jefes.md, Alcance).

    Ritmo de combate-rápido (a prueba): menos vida (40), acecho más corto y anticipaciones ~20 % más
    rápidas, igual que la transición; las figuras aguantan 2 golpes. La hitbox sigue siendo la de main
    (``BODY_SIZE`` 210 de ancho): la de la rama (136) estaba medida para su arte nuevo del tigre, que no
    se usa. Con el aviso del ojo (``GLINT_LEAD``) casi tan largo como la anticipación del zarpazo, el
    destello sale apenas el tigre empieza a alzarse.
    '''

    # ------------------------------------------------------------------ tigre: vida
    MAX_HEALTH : int = 40                   # combate-rápido (antes 64)
    PHASE_TWO_AT : float = 0.5              # fracción de vida en la que cae y empieza la transición
    HURT_FLICKER : float = 0.18             # s que parpadea (se deshace) al recibir un golpe

    # ------------------------------------------------------------------ tigre: movimiento
    HEIGHT : float = 190.0                  # alto en pantalla de la silueta de pie (~3x el profesor)
    BODY_SIZE : tuple[int, int] = (210, 140)   # hitbox de física y de daño (de pie)
    LYING_HURTBOX_HEIGHT : int = 70
    WALK_SPEED : float = 120.0
    STALK_TIME : tuple[float, float] = (0.35, 0.7)  # pausa (acechando) entre ataques, al azar en el rango (antes 0,55-1,1)

    # ------------------------------------------------------------------ ataque: zarpazo
    SWIPE_RANGE : float = 200.0             # distancia horizontal entre centros para elegir el zarpazo
    SWIPE_WINDUP : float = 0.45             # anticipación: se alza con la garra arriba y la boca abierta (antes 0,55)
    SWIPE_ACTIVE : float = 0.14
    SWIPE_RECOVER : float = 0.7             # ventana para castigar
    SWIPE_REACH : tuple[int, int] = (155, 130)   # hitbox delante del tigre (ancho, alto); 60 px se meten en el cuerpo
    SWIPE_DAMAGE : int = 1
    SWIPE_KNOCKBACK : tuple[float, float] = (420.0, 320.0)

    # ------------------------------------------------------------------ ataque: embestida
    CHARGE_MIN_DISTANCE : float = 380.0     # más lejos que esto, prefiere embestir
    CHARGE_WINDUP : float = 0.6             # se agacha, cola arriba, temblando (antes 0,75)
    CHARGE_SPEED : float = 640.0
    CHARGE_MAX_TIME : float = 1.8
    CHARGE_OVERSHOOT : float = 260.0        # sigue de largo esta distancia después de pasar al jugador
    CHARGE_HEIGHT : int = 80                # la embestida es baja: se puede saltar por encima
    CHARGE_RECOVER : float = 0.55
    CHARGE_WALL_STUN : float = 1.1          # si choca contra el borde queda aturdido
    CHARGE_DAMAGE : int = 1
    CHARGE_KNOCKBACK : tuple[float, float] = (520.0, 360.0)

    # ------------------------------------------------------------------ ataque: salto
    POUNCE_WINDUP : float = 0.48            # antes 0,6
    POUNCE_JUMP_SPEED : float = 950.0       # velocidad vertical al despegar
    POUNCE_RECOVER : float = 0.6
    POUNCE_DAMAGE : int = 1
    POUNCE_KNOCKBACK : tuple[float, float] = (460.0, 300.0)
    POUNCE_CHANCE : float = 0.35            # probabilidad de saltar en vez de zarpazo/embestida

    # ------------------------------------------------------------------ rebatido
    PARRY_STUN : float = 1.7                # aturdido tras un parry: ventana grande para castigar

    # ------------------------------------------------------------------ aviso en los ojos (inspirado en ZZZ)
    # Antes de cada ataque le destellan los ojos. Dorado: se puede rebatir (zarpazos). Rojo: no se puede
    # (embestida: saltarla; salto: alejarse). El destello sale GLINT_LEAD s antes de que el golpe dañe.
    GLINT_LEAD : float = 0.42               # con PARRY_WINDOW 0,26: el parry entra apretando entre 0,16 y 0,42 s después del destello
    GLINT_TIME : float = 0.34
    GLINT_SIZE : float = 84.0               # las puntas salen de la cabeza: se leen sobre el fondo oscuro
    GLINT_PARRY : tuple[int, int, int] = (255, 214, 120)     # dorado pálido
    GLINT_DANGER : tuple[int, int, int] = (236, 44, 40)

    # ------------------------------------------------------------------ feedback (ver ``TigerFeedback``)
    CLAW_SIZE : float = 190.0               # ancho del zarpazo que se ve delante de la garra
    CLAW_TIME : float = 0.24
    CLAW_HIT_SIZE : float = 120.0           # el destello donde el zarpazo acierta
    CLAW_HIT_TIME : float = 0.2
    CLAW_RECOIL : tuple[float, float] = (640.0, 240.0)  # retroceso del jugador al acertarle el zarpazo (mayor que el golpe)
    CLAW_RECOIL_TIME : float = 0.28
    SPEED_LINES_TIME : float = 0.45
    GROUND_WAVE_SIZE : float = 300.0
    GROUND_WAVE_TIME : float = 0.5
    GROUND_CRACK_SIZE : float = 240.0
    GROUND_CRACK_TIME : float = 1.1

    # ------------------------------------------------------------------ transición
    RETREAT_JUMP_SPEED : float = 800.0      # salto al centro de la arena al llegar a la mitad
    COLLAPSE_TIME : float = 0.77            # antes 1,1
    ROAR_DELAY : float = 0.25               # antes 0,35
    ROAR_TIME : float = 0.98                # mientras dura, empuja al jugador hacia el borde (antes 1,4)
    ROAR_PUSH_SPEED : float = 720.0
    ROAR_WAVE_SPEED : float = 1300.0         # velocidad del frente de la onda: empuja al jugador cuando lo alcanza
    PILLAR_RISE_DELAY : float = 0.42        # desde el inicio del rugido (antes 0,6)
    PILLAR_RISE_TIME : float = 1.26         # antes 1,8
    PILLAR_STAGGER : float = 0.25           # cada pilar empieza un poco después del anterior (antes 0,35)

    # ------------------------------------------------------------------ fase 2
    # El tigre queda rendido e inerte (no ataca). La fase dura WHISPER_TIME s; al terminar, cada figura que
    # siga viva le devuelve RESTORE_PER_VOICE de su vida total (las tres: vuelve lleno) y se levanta. Si
    # cayeron las tres antes, se levanta con la mitad y ya no hay otra fase 2: se pelea hasta el final.
    WHISPER_TIME : float = 20.0
    RESTORE_PER_VOICE : float = 1 / 6

    # ------------------------------------------------------------------ figuras que susurran
    FIGURE_HEALTH : int = 2                 # golpes que aguanta cada figura (antes 3)
    FIGURE_REST_HEIGHT : float = 68.0       # alto de la figura erguida (pose de reposo); agachada mide ~50, algo menos que el profesor (~58)
    FIGURE_BODY : tuple[int, int] = (34, 46)
    WAVE_INTERVAL : float = 4.5             # s entre susurros de una misma figura
    WAVE_RANGE : float = 560.0              # solo susurra hacia el jugador si está a menos de esto
    WAVE_FIRST_DELAY : float = 1.2          # el primero, tras terminar de subir (escalonado por figura)
    WAVE_SPEED : float = 150.0
    WAVE_LIFETIME : float = 5.0
    WAVE_RADIUS : float = 22.0              # radio del dibujo
    WAVE_HIT_RADIUS : float = 16.0          # radio con el que empuja (algo menor: perdona los roces)
    WAVE_PUSH : tuple[float, float] = (260.0, 160.0)
    WAVE_PUSH_TIME : float = 0.22
    WAVE_DAMAGE : int = 0                   # solo empujan

    # ------------------------------------------------------------------ regeneración completa / final
    PILLAR_LOWER_TIME : float = 1.3
    RISE_TIME : float = 1.2                 # el tigre se levanta y vuelve la fase 1
    DISSOLVE_TIME : float = 2.6             # se deshace en niebla: fin de la pelea
