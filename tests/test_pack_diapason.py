from __future__ import annotations

import json
import math
from pathlib import Path

import pygame
import pytest

from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig_pack import RigPack, RigPackAdapter
from distortium.animation.skeleton import Skeleton
from distortium.shared.asset_manager import AssetManager
from distortium.shared.config import Config
from distortium.tools.asset_import.framing import ContentCropper
from distortium.tools.asset_import.keyers import BackdropKeyer
from distortium.tools.rig_pack.validate import main as validate_main
from distortium.tools.rig_pack.validate import validate_pack

ARMA_DIR: Path = Config.ASSETS_DIR / "sprites/new/arma"
RIG_JSON: Path = ARMA_DIR / "rig_diapason.json"
FUENTE_PNG: Path = ARMA_DIR / "fuente/Gemini_Generated_Image_ofgdk8ofgdk8ofgd.png"


def test_pack_diapason_m1_structure_and_validate() -> None:
    '''Verifica M1: estructura completa del pack, fuente preservado y validación oficial.'''
    assert FUENTE_PNG.is_file()
    assert (ARMA_DIR / "README.txt").is_file()
    assert (ARMA_DIR / "partes/01_diapason.png").is_file()
    assert (ARMA_DIR / "partes/02_brillo_puntas.png").is_file()
    assert (ARMA_DIR / "referencia/hoja_catalogo_piezas.png").is_file()
    assert (ARMA_DIR / "referencia/diapason_ensamblado.png").is_file()
    assert (ARMA_DIR / "referencia/diapason_esqueleto_preview.png").is_file()

    assert validate_pack(ARMA_DIR) == []
    assert validate_main(["validate", str(ARMA_DIR)]) == 0

    pack = RigPack.load(RIG_JSON)
    assert pack.personaje == "Arma - Diapasón de Hierro"
    assert pack.orientacion_base == "derecha (+X)"
    assert set(pack.partes) == {"01_diapason.png", "02_brillo_puntas.png"}
    assert [bone.id for bone in pack.jerarquia_huesos] == ["diapason", "brillo_puntas"]
    assert pack.partes["01_diapason.png"].ancho_px == pack.partes["02_brillo_puntas.png"].ancho_px
    assert pack.partes["01_diapason.png"].alto_px == pack.partes["02_brillo_puntas.png"].alto_px


def test_pack_diapason_m2_keying_fidelity_and_glow_separation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    '''Verifica M2: fidelidad de BackdropKeyer, margen=2 y separación de brillo con GlowSplitter.'''
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        src = pygame.image.load(FUENTE_PNG).convert_alpha()
        assert src.get_size() == (4096, 1024)

        keyed = BackdropKeyer().key(src).base
        src_raw = pygame.image.tobytes(src, "RGBA")
        keyed_raw = pygame.image.tobytes(keyed, "RGBA")

        opaque_total = 0
        opaque_mismatch = 0
        halo_count = 0
        for i in range(0, len(keyed_raw), 4):
            a = keyed_raw[i + 3]
            if a == 255:
                opaque_total += 1
                if keyed_raw[i : i + 3] != src_raw[i : i + 3]:
                    opaque_mismatch += 1
            elif a > 0:
                r, g, b = keyed_raw[i], keyed_raw[i + 1], keyed_raw[i + 2]
                if abs(r - 140) < 20 and abs(g - 135) < 20 and abs(b - 130) < 20:
                    halo_count += 1

        assert opaque_total > 400_000
        assert opaque_mismatch == 0
        assert halo_count / (4096 * 1024) < 0.01

        base_part = pygame.image.load(ARMA_DIR / "partes/01_diapason.png").convert_alpha()
        glow_part = pygame.image.load(ARMA_DIR / "partes/02_brillo_puntas.png").convert_alpha()
        assert base_part.get_size() == glow_part.get_size()

        w, h = base_part.get_size()
        crop_rect = base_part.get_bounding_rect(min_alpha=1)
        assert crop_rect.left == 2
        assert crop_rect.top == 2
        assert w - crop_rect.right == 2
        assert h - crop_rect.bottom == 2

        cleaned = bytearray(keyed_raw)
        for i in range(0, len(cleaned), 4):
            if cleaned[i + 3] < 8:
                cleaned[i] = cleaned[i + 1] = cleaned[i + 2] = cleaned[i + 3] = 0
        cleaned_surf = pygame.image.frombytes(bytes(cleaned), src.get_size(), "RGBA")
        cropper = ContentCropper(margin=2)
        expected_rect = cropper.content_rect(cleaned_surf)
        expected_pad = cropper.padding(cleaned_surf.get_rect(), expected_rect)
        aligned_src = cropper.pad(cropper.crop(src, expected_rect), expected_pad)
        assert aligned_src.get_size() == base_part.get_size()

        aligned_raw = pygame.image.tobytes(aligned_src, "RGBA")
        base_raw = pygame.image.tobytes(base_part, "RGBA")
        base_255 = 0
        base_exact = 0
        for i in range(0, len(base_raw), 4):
            if base_raw[i + 3] == 255:
                base_255 += 1
                if base_raw[i : i + 3] == aligned_raw[i : i + 3]:
                    base_exact += 1
        assert base_255 > 400_000
        assert base_exact / base_255 > 0.995

        glow_raw = pygame.image.tobytes(glow_part, "RGBA")
        glow_total = 0
        glow_prongs = 0
        for y in range(h):
            for x in range(w):
                idx = (y * w + x) * 4
                ga = glow_raw[idx + 3]
                if ga > 0:
                    glow_total += 1
                    gr, gg, gb = glow_raw[idx], glow_raw[idx + 1], glow_raw[idx + 2]
                    assert gr == 0
                    assert gb > gg >= gr
                    if x >= round(w * 0.65):
                        glow_prongs += 1
        assert glow_total > 1000
        assert glow_prongs / glow_total > 0.85
    finally:
        pygame.quit()


def test_pack_diapason_m3_skeleton_alignment_poses_and_puntos(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    '''Verifica M3: alineación de brillo_puntas, poses idle/ataque/parry y Skeleton.punto.'''
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    monkeypatch.setenv("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((1, 1))
    try:
        raw_json = json.loads(RIG_JSON.read_text(encoding="utf-8"))
        puntos = raw_json["puntos_referencia"]
        assert set(puntos) >= {"pomo", "agarre", "puntas"}

        pack = RigPack.load(RIG_JSON)
        lib = PoseLibrary(pack)
        assert set(lib.poses) == {"idle", "ataque", "parry"}
        assert lib.pose("idle").angle("diapason") == 0.0
        assert lib.pose("ataque").angle("diapason") == 0.0
        assert lib.pose("parry").angle("diapason") == -45.0

        rig = RigPackAdapter.to_rig_spec(pack, "sprites/new/arma/partes/")
        skeleton = Skeleton.load(rig, AssetManager(Config.ASSETS_DIR), 60.0)

        for pose_name in ("idle", "ataque", "parry"):
            pose = lib.pose(pose_name, grounded=0.0)
            placements = {p.bone.spec.name: p for p in skeleton.solve(pose)}
            root = placements["diapason"]
            glow = placements["brillo_puntas"]
            assert glow.pivot.x == pytest.approx(root.pivot.x, abs=1e-4)
            assert glow.pivot.y == pytest.approx(root.pivot.y, abs=1e-4)
            assert glow.center.x == pytest.approx(root.center.x, abs=1e-4)
            assert glow.center.y == pytest.approx(root.center.y, abs=1e-4)
            assert glow.angle == pytest.approx(root.angle, abs=1e-4)

        pomo_px = tuple(puntos["pomo"]["px"])
        agarre_px = tuple(puntos["agarre"]["px"])
        puntas_px = tuple(puntos["puntas"]["px"])

        idle_pose = lib.pose("idle", grounded=0.0)
        pomo_idle = skeleton.punto(idle_pose, "diapason", pomo_px)
        agarre_idle = skeleton.punto(idle_pose, "diapason", agarre_px)
        puntas_idle = skeleton.punto(idle_pose, "diapason", puntas_px)

        assert pomo_idle.x < agarre_idle.x < puntas_idle.x
        assert pomo_idle.y == pytest.approx(agarre_idle.y, abs=1e-3)
        assert puntas_idle.y == pytest.approx(agarre_idle.y, abs=1e-3)

        parry_pose = lib.pose("parry", grounded=0.0)
        pomo_parry = skeleton.punto(parry_pose, "diapason", pomo_px)
        agarre_parry = skeleton.punto(parry_pose, "diapason", agarre_px)
        puntas_parry = skeleton.punto(parry_pose, "diapason", puntas_px)

        assert agarre_parry.distance_to(agarre_idle) < 0.1
        pivot_idle = skeleton.punto(idle_pose, "diapason", rig.bones[0].pivot)
        pivot_parry = skeleton.punto(parry_pose, "diapason", rig.bones[0].pivot)
        assert pivot_parry.distance_to(pivot_idle) == pytest.approx(0.0, abs=1e-4)
        assert pomo_parry.x < agarre_parry.x < puntas_parry.x
        assert pomo_parry.y < agarre_parry.y < puntas_parry.y

        len_right_idle = puntas_idle.distance_to(agarre_idle)
        len_right_parry = puntas_parry.distance_to(agarre_parry)
        assert len_right_parry == pytest.approx(len_right_idle, abs=1e-3)

        angle_deg = math.degrees(
            math.atan2(puntas_parry.y - agarre_parry.y, puntas_parry.x - agarre_parry.x)
        )
        assert angle_deg == pytest.approx(45.0, abs=1.5)
    finally:
        pygame.quit()
