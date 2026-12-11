from typing import override

from pygame import Surface, Vector2

from distortium.render.renderer import Color, Renderer
from distortium.world.background.background_layer import BackgroundLayer


class PresenceLayer(BackgroundLayer):
    '''Una silueta que solo se ve de lejos: las "presencias" del fondo.

    Se ve entera mientras está lejos del centro de la pantalla y se desvanece a medida que el
    centro se le acerca. Como la cámara sigue al jugador, el efecto es que la figura deja de estar
    ahí cuando el jugador va hacia ella (los tigres en la niebla del piso 1, ver
    temp/contexto_gemini.md).

    ``position``: esquina superior izquierda con la cámara en (0, 0). ``parallax`` como en
    ``ImageLayer``. ``near`` y ``far``: distancia horizontal en píxeles de pantalla entre el centro
    de la figura y el centro de la pantalla; por debajo de ``near`` es invisible y por encima de
    ``far`` se ve con la opacidad completa (``tint`` y su alfa, si lo trae).
    '''

    # La opacidad se redondea a pasos: el backend pygame guarda en caché cada combinación de
    # tinte y alfa, y así no genera una copia nueva por cada frame del desvanecimiento
    ALPHA_STEP : int = 15

    image : Surface
    position : Vector2
    parallax : Vector2
    tint : Color | None
    near : float
    far : float
    flip_x : bool

    def __init__(
            self,
            image : Surface,
            position : Vector2,
            parallax : Vector2 | None = None,
            tint : Color | None = None,
            near : float = 60.0,
            far : float = 260.0,
            flip_x : bool = False
        ) -> None:
        super().__init__()
        if far <= near:
            raise ValueError("'far' debe ser mayor que 'near'")
        self.image = image
        # Copias propias: evita que varias capas compartan (y modifiquen) el mismo Vector2
        self.position = Vector2(position)
        self.parallax = Vector2(parallax) if parallax is not None else Vector2(0.5, 0.5)
        self.tint = tint
        self.near = near
        self.far = far
        self.flip_x = flip_x

    @override
    def update(self, dt : float) -> None:
        pass

    @override
    def draw(self, renderer : Renderer, camera_offset : Vector2) -> None:
        screen = self.position - camera_offset.elementwise() * self.parallax
        w, h = self.image.get_size()
        logical = renderer.logical_size
        if screen.x >= logical.x or screen.x + w <= 0 or screen.y >= logical.y or screen.y + h <= 0:
            return
        alpha = self._alpha(abs(screen.x + w / 2 - logical.x / 2))
        if alpha > 0:
            renderer.draw(self.image, Vector2(int(screen.x), int(screen.y)),
                          alpha=alpha, tint=self.tint, flip_x=self.flip_x)

    def _alpha(self, distance : float) -> int:
        '''Opacidad (0-255) según la distancia al centro, con una curva suave (smoothstep).'''
        k = min(max((distance - self.near) / (self.far - self.near), 0.0), 1.0)
        k = k * k * (3 - 2 * k)
        return round(k * 255 / self.ALPHA_STEP) * self.ALPHA_STEP if k < 1 else 255
