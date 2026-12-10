from __future__ import annotations

from pathlib import Path
from typing import ClassVar

from distortium.animation.bone import BoneSpec, Point
from distortium.animation.pose_library import PoseLibrary
from distortium.animation.rig import RigSpec
from distortium.animation.rig_pack import RigOverlay, RigPack
from distortium.shared.config import Config


class RigPackAdapter:
    '''Traduce un pack de rig (``RigPack``) a lo que usa el juego: un ``RigSpec`` y una ``PoseLibrary``
    (patrón Adapter).

    Así ``Skeleton``, ``RiggedCreature`` y ``SkeletonVisual`` no saben que el esqueleto vino de un JSON
    del pipeline de arte: un jefe hecho con un pack se arma igual que el tigre, que escribe su
    ``RigSpec`` a mano.

    Un pack vive en una carpeta de ``assets/`` con su ``rig_<nombre>.json``, sus piezas en ``partes/``
    y sus hojas en ``referencia/`` (ver ``tools.rig_pack``). ``load`` la abre por su ruta relativa a
    ``assets/`` (``"sprites/cofre"``); los packs leídos se guardan (patrón Flyweight): las poses, los
    clips y el esqueleto de un jefe leen el JSON una sola vez.

    Conversión de coordenadas: el pack mide el pivote y el anclaje normalizados (0..1) sobre la pieza
    (el anclaje, sobre la pieza del PADRE); ``BoneSpec`` los quiere en píxeles del PNG original.
    '''

    PACK_GLOB : str = "rig_*.json"
    PARTS_DIR : str = "partes"

    _packs : ClassVar[dict[Path, RigPack]] = {}

    pack : RigPack
    folder : str            # carpeta del pack relativa a ``assets/`` ("" si es la raíz)

    def __init__(self, pack : RigPack, folder : str = "") -> None:
        self.pack = pack
        self.folder = folder.strip("/")

    @classmethod
    def load(cls, folder : str, assets_root : Path = Config.ASSETS_DIR) -> RigPackAdapter:
        '''El pack de ``assets_root / folder`` (debe haber exactamente un ``rig_*.json``).'''
        directory = assets_root / folder
        found = sorted(directory.glob(cls.PACK_GLOB))
        if len(found) != 1:
            raise FileNotFoundError(f"[RigPackAdapter]: se esperaba un {cls.PACK_GLOB} en {directory}, hay {len(found)}")
        path = found[0].resolve()
        if path not in cls._packs:
            cls._packs[path] = RigPack.load(path)
        return cls(cls._packs[path], folder)

    @classmethod
    def clear_cache(cls) -> None:
        '''Olvida los packs leídos (para pruebas o para recargar el arte en caliente).'''
        cls._packs.clear()

    def image(self, part : str) -> str:
        '''Ruta de la pieza ``part`` relativa a ``assets/`` (como la pide ``BoneSpec.image``).'''
        return "/".join(piece for piece in (self.folder, self.PARTS_DIR, part) if piece)

    def spec(self, overlay : RigOverlay | None = None) -> RigSpec:
        '''El esqueleto del pack como ``RigSpec``, con los ajustes de ``overlay`` (los del juego:
        contactos, escalas, huesos extra...). Los huesos extra van al final, en el orden dado.'''
        active = overlay if overlay is not None else RigOverlay()
        parts = self.pack.parts
        bones : list[BoneSpec] = []
        for entry in self.pack.bones:
            part = parts[entry.part]
            anchor : Point = (0.0, 0.0)
            if entry.parent is not None and entry.anchor_norm is not None:
                anchor = parts[self.pack.bone(entry.parent).part].point(entry.anchor_norm)
            bones.append(BoneSpec(
                name=entry.id,
                image=self.image(entry.part),
                pivot=part.pivot,
                parent=entry.parent,
                anchor=anchor,
                scale=active.global_scale * active.scale.get(entry.id, 1.0),
                z=active.z_overrides.get(entry.id, entry.z),
                tint=active.tint_overrides.get(entry.id, entry.tint),
                rest_angle=active.rest_angle.get(entry.id, 0.0),
                inherit_rotation=active.inherit_rotation.get(entry.id, True),
                contacts=active.contacts.get(entry.id, ()),
                measured=active.measured.get(entry.id, True),
            ))
        bones.extend(active.extra_bones)
        return RigSpec(self.pack.character, tuple(bones))

    def poses(self, angle_sign : float = PoseLibrary.DEFAULT_SIGN) -> PoseLibrary:
        '''Las poses de referencia del pack (ver ``PoseLibrary``).'''
        return PoseLibrary(self.pack, angle_sign)
