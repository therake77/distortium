'''El pack de arte de la rana (jefe 3) está completo y es el que espera su pelea.

En la rama original este test también comparaba las piezas con la imagen fuente de Gemini; esa imagen
no se trae al repo (solo las piezas ya recortadas), así que esa parte no se porta.
'''

from __future__ import annotations

import pygame

from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.shared.config import Config

FOLDER = "sprites/rana"
DIR = Config.ASSETS_DIR / FOLDER

PARTS = ("01_cabeza.png", "02_mandibula.png", "03_saco_vocal.png", "04_lengua.png", "05_cuerpo.png",
         "06_brazo_sup.png", "07_antebrazo_mano.png", "08_muslo.png", "09_espinilla.png", "10_pie.png")
POSES = ("idle", "salto_carga", "salto_aire", "lengua_anticipa", "lengua_golpe", "croar", "tapar_cielo", "de_espaldas")
FAR_BONES = ("brazo_sup_far", "antebrazo_mano_far", "muslo_far", "espinilla_far", "pie_far")


def test_rana_parts_match_json() -> None:
    pack = RigPackAdapter.load(FOLDER).pack
    assert tuple(pack.parts) == PARTS
    assert {path.name for path in (DIR / "partes").glob("*.png")} == set(PARTS)
    assert not (DIR / "fuente").exists()            # la imagen fuente de Gemini no entra al repo


def test_rana_hierarchy_and_poses() -> None:
    pack = RigPackAdapter.load(FOLDER).pack
    assert pack.orientation == "derecha (+X)"
    body = pack.bone("cuerpo")
    assert body.parent is None and body.part == "05_cuerpo.png"
    for bone_id in FAR_BONES:
        far = pack.bone(bone_id)
        assert far.tint is not None
        assert far.z < body.z                        # las extremidades lejanas van detrás del cuerpo
    assert set(POSES) <= set(pack.poses)


def test_rana_parts_are_cut_out() -> None:
    '''Cada pieza viene recortada sobre transparencia (esquinas vacías y contenido visible).'''
    for name in PARTS:
        part = pygame.image.load(DIR / "partes" / name)
        width, height = part.get_size()
        assert part.get_at((0, 0)).a == 0, name
        assert part.get_bounding_rect(min_alpha=1).width > width * 0.3, name
        assert height > 0


def test_rana_reference_sheets_present() -> None:
    for name in ("hoja_catalogo_piezas.png", "rana_ensamblado.png", "rana_esqueleto_preview.png"):
        sheet = pygame.image.load(DIR / "referencia" / name)
        assert sheet.get_bounding_rect(min_alpha=1).width > 100
