from dataclasses import dataclass

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class FloorPalette:
    '''Paleta cromática de un piso según la dirección de arte del proyecto.'''

    floor_id: int
    name: str
    sky_top: RGB
    sky_mid: RGB
    sky_horizon: RGB
    fog: RGB
    l0: RGB
    l1: RGB
    l2: RGB
    l3: RGB
    l4: RGB
    ground_tint: RGB
    accent: RGB


FLOOR_1: FloorPalette = FloorPalette(
    floor_id=1,
    name="piso_1_tigre",
    sky_top=(14, 12, 18),
    sky_mid=(0x6E, 0x68, 0x78),
    sky_horizon=(0xE8, 0xE2, 0xD6),
    fog=(0xE8, 0xE2, 0xD6),
    l0=(0, 0, 0),
    l1=(0x2A, 0x24, 0x30),
    l2=(0x54, 0x4E, 0x55),
    l3=(0x80, 0x7A, 0x7B),
    l4=(0xAF, 0xA9, 0xA4),
    ground_tint=(0, 0, 0),
    accent=(0xC8, 0x37, 0x2D),
)

FLOOR_2: FloorPalette = FloorPalette(
    floor_id=2,
    name="piso_2_cofre",
    sky_top=(10, 18, 16),
    sky_mid=(38, 66, 56),
    sky_horizon=(172, 162, 118),
    fog=(214, 206, 168),
    l0=(0, 0, 0),
    l1=(22, 30, 26),
    l2=(54, 72, 58),
    l3=(108, 114, 76),
    l4=(166, 152, 102),
    ground_tint=(14, 20, 17),
    accent=(0xCF, 0xC8, 0xB8),
)

FLOOR_3: FloorPalette = FloorPalette(
    floor_id=3,
    name="piso_3_rana",
    sky_top=(8, 10, 26),
    sky_mid=(34, 26, 68),
    sky_horizon=(108, 92, 146),
    fog=(178, 168, 212),
    l0=(0, 0, 0),
    l1=(18, 16, 36),
    l2=(42, 36, 74),
    l3=(78, 64, 116),
    l4=(122, 108, 156),
    ground_tint=(12, 10, 24),
    accent=(0xFF, 0xF6, 0xD8),
)

FLOOR_PALETTES: dict[int, FloorPalette] = {
    1: FLOOR_1,
    2: FLOOR_2,
    3: FLOOR_3,
}


def palette_for(floor_id: int) -> FloorPalette:
    '''Devuelve la paleta definida para ``floor_id`` (1, 2 o 3).'''
    palette = FLOOR_PALETTES.get(floor_id)
    if palette is None:
        raise ValueError(f"Piso desconocido para paleta procedural: {floor_id}")
    return palette
