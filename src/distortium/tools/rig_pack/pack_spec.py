from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from distortium.animation.rig_pack import RigBoneEntry, RigPack, RigPartSpec
from distortium.render.renderer import Color


def _to_point(raw : Any, label : str) -> tuple[float, float]:
    if not isinstance(raw, list | tuple) or len(raw) != 2:
        raise ValueError(f"[PackSpec]: {label} debe ser un par [x, y]")
    return (float(raw[0]), float(raw[1]))


def _to_color(raw : Any, label : str) -> Color:
    if not isinstance(raw, list | tuple) or len(raw) not in (3, 4):
        raise ValueError(f"[PackSpec]: {label} debe tener 3 o 4 canales RGB(A)")
    values = tuple(int(c) for c in raw)
    if len(values) == 3:
        return (values[0], values[1], values[2])
    return (values[0], values[1], values[2], values[3])


@dataclass(frozen=True)
class PackPart:
    '''Metadatos de una pieza PNG dentro de un pack de rig articulado.'''

    ancho_px : int
    alto_px : int
    pivote_norm : tuple[float, float]
    pivote_px : tuple[int, int] | None = None

    def resolved_pivote_px(self) -> tuple[int, int]:
        return (
            round(self.ancho_px * self.pivote_norm[0]),
            round(self.alto_px * self.pivote_norm[1]),
        )


@dataclass(frozen=True)
class PackBone:
    '''Definición de un hueso en ``jerarquia_huesos`` del pack.'''

    id : str
    parte : str
    padre : str | None = None
    z_order : int = 0
    anclaje_padre_norm : tuple[float, float] | None = None
    tinte_profundidad : Color | None = None


@dataclass(frozen=True)
class PackSpec:
    '''Especificación serializable de un pack de rig (esquema ``rig_*.json``).'''

    personaje : str
    partes : dict[str, PackPart]
    jerarquia_huesos : tuple[PackBone, ...]
    poses_referencia_grados : dict[str, dict[str, float]] = field(default_factory=dict)
    orientacion_base : str | None = "derecha (+X)"
    notas_motor : str | None = None
    piso : str | None = None
    proverbio : str | None = None
    descripciones_partes : dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data : dict[str, Any]) -> PackSpec:
        rig = RigPack.from_dict(data)
        partes = {
            filename: PackPart(
                ancho_px=part.ancho_px,
                alto_px=part.alto_px,
                pivote_norm=part.pivote_norm,
                pivote_px=part.pivote_px,
            )
            for filename, part in rig.partes.items()
        }
        huesos = tuple(
            PackBone(
                id=bone.id,
                parte=bone.parte,
                padre=bone.padre,
                z_order=bone.z_order,
                anclaje_padre_norm=bone.anclaje_padre_norm,
                tinte_profundidad=bone.tinte_profundidad,
            )
            for bone in rig.jerarquia_huesos
        )
        return cls(
            personaje=rig.personaje,
            partes=partes,
            jerarquia_huesos=huesos,
            poses_referencia_grados=rig.poses_referencia_grados,
            orientacion_base=rig.orientacion_base,
            notas_motor=rig.notas_motor,
            piso=data.get("piso"),
        )

    @classmethod
    def load(cls, path : Path | str) -> PackSpec:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise TypeError("[PackSpec]: el JSON raíz debe ser un objeto")
        return cls.from_dict(raw)

    @classmethod
    def from_rig_pack(
            cls,
            pack : RigPack,
            *,
            piso : str | None = None,
            proverbio : str | None = None
        ) -> PackSpec:
        partes = {
            filename: PackPart(
                ancho_px=part.ancho_px,
                alto_px=part.alto_px,
                pivote_norm=part.pivote_norm,
                pivote_px=part.pivote_px,
            )
            for filename, part in pack.partes.items()
        }
        huesos = tuple(
            PackBone(
                id=bone.id,
                parte=bone.parte,
                padre=bone.padre,
                z_order=bone.z_order,
                anclaje_padre_norm=bone.anclaje_padre_norm,
                tinte_profundidad=bone.tinte_profundidad,
            )
            for bone in pack.jerarquia_huesos
        )
        return cls(
            personaje=pack.personaje,
            partes=partes,
            jerarquia_huesos=huesos,
            poses_referencia_grados=pack.poses_referencia_grados,
            orientacion_base=pack.orientacion_base,
            notas_motor=pack.notas_motor,
            piso=piso,
            proverbio=proverbio,
        )

    def to_rig_pack(self) -> RigPack:
        partes = {
            filename: RigPartSpec(
                ancho_px=part.ancho_px,
                alto_px=part.alto_px,
                pivote_norm=part.pivote_norm,
                pivote_px=part.resolved_pivote_px(),
            )
            for filename, part in self.partes.items()
        }
        huesos = tuple(
            RigBoneEntry(
                id=bone.id,
                parte=bone.parte,
                padre=bone.padre,
                z_order=bone.z_order,
                anclaje_padre_norm=bone.anclaje_padre_norm,
                tinte_profundidad=bone.tinte_profundidad,
            )
            for bone in self.jerarquia_huesos
        )
        return RigPack(
            personaje=self.personaje,
            partes=partes,
            jerarquia_huesos=huesos,
            poses_referencia_grados=self.poses_referencia_grados,
            orientacion_base=self.orientacion_base,
            notas_motor=self.notas_motor,
        )
