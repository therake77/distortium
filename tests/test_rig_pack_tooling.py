from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pygame
import pytest

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.asset_import.cli import AssetImportCli
from distortium.tools.asset_import.keyers import BackdropKeyer, GlowSplitter
from distortium.tools.rig_pack.pack_spec import PackSpec
from distortium.tools.rig_pack.pack_writer import PackWriter
from distortium.tools.rig_pack.reference_sheets import generate_reference_sheets
from distortium.tools.rig_pack.validate import main as validate_main
from distortium.tools.rig_pack.validate import validate_pack

TIGRE_DIR = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1_Tigre"
SUSURRANTE_DIR = Config.ASSETS_DIR / "sprites/new/Distortium_Jefe1b_Susurrante"


def _make_minimal_pack(root: Path, name: str = "mini") -> Path:
    partes = root / "partes"
    partes.mkdir(parents=True, exist_ok=True)
    body = pygame.Surface((40, 40), pygame.SRCALPHA)
    body.fill((0, 0, 0, 0))
    pygame.draw.rect(body, (120, 120, 130, 255), (4, 4, 32, 32))
    pygame.image.save(body, partes / "01_cuerpo.png")

    arm = pygame.Surface((30, 16), pygame.SRCALPHA)
    arm.fill((0, 0, 0, 0))
    pygame.draw.rect(arm, (160, 70, 70, 255), (2, 2, 26, 12))
    pygame.image.save(arm, partes / "02_brazo.png")

    spec = PackSpec.from_dict(
        {
            "personaje": "Mini Test",
            "orientacion_base": "derecha (+X)",
            "partes": {
                "01_cuerpo.png": {
                    "ancho_px": 40,
                    "alto_px": 40,
                    "pivote_norm": [0.5, 0.5],
                    "pivote_px": [20, 20],
                },
                "02_brazo.png": {
                    "ancho_px": 30,
                    "alto_px": 16,
                    "pivote_norm": [0.2, 0.5],
                    "pivote_px": [6, 8],
                },
            },
            "jerarquia_huesos": [
                {
                    "id": "root",
                    "parte": "01_cuerpo.png",
                    "padre": None,
                    "z_order": 1,
                    "anclaje_padre_norm": None,
                },
                {
                    "id": "arm",
                    "parte": "02_brazo.png",
                    "padre": "root",
                    "z_order": 2,
                    "anclaje_padre_norm": [0.75, 0.4],
                },
            ],
            "poses_referencia_grados": {
                "idle": {"root": 0, "arm": 15},
                "attack": {"root": 8, "arm": -45},
            },
        }
    )
    PackWriter.write_pack(spec, root, name)
    return root


def test_backdrop_keyer_preserves_gray_interior_and_alpha() -> None:
    surface = pygame.Surface((64, 64), pygame.SRCALPHA)
    surface.fill((232, 230, 228, 255))
    surface.set_at((0, 0), (238, 235, 232, 255))
    surface.set_at((63, 63), (225, 224, 222, 255))

    pygame.draw.rect(surface, (18, 18, 22, 255), (14, 14, 36, 36), width=3)
    pygame.draw.rect(surface, (230, 228, 226, 255), (17, 17, 30, 30))
    pygame.draw.rect(surface, (180, 40, 40, 255), (24, 24, 16, 16))

    keyed = BackdropKeyer(tolerance=24.0).key(surface).base

    assert keyed.get_at((2, 2)) == (0, 0, 0, 0)
    assert keyed.get_at((60, 60)) == (0, 0, 0, 0)
    assert keyed.get_at((20, 20)) == (230, 228, 226, 255)
    assert keyed.get_at((30, 30)) == (180, 40, 40, 255)
    assert keyed.get_at((16, 16)) == (18, 18, 22, 255)


def test_backdrop_keyer_softens_border_and_low_halo() -> None:
    high_res = pygame.Surface((160, 160), pygame.SRCALPHA)
    high_res.fill((236, 236, 236, 255))
    pygame.draw.circle(high_res, (24, 24, 28, 255), (80, 80), 48)
    pygame.draw.circle(high_res, (160, 155, 150, 255), (80, 80), 36)
    surface = pygame.transform.smoothscale(high_res, (80, 80))

    keyed = BackdropKeyer(tolerance=24.0).key(surface).base

    border_alphas = []
    halo_pixels = 0
    total_pixels = 80 * 80
    for y in range(80):
        for x in range(80):
            r, g, b, a = keyed.get_at((x, y))
            if 0 < a < 255:
                border_alphas.append(a)
            if a == 255:
                assert (r, g, b) == surface.get_at((x, y))[:3]
            if a > 0 and abs(r - 236) < 20 and abs(g - 236) < 20 and abs(b - 236) < 20:
                halo_pixels += 1

    assert len(border_alphas) > 0
    assert halo_pixels / total_pixels < 0.01


def test_backdrop_keyer_cli_registered() -> None:
    assert "backdrop" in AssetImportCli.KEYERS
    args = AssetImportCli.parser().parse_args(["in.png", "out.png", "--keyer", "backdrop"])
    importer = AssetImportCli.build(args)
    assert isinstance(importer.keyer, BackdropKeyer)


def test_glow_splitter_separates_blue_glow_and_preserves_aa() -> None:
    surface = pygame.Surface((16, 4), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))
    surface.set_at((0, 0), (120, 110, 100, 255))
    surface.set_at((1, 0), (0, 60, 240, 255))
    surface.set_at((2, 0), (100, 130, 230, 255))
    surface.set_at((3, 0), (40, 80, 116, 255))

    clean_base, glow_surface = GlowSplitter(threshold=24, feather=24).split(surface)

    assert clean_base.get_size() == surface.get_size()
    assert glow_surface.get_size() == surface.get_size()

    assert clean_base.get_at((0, 0)) == (120, 110, 100, 255)
    assert glow_surface.get_at((0, 0)) == (0, 0, 0, 0)

    assert clean_base.get_at((1, 0)) == (0, 0, 0, 0)
    glow_pure = glow_surface.get_at((1, 0))
    assert glow_pure.a == 255
    assert glow_pure.b > glow_pure.g >= glow_pure.r

    base_over = clean_base.get_at((2, 0))
    glow_over = glow_surface.get_at((2, 0))
    assert base_over.a == 255
    assert base_over.b <= max(base_over.r, base_over.g) + 24
    assert glow_over.a == 255
    assert glow_over.b > 0

    glow_aa = glow_surface.get_at((3, 0))
    assert 0 < glow_aa.a < 255


def test_pack_writer_tigre_roundtrip(tmp_path: Path) -> None:
    tigre_json = TIGRE_DIR / "rig_tigre.json"
    original_dict = json.loads(tigre_json.read_text(encoding="utf-8"))
    spec = PackSpec.load(tigre_json)

    written_json, written_readme = PackWriter.write_pack(spec, tmp_path, "tigre")
    assert written_json.name == "rig_tigre.json"
    assert written_readme.is_file()

    roundtrip_dict = json.loads(written_json.read_text(encoding="utf-8"))
    assert roundtrip_dict["personaje"] == original_dict["personaje"]
    assert roundtrip_dict["orientacion_base"] == original_dict["orientacion_base"]
    assert roundtrip_dict["notas_motor"] == original_dict["notas_motor"]
    assert roundtrip_dict["partes"] == original_dict["partes"]
    assert roundtrip_dict["jerarquia_huesos"] == original_dict["jerarquia_huesos"]
    assert roundtrip_dict["poses_referencia_grados"] == original_dict["poses_referencia_grados"]

    reloaded = RigPack.load(written_json)
    original_pack = RigPack.load(tigre_json)
    assert reloaded == original_pack


def test_validate_passes_on_tigre_and_susurrante() -> None:
    assert validate_main(["validate", str(TIGRE_DIR)]) == 0
    assert validate_main(["validate", str(SUSURRANTE_DIR)]) == 0

    proc = subprocess.run(
        [sys.executable, "-m", "distortium.tools.rig_pack", "validate", str(TIGRE_DIR)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0


def test_validate_fails_on_invalid_packs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pack_dir = _make_minimal_pack(tmp_path / "valid_pack", "mini")
    generate_reference_sheets(pack_dir, "mini")
    assert validate_pack(pack_dir) == []
    assert validate_main(["validate", str(pack_dir)]) == 0

    (pack_dir / "README.txt").unlink()
    assert validate_main(["validate", str(pack_dir)]) == 1
    PackWriter.write_readme(PackSpec.load(pack_dir / "rig_mini.json"), "mini", pack_dir / "README.txt")

    (pack_dir / "referencia" / "mini_ensamblado.png").unlink()
    assert validate_main(["validate", str(pack_dir)]) == 1
    generate_reference_sheets(pack_dir, "mini")

    wrong_size = pygame.Surface((12, 12), pygame.SRCALPHA)
    pygame.image.save(wrong_size, pack_dir / "partes" / "02_brazo.png")
    assert validate_main(["validate", str(pack_dir)]) == 1

    rig_path = pack_dir / "rig_mini.json"
    raw = json.loads(rig_path.read_text(encoding="utf-8"))
    raw["partes"]["02_brazo.png"]["ancho_px"] = 12
    raw["partes"]["02_brazo.png"]["alto_px"] = 12
    raw["partes"]["02_brazo.png"]["pivote_px"] = [12, 6]
    rig_path.write_text(json.dumps(raw), encoding="utf-8")
    assert validate_main(["validate", str(pack_dir)]) == 1

    (pack_dir / "partes" / "02_brazo.png").unlink()
    assert validate_main(["validate", str(pack_dir)]) == 1


def test_reference_sheets_generation_passes_validate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pack_dir = _make_minimal_pack(tmp_path / "pack", "mini")
    outputs = generate_reference_sheets(pack_dir, "mini")
    assert len(outputs) == 3

    ref_dir = pack_dir / "referencia"
    catalog = ref_dir / "hoja_catalogo_piezas.png"
    assembled = ref_dir / "mini_ensamblado.png"
    preview = ref_dir / "mini_esqueleto_preview.png"
    assert catalog.is_file()
    assert assembled.is_file()
    assert preview.is_file()

    assembled_surf = pygame.image.load(assembled)
    assert assembled_surf.get_bounding_rect(min_alpha=1).width > 0
    assert validate_main(["validate", str(pack_dir)]) == 0


def test_tigre_pose_library_sign_zarpazo_golpe(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        pack = RigPack.load(TIGRE_DIR / "rig_tigre.json")
        rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/Distortium_Jefe1_Tigre/partes/")
        skeleton = Skeleton.load(rig, AssetManager(Config.ASSETS_DIR), 240.0)

        assert PoseLibrary.DEFAULT_SIGN == 1.0
        lib_pos = PoseLibrary(pack, angle_sign=1.0)
        lib_neg = PoseLibrary(pack, angle_sign=-1.0)

        def paw_rel_chest(lib: PoseLibrary, pose_name: str) -> pygame.Vector2:
            placements = {p.bone.spec.name: p for p in skeleton.solve(lib.pose(pose_name, grounded=0.0))}
            return placements["front_paw_near"].pivot - placements["chest"].pivot

        idle_pos = paw_rel_chest(lib_pos, "idle")
        anticipa_pos = paw_rel_chest(lib_pos, "zarpazo_anticipa")
        golpe_pos = paw_rel_chest(lib_pos, "zarpazo_golpe")

        assert anticipa_pos.x < idle_pos.x
        assert anticipa_pos.y < idle_pos.y
        assert golpe_pos.x > idle_pos.x
        assert golpe_pos.x > 0.0

        golpe_neg = paw_rel_chest(lib_neg, "zarpazo_golpe")
        assert golpe_neg.x < 0.0
    finally:
        pygame.quit()
