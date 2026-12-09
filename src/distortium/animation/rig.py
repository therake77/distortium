from __future__ import annotations

from dataclasses import dataclass

from distortium.animation.bone import BoneSpec


@dataclass(frozen=True)
class RigSpec:
    '''Descripción completa de un esqueleto: sus huesos, en cualquier orden.

    Es solo datos (patrón Builder del lado de ``Skeleton.load``): el mismo ``RigSpec`` sirve para
    armar el esqueleto a cualquier altura en pantalla. Al crearse valida la jerarquía: nombres únicos,
    una sola raíz, padres existentes y sin ciclos.
    '''

    name : str
    bones : tuple[BoneSpec, ...]

    def __post_init__(self) -> None:
        names = [bone.name for bone in self.bones]
        if len(set(names)) != len(names):
            raise ValueError(f"[RigSpec {self.name}]: hay huesos con el mismo nombre")
        roots = [bone.name for bone in self.bones if bone.parent is None]
        if len(roots) != 1:
            raise ValueError(f"[RigSpec {self.name}]: debe haber exactamente una raíz, hay {roots}")
        for bone in self.bones:
            if bone.parent is not None and bone.parent not in names:
                raise ValueError(f"[RigSpec {self.name}]: el padre {bone.parent!r} de {bone.name!r} no existe")
        self.ordered()      # detecta ciclos

    def ordered(self) -> list[BoneSpec]:
        '''Los huesos con cada padre antes que sus hijos (orden en que se resuelve la cinemática).'''
        result : list[BoneSpec] = []
        placed : set[str] = set()
        pending = list(self.bones)
        while pending:
            ready = [bone for bone in pending if bone.parent is None or bone.parent in placed]
            if not ready:
                raise ValueError(f"[RigSpec {self.name}]: la jerarquía tiene un ciclo")
            for bone in ready:
                result.append(bone)
                placed.add(bone.name)
                pending.remove(bone)
        return result
