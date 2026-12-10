from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from distortium.tools.rig_pack.pack_spec import PackSpec


class PackWriter:
    '''Serializa un ``PackSpec`` al formato de paquete ``rig_*.json`` y ``README.txt``.'''

    @staticmethod
    def _number(value : float) -> int | float:
        as_float = float(value)
        return int(as_float) if as_float.is_integer() else as_float

    @classmethod
    def to_dict(cls, spec : PackSpec) -> dict[str, Any]:
        spec.to_rig_pack()
        payload : dict[str, Any] = {"personaje": spec.personaje}
        if spec.piso is not None:
            payload["piso"] = spec.piso
        if spec.orientacion_base is not None:
            payload["orientacion_base"] = spec.orientacion_base
        if spec.notas_motor is not None:
            payload["notas_motor"] = spec.notas_motor

        partes_dict : dict[str, Any] = {}
        for filename, part in spec.partes.items():
            px_x, px_y = part.resolved_pivote_px()
            partes_dict[filename] = {
                "ancho_px": int(part.ancho_px),
                "alto_px": int(part.alto_px),
                "pivote_norm": [cls._number(part.pivote_norm[0]), cls._number(part.pivote_norm[1])],
                "pivote_px": [px_x, px_y],
            }
        payload["partes"] = partes_dict

        huesos_list : list[dict[str, Any]] = []
        for bone in spec.jerarquia_huesos:
            entry : dict[str, Any] = {
                "id": bone.id,
                "parte": bone.parte,
                "padre": bone.padre,
                "z_order": int(bone.z_order),
            }
            if bone.tinte_profundidad is not None:
                entry["tinte_profundidad"] = [int(c) for c in bone.tinte_profundidad]
            entry["anclaje_padre_norm"] = (
                [cls._number(bone.anclaje_padre_norm[0]), cls._number(bone.anclaje_padre_norm[1])]
                if bone.anclaje_padre_norm is not None
                else None
            )
            huesos_list.append(entry)
        payload["jerarquia_huesos"] = huesos_list

        poses_dict : dict[str, dict[str, int | float]] = {
            pose_name: {
                bone_id: cls._number(angle)
                for bone_id, angle in angles.items()
            }
            for pose_name, angles in spec.poses_referencia_grados.items()
        }
        payload["poses_referencia_grados"] = poses_dict
        return payload

    @classmethod
    def write_json(cls, spec : PackSpec, path : Path) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = cls.to_dict(spec)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    @classmethod
    def write_readme(
            cls,
            spec : PackSpec,
            pack_name : str,
            path : Path,
            *,
            rig_filename : str | None = None
        ) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        rig_name = rig_filename or f"rig_{pack_name}.json"
        lines = [
            "========================================================================",
            f"DISTORTIUM — PACK DE ASSETS ARTICULADOS: {spec.personaje.upper()}",
        ]
        if spec.proverbio:
            lines.append(f"Proverbio: {spec.proverbio}")
        lines += [
            "========================================================================",
            "",
            f"1. partes/ ({len(spec.partes)} sprites PNG individuales con fondo transparente)",
        ]
        for filename, part in spec.partes.items():
            desc = spec.descripciones_partes.get(filename, f"{part.ancho_px}x{part.alto_px} px")
            lines.append(f"   - {filename:<28}: {desc}")
        lines += [
            "",
            "2. referencia/",
            f"   - {pack_name}_ensamblado.png        : Vista previa ensamblada con fondo transparente.",
            f"   - {pack_name}_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.",
            "   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.",
            "",
            f"3. {rig_name}",
            f"   - Jerarquía padre-hijo de {len(spec.jerarquia_huesos)} huesos y pivotes normalizados.",
        ]
        if spec.poses_referencia_grados:
            poses = ", ".join(spec.poses_referencia_grados.keys())
            lines.append(f"   - Poses de referencia: {poses}.")
        if spec.notas_motor:
            lines += ["", "NOTA PARA PYGAME:", f"- {spec.notas_motor}"]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    @classmethod
    def write_pack(cls, spec : PackSpec, pack_dir : Path, pack_name : str) -> tuple[Path, Path]:
        pack_dir.mkdir(parents=True, exist_ok=True)
        (pack_dir / "partes").mkdir(exist_ok=True)
        (pack_dir / "referencia").mkdir(exist_ok=True)
        json_path = cls.write_json(spec, pack_dir / f"rig_{pack_name}.json")
        readme_path = cls.write_readme(spec, pack_name, pack_dir / "README.txt", rig_filename=json_path.name)
        return json_path, readme_path
