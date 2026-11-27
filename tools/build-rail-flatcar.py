import bpy
import bmesh
import itertools
import math
import sys
from pathlib import Path
from mathutils import Matrix, Vector

bpy.ops.wm.read_factory_settings(use_empty=True)
media = Path(sys.argv[-1])
parts = []
aircraft_only = "--aircraft-only" in sys.argv
model_name = "AcesRailFlatcarAircraft" if aircraft_only else "AcesRailFlatcar"
half_length = 6.65 if aircraft_only else 9.05
deck_top = 1.157
plane_offset = -.794 if aircraft_only else 1.35
truck_station = 4.35 if aircraft_only else 6.51
cart_span = 1.115
cart_station = -7.15
rail_scale = 1.05
cart_scale = 1 / rail_scale
atlas_columns = 32
repo = Path(__file__).resolve().parents[1]
cart_models = repo.parent / "ZomboidAcesCore/core/Contents/mods/VehicleSystemsCore/42/media/models_X"
f16_models = repo.parent / "ZomboidAcesCore-F16cm-B40/packs/F16Falcon/Contents/mods/F16Falcon/42/media/models_X"
if "--cart-models" in sys.argv:
    cart_models = Path(sys.argv[sys.argv.index("--cart-models") + 1])
if "--aircraft-models" in sys.argv:
    f16_models = Path(sys.argv[sys.argv.index("--aircraft-models") + 1])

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

beam("Steel deck", (0, 0, 1.04), (3.43, 2*half_length, .20), 1)
beam("Center sill", (0, 0, .74), (.67, 2*half_length-.07, .42), 0)
for side in (-1, 1):
    beam("Side sill", (side*1.62, 0, .88), (.16, 2*half_length, .38), 2)
    beam("Sill top flange", (side*1.65, 0, 1.08), (.18, 2*half_length-.10, .038), 23)
    beam("Sill bottom flange", (side*1.65, 0, .69), (.18, 2*half_length-.10, .045), 24)
    beam("Tie rail", (side*1.61, 0, 1.17), (.08, 2*half_length-.40, .06), 0)
    for end in (-1, 1):
        y = end*(half_length-.11)
        beam("End marking", (side*1.37, y, 1.149), (.42, .18, .022), 6)
        beam("Bolster pad", (side*.73, end*truck_station, .63), (.55, 1.02, .20), 0)
        beam("End grab iron", (side*1.18, end*(half_length+.015), 1.01), (.36, .045, .038), 26)
        beam("End reflector", (side*1.37, end*(half_length+.008), .89), (.16, .024, .065), 6)
        beam("Step tread", (side*1.59, end*(half_length-.31), .60), (.36, .40, .07), 24)
        for dy in (-.15, .15):
            beam("Step hanger", (side*1.73, end*(half_length-.31)+dy, .77), (.036, .040, .36), 24)
    for index in range(-int(half_length), int(half_length)+1):
        y = index*.92
        beam("Sill gusset", (side*1.710, y, .885), (.026, .14, .33), 23)
        for z in (.78, .99):
            beam("Sill rivet", (side*1.729, y, z), (.024, .035, .035), 26)
    for end in (-1, 1):
        beam("Data placard", (side*1.724, end*1.80, .88), (.024, .70, .19), 27)

for y in range(-int(half_length)+1, int(half_length), 2):
    beam("Cross member", (0, y, .89), (3.22, .16, .20), 0)
plank_count = int(2*(half_length-.15)/.233)
plank_pitch = 2*(half_length-.15)/plank_count
for i in range(plank_count):
    y = -half_length+.15+(i+.5)*plank_pitch
    beam("Deck plank", (0, y, 1.148), (3.15, plank_pitch-.005, .018), 3 + (i*13+i//7)%3)
    for x in (-1.38, 1.38):
        beam("Plank fastener", (x, y, deck_top+.0007), (.030, .027, .002), 25)
if not aircraft_only:
    # The expanded aft deck supports both cargo carts at full scale.
    for side in (-1, 1):
        beam("Aft deck extension", (side*1.96,-6.68,1.057), (.55,4.76,.20), 2)
        beam("Aft tie rail", (side*2.21,-6.71,1.16), (.07,4.65,.06), 23)
        for y in (-8.55, -7.40, -6.25, -5.10, -4.45):
            beam("Aft extension bracket", (side*1.90,y,.88), (.53,.16,.21), 24)
for end in (-1, 1):
    width = 4.48 if end < 0 and not aircraft_only else 3.44
    beam("End sill", (0, end*(half_length-.108), .94), (width, .18, .38), 2)
    beam("Draft gear housing", (0, end*(half_length-.19), .82), (.69,.43,.30), 24)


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
        for anchor_y, cart_y in ((-5.72,-6.36),(-8.52,-7.86)):
            x = side*2.11
            hook(x,anchor_y)
            cable("Cart tie-down", (x,anchor_y,deck_top+.088),
                  (side*1.29,cart_y,1.78),cart_cable)

def source_mesh(folder, name, *, faces_target=None, dissolve_planar=False, source_uv=False):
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
    if source_uv:
        for line in lines:
            if line.strip() == "MeshTextureCoords {":
                break
        coords = [tuple(map(float, next(lines).strip(";, ").split(";")))
                  for _ in range(int(next(lines).strip(";")))]
        uv = data.uv_layers.new().data
        for loop in data.loops:
            u, v = coords[loop.vertex_index]
            uv[loop.index].uv = ((19.04 + .92*u)/atlas_columns, .02 + .96*(1-v))
    bm = bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00008)
    if dissolve_planar:
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(2),
                                 verts=list(bm.verts), edges=list(bm.edges))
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
def airframe(name, column, *, dissolve_planar=False, source_uv=False):
    obj = source_mesh(f16_models, "VSC_F16" + name, dissolve_planar=dissolve_planar, source_uv=source_uv)
    aircraft.append((obj, column))
    return obj


airframe("Airframe_BodyFixed", 8)
airframe("Airframe_BodyRadome", 9)
airframe("Airframe_Detail06FixedNoSeat_DebugOther", 8)
airframe("Airframe_Detail10_DebugOther", 8)
airframe("MotionCanopy_Detail05", 8)
canvas_cover = airframe("StorageDrape", 19, source_uv=True)
for name in ("Rudder", "NoseStrut", "NoseSupport", "NoseSupportLink01",
             "GearDoorNose", "GearDoorNoseInner"):
    airframe("Motion" + name, 8)
nose_wheel = airframe("MotionNoseWheel_Detail05", 21)
main_wheels = []
for side in ("L", "R"):
    airframe(f"MotionLef{side}_Body", 8, dissolve_planar=True)
    for control in ("Tail", "Aileron", "Flap", "GearDoor"):
        airframe(f"Motion{control}{side}_Body", 8)
    for brake in ("L", "U"):
        airframe(f"MotionBrake{side}{brake}_Body", 8)
    airframe(f"MotionMainStrut{side}", 20)
    for link in range(1, 5):
        airframe(f"MotionMainStrut{side}Link{link:02}", 20)
    main_wheels.append(airframe(f"MotionMainWheel{side}_Detail05", 21))
for petal in range(1, 13):
    airframe(f"MotionNozzlePetal{petal:02}", 22)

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


for obj, column in aircraft:
    for vertex in obj.data.vertices:
        vertex.co = installed_point(vertex.co)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    for face in bm.faces:
        face.smooth = True
    for edge in bm.edges:
        edge.smooth = edge.is_manifold and edge.calc_face_angle() < math.radians(35)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    if obj == canvas_cover:
        parts.append(obj)
    else:
        swatch(obj, column)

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

def aircraft_lashing(station):
    _, y, _ = installed_point(Vector((0, station, 0)) * cart_scale)
    left = (-1.53, deck_top+.088)
    right = (1.53, deck_top+.088)
    for x, z in (left, right):
        hook(x, y, 30)
    # Follow the upper convex envelope of the airframe section, as a taut
    # cable under tension would. Sample it in wagon space after landing pitch.
    section = []
    for obj, _ in aircraft:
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
    swatch(bpy.context.object, 16)


aircraft_lashing(5.70)
aircraft_lashing(-2.62)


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

stow_x, stow_y = -1.15, half_length-.89
beam("Chock storage tray", (stow_x, stow_y, deck_top+.026), (.69,.85,.052), 29)
for side in (-1, 1):
    beam("Chock tray side lip", (stow_x+side*.33, stow_y, deck_top+.065), (.035,.85,.038), 29)
    for row, width in zip((-.27, 0, .27), (.16, .29, .29)):
        chock(stow_x+side*.163, stow_y+row-.105, deck_top+.052, 1, 29, width)

for x, y, z in contacts:
    assert abs(z + height - pallet_top) < .008
    assert abs(x) < 1.43 and abs(y + plane_offset - center_y) < pallet_length / 2
assert max(abs(v.co.y) for obj, _ in aircraft for v in obj.data.vertices) < half_length
print("Aircraft tire contacts on pallet", [(round(x, 4), round(y + plane_offset, 4),
                                            round(z + height, 4)) for x, y, z in contacts])
print("F-16 exterior bounds in model units", [
    tuple(round(fn(v.co[i] for obj, _ in aircraft for v in obj.data.vertices), 4)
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
# Alternate packed pose. Only the airframe and its transport hardware turn;
# carts and the front-left stowage tray remain attached to the wagon.
reversible = {8, 9, 10, 16, 19, 20, 21, 22, 28, 30}
aircraft_y = [v.co.y for obj, _ in aircraft for v in obj.data.vertices]
pivot = (min(aircraft_y)+max(aircraft_y))/2
front_parts = tuple(parts)
bpy.context.view_layer.update()
for part in front_parts:
    uv = part.data.uv_layers.active.data
    column = int(uv[0].uv.x*atlas_columns)
    if column not in reversible:
        continue
    reverse = part.copy()
    reverse.name = part.name + " (reversed)"
    reverse.data = part.data.copy()
    bpy.context.collection.objects.link(reverse)
    matrix = part.matrix_world.copy()
    reverse.matrix_world = (Matrix.Translation((0,2*pivot,0))
                            @ Matrix.Rotation(math.pi,4,"Z") @ matrix)
    for point in reverse.data.uv_layers.active.data:
        point.uv.x = point.uv.x*.5 + .5
    parts.append(reverse)
for part in front_parts:
    for point in part.data.uv_layers.active.data:
        point.uv.x *= .5


bpy.ops.object.select_all(action="DESELECT")
for part in parts:
    part.select_set(True)
bpy.context.view_layer.objects.active = parts[0]
bpy.ops.object.join()
mesh = bpy.context.object
mesh.name = model_name
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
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
palette.extend([(.43,.47,.50),(.55,.56,.51),(.38,.27,.16),(.17,.26,.20),
                (.07,.075,.08),(.17,.26,.20),(.07,.075,.08),(.37,.36,.31)])
palette.extend([(.66,.50,.29)]*3)
palette.extend([(.10,.17,.20),(.54,.55,.51),(.055,.06,.065),(.19,.20,.19)])
if aircraft_only:
    # Both models use the same material atlas and aircraft mask. The short
    # body contains no cart or cart tie-down geometry.
    sys.exit(0)

palette.extend([(.24,.29,.27),(.11,.14,.13),(.17,.14,.11),(.38,.39,.35),(.23,.27,.24),(.83,.58,.20),(.83,.58,.20)])
palette.extend([(.15,.16,.16)]*(atlas_columns-len(palette)))

tile_width, tile_height = 24, 64
atlas_width = atlas_columns*tile_width*2
wood = {3, 4, 5, 10}
steel = {0, 1, 2, 23, 24, 26, 27}
canvas_path = f16_models.parent / "textures/Vehicles/VSC_F16StorageCanvas.png"
canvas = bpy.data.images.load(str(canvas_path))
canvas_pixels = canvas.pixels[:]
canvas_w, canvas_h = canvas.size

def color_at(column, x, y):
    if column == 19:
        sx = x * canvas_w // tile_width
        sy = y * canvas_h // tile_height
        index = 4*(sy*canvas_w+sx)
        return canvas_pixels[index:index+3]
    base = palette[column]
    brightness = 1 if y < tile_height/2 else .80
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

colors = [color_at((x//tile_width)%atlas_columns, x%tile_width, y) for y in range(tile_height) for x in range(atlas_width)]
for plane, left, right, backwards in itertools.product((0,1,2),(0,1,2),(0,1,2),(False,True)):
    if backwards and plane == 0:
        continue
    mask = f"{plane}{left}{right}"
    if backwards:
        name = "AcesRailFlatcarReverse" + mask
    else:
        name = {"000":"AcesRailFlatcar","100":"AcesRailFlatcarLoaded"}.get(mask,"AcesRailFlatcarCargo"+mask)
    image = bpy.data.images.new(name, width=atlas_width, height=tile_height, alpha=True)
    visible = [1]*8+[int(plane>0)]*3+[int(left>0)]*2+[int(right>0)]*2+[1]
    visible += [int(value==2) for value in (plane,left,right)] + [int(plane>0)]*4
    visible += [1]*5 + [int(plane>0),int(plane==0),1,1]
    alternate = [0]*atlas_columns
    for column in reversible:
        if backwards:
            alternate[column] = visible[column]
            visible[column] = 0
    # On an empty wagon only the forward set of aircraft anchor eyes shows.
    visible += alternate
    image.pixels = [value for i, rgb in enumerate(colors)
                    for value in (*rgb, visible[(i%atlas_width)//tile_width])]
    body = media/"textures/Body"
    body.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(body/(name+".png"))
    image.file_format = "PNG"
    image.save()
    if mask == "000":
        image.filepath_raw = str(media/"textures"/(name+".png"))
        image.save()
