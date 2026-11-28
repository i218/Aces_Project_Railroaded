"""Run with Rafale-Transport.blend open in background Blender."""
import struct
import sys
from pathlib import Path

import bpy
from mathutils import Vector


highway, media = map(Path, sys.argv[sys.argv.index("--") + 1:])
sys.path.insert(0, str(highway.resolve() / "tools"))
import build_rafale_cargo as rafale
import build_packed_cargo as packed


# Share the exact Highway packed arrangement. Keep the straps that secure the
# removed surfaces with their racks and give the overbody restraint its own mesh.
overbody_ties = rafale.overbody_ties
restraints = []


def capture_restraints(*args, extended=False):
    if extended:
        restraints.extend(overbody_ties(*args, extended=True))
    return []


def export(name, triangles):
    if name != "AcesW900PackedRafale":
        return
    packed.materials.clear()
    chocks = []
    for name in ("NoseGear", "MainGearLeft", "MainGearRight"):
        gear = bpy.data.objects[name]
        points = [gear.matrix_world @ vertex.co + Vector((0, rafale.PACKED_AIRFRAME_Y, rafale.DECK_TOP))
                  for vertex in gear.data.vertices]
        bottom = min(point.z for point in points)
        contact = [point for point in points if point.z < bottom+.035]
        x = (min(point.x for point in contact)+max(point.x for point in contact))/2
        for edge, sign in ((min(point.y for point in contact), -1), (max(point.y for point in contact), 1)):
            chocks += packed.step((x, edge+sign*.15, rafale.DECK_TOP+.065), (.38,.19,.13), "Wood")
    packed.save_model("AcesRailLoadRafalePacked", triangles + chocks)
    packed.save_model("AcesRailLoadRafalePackedTies", restraints)
    packed.save_atlas("AcesRailRafalePacked")


rafale.overbody_ties = capture_restraints
rafale.export = export
(media / "textures/Vehicles").mkdir(exist_ok=True)
rafale.build()

texture = media / "textures/Vehicles/AcesRailRafalePacked.png"
data = texture.read_bytes()
chunks = bytearray(data[:8])
offset = 8
while offset < len(data):
    size, kind = struct.unpack_from(">I4s", data, offset)
    end = offset + size + 12
    if kind not in (b"eXIf", b"oFFs"):
        chunks.extend(data[offset:end])
    offset = end
texture.write_bytes(chunks)
