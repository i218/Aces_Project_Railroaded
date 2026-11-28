import bpy
import bmesh
import itertools
import math
import numpy as np
import struct
import sys
from pathlib import Path
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

bpy.ops.wm.read_factory_settings(use_empty=True)
media = Path(sys.argv[-1]).resolve()
parts = []
aircraft_only = "--aircraft-only" in sys.argv
model_name = "AcesRailFlatcarAircraft" if aircraft_only else "AcesRailFlatcar"
rail_scale = 1.05
deck_rear, deck_front = (-6.65, 6.65) if aircraft_only else (-11.0, 7.65 + 1/rail_scale)
deck_center = (deck_rear + deck_front) / 2
half_length = (deck_front - deck_rear) / 2
deck_top = 1.157
plane_offset = -.794
truck_station = 4.35 if aircraft_only else half_length*.72
cart_span = 1.115
cart_station = -9.0
wing_cart_station = 4.80
tail_rack_station = -4.36
cart_scale = 1 / rail_scale
atlas_columns = 32
tile_width, strip_height = 32, 64
half_atlas_width, atlas_height = atlas_columns * tile_width, 512
transport_regions = {
    "Vehicles/VSC_F16Body": (8, 72, 352, 352),
    "Vehicles/VSC_F16Detail06": (648, 72, 176, 176),
    "Vehicles/VSC_F16Detail10": (832, 72, 168, 168),
    "Vehicles/VSC_F16Detail03": (648, 256, 112, 112),
    "Vehicles/VSC_F16Detail04": (768, 256, 112, 112),
    "Vehicles/VSC_F16Detail05": (888, 256, 112, 112),
    "Vehicles/VSC_F16Detail11": (368, 352, 112, 112),
    "Vehicles/VSC_F16StorageCanvas": (488, 352, 64, 128),
    "Vehicles/VSC_NavigationLens_Red": (560, 352, 24, 24),
    "Vehicles/VSC_NavigationLens_Green": (592, 352, 24, 24),
    "Exposed wing root": (624, 376, 24, 24),
}
rafale_regions = {
    "Rafale B | Escadron 17": (368, 72, 272, 272),
    "Exposed attachment": (656, 376, 24, 24),
    "Olive canvas": (688, 376, 24, 24),
    "Canvas binding": (720, 376, 24, 24),
}
textured_parts = set()
transport_images = {}
repo = Path(__file__).resolve().parents[1]
cart_models = repo.parent / "ZomboidAcesCore/core/Contents/mods/VehicleSystemsCore/42/media/models_X"
f16_models = repo.parent / "ZomboidAcesCore-F16cm-B40/packs/F16Falcon/Contents/mods/F16Falcon/42/media/models_X"
transport_asset = repo.parent / "artwork/F16-Transport/F16-Transport.blend"
rafale_asset = repo.parent / "artwork/Rafale-Transport/Rafale-Transport.blend"
if "--cart-models" in sys.argv:
    cart_models = Path(sys.argv[sys.argv.index("--cart-models") + 1])
if "--aircraft-models" in sys.argv:
    f16_models = Path(sys.argv[sys.argv.index("--aircraft-models") + 1])
if "--transport-asset" in sys.argv:
    transport_asset = Path(sys.argv[sys.argv.index("--transport-asset") + 1])
if "--rafale-transport-asset" in sys.argv:
    rafale_asset = Path(sys.argv[sys.argv.index("--rafale-transport-asset") + 1])

def beam(name, center, dimensions, palette):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    part = bpy.context.object
    part.name = name
    part.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for face in part.data.polygons:
        for index in face.loop_indices:
            loop = part.data.uv_layers.active.data[index]
            vertex = part.data.vertices[part.data.loops[index].vertex_index].co
            if face.normal.z > .5 and palette in (3, 4, 5, 10):
                # Each plank reads across its entire grain tile.
                u = .14 + .72 * (vertex.x / dimensions[0] + .5)
                v = .09 + .36 * (vertex.y / dimensions[1] + .5)
            elif palette in (1, 2, 23, 24, 25):
                u = .14 + .72 * (vertex.y / dimensions[1] + .5)
                v = .53 + .38 * (vertex.z / dimensions[2] + .5)
            else:
                u, v = .5, .25 if face.normal.z > .5 else .75
            loop.uv = ((palette + u) / atlas_columns, v)
    parts.append(part)

beam("Steel deck", (0, deck_center, 1.04), (3.43, 2*half_length, .20), 1)
beam("Center sill", (0, deck_center, .74), (.67, 2*half_length-.07, .42), 0)
for side in (-1, 1):
    beam("Side sill", (side*1.62, deck_center, .88), (.16, 2*half_length, .38), 2)
    beam("Sill top flange", (side*1.65, deck_center, 1.08), (.18, 2*half_length-.10, .038), 23)
    beam("Sill bottom flange", (side*1.65, deck_center, .69), (.18, 2*half_length-.10, .045), 24)
    beam("Tie rail", (side*1.61, deck_center, 1.17), (.08, 2*half_length-.40, .06), 0)
    for end in (-1, 1):
        y = deck_center+end*(half_length-.11)
        beam("End marking", (side*1.37, y, 1.149), (.42, .18, .022), 6)
        beam("Bolster pad", (side*.73, deck_center+end*truck_station, .63), (.55, 1.02, .20), 0)
        beam("End grab iron", (side*1.18, deck_center+end*(half_length+.015), 1.01), (.36, .045, .038), 26)
        beam("End reflector", (side*1.37, deck_center+end*(half_length+.008), .89), (.16, .024, .065), 6)
        beam("Step tread", (side*1.59, deck_center+end*(half_length-.31), .60), (.36, .40, .07), 24)
        for dy in (-.15, .15):
            beam("Step hanger", (side*1.73, deck_center+end*(half_length-.31)+dy, .77), (.036, .040, .36), 24)
    for index in range(-int(half_length), int(half_length)+1):
        y = deck_center+index*.92
        beam("Sill gusset", (side*1.710, y, .885), (.026, .14, .33), 23)
        for z in (.78, .99):
            beam("Sill rivet", (side*1.729, y, z), (.024, .035, .035), 26)
    for end in (-1, 1):
        beam("Data placard", (side*1.724, deck_center+end*1.80, .88), (.024, .70, .19), 27)

for y in range(-int(half_length)+1, int(half_length), 2):
    beam("Cross member", (0, deck_center+y, .89), (3.22, .16, .20), 0)
plank_count = int(2*(half_length-.15)/.233)
plank_pitch = 2*(half_length-.15)/plank_count
for i in range(plank_count):
    y = deck_rear+.15+(i+.5)*plank_pitch
    beam("Deck plank", (0, y, 1.148), (3.15, plank_pitch-.005, .018), 3 + (i*13+i//7)%3)
    for x in (-1.38, 1.38):
        beam("Plank fastener", (x, y, deck_top+.0007), (.030, .027, .002), 25)
if not aircraft_only:
    # The expanded aft deck supports both cargo carts at full scale.
    for side in (-1, 1):
        beam("Aft deck extension", (side*1.96,cart_station+.47,1.057), (.55,4.76,.20), 2)
        beam("Aft tie rail", (side*2.21,cart_station+.44,1.16), (.07,4.65,.06), 23)
        for offset in (-1.40, -.25, .90, 2.05, 2.70):
            beam("Aft extension bracket", (side*1.90,cart_station+offset,.88), (.53,.16,.21), 24)
for end in (-1, 1):
    width = 4.48 if end < 0 and not aircraft_only else 3.44
    beam("End sill", (0, deck_center+end*(half_length-.108), .94), (width, .18, .38), 2)
    beam("Draft gear housing", (0, deck_center+end*(half_length-.19), .82), (.69,.43,.30), 24)


def swatch(obj, column):
    uv = obj.data.uv_layers.active
    if not uv:
        uv = obj.data.uv_layers.new()
    for face in obj.data.polygons:
        for index in face.loop_indices:
            uv.data[index].uv = ((column+.5)/atlas_columns,.25 if face.normal.z > .3 else .75)
    parts.append(obj)

def hook(x, y, column=15):
    beam("Tie-down mounting plate", (x,y,deck_top+.014),(.22,.19,.028),column)
    bpy.ops.mesh.primitive_torus_add(major_segments=12,minor_segments=6,major_radius=.074,
                                    minor_radius=.021,location=(x,y,deck_top+.088),
                                    rotation=(0,math.pi/2,0))
    obj = bpy.context.object
    obj.name = "Tie-down eye"
    swatch(obj,column)

def cable(name, start, end, column):
    a,b = Vector(start),Vector(end)
    direction = b-a
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=.032, depth=direction.length,
                                       location=(a+b)*.5)
    obj = bpy.context.object
    obj.name = name
    obj.rotation_euler = direction.to_track_quat("Z","Y").to_euler()
    swatch(obj,column)

if not aircraft_only:
    for side, cart_cable in ((-1,17),(1,18)):
        for anchor, cart in ((1.43,.79),(-1.37,-.71)):
            anchor_y, cart_y = cart_station + anchor, cart_station + cart
            x = side*2.11
            hook(x,anchor_y)
            cable("Cart tie-down", (x,anchor_y,deck_top+.088),
                  (side*1.29,cart_y,1.78),cart_cable)

def source_mesh(folder, name, *, faces_target=None):
    # The shipped DirectX meshes store Y up and Z forward.
    lines = iter((folder / (name + ".x")).read_text(encoding="utf-8").splitlines())
    next(lines)
    next(lines)
    vertices = []
    for _ in range(int(next(lines).strip(";"))):
        x, y, z = (float(n) for n in next(lines).strip(";, ").split(";"))
        vertices.append((x*cart_scale,z*cart_scale,y*cart_scale))
    faces = []
    for _ in range(int(next(lines).strip(";"))):
        fields = next(lines).split(";")
        corners = int(fields[0])
        faces.append(tuple(int(i) for i in reversed(fields[1:corners+1])))
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    data.update()
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00008)
    bm.to_mesh(data)
    bm.free()
    obj = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    if faces_target is not None:
        bpy.context.view_layer.objects.active = obj
        modifier = obj.modifiers.new(name="Deck detail budget", type="DECIMATE")
        modifier.ratio = min(1, faces_target / len(data.polygons))
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    return obj


# Freeze F16/StorageProfiles.lua's transport presentation on the wagon:
# exterior, the draped canvas, and no cockpit or airborne effects.
aircraft = []
def texture_transport_mesh(obj, regions):
    uv = obj.data.uv_layers.active.data
    for face in obj.data.polygons:
        material = obj.data.materials[face.material_index]
        material_name = material.name
        if material_name not in transport_images:
            source = next(
                (node.image for node in material.node_tree.nodes if node.type == "TEX_IMAGE" and node.image),
                None,
            ) if material.node_tree else None
            transport_images[material_name] = (source, tuple(material.diffuse_color[:3]))
        x, y, width, height = regions[material_name]
        # The game meshes can use a repeated UV tile (notably V > 1 in
        # Blender). Rebase the whole face before packing it into the atlas.
        uv_points = [uv[loop].uv.copy() for loop in face.loop_indices]
        tile_u = math.floor(sum(point.x for point in uv_points) / len(uv_points))
        tile_v = math.floor(sum(point.y for point in uv_points) / len(uv_points))
        for loop, (u, v) in zip(face.loop_indices, uv_points):
            uv[loop].uv = ((x + 1 + min(1, max(0, u-tile_u)) * (width-2)) / half_atlas_width,
                           (y + 1 + min(1, max(0, v-tile_v)) * (height-2)) / atlas_height)
    obj.data.materials.clear()
    textured_parts.add(obj)
    parts.append(obj)


nose_wheel = source_mesh(f16_models, "VSC_F16MotionNoseWheel_Detail05")
main_wheels = [source_mesh(f16_models, f"VSC_F16MotionMainWheel{side}_Detail05")
               for side in ("L", "R")]

def lowest(wheel):
    return min((vertex.co for vertex in wheel.data.vertices), key=lambda co: co.z)


nose, main_left, main_right = map(lowest, (nose_wheel, *main_wheels))
main = (main_left + main_right) / 2
pitch = math.atan2(main.z - nose.z, nose.y - main.y)

def pitch_point(co):
    return (co.x, co.y * math.cos(pitch) - co.z * math.sin(pitch),
            co.y * math.sin(pitch) + co.z * math.cos(pitch))


contacts = [min((pitch_point(v.co) for v in wheel.data.vertices), key=lambda co: co[2])
            for wheel in (nose_wheel, *main_wheels)]
pallet_top = deck_top + .16
height = pallet_top - min(z for _, _, z in contacts)

def installed_point(co):
    x, y, z = pitch_point(co)
    return (x, y + plane_offset, z + height)


for wheel in (nose_wheel, *main_wheels):
    for vertex in wheel.data.vertices:
        vertex.co = installed_point(vertex.co)

names = ("Aircraft", "Left wing assembly", "Right wing assembly", "Vertical tail assembly",
         "Left stabilizer assembly", "Right stabilizer assembly")
with bpy.data.libraries.load(str(transport_asset)) as (_, imported):
    imported.collections = list(names)
for collection in imported.collections:
    bpy.context.scene.collection.children.link(collection)
bpy.context.view_layer.update()

def copy_transport_mesh(original, transform, name):
    mesh = original.data.copy()
    mesh.transform(transform @ original.matrix_world)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

alignment = (Matrix.Translation((0, plane_offset, pallet_top))
             @ Matrix.Scale(cart_scale, 4))
for collection in (imported.collections if aircraft_only else imported.collections[:1]):
    for original in collection.all_objects:
        if original.type == "MESH":
            body = copy_transport_mesh(original, alignment, original.name + " on pallet")
            aircraft.append(body)
            texture_transport_mesh(body, transport_regions)

if not aircraft_only:
    def pack_assembly(collection, center, rotation):
        meshes = [obj for obj in collection.objects if obj.type == "MESH"]
        packing = rotation @ Matrix.Scale(cart_scale, 4)
        coordinates = [packing @ obj.matrix_world @ v.co
                       for obj in meshes for v in obj.data.vertices]
        low = [min(v[i] for v in coordinates) for i in range(3)]
        high = [max(v[i] for v in coordinates) for i in range(3)]
        packing = Matrix.Translation((center[0]-(low[0]+high[0])/2,
                                      center[1]-(low[1]+high[1])/2,
                                      center[2]-low[2])) @ packing
        assert abs(center[0]) + (high[0]-low[0])/2 < 2.2
        assert deck_rear < center[1]-(high[1]-low[1])/2 < center[1]+(high[1]-low[1])/2 < deck_front
        for obj in meshes:
            part = copy_transport_mesh(obj, packing, obj.name + " packed")
            texture_transport_mesh(part, transport_regions)

    for index, collection in enumerate(imported.collections[1:3]):
        pack_assembly(collection, (0, wing_cart_station, deck_top+.22+index*.38), Matrix.Identity(4))
    pack_assembly(imported.collections[3], (0, tail_rack_station, deck_top+.13),
                  Matrix.Rotation(math.pi/2, 4, "Y"))
    for side, collection in zip((1, -1), imported.collections[4:]):
        pack_assembly(collection, (side*.87, tail_rack_station, deck_top+.39), Matrix.Identity(4))

    # A dedicated wheeled dolly travels with the aircraft, independently of
    # the two player-loadable ammunition carts.
    for x in (-1.07, 1.07):
        beam("Wing dolly runner", (x, wing_cart_station, deck_top+.16), (.18, 3.38, .12), 31)
    for end in (-1, 1):
        y = wing_cart_station+end*.90
        beam("Wing dolly crossmember", (0, y, deck_top+.15), (2.35, .22, .12), 31)
        beam("Wing dolly cradle", (0, y, deck_top+.19), (2.67, .25, .06), 31)
        for x in (-1.08, 1.08):
            bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=.10, depth=.14,
                                               location=(x, y, deck_top+.10),
                                               rotation=(0, math.pi/2, 0))
            bpy.context.object.name = "Wing dolly wheel"
            swatch(bpy.context.object, 31)
    for end in (-1, 1):
        beam("Tail cradle crosspiece", (0, tail_rack_station+end*.67, deck_top+.064),
             (3.48, .21, .128), 31)
    for side in (-1, 1):
        beam("Tail cradle upper support", (side*1.36, tail_rack_station, deck_top+.24),
             (.22, 2.2, .30), 31)

for collection in imported.collections:
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.collections.remove(collection)

# Three tire positions determine the pallet. Its skids and top boards
# share the loaded flag with the aircraft.
main_row = (contacts[1][1] + contacts[2][1]) / 2 + plane_offset
nose_row = contacts[0][1] + plane_offset
center_y = (main_row + nose_row) / 2
pallet_length = nose_row - main_row + .9
for x in (-1.15, 0, 1.15):
    beam("Pallet skid", (x, center_y, deck_top+.045), (.20, pallet_length, .09), 10)
for i in range(13):
    board_pitch = pallet_length / 13
    y = center_y - pallet_length / 2 + (i+.5)*board_pitch
    beam("Pallet board", (0, y, pallet_top-.035), (2.86, board_pitch, .07), 10)

# Other aircraft travel in a low crate. The common crate fits both decks
# and keeps the standard wagon's two aft cart slots available.
crate_y = deck_center
crate_start = len(parts)
beam("Aircraft crate", (0, crate_y, deck_top+.56), (2.56, 6.10, .92), 19)
for x in (-1.10, 1.10):
    beam("Crate skid", (x, crate_y, deck_top+.05), (.18, 6.25, .10), 20)
for y in (crate_y-2.84, crate_y-.92, crate_y+.92, crate_y+2.84):
    beam("Crate top brace", (0, y, deck_top+1.05), (2.63, .16, .07), 20)
    for side in (-1, 1):
        beam("Crate side brace", (side*1.30, y, deck_top+.56), (.07, .16, .97), 20)
for y in (crate_y-1.72, crate_y+1.72):
    for side in (-1, 1):
        cable("Crate tie-down", (side*1.55,y,deck_top+.04), (side*1.31,y,deck_top+1.05), 21)
    cable("Crate tie-down", (-1.31,y,deck_top+1.05), (1.31,y,deck_top+1.05), 21)
crate_parts = parts[crate_start:]

def aircraft_lashing(y, airframe, cable_column, hook_column):
    left = (-1.53, deck_top+.088)
    right = (1.53, deck_top+.088)
    for x, z in (left, right):
        hook(x, y, hook_column)
    # Follow the upper convex envelope of the airframe section, as a taut
    # cable under tension would. Sample it in wagon space after landing pitch.
    section = []
    for obj in airframe:
        for edge in obj.data.edges:
            a, b = (obj.data.vertices[i].co for i in edge.vertices)
            if (a.y-y)*(b.y-y) < 0:
                point = a.lerp(b, (y-a.y)/(b.y-a.y))
                section.append((point.x, point.z))
    assert section and min(x for x, _ in section) > left[0]+.06
    assert max(x for x, _ in section) < right[0]-.06
    points = [left, right]
    for x, z in section:
        points.append((x + math.copysign(.036, x), z+.036))
    route = []
    for point in sorted(points):
        while len(route) >= 2:
            a, b = route[-2:]
            cross = (b[0]-a[0])*(point[1]-a[1]) - (b[1]-a[1])*(point[0]-a[0])
            if cross < 0:
                break
            route.pop()
        route.append(point)
    assert len(route) > 2 and route[0] == left and route[-1] == right
    curve = bpy.data.curves.new("Fuselage lashing", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = .022
    curve.bevel_resolution = 2
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(route)-1)
    for control, (x, z) in zip(spline.points, route):
        control.co = (x, y, z, 1)
    obj = bpy.data.objects.new("Fuselage lashing", curve)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    swatch(bpy.context.object, cable_column)


for station in ((5.70, -2.62) if aircraft_only else (3.35, -1.72)):
    _, y, _ = installed_point(Vector((0, station, 0)) * cart_scale)
    aircraft_lashing(y, aircraft, 16, 30)


def chock(x, y, z, side, column, width=.27):
    # The high lip faces the tyre. Stowed chocks have the same geometry.
    depth, height = .23, .135
    outer, inner = y + side*depth, y
    vertices = [(x+dx, cy, cz) for dx in (-width/2, width/2)
                for cy, cz in ((outer,z), (inner,z), (inner,z+height))]
    faces = [(0,1,2),(5,4,3),(0,3,4,1),(1,4,5,2),(2,5,3,0)]
    if side < 0:
        faces = [tuple(reversed(face)) for face in faces]
    data = bpy.data.meshes.new("Wheel chock")
    data.from_pydata(vertices, [], faces)
    data.update()
    obj = bpy.data.objects.new(data.name, data)
    bpy.context.collection.objects.link(obj)
    swatch(obj, column)


for wheel in (nose_wheel, *main_wheels):
    coords = [vertex.co for vertex in wheel.data.vertices]
    x = (min(v.x for v in coords)+max(v.x for v in coords))/2
    width = .16 if wheel == nose_wheel else .29
    top = pallet_top+.135
    low_tyre = [v.y for v in coords if v.z <= top]
    for edge in wheel.data.edges:
        a, b = (coords[i] for i in edge.vertices)
        if (a.z-top)*(b.z-top) < 0:
            low_tyre.append(a.lerp(b, (top-a.z)/(b.z-a.z)).y)
    chock(x, min(low_tyre)-.010, pallet_top, -1, 28, width)
    chock(x, max(low_tyre)+.010, pallet_top, 1, 28, width)
    bpy.data.objects.remove(wheel, do_unlink=True)

stow_x, stow_y = -1.15, deck_front-.89
beam("Chock storage tray", (stow_x, stow_y, deck_top+.026), (.69,.85,.052), 29)
for side in (-1, 1):
    beam("Chock tray side lip", (stow_x+side*.33, stow_y, deck_top+.065), (.035,.85,.038), 29)
    for row, width in zip((-.27, 0, .27), (.16, .29, .29)):
        chock(stow_x+side*.163, stow_y+row-.105, deck_top+.052, 1, 29, width)

for x, y, z in contacts:
    assert abs(z + height - pallet_top) < .008
    assert abs(x) < 1.43 and abs(y + plane_offset - center_y) < pallet_length / 2
assert all(deck_rear < v.co.y < deck_front for obj in aircraft for v in obj.data.vertices)
print("Aircraft tire contacts on pallet", [(round(x, 4), round(y + plane_offset, 4),
                                            round(z + height, 4)) for x, y, z in contacts])
print("F-16 exterior bounds in model units", [
    tuple(round(fn(v.co[i] for obj in aircraft for v in obj.data.vertices), 4)
          for fn in (min, max))
    for i in range(3)
])

if not aircraft_only:
    cart_parts = [(source_mesh(cart_models, "VSC_AmmoCart", faces_target=3600), 0, 0, False)]
    for side, x in (("Left",.84889),("Right",-.85546)):
        for end, y in (("Front",1.06047),("Rear",-1.06047)):
            cart_parts.append((source_mesh(cart_models, "VSC_AmmoCartWheel"+end+side, faces_target=360),x,y,True))

    for corner, x, palette_start in (("left",-cart_span,11),("right",cart_span,13)):
        for original, dx, dy, wheel in cart_parts:
            part = original.copy()
            part.data = original.data.copy()
            part.name = corner + " " + original.name
            bpy.context.collection.objects.link(part)
            part.location = (x+dx*cart_scale,cart_station+dy*cart_scale,deck_top+.3171*cart_scale)
            uv = part.data.uv_layers.new().data
            for face in part.data.polygons:
                for i in face.loop_indices:
                    uv[i].uv = ((palette_start+int(wheel)+.5)/atlas_columns,.25 if face.normal.z > .5 else .75)
            parts.append(part)
    for original, _, _, _ in cart_parts:
        bpy.data.objects.remove(original,do_unlink=True)
rafale_parts = set()
rafale_airframe = []
rafale_contacts = []
with bpy.data.libraries.load(str(rafale_asset)) as (_, rafale):
    rafale.collections = ["Rafale B Transport"]
collection, = rafale.collections
bpy.context.scene.collection.children.link(collection)
bpy.context.view_layer.update()
originals = [obj for obj in collection.all_objects if obj.type == "MESH"]
stations = [(obj.matrix_world @ vertex.co).y * cart_scale
            for obj in originals for vertex in obj.data.vertices]
rafale_pivot = (min(stations)+max(stations))/2
# The short wagon centres the airframe's actual bounds. The longer wagon
# moves it forward to clear the cart slots while preserving both headings.
rafale_offset = -rafale_pivot if aircraft_only else .45
rafale_pivot += rafale_offset
rafale_pose = Matrix.Translation((0, rafale_offset, pallet_top)) @ Matrix.Scale(cart_scale, 4)
for original in originals:
    model = copy_transport_mesh(original, rafale_pose, "Rafale " + original.name)
    if original.name in ("NoseGear", "MainGearLeft", "MainGearRight"):
        lower = [v.co.copy() for v in model.data.vertices if v.co.z < pallet_top+.055]
        rafale_contacts.append(sum(lower, Vector()) / len(lower))
    rafale_airframe.append(model)
    texture_transport_mesh(model, rafale_regions)
rafale_parts.update(rafale_airframe)
for original in list(collection.all_objects):
    bpy.data.objects.remove(original, do_unlink=True)
for child in list(collection.children):
    bpy.data.collections.remove(child)
bpy.data.collections.remove(collection)

rear_overhang = max(0, deck_rear - (min(stations)+rafale_offset))
front_overhang = max(0, (max(stations)+rafale_offset) - deck_front)
if aircraft_only:
    assert abs(rear_overhang-front_overhang) < .001
    assert max(rear_overhang, front_overhang)*rail_scale < .70
    # The nose and fin may project past the deck, clear of the coupler gear.
    assert all(vertex.co.z > deck_top+.20 for model in rafale_airframe for vertex in model.data.vertices
               if not deck_rear <= vertex.co.y <= deck_front)
else:
    assert not (rear_overhang or front_overhang)
print("Rafale overhang in tiles (rear, front):", rear_overhang*rail_scale, front_overhang*rail_scale)

start = len(parts)
assert len(rafale_contacts) == 3
print("Rafale tyre contacts on deck:", [tuple(contact) for contact in rafale_contacts])
for x, row, z in rafale_contacts:
    width = min(.72, 2*(1.575-abs(x)))
    assert width >= .30 and deck_rear+.55 < row < deck_front-.55
    assert abs(z-pallet_top) < .055
    beam("Rafale wheel pallet", (x, row, deck_top+.08), (width, 1.10, .16), 9)
    for direction in (-1, 1):
        chock(x, row+direction*.25, pallet_top, direction, 8)
# Keep both straps ahead of the delta wing so their runs reach the deck
# without passing through wings, canards or landing gear.
for y in (2.70, 5.15):
    aircraft_lashing(y+rafale_offset, rafale_airframe, 22, 22)
rafale_parts.update(parts[start:])

# Alternate packed pose. The aircraft and wing dolly turn together.
# Ammunition carts and the front-left stowage tray stay fixed to the wagon.
reversible = {8, 9, 10, 16, 28, 30, 31}
aircraft_y = [v.co.y for obj in aircraft for v in obj.data.vertices]
pivot = (min(aircraft_y)+max(aircraft_y))/2
front_parts = tuple(parts)
bpy.context.view_layer.update()
reverse_pose = Matrix.Translation((0,2*pivot,0)) @ Matrix.Rotation(math.pi,4,"Z")
rafale_reverse = Matrix.Translation((0,2*rafale_pivot,0)) @ Matrix.Rotation(math.pi,4,"Z")
if not aircraft_only:
    def surface(objects, pose):
        vertices, faces = [], []
        for obj in objects:
            mesh_pose = pose @ obj.matrix_world
            start = len(vertices)
            vertices.extend(mesh_pose @ vertex.co for vertex in obj.data.vertices)
            faces.extend(tuple(start+i for i in face.vertices) for face in obj.data.polygons)
        return BVHTree.FromPolygons(vertices, faces)

    identity = Matrix.Identity(4)
    stowed = [part for part in textured_parts if part.name.endswith(" packed")]
    secured = aircraft + [
        part for part in front_parts
        if part.name.startswith(("Fuselage lashing", "Wheel chock"))
        and int(part.data.uv_layers.active.data[0].uv.x*atlas_columns) in (16, 28)
    ]
    ammunition = [part for part in front_parts if part.name.startswith(
        ("left VSC_AmmoCart", "right VSC_AmmoCart", "Cart tie-down")
    )]
    ammo_surface = surface(ammunition, identity)
    assert not surface(crate_parts, identity).overlap(ammo_surface), "Aircraft crate intersects ammunition carts"
    for pose in (identity, rafale_reverse):
        assert not surface(rafale_parts, pose).overlap(ammo_surface), "Rafale cargo intersects ammunition carts"
    assert not surface(stowed, identity).overlap(surface(secured, identity)), "Packed parts intersect aircraft or restraints"
    for pose in (identity, reverse_pose):
        for part in stowed:
            mesh_pose = pose @ part.matrix_world
            assert all(deck_rear < (mesh_pose @ vertex.co).y < deck_front
                       for vertex in part.data.vertices), "Packed parts extend past the deck"
        assert not surface(stowed, pose).overlap(ammo_surface), "Packed parts intersect ammunition carts"

for part in front_parts:
    uv = part.data.uv_layers.active.data
    column = int(uv[0].uv.x*atlas_columns)
    if part not in textured_parts and part not in rafale_parts and column not in reversible:
        continue
    reverse = part.copy()
    reverse.name = part.name + " (reversed)"
    reverse.data = part.data.copy()
    bpy.context.collection.objects.link(reverse)
    matrix = part.matrix_world.copy()
    reverse.matrix_world = (rafale_reverse if part in rafale_parts else reverse_pose) @ matrix
    for point in reverse.data.uv_layers.active.data:
        point.uv.x = point.uv.x*.5 + .5
        if part not in textured_parts:
            point.uv.y *= strip_height/atlas_height
    parts.append(reverse)
for part in front_parts:
    for point in part.data.uv_layers.active.data:
        point.uv.x *= .5
        if part not in textured_parts:
            point.uv.y *= strip_height/atlas_height


bpy.ops.object.select_all(action="DESELECT")
for part in parts:
    part.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = model_name
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
mesh.data.transform(Matrix.Translation((0, -deck_center, 0)))
bpy.ops.object.armature_add()
armature = bpy.context.object
armature.name = "Arm"
armature.data.bones[0].name = "Bip01"
group = mesh.vertex_groups.new(name="Bip01")
group.add(list(range(len(mesh.data.vertices))), 1, "REPLACE")
modifier = mesh.modifiers.new(name="Bind deck", type="ARMATURE")
modifier.object = armature
mesh.parent = armature
bpy.ops.export_scene.fbx(filepath=str(media/"models_X/AcesRail"/(model_name+".fbx")),
                         add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y")

palette = [(0.07,0.08,0.08),(.18,.19,.19),(.15,.19,.17),(.28,.23,.17),
           (.25,.21,.15),(.30,.25,.18),(.80,.64,.19),(.18,.18,.18)]
palette.extend([(.83,.58,.20),(.38,.27,.16),(.38,.27,.16),(.17,.26,.20),
                (.07,.075,.08),(.17,.26,.20),(.07,.075,.08),(.37,.36,.31)])
palette.extend([(.66,.50,.29)]*3)
palette.extend([(.34,.32,.22),(.23,.24,.18),(.68,.49,.29),(.66,.50,.29)])
if aircraft_only:
    # Both models use the same material atlas and aircraft mask. The short
    # body contains no cart or cart tie-down geometry.
    sys.exit(0)

palette.extend([(.24,.29,.27),(.11,.14,.13),(.17,.14,.11),(.38,.39,.35),(.23,.27,.24),(.83,.58,.20),(.83,.58,.20)])
palette.extend([(.15,.16,.16)]*(atlas_columns-len(palette)))

atlas_width = 2*half_atlas_width
wood = {3, 4, 5, 9, 10}
steel = {0, 1, 2, 23, 24, 26, 27}
def color_at(column, x, y):
    base = palette[column]
    brightness = 1 if y < strip_height/2 else .80
    grain = 0
    if column in wood:
        w = y + .66*math.sin(x*.22+y*.06) + .44*math.sin(x*.57+y*.11)
        grain = .070*math.sin(w*1.11) + .043*math.sin(w*2.64 + column)
        grain += ((x*47+y*113+x*y*7)%53/52-.50)*.09
    if column in steel:
        grain = ((x*181+y*89+x*y*43)%97/96-.50)*.09
        if (x*17 + y*5 + x*y*3) % 71 < 6:
            return (base[0]*1.15, base[1]*.80, base[2]*.58)
    if column == 27 and y in (38, 39, 43, 48, 49, 52) and 5 <= x <= (19 if y < 44 else 15):
        return (.62,.62,.51)
    return tuple(value*(brightness+grain) for value in base)

atlas = np.zeros((atlas_height, atlas_width, 4), dtype=np.float32)
strip = np.array([color_at((x//tile_width)%atlas_columns, x%tile_width, y)
                  for y in range(strip_height) for x in range(atlas_width)], dtype=np.float32)
atlas[:strip_height, :, :3] = strip.reshape(strip_height, atlas_width, 3)
for material, (x, y, width, height) in (transport_regions | rafale_regions).items():
    source, diffuse = transport_images[material]
    if source:
        source_width, source_height = source.size
        rgba = np.empty(source_width*source_height*4, dtype=np.float32)
        source.pixels.foreach_get(rgba)
        pixels = rgba.reshape(source_height, source_width, 4)
        xs = np.arange(width)*source_width//width
        ys = np.arange(height)*source_height//height
        colors = pixels[ys[:, None], xs, :3]
    else:
        colors = diffuse
    for offset in (0, half_atlas_width):
        atlas[y:y+height, offset+x:offset+x+width, :3] = colors


def save_atlas(image, target):
    image.filepath_raw = str(target)
    image.file_format = "PNG"
    image.save()
    # Blender supplies EXIF and image-offset chunks even when saving generated
    # images. Preserve the pixels and color profile without those headers.
    data = target.read_bytes()
    chunks = bytearray(data[:8])
    offset = 8
    while offset < len(data):
        size, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + size + 12
        if kind not in (b"eXIf", b"oFFs"):
            chunks.extend(data[offset:end])
        offset = end
    target.write_bytes(chunks)


for plane, left, right, backwards in itertools.product((0,1,2),(0,1,2),(0,1,2),(False,True)):
    if backwards and plane == 0:
        continue
    mask = f"{plane}{left}{right}"
    if backwards:
        name = "AcesRailFlatcarReverse" + mask
    else:
        name = {"000":"AcesRailFlatcar","100":"AcesRailFlatcarLoaded"}.get(mask,"AcesRailFlatcarCargo"+mask)
    image = bpy.data.images.new(name, width=atlas_width, height=atlas_height, alpha=True)
    visible = [1]*8+[int(plane>0)]*3+[int(left>0)]*2+[int(right>0)]*2+[1]
    visible += [int(value==2) for value in (plane,left,right)] + [0,0,0,0]
    visible += [1]*5 + [int(plane>0),int(plane==0),1,int(plane>0)]
    alternate = [0]*atlas_columns
    for column in reversible:
        if backwards:
            alternate[column] = visible[column]
            visible[column] = 0
    # On an empty wagon only the forward set of aircraft anchor eyes shows.
    visible += alternate
    atlas[:strip_height, :, 3] = np.repeat(visible, tile_width)
    atlas[strip_height:, :, 3] = 0
    if plane > 0:
        offset = half_atlas_width if backwards else 0
        for x, y, width, height in transport_regions.values():
            atlas[y:y+height, offset+x:offset+x+width, 3] = 1
    image.pixels.foreach_set(atlas.ravel())
    body = media/"textures/Body"
    body.mkdir(parents=True, exist_ok=True)
    save_atlas(image, body/(name+".png"))
    if mask == "000":
        save_atlas(image, media/"textures"/(name+".png"))
    if plane == 0:
        # The packed Rafale is drawn as attachments with its own wheel chocks.
        # Keep the cart layers and hide the empty wagon's chock tray contents.
        atlas[:strip_height, 29*tile_width:30*tile_width, 3] = 0
        image.pixels.foreach_set(atlas.ravel())
        save_atlas(image, body/("AcesRailFlatcarPacked" + mask + ".png"))
    if not backwards and plane:
        generic = visible[:]
        for column in reversible:
            generic[column] = 0
        generic[19:22] = [1, 1, int(plane == 2)]
        crate_atlas = np.zeros_like(atlas)
        crate_atlas[:strip_height, :, :3] = atlas[:strip_height, :, :3]
        crate_atlas[:strip_height, :, 3] = np.repeat(generic, tile_width)
        image = bpy.data.images.new("Crated" + mask, width=atlas_width, height=atlas_height, alpha=True)
        image.pixels.foreach_set(crate_atlas.ravel())
        save_atlas(image, body/("AcesRailFlatcarCrated"+mask+".png"))
    if plane:
        rafale_visual = visible[:]
        for column in reversible:
            rafale_visual[column] = 0
            rafale_visual[column+atlas_columns] = 0
        side = atlas_columns if backwards else 0
        rafale_visual[8+side] = 1
        rafale_visual[9+side] = 1
        rafale_visual[22+side] = int(plane == 2)
        rafale_atlas = np.zeros_like(atlas)
        rafale_atlas[:strip_height, :, :3] = atlas[:strip_height, :, :3]
        rafale_atlas[:strip_height, :, 3] = np.repeat(rafale_visual, tile_width)
        offset = half_atlas_width if backwards else 0
        for x, y, width, height in rafale_regions.values():
            rafale_atlas[y:y+height, offset+x:offset+x+width] = atlas[y:y+height, offset+x:offset+x+width]
            rafale_atlas[y:y+height, offset+x:offset+x+width, 3] = 1
        label = "AcesRailFlatcarRafale" + ("Reverse" if backwards else "") + mask
        image = bpy.data.images.new(label, width=atlas_width, height=atlas_height, alpha=True)
        image.pixels.foreach_set(rafale_atlas.ravel())
        save_atlas(image, body/(label+".png"))
