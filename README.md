# Distortium

Juego realizado para la **pc5-GameJAM** de Computación Gráfica.

Un profesor de oficina cruza un pasillo hasta un mundo de niebla donde los rumores toman forma. Su arma es un
diapasón: golpea, rebate los ataques con el parry y, con la Armonía llena, toca un acorde perfecto. Tres pisos,
cada uno con un jefe (el tigre, el cofre y la rana), y un modo Desafío para repetir cada pelea por separado.

## Requisitos

- Python `>= 3.13`
- [uv](https://docs.astral.sh/uv/) (gestor de paquetes y entorno virtual)
- Dependencias principales: `pygame >= 2.6.1`, `pyopengl >= 3.1.10`

## Ejecución

Instalar dependencias y crear el entorno virtual:

```bash
uv sync
```

Ejecutar el juego:

```bash
uv run distortium
```

Alternativamente, ejecutando el módulo directamente:

```bash
uv run python -m distortium
```

Correr las pruebas:

```bash
uv run pytest
```

### Controles

| Acción | Teclado / mouse |
| --- | --- |
| Moverse | `A` / `D` o flechas izquierda / derecha |
| Saltar | `Espacio` o `Z` |
| Atacar | Clic izquierdo o `X` |
| Parry | Clic derecho o `C` |
| Dash | `Shift` izquierdo o `V` |
| Lanzar el diapasón (boomerang) | `F` |
| Acorde perfecto | `E`, `B` o botón central del mouse |
| Pausa / volver | `Esc` |

En los menús y las viñetas, `Enter`, `Espacio`, `Z` o el clic izquierdo aceptan y `Esc` vuelve (en las viñetas,
salta la secuencia). Las teclas están definidas en `Config` (`KEYS_*` y `MOUSE_*`) y se pueden cambiar sin tocar el
resto del código.

## Modos de juego

- **Historia**: la introducción en viñetas, los tres pisos (`piso1`, `piso2`, `piso3`; cada uno termina en la arena
  de su jefe) y el final. Si el profesor muere, la pantalla de derrota deja reintentar desde el último punto de control.
  En el pasillo del piso 1, unos carteles enseñan los controles a medida que el profesor avanza (moverse, atacar, la
  onda, el dash, rebatir y la Armonía); las teclas que muestran salen de `Config`.
- **Desafío**: cada jefe suelto en su arena (`jefe1`, `jefe2`, `jefe3`), con tiempo, golpes recibidos y récords guardados.

### Cinemáticas

La introducción (la noche) y el final (la mañana siguiente) se cuentan en viñetas a pantalla completa, con un
narrador en tercera persona. Cada viñeta es una ilustración con un movimiento de cámara (acercarse o deslizarse) y
efectos encima: brillos que siguen a la cámara, niebla, partículas y un destello. Cada plano es un objeto
(`CinematicShot`, en `src/distortium/scenes/cinematics/`) armado con capas reutilizables. Las ilustraciones están en
`assets/vignettes/intro/` y `assets/vignettes/final/`; si falta algo de un plano, la viñeta se ve con su imagen quieta.
Al vencer a la rana, la luna rota del fondo resplandece y su luz se traga el mapa: ese resplandor lleva de la pelea a las viñetas de la mañana.

## Arquitectura

El juego sigue una arquitectura modular desacoplada por responsabilidades:

- **Bucle principal (`Game`)**: implementa un *fixed timestep* (`Config.FIXED_DT = 1/120` s) para desacoplar la simulación física de la tasa de refresco (`Config.FPS = 60`), con renderizado una vez por frame.
- **Gestión de escenas (`SceneManager` + `GameFlow`)**: `GameFlow` actúa como *Mediator* entre las escenas (menú, viñetas, juego, pausa, derrota, final, desafíos), gestionando transiciones (`FadeTransition`), la progresión entre pisos (`Progression`), los modos de juego (`StoryMode` y `ChallengeMode`), las políticas de muerte (`DeathPolicy`) y el estado de la partida (`GameSession`).
- **Niveles (`LevelRegistry`)**: catálogo basado en *Registry + Factory* que instancia niveles por nombre (`piso1`, `piso2`, `piso3`, `jefe1`, `jefe2`, `jefe3`) y emite eventos de nivel (`ArenaLocked`, `CheckpointReached`, `BossDefeated`, `LevelCompleted`, `PlayerDied`).
- **Renderizado (`RendererFactory`)**: abstracción sobre el backend gráfico configurable mediante `Config.RENDER_BACKEND`, soportando renderizado por software (`pygame`) y aceleración por GPU (`opengl`, OpenGL 3.3 Core con PyOpenGL). Todo se dibuja con imágenes (PNG en `assets/`); el texto pasa por `TextCache`.
- **Entidades, física y animación**: simulación de cuerpos y colisiones (`physics`), controlador del jugador y combate (`entities`: ataque, parry, dash, Armonía y acorde perfecto), esqueletos y clips de animación por huesos (`animation`), jefes articulados (`bosses`), efectos y partículas (`vfx`) y audio (`audio`: efectos sintetizados, sonidos y música de fondo).
- **Cinemáticas (`scenes/cinematics`)**: planos 2.5D como *Strategy* (`CinematicShot`) compuestos por capas (`CinematicLayer`), que `VignetteScene` dibuja a pantalla completa en cada viñeta.

## Organización de carpetas

```text
distortium/
├── art_source/                 # Recursos gráficos fuente (ilustraciones, partes)
├── assets/                     # Recursos procesados listos para el juego
│   ├── fonts/                  # Fuentes de la interfaz (Spectral y Noto Serif SC recortada, OFL)
│   ├── layers/                 # Capas de parallax y atmósfera por piso
│   ├── sounds/                 # Efectos de sonido
│   ├── soundtrack/             # Música de fondo
│   ├── sprites/                # Piezas de personajes y jefes
│   ├── tiles/                  # Tilesets de terreno
│   ├── ui/                     # Interfaz: marcos, teclas, iconos del HUD y ornamentos
│   ├── vfx/                    # Efectos visuales y partículas
│   └── vignettes/              # Viñetas de la historia: intro/, final/ y efectos/
├── src/
│   └── distortium/
│       ├── __init__.py         # Punto de entrada `main()`
│       ├── __main__.py         # Ejecución vía `python -m distortium`
│       ├── game.py             # Ventana y bucle principal
│       ├── animation/          # Esqueletos, huesos, rigs, poses y clips
│       ├── audio/              # Efectos, sonidos y música de fondo
│       ├── bosses/             # Jefes: el tigre, el cofre y la rana
│       ├── camera/             # Cámara y comportamientos de seguimiento/límites
│       ├── challenges/         # Modo Desafío: catálogo, estadísticas y récords
│       ├── entities/           # Jugador, combate, parry, dash, Armonía y estados
│       ├── input/              # Mapeo de teclas y estado de entrada
│       ├── levels/             # Pisos, arenas y registro de niveles
│       ├── physics/            # Cuerpos físicos y solver de colisiones
│       ├── render/             # Interfaz de renderizado y backends (Pygame / OpenGL)
│       ├── scenes/             # Escenas, transiciones, flujo de partida y cinemáticas
│       ├── shared/             # Configuración (`Config`), gestión de assets y utilidades
│       ├── tools/              # Herramientas auxiliares (importación de assets, paquetes de rig)
│       ├── tutorial/           # Carteles del tutorial del piso 1
│       ├── ui/                 # HUD (widgets), menús, botones, marcos y ayudas de teclas
│       ├── vfx/                # Librería de efectos visuales y partículas
│       └── world/              # Fondos, suelo y estructura del mundo
├── tests/                      # Pruebas (`uv run pytest`)
├── pyproject.toml              # Metadatos del proyecto y dependencias
├── uv.lock                     # Versiones bloqueadas de dependencias
└── LICENSE                     # Licencia MIT
```

## Licencia

Este proyecto está bajo la [Licencia MIT](LICENSE).
