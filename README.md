# Distortium

Juego realizado para la **pc5-GameJAM** de Computación Gráfica.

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

### Controles básicos

- **Moverse**: `A` / `D` o flechas izquierda / derecha
- **Apuntar**: `W` / `S` o flechas arriba / abajo
- **Saltar**: `Espacio` o `Z` (`Abajo + Saltar` para bajar de plataformas)
- **Atacar**: Clic izquierdo o `X`
- **Parry**: Clic derecho o `C`
- **Salir**: `Esc`

## Arquitectura

El juego sigue una arquitectura modular desacoplada por responsabilidades:

- **Bucle principal (`Game`)**: implementa un *fixed timestep* (`Config.FIXED_DT = 1/120` s) para desacoplar la simulación física de la tasa de refresco (`Config.FPS = 60`), con renderizado una vez por frame.
- **Gestión de escenas (`SceneManager` + `GameFlow`)**: `GameFlow` actúa como *Mediator* entre escenas (`GameplayScene`), gestionando transiciones (`FadeTransition`), progresión entre niveles (`Progression`), políticas de muerte (`DeathPolicy`) y estado persistente (`GameSession`).
- **Niveles (`LevelRegistry`)**: catálogo basado en *Registry + Factory* que instancia niveles por nombre (`pasillo`, `piso1`, `jefe1`) y emite eventos de nivel (`ArenaLocked`, `CheckpointReached`, `LevelCompleted`, `PlayerDied`).
- **Renderizado (`RendererFactory`)**: abstracción sobre el backend gráfico configurable mediante `Config.RENDER_BACKEND`, soportando renderizado por software (`pygame`) y aceleración por GPU (`opengl`, OpenGL 3.3 Core con PyOpenGL).
- **Entidades, física y animación**: simulación de cuerpos y colisiones (`physics`), controlador y máquina de estados del jugador/enemigos (`entities`), esqueletos y clips de animación por huesos (`animation`), efectos visuales (`vfx`) y síntesis de audio (`audio`).

## Organización de carpetas

```text
distortium/
├── art_source/                 # Recursos gráficos fuente (ilustraciones, partes, SVGs)
├── assets/                     # Recursos procesados listos para el juego
│   ├── backgrounds/            # Fondos base
│   ├── layers/                 # Capas de parallax y atmósfera por nivel
│   ├── props/                  # Objetos del entorno
│   ├── sprites/                # Spritesheets y piezas de personajes/jefes
│   ├── tiles/                  # Tilesets de terreno
│   ├── ui/                     # Elementos de interfaz
│   └── vfx/                    # Hojas de efectos visuales
├── src/
│   └── distortium/
│       ├── __init__.py         # Punto de entrada `main()`
│       ├── __main__.py         # Ejecución vía `python -m distortium`
│       ├── game.py             # Ventana y bucle principal
│       ├── animation/          # Esqueletos, huesos, rigs, poses y clips
│       ├── audio/              # Síntesis de tonos y efectos de sonido
│       ├── bosses/             # Lógica de jefes y criaturas articuladas
│       ├── camera/             # Cámara y comportamientos de seguimiento/límites
│       ├── entities/           # Jugador, combate, parry, vida, resonancia y estados
│       ├── input/              # Mapeo de teclas y estado de entrada
│       ├── levels/             # Definición y registro de niveles y arenas
│       ├── physics/            # Cuerpos físicos y solver de colisiones
│       ├── render/             # Interfaz de renderizado y backends (Pygame / OpenGL)
│       ├── scenes/             # Escenas, transiciones y flujo de partida
│       ├── shared/             # Configuración (`Config`), gestión de assets y utilidades
│       ├── tools/              # Herramientas auxiliares (importación de assets)
│       ├── ui/                 # HUD provisional y sprites de interfaz
│       ├── vfx/                # Librería y atlas de efectos visuales
│       └── world/              # Fondos, suelo y estructura del mundo
├── pyproject.toml              # Metadatos del proyecto y dependencias
├── uv.lock                     # Versiones bloqueadas de dependencias
└── LICENSE                     # Licencia MIT
```

## Licencia

Este proyecto está bajo la [Licencia MIT](LICENSE).
