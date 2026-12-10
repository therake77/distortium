'''El pack de arte del cofre (jefe 2) está completo y es el que espera su pelea.'''

from __future__ import annotations

import pygame

from distortium.animation.rig_pack_adapter import RigPackAdapter
from distortium.shared.config import Config

FOLDER = "sprites/cofre"
DIR = Config.ASSETS_DIR / FOLDER

PARTS = {
    "01_tapa_cofre.png", "02_caja_cofre.png", "03_corona_ornamentos_f2.png", "04_dentadura_superior.png",
    "05_dentadura_inferior.png", "06_perla_opaca.png", "07_cojin_perla.png", "08_pata_del_muslo.png",
    "09_pata_del_espinilla.png", "10_garra_delantera.png", "11_pata_tras_muslo.png", "12_pata_tras_espinilla.png",
    "13_garra_trasera.png", "14_gema_rubi.png", "15_gema_esmeralda.png", "16_gema_zafiro.png", "17_destello_senuelo.png",
}
POSES = {"idle", "boca_abierta", "mordida_anticipa", "mordida_golpe", "lluvia_gemas", "fase2_corona"}


def test_cofre_parts_match_json() -> None:
    pack = RigPackAdapter.load(FOLDER).pack
    on_disk = {path.name for path in (DIR / "partes").glob("*.png")}
    assert on_disk == PARTS
    assert set(pack.parts) == PARTS


def test_cofre_metadata_hierarchy_and_poses() -> None:
    pack = RigPackAdapter.load(FOLDER).pack
    assert pack.character == "Jefe 2 - El Cofre (买椟还珠)"
    assert len(pack.bones) == 19
    assert pack.bone("box_root").parent is None
    assert pack.bone("pearl_weakpoint").part == "06_perla_opaca.png"
    assert pack.bone("front_thigh_far").tint == pack.bone("rear_paw_far").tint == (150, 145, 130)
    assert POSES <= set(pack.poses)


def test_cofre_pearl_is_opaque_matte() -> None:
    '''La perla (único punto débil) es el placeholder mate #CFC8B8 que documenta el README.'''
    pearl = pygame.image.load(DIR / "partes" / "06_perla_opaca.png")
    center = pearl.get_at((pearl.get_width() // 2, pearl.get_height() // 2))
    assert center.a == 255
    assert all(abs(channel - target) <= 20 for channel, target in zip(center[:3], (0xCF, 0xC8, 0xB8)))
    readme = (DIR / "README.txt").read_text(encoding="utf-8")
    assert "06_perla_opaca.png" in readme and "CFC8B8" in readme


def test_cofre_reference_sheets_present() -> None:
    for name in ("hoja_catalogo_piezas.png", "cofre_ensamblado.png", "cofre_esqueleto_preview.png"):
        sheet = pygame.image.load(DIR / "referencia" / name)
        assert sheet.get_bounding_rect(min_alpha=1).width > 100
