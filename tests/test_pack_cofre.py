from __future__ import annotations

import pygame
import pytest
from pygame import Vector2

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.rig_pack.validate import main as validate_main
from distortium.tools.rig_pack.validate import validate_pack

COFRE_DIR = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe2_Cofre"
COFRE_JSON = COFRE_DIR / "rig_cofre.json"

EXPECTED_PARTS = {
    "01_tapa_cofre.png",
    "02_caja_cofre.png",
    "03_corona_ornamentos_f2.png",
    "04_dentadura_superior.png",
    "05_dentadura_inferior.png",
    "06_perla_opaca.png",
    "07_cojin_perla.png",
    "08_pata_del_muslo.png",
    "09_pata_del_espinilla.png",
    "10_garra_delantera.png",
    "11_pata_tras_muslo.png",
    "12_pata_tras_espinilla.png",
    "13_garra_trasera.png",
    "14_gema_rubi.png",
    "15_gema_esmeralda.png",
    "16_gema_zafiro.png",
    "17_destello_senuelo.png",
}

REMOVED_FROG_PARTS = {
    "17_gema_topacio.png",
    "18_gema_amatista.png",
    "19_orbe_senuelo.png",
    "20_destello_senuelo.png",
    "21_onda_resonancia_perla.png",
}


def test_cofre_pack_validates_and_has_no_frog_pieces() -> None:
    assert validate_pack(COFRE_DIR) == []
    assert validate_main(["validate", str(COFRE_DIR)]) == 0

    pack = RigPack.load(COFRE_JSON)
    partes_dir = COFRE_DIR / "partes"
    actual_pngs = {path.name for path in partes_dir.glob("*.png")}

    assert actual_pngs == EXPECTED_PARTS
    assert set(pack.partes.keys()) == EXPECTED_PARTS
    assert actual_pngs.isdisjoint(REMOVED_FROG_PARTS)


def test_cofre_pack_metadata_pearl_and_hierarchy() -> None:
    pack = RigPack.load(COFRE_JSON)
    assert pack.personaje == "Jefe 2 - El Cofre (买椟还珠)"
    assert pack.orientacion_base == "derecha (+X)"
    assert len(pack.jerarquia_huesos) == 19

    by_id = {bone.id: bone for bone in pack.jerarquia_huesos}
    assert by_id["box_root"].padre is None
    assert by_id["pearl_weakpoint"].parte == "06_perla_opaca.png"
    assert by_id["front_thigh_far"].tinte_profundidad == (150, 145, 130)
    assert by_id["rear_paw_far"].tinte_profundidad == (150, 145, 130)

    expected_poses = {
        "idle",
        "boca_abierta",
        "mordida_anticipa",
        "mordida_golpe",
        "lluvia_gemas",
        "fase2_corona",
    }
    assert expected_poses.issubset(pack.poses_referencia_grados.keys())

    pearl = pygame.image.load(COFRE_DIR / "partes" / "06_perla_opaca.png")
    center_color = pearl.get_at((pearl.get_width() // 2, pearl.get_height() // 2))
    assert center_color.a == 255
    assert abs(center_color.r - 207) <= 20
    assert abs(center_color.g - 200) <= 20
    assert abs(center_color.b - 184) <= 20

    readme = (COFRE_DIR / "README.txt").read_text(encoding="utf-8")
    assert "06_perla_opaca.png" in readme
    assert "CFC8B8" in readme
    assert "placeholder" in readme.lower()


def test_cofre_skeleton_joints_and_poses(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        pack = RigPack.load(COFRE_JSON)
        rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe2_Cofre/partes/")
        skeleton = Skeleton.load(rig, AssetManager(Config.ASSETS_DIR), 240.0)
        assert skeleton.height == pytest.approx(240.0, abs=4.0)
        assert len(skeleton.bones) == 19

        lib = PoseLibrary(pack)
        for pose_name in pack.poses_referencia_grados:
            pose = lib.pose(pose_name, grounded=1.0)
            placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
            for bone in skeleton.bones:
                if bone.parent is None:
                    continue
                parent_name = bone.parent.spec.name
                expected_pivot: Vector2 = skeleton.punto(pose, parent_name, bone.spec.anchor)
                actual_pivot = placements[bone.spec.name].pivot
                assert (actual_pivot - expected_pivot).length() <= 2.0

        idle_lid = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("idle"))}.get("lid")
        open_lid = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("boca_abierta"))}.get("lid")
        bite_lid = {p.bone.spec.name: p for p in skeleton.solve(lib.pose("mordida_golpe"))}.get("lid")
        assert idle_lid is not None and open_lid is not None and bite_lid is not None
        assert open_lid.angle > idle_lid.angle
        assert bite_lid.angle < idle_lid.angle
    finally:
        pygame.quit()


def test_cofre_reference_sheets_exist_and_non_empty() -> None:
    ref_dir = COFRE_DIR / "referencia"
    for name in ("hoja_catalogo_piezas.png", "cofre_ensamblado.png", "cofre_esqueleto_preview.png"):
        path = ref_dir / name
        assert path.is_file()
        surf = pygame.image.load(path)
        assert surf.get_bounding_rect(min_alpha=1).width > 100
