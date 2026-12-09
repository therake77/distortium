class TigerTuning:
    '''Números de balance del jefe 1 (三人成虎), todos juntos para ajustarlos sin buscar en el código.

    Tiempos en segundos, distancias en píxeles del mundo, velocidades en px/s. Duración objetivo de
    la pelea: 60-90 s (temp/jefes.md, Alcance). Con estos valores la fase 1 pide 32 de daño (~24
    estocadas: cada tercer golpe encadenado suma la onda de la resonancia) y en la fase 2 el tigre tarda
    ~27 s en regenerarse con las tres voces: ~8 s por pilar. Un bot que juega solo gana en ~50-65 s;
    una persona, más cauta, debería tardar 60-90 s.
    '''

    # ------------------------------------------------------------------ tigre: vida
    MAX_HEALTH : int = 64
    PHASE_TWO_AT : float = 0.5              # fracción de vida en la que cae y empieza la transición
    HURT_FLICKER : float = 0.18             # s que parpadea (se deshace) al recibir un golpe

    # ------------------------------------------------------------------ tigre: movimiento
    HEIGHT : float = 190.0                  # alto en pantalla de la silueta de pie (~3x el profesor)
    BODY_SIZE : tuple[int, int] = (210, 140)   # hitbox de física y de daño (de pie)
    LYING_HURTBOX_HEIGHT : int = 70
    WALK_SPEED : float = 120.0
    STALK_TIME : tuple[float, float] = (0.55, 1.1)  # pausa (acechando) entre ataques, al azar en el rango

    # ------------------------------------------------------------------ ataque: zarpazo
    SWIPE_RANGE : float = 200.0             # distancia horizontal entre centros para elegir el zarpazo
    SWIPE_WINDUP : float = 0.55             # anticipación: se alza con la garra arriba y la boca abierta
    SWIPE_ACTIVE : float = 0.14
    SWIPE_RECOVER : float = 0.7             # ventana para castigar
    SWIPE_REACH : tuple[int, int] = (155, 130)   # hitbox delante del tigre (ancho, alto); 60 px se meten en el cuerpo
    SWIPE_DAMAGE : int = 1
    SWIPE_KNOCKBACK : tuple[float, float] = (420.0, 320.0)

    # ------------------------------------------------------------------ ataque: embestida
    CHARGE_MIN_DISTANCE : float = 380.0     # más lejos que esto, prefiere embestir
    CHARGE_WINDUP : float = 0.75            # se agacha, cola arriba, temblando
    CHARGE_SPEED : float = 640.0
    CHARGE_MAX_TIME : float = 1.8
    CHARGE_OVERSHOOT : float = 260.0        # sigue de largo esta distancia después de pasar al jugador
    CHARGE_HEIGHT : int = 80                # la embestida es baja: se puede saltar por encima
    CHARGE_RECOVER : float = 0.55
    CHARGE_WALL_STUN : float = 1.1          # si choca contra el borde queda aturdido
    CHARGE_DAMAGE : int = 1
    CHARGE_KNOCKBACK : tuple[float, float] = (520.0, 360.0)

    # ------------------------------------------------------------------ ataque: salto
    POUNCE_WINDUP : float = 0.6
    POUNCE_JUMP_SPEED : float = 950.0       # velocidad vertical al despegar
    POUNCE_RECOVER : float = 0.6
    POUNCE_DAMAGE : int = 1
    POUNCE_KNOCKBACK : tuple[float, float] = (460.0, 300.0)
    POUNCE_CHANCE : float = 0.35            # probabilidad de saltar en vez de zarpazo/embestida

    # ------------------------------------------------------------------ rebatido
    PARRY_STUN : float = 1.7                # aturdido tras un parry: ventana grande para castigar

    # ------------------------------------------------------------------ transición
    RETREAT_JUMP_SPEED : float = 800.0      # salto al centro de la arena al llegar a la mitad
    COLLAPSE_TIME : float = 1.1
    ROAR_DELAY : float = 0.35
    ROAR_TIME : float = 1.4                 # mientras dura, empuja al jugador hacia el borde
    ROAR_PUSH_SPEED : float = 720.0
    ROAR_WAVE_SPEED : float = 1300.0         # velocidad del frente de la onda: empuja al jugador cuando lo alcanza
    PILLAR_RISE_DELAY : float = 0.6         # desde el inicio del rugido
    PILLAR_RISE_TIME : float = 1.8
    PILLAR_STAGGER : float = 0.35           # cada pilar empieza un poco después del anterior

    # ------------------------------------------------------------------ fase 2
    REGEN_PER_VOICE : float = 0.4           # vida por segundo que suma cada figura viva
    MIN_VOICES_TO_HEAL : int = 1            # 2: "con una sola voz nadie le cree" (regla del refrán)
    LYING_SWIPE_RANGE : float = 240.0       # distancia horizontal al centro del tigre tendido
    LYING_SWIPE_FLOOR_BAND : float = 90.0   # solo si los pies del jugador están a menos de esto del suelo
    LYING_SWIPE_WINDUP : float = 0.5
    LYING_SWIPE_ACTIVE : float = 0.14
    LYING_SWIPE_RECOVER : float = 0.5
    LYING_SWIPE_COOLDOWN : float = 1.4
    LYING_SWIPE_REACH : tuple[int, int] = (190, 100)

    # ------------------------------------------------------------------ figuras que susurran
    FIGURE_HEALTH : int = 3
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
