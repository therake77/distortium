from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pygame
import pytest

from distortium.animation.rig_pack import RigPack
from distortium.shared.config import Config
from distortium.tools.asset_import.cli import AssetImportCli
from distortium.tools.asset_import.keyers import BackdropKeyer, GlowSplitter
from distortium.tools.rig_pack.cli import RigPackCli
from distortium.tools.rig_pack.pack_writer import PackInfo, PackWriter
from distortium.tools.rig_pack.reference_sheets import ReferenceSheets
from distortium.tools.rig_pack.validate import PackValidator

COFRE_DIR = Config.ASSETS_DIR / "sprites/cofre"
RANA_DIR = Config.ASSETS_DIR / "sprites/rana"


@pytest.fixture
def display(monkeypatch : pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    yield
    pygame.quit()


def _minimal_pack(folder : Path, name : str = "mini") -> Path:
    '''Un pack de dos piezas (rectángulos de prueba) escrito con ``PackWriter``.'''
    parts = folder / "partes"
    parts.mkdir(parents=True, exist_ok=True)
    for filename, size, color in (("01_cuerpo.png", (40, 40), (120, 120, 130)), ("02_brazo.png", (30, 16), (160, 70, 70))):
        surface = pygame.Surface(size, pygame.SRCALPHA)
        surface.fill((*color, 255), pygame.Rect(2, 2, size[0] - 4, size[1] - 4))
        pygame.image.save(surface, parts / filename)
    pack = RigPack.from_dict({
        "personaje": "Mini Test",
        "orientacion_base": "derecha (+X)",
        "partes": {
            "01_cuerpo.png": {"ancho_px": 40, "alto_px": 40, "pivote_norm": [0.5, 0.5], "pivote_px": [20, 20]},
            "02_brazo.png": {"ancho_px": 30, "alto_px": 16, "pivote_norm": [0.2, 0.5], "pivote_px": [6, 8]},
        },
        "jerarquia_huesos": [
            {"id": "root", "parte": "01_cuerpo.png", "padre": None, "z_order": 1, "anclaje_padre_norm": None},
            {"id": "arm", "parte": "02_brazo.png", "padre": "root", "z_order": 2, "anclaje_padre_norm": [0.75, 0.4]},
        ],
        "poses_referencia_grados": {"idle": {"root": 0, "arm": 15}, "attack": {"root": 8, "arm": -45}},
    })
    PackWriter.write_pack(pack, folder, name, PackInfo(proverb="prueba", descriptions={"02_brazo.png": "Un brazo."}))
    return folder


# ---------------------------------------------------------------------- keyers

def test_backdrop_keyer_keeps_enclosed_interior() -> None:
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
    assert keyed.get_at((20, 20)) == (230, 228, 226, 255)       # mismo color que el fondo, pero encerrado
    assert keyed.get_at((30, 30)) == (180, 40, 40, 255)
    assert keyed.get_at((16, 16)) == (18, 18, 22, 255)


def test_backdrop_keyer_softens_border_without_halo() -> None:
    big = pygame.Surface((160, 160), pygame.SRCALPHA)
    big.fill((236, 236, 236, 255))
    pygame.draw.circle(big, (24, 24, 28, 255), (80, 80), 48)
    pygame.draw.circle(big, (160, 155, 150, 255), (80, 80), 36)
    surface = pygame.transform.smoothscale(big, (80, 80))

    keyed = BackdropKeyer(tolerance=24.0).key(surface).base

    soft = halo = 0
    for y in range(80):
        for x in range(80):
            r, g, b, a = keyed.get_at((x, y))
            soft += 0 < a < 255
            if a == 255:
                assert (r, g, b) == surface.get_at((x, y))[:3]
            halo += a > 0 and abs(r - 236) < 20 and abs(g - 236) < 20 and abs(b - 236) < 20
    assert soft > 0
    assert halo / (80 * 80) < 0.01


def test_backdrop_keyer_is_registered_in_cli() -> None:
    args = AssetImportCli.parser().parse_args(["in.png", "out.png", "--keyer", "backdrop"])
    assert isinstance(AssetImportCli.build(args).keyer, BackdropKeyer)
    args = AssetImportCli.parser().parse_args(["in.png", "out.png", "--keyer", "backdrop", "--levels", "10", "40"])
    keyer = AssetImportCli.build(args).keyer
    assert isinstance(keyer, BackdropKeyer)
    assert (keyer.tolerance, keyer.soft_tolerance) == (10.0, 40.0)


def test_glow_splitter_separates_blue_glow() -> None:
    surface = pygame.Surface((16, 4), pygame.SRCALPHA)
    surface.fill((0, 0, 0, 0))
    surface.set_at((0, 0), (120, 110, 100, 255))       # sin brillo
    surface.set_at((1, 0), (0, 60, 240, 255))          # brillo puro
    surface.set_at((2, 0), (100, 130, 230, 255))       # brillo sobre base
    surface.set_at((3, 0), (40, 80, 116, 255))         # brillo parcial (feather)

    base, glow = GlowSplitter(threshold=24, feather=24).split(surface)

    assert base.get_size() == glow.get_size() == surface.get_size()
    assert base.get_at((0, 0)) == (120, 110, 100, 255)
    assert glow.get_at((0, 0)) == (0, 0, 0, 0)
    assert base.get_at((1, 0)) == (0, 0, 0, 0)
    pure = glow.get_at((1, 0))
    assert pure.a == 255 and pure.b > pure.g >= pure.r
    over_base, over_glow = base.get_at((2, 0)), glow.get_at((2, 0))
    assert over_base.a == 255 and over_base.b <= max(over_base.r, over_base.g) + 24
    assert over_glow.a == 255 and over_glow.b > 0
    assert 0 < glow.get_at((3, 0)).a < 255


# ---------------------------------------------------------------------- escritor, validador y hojas

@pytest.mark.parametrize("folder,name", [(COFRE_DIR, "cofre"), (RANA_DIR, "rana")])
def test_pack_writer_roundtrip(tmp_path : Path, folder : Path, name : str) -> None:
    original = json.loads((folder / f"rig_{name}.json").read_text(encoding="utf-8"))
    pack = RigPack.from_dict(original)
    written, readme = PackWriter.write_pack(pack, tmp_path, name)
    assert written.name == f"rig_{name}.json"
    assert json.loads(written.read_text(encoding="utf-8")) == original
    assert RigPack.load(written) == pack
    assert pack.character.upper() in readme.read_text(encoding="utf-8")


@pytest.mark.parametrize("folder", [COFRE_DIR, RANA_DIR])
def test_boss_packs_validate(folder : Path, display : None) -> None:
    assert PackValidator(folder).errors() == []
    assert RigPackCli.main(["validate", str(folder)]) == 0


def test_cli_resolves_folders_inside_assets() -> None:
    proc = subprocess.run([sys.executable, "-m", "distortium.tools.rig_pack", "validate", "sprites/cofre"],
                          capture_output=True, text=True, check=False, env={**os.environ, "SDL_VIDEODRIVER": "dummy"})
    assert proc.returncode == 0, proc.stderr


def test_reference_sheets_pass_validation(tmp_path : Path, display : None) -> None:
    folder = _minimal_pack(tmp_path / "pack")
    outputs = ReferenceSheets(folder, "mini").generate()
    assert [path.name for path in outputs] == ["hoja_catalogo_piezas.png", "mini_ensamblado.png", "mini_esqueleto_preview.png"]
    assert pygame.image.load(outputs[1]).get_bounding_rect(min_alpha=1).width > 0
    assert PackValidator(folder).errors() == []
    assert "Un brazo." in (folder / "README.txt").read_text(encoding="utf-8")


def test_validator_reports_broken_packs(tmp_path : Path, display : None) -> None:
    folder = _minimal_pack(tmp_path / "pack")
    ReferenceSheets(folder, "mini").generate()
    assert RigPackCli.main(["validate", str(folder)]) == 0

    (folder / "README.txt").unlink()
    assert any("README" in error for error in PackValidator(folder).errors())
    PackWriter.write_readme(RigPack.load(folder / "rig_mini.json"), "mini", folder / "README.txt")

    (folder / "referencia" / "mini_ensamblado.png").unlink()
    assert PackValidator(folder).errors() == ["Falta referencia/mini_ensamblado.png"]
    ReferenceSheets(folder, "mini").generate()

    pygame.image.save(pygame.Surface((12, 12), pygame.SRCALPHA), folder / "partes" / "02_brazo.png")
    assert any("Tamaño distinto" in error for error in PackValidator(folder).errors())

    rig = folder / "rig_mini.json"
    raw = json.loads(rig.read_text(encoding="utf-8"))
    raw["partes"]["02_brazo.png"].update(ancho_px=12, alto_px=12, pivote_px=[12, 6])
    rig.write_text(json.dumps(raw), encoding="utf-8")
    assert any("fuera de la pieza" in error for error in PackValidator(folder).errors())

    (folder / "partes" / "02_brazo.png").unlink()
    assert any("Falta la pieza" in error for error in PackValidator(folder).errors())
    assert RigPackCli.main(["validate", str(folder)]) == 1

    assert PackValidator(tmp_path / "nope").errors() == [f"No existe la carpeta del pack: {tmp_path / 'nope'}"]
