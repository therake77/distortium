from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from distortium.animation.bone import BoneSpec, Point
from distortium.animation.rig import RigSpec
from distortium.render.renderer import Color


def _parse_point(raw : Any, label : str) -> Point:
    if not isinstance(raw, list | tuple) or len(raw) != 2:
        raise ValueError(f"[RigPack]: {label} debe ser un par [x, y]")
    return (float(raw[0]), float(raw[1]))


def _parse_color(raw : Any, label : str) -> Color:
    if not isinstance(raw, list | tuple) or len(raw) not in (3, 4):
        raise ValueError(f"[RigPack]: {label} debe tener 3 o 4 componentes RGB(A)")
    values = tuple(int(channel) for channel in raw)
    if len(values) == 3:
        return (values[0], values[1], values[2])
    return (values[0], values[1], values[2], values[3])


@dataclass(frozen=True)
class RigPartSpec:
    '''Metadatos de una pieza PNG exportada en el JSON de rig.'''

    ancho_px : int
    alto_px : int
    pivote_norm : Point
    pivote_px : tuple[int, int] | None = None


@dataclass(frozen=True)
class RigBoneEntry:
    '''Entrada de hueso dentro de ``jerarquia_huesos`` del JSON de rig.'''

    id : str
    parte : str
    padre : str | None
    z_order : int = 0
    anclaje_padre_norm : Point | None = None
    tinte_profundidad : Color | None = None


@dataclass(frozen=True)
class RigPack:
    '''Paquete de rig cargado y validado desde un archivo JSON de personaje.'''

    personaje : str
    partes : dict[str, RigPartSpec]
    jerarquia_huesos : tuple[RigBoneEntry, ...]
    poses_referencia_grados : dict[str, dict[str, float]]
    orientacion_base : str | None = None
    notas_motor : str | None = None

    def __post_init__(self) -> None:
        ids = [bone.id for bone in self.jerarquia_huesos]
        if len(set(ids)) != len(ids):
            raise ValueError(f"[RigPack {self.personaje}]: hay huesos con id repetido")
        id_set = set(ids)
        for bone in self.jerarquia_huesos:
            if bone.parte not in self.partes:
                raise ValueError(
                    f"[RigPack {self.personaje}]: la parte {bone.parte!r} de {bone.id!r} no existe en 'partes'"
                )
        roots = [bone.id for bone in self.jerarquia_huesos if bone.padre is None]
        if len(roots) != 1:
            raise ValueError(f"[RigPack {self.personaje}]: debe haber exactamente una raíz, hay {roots}")
        for bone in self.jerarquia_huesos:
            if bone.padre is not None and bone.padre not in id_set:
                raise ValueError(
                    f"[RigPack {self.personaje}]: el padre {bone.padre!r} de {bone.id!r} no existe"
                )
        self._validate_acyclic()

    def _validate_acyclic(self) -> None:
        placed : set[str] = set()
        pending = list(self.jerarquia_huesos)
        while pending:
            ready = [bone for bone in pending if bone.padre is None or bone.padre in placed]
            if not ready:
                raise ValueError(f"[RigPack {self.personaje}]: la jerarquía tiene un ciclo")
            for bone in ready:
                placed.add(bone.id)
                pending.remove(bone)

    @classmethod
    def from_dict(cls, data : dict[str, Any]) -> RigPack:
        required = ("personaje", "partes", "jerarquia_huesos", "poses_referencia_grados")
        for key in required:
            if key not in data:
                raise ValueError(f"[RigPack]: falta la clave obligatoria {key!r}")

        partes : dict[str, RigPartSpec] = {}
        for filename, raw_part in data["partes"].items():
            raw_px = raw_part.get("pivote_px")
            pivote_px = (int(raw_px[0]), int(raw_px[1])) if raw_px is not None else None
            partes[filename] = RigPartSpec(
                ancho_px=int(raw_part["ancho_px"]),
                alto_px=int(raw_part["alto_px"]),
                pivote_norm=_parse_point(raw_part["pivote_norm"], f"partes[{filename}].pivote_norm"),
                pivote_px=pivote_px,
            )

        bones : list[RigBoneEntry] = []
        for raw_bone in data["jerarquia_huesos"]:
            raw_anchor = raw_bone.get("anclaje_padre_norm")
            raw_tint = raw_bone.get("tinte_profundidad")
            bones.append(
                RigBoneEntry(
                    id=str(raw_bone["id"]),
                    parte=str(raw_bone["parte"]),
                    padre=str(raw_bone["padre"]) if raw_bone.get("padre") is not None else None,
                    z_order=int(raw_bone.get("z_order", 0)),
                    anclaje_padre_norm=(
                        _parse_point(raw_anchor, f"{raw_bone['id']}.anclaje_padre_norm")
                        if raw_anchor is not None
                        else None
                    ),
                    tinte_profundidad=(
                        _parse_color(raw_tint, f"{raw_bone['id']}.tinte_profundidad")
                        if raw_tint is not None
                        else None
                    ),
                )
            )

        poses : dict[str, dict[str, float]] = {
            pose_name: {bone_id: float(angle) for bone_id, angle in angles.items()}
            for pose_name, angles in data["poses_referencia_grados"].items()
        }

        return cls(
            personaje=str(data["personaje"]),
            partes=partes,
            jerarquia_huesos=tuple(bones),
            poses_referencia_grados=poses,
            orientacion_base=data.get("orientacion_base"),
            notas_motor=data.get("notas_motor"),
        )

    @classmethod
    def load(cls, path : Path | str) -> RigPack:
        '''Carga y valida un ``RigPack`` desde una ruta de archivo JSON.'''
        raw_text = Path(path).read_text(encoding="utf-8")
        data = json.loads(raw_text)
        if not isinstance(data, dict):
            raise TypeError("[RigPack]: el JSON raíz debe ser un objeto")
        return cls.from_dict(data)


@dataclass(frozen=True)
class RigOverlay:
    '''Ajustes y extensiones por personaje que no están en el JSON del rig.'''

    contacts : dict[str, tuple[Point, ...]] = field(default_factory=dict)
    scale : dict[str, float] = field(default_factory=dict)
    rest_angle : dict[str, float] = field(default_factory=dict)
    inherit_rotation : dict[str, bool] = field(default_factory=dict)
    measured : dict[str, bool] = field(default_factory=dict)
    z_overrides : dict[str, int] = field(default_factory=dict)
    tint_overrides : dict[str, Color | None] = field(default_factory=dict)
    extra_bones : tuple[BoneSpec, ...] = ()
    global_scale : float = 1.0


class RigPackAdapter:
    '''Adaptador que convierte un ``RigPack`` y un ``RigOverlay`` opcional en ``RigSpec``.'''

    @staticmethod
    def to_rig_spec(pack : RigPack, asset_prefix : str, overlay : RigOverlay | None = None) -> RigSpec:
        active = overlay if overlay is not None else RigOverlay()
        prefix = asset_prefix.rstrip("/")
        bones_by_id = {entry.id: entry for entry in pack.jerarquia_huesos}
        specs : list[BoneSpec] = []

        for entry in pack.jerarquia_huesos:
            part = pack.partes[entry.parte]
            image = f"{prefix}/{entry.parte}" if prefix else entry.parte
            pivot : Point = (part.pivote_norm[0] * part.ancho_px, part.pivote_norm[1] * part.alto_px)
            if entry.padre is None or entry.anclaje_padre_norm is None:
                anchor : Point = (0.0, 0.0)
            else:
                parent_part = pack.partes[bones_by_id[entry.padre].parte]
                anchor = (
                    entry.anclaje_padre_norm[0] * parent_part.ancho_px,
                    entry.anclaje_padre_norm[1] * parent_part.alto_px,
                )
            tint = active.tint_overrides.get(entry.id, entry.tinte_profundidad)
            specs.append(
                BoneSpec(
                    name=entry.id,
                    image=image,
                    pivot=pivot,
                    parent=entry.padre,
                    anchor=anchor,
                    scale=active.global_scale * active.scale.get(entry.id, 1.0),
                    z=active.z_overrides.get(entry.id, entry.z_order),
                    tint=tint,
                    rest_angle=active.rest_angle.get(entry.id, 0.0),
                    inherit_rotation=active.inherit_rotation.get(entry.id, True),
                    contacts=active.contacts.get(entry.id, ()),
                    measured=active.measured.get(entry.id, True),
                )
            )

        specs.extend(active.extra_bones)
        return RigSpec(pack.personaje, tuple(specs))
