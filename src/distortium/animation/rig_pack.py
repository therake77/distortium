from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from distortium.animation.bone import BoneSpec, Point
from distortium.render.renderer import Color


@dataclass(frozen=True)
class RigPartSpec:
    '''Una pieza PNG de un pack de rig (una entrada de ``partes`` del JSON).

    El JSON mide el pivote normalizado (0..1 sobre el tamaño de la pieza) y, opcionalmente, en
    píxeles. ``pivot`` lo devuelve en píxeles del PNG original, que es como lo mide ``BoneSpec``.
    '''

    width : int
    height : int
    pivot_norm : Point
    pivot_px : tuple[int, int] | None = None    # el mismo pivote redondeado, si el JSON lo trae

    @property
    def pivot(self) -> Point:
        '''El pivote en píxeles del PNG original (sin redondear).'''
        return (self.pivot_norm[0] * self.width, self.pivot_norm[1] * self.height)

    def point(self, norm : Point) -> Point:
        '''Un punto normalizado de la pieza, en píxeles de su PNG original.'''
        return (norm[0] * self.width, norm[1] * self.height)


@dataclass(frozen=True)
class RigBoneEntry:
    '''Un hueso de un pack (una entrada de ``jerarquia_huesos`` del JSON).

    ``anchor_norm``: dónde se clava el pivote de este hueso en la pieza del padre, normalizado sobre
    la pieza del PADRE (``None`` en la raíz). ``tint``: el tinte de profundidad de las extremidades
    del fondo.
    '''

    id : str
    part : str                          # nombre del PNG en ``partes/``
    parent : str | None
    z : int = 0
    anchor_norm : Point | None = None
    tint : Color | None = None


@dataclass(frozen=True)
class RigPack:
    '''Un pack de rig articulado: las piezas, la jerarquía de huesos y las poses de referencia, tal como
    las exporta el pipeline de arte en ``rig_<nombre>.json`` (junto a ``partes/`` y ``referencia/``).

    Es solo datos, validados al crearse: ids únicos, cada hueso con una pieza que existe, una sola
    raíz, padres existentes y sin ciclos. El juego no lo usa directo: ``RigPackAdapter`` lo traduce a
    un ``RigSpec`` y a una ``PoseLibrary``.

    Esquema del JSON (claves en español, las del pipeline de arte): ``personaje``, ``partes``
    (``ancho_px``, ``alto_px``, ``pivote_norm``, ``pivote_px``), ``jerarquia_huesos`` (``id``,
    ``parte``, ``padre``, ``z_order``, ``anclaje_padre_norm``, ``tinte_profundidad``),
    ``poses_referencia_grados`` (pose -> hueso -> grados) y, opcionales, ``orientacion_base``,
    ``notas_motor`` y ``piso``. ``from_dict`` y ``to_dict`` son inversos.
    '''

    character : str
    parts : dict[str, RigPartSpec]
    bones : tuple[RigBoneEntry, ...]
    poses : dict[str, dict[str, float]] = field(default_factory=dict)     # pose -> hueso -> grados
    orientation : str | None = None     # hacia dónde mira el arte ("derecha (+X)")
    notes : str | None = None           # notas del pipeline de arte para el motor
    floor : str | None = None           # a qué piso pertenece (solo informativo)

    def __post_init__(self) -> None:
        ids = [bone.id for bone in self.bones]
        if len(set(ids)) != len(ids):
            raise ValueError(f"[RigPack {self.character}]: hay huesos con id repetido")
        for bone in self.bones:
            if bone.part not in self.parts:
                raise ValueError(f"[RigPack {self.character}]: la pieza {bone.part!r} de {bone.id!r} no está en 'partes'")
        roots = [bone.id for bone in self.bones if bone.parent is None]
        if len(roots) != 1:
            raise ValueError(f"[RigPack {self.character}]: debe haber exactamente una raíz, hay {roots}")
        known = set(ids)
        for bone in self.bones:
            if bone.parent is not None and bone.parent not in known:
                raise ValueError(f"[RigPack {self.character}]: el padre {bone.parent!r} de {bone.id!r} no existe")
        self._check_acyclic()

    def bone(self, bone_id : str) -> RigBoneEntry:
        '''El hueso ``bone_id`` (``KeyError`` si no existe).'''
        for bone in self.bones:
            if bone.id == bone_id:
                return bone
        raise KeyError(bone_id)

    # ------------------------------------------------------------------ JSON

    @classmethod
    def load(cls, path : Path | str) -> RigPack:
        '''Carga y valida un pack desde su ``rig_*.json``.'''
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise TypeError("[RigPack]: el JSON raíz debe ser un objeto")
        return cls.from_dict(data)

    @classmethod
    def from_dict(cls, data : dict[str, Any]) -> RigPack:
        for key in ("personaje", "partes", "jerarquia_huesos", "poses_referencia_grados"):
            if key not in data:
                raise ValueError(f"[RigPack]: falta la clave obligatoria {key!r}")
        parts = {
            name: RigPartSpec(
                width=int(raw["ancho_px"]),
                height=int(raw["alto_px"]),
                pivot_norm=_point(raw["pivote_norm"], f"partes[{name}].pivote_norm"),
                pivot_px=(int(raw["pivote_px"][0]), int(raw["pivote_px"][1])) if raw.get("pivote_px") is not None else None,
            )
            for name, raw in data["partes"].items()
        }
        bones = tuple(
            RigBoneEntry(
                id=str(raw["id"]),
                part=str(raw["parte"]),
                parent=str(raw["padre"]) if raw.get("padre") is not None else None,
                z=int(raw.get("z_order", 0)),
                anchor_norm=_point(raw["anclaje_padre_norm"], f"{raw['id']}.anclaje_padre_norm")
                if raw.get("anclaje_padre_norm") is not None else None,
                tint=_color(raw["tinte_profundidad"], f"{raw['id']}.tinte_profundidad")
                if raw.get("tinte_profundidad") is not None else None,
            )
            for raw in data["jerarquia_huesos"]
        )
        poses = {
            name: {bone: float(angle) for bone, angle in angles.items()}
            for name, angles in data["poses_referencia_grados"].items()
        }
        return cls(
            character=str(data["personaje"]),
            parts=parts,
            bones=bones,
            poses=poses,
            orientation=data.get("orientacion_base"),
            notes=data.get("notas_motor"),
            floor=data.get("piso"),
        )

    def to_dict(self) -> dict[str, Any]:
        '''El pack en el esquema del JSON (inverso de ``from_dict``). Los números enteros se escriben
        sin decimales y ``pivote_px`` siempre se incluye, redondeado si el pack no lo traía.'''
        data : dict[str, Any] = {"personaje": self.character}
        if self.floor is not None:
            data["piso"] = self.floor
        if self.orientation is not None:
            data["orientacion_base"] = self.orientation
        if self.notes is not None:
            data["notas_motor"] = self.notes
        data["partes"] = {
            name: {
                "ancho_px": part.width,
                "alto_px": part.height,
                "pivote_norm": [_number(part.pivot_norm[0]), _number(part.pivot_norm[1])],
                "pivote_px": list(part.pivot_px) if part.pivot_px is not None
                else [round(part.pivot[0]), round(part.pivot[1])],
            }
            for name, part in self.parts.items()
        }
        bones : list[dict[str, Any]] = []
        for bone in self.bones:
            entry : dict[str, Any] = {"id": bone.id, "parte": bone.part, "padre": bone.parent, "z_order": bone.z}
            if bone.tint is not None:
                entry["tinte_profundidad"] = list(bone.tint)
            entry["anclaje_padre_norm"] = (
                [_number(bone.anchor_norm[0]), _number(bone.anchor_norm[1])] if bone.anchor_norm is not None else None
            )
            bones.append(entry)
        data["jerarquia_huesos"] = bones
        data["poses_referencia_grados"] = {
            name: {bone: _number(angle) for bone, angle in angles.items()} for name, angles in self.poses.items()
        }
        return data

    # ------------------------------------------------------------------ ayudas

    def _check_acyclic(self) -> None:
        placed : set[str] = set()
        pending = list(self.bones)
        while pending:
            ready = [bone for bone in pending if bone.parent is None or bone.parent in placed]
            if not ready:
                raise ValueError(f"[RigPack {self.character}]: la jerarquía tiene un ciclo")
            for bone in ready:
                placed.add(bone.id)
                pending.remove(bone)


@dataclass(frozen=True)
class RigOverlay:
    '''Ajustes por personaje que el JSON del pipeline de arte no trae (todos por id de hueso).

    El pack describe el arte; el overlay, cómo lo usa el juego: puntos de apoyo (``contacts``), escala
    propia de una pieza, ángulo de reposo, huesos que no heredan el giro del padre, piezas que no
    cuentan para la silueta (``measured``), cambios de orden de dibujo o de tinte, huesos extra que no
    vienen del pack y una escala general. Lo que no aparece queda con el valor de ``BoneSpec``.
    '''

    contacts : dict[str, tuple[Point, ...]] = field(default_factory=dict)
    scale : dict[str, float] = field(default_factory=dict)
    rest_angle : dict[str, float] = field(default_factory=dict)
    inherit_rotation : dict[str, bool] = field(default_factory=dict)
    measured : dict[str, bool] = field(default_factory=dict)
    z_overrides : dict[str, int] = field(default_factory=dict)
    tint_overrides : dict[str, Color | None] = field(default_factory=dict)
    extra_bones : tuple[BoneSpec, ...] = ()
    global_scale : float = 1.0


def _point(raw : Any, label : str) -> Point:
    if not isinstance(raw, list | tuple) or len(raw) != 2:
        raise ValueError(f"[RigPack]: {label} debe ser un par [x, y]")
    return (float(raw[0]), float(raw[1]))


def _color(raw : Any, label : str) -> Color:
    if not isinstance(raw, list | tuple) or len(raw) not in (3, 4):
        raise ValueError(f"[RigPack]: {label} debe tener 3 o 4 componentes RGB(A)")
    values = [int(channel) for channel in raw]
    if len(values) == 3:
        return (values[0], values[1], values[2])
    return (values[0], values[1], values[2], values[3])


def _number(value : float) -> int | float:
    '''Un número para el JSON: entero si no tiene decimales (``45`` y no ``45.0``).'''
    return int(value) if float(value).is_integer() else float(value)
