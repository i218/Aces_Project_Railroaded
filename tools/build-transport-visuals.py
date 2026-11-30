"""Generate wagon attachments from Highway's parked poses and original hardware."""
import argparse
import re
import runpy
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "Contents/mods/AceProjectRailroaded/42/media"
RAIL_SCALE = 1.05
DECK = 1.157
ROAD_DECK = .402
PREFIX = "AcesRailLoad"

# Cargo is centred on the wagon. Retain the compact Nightfang racks with the
# airframe offset they were designed for. The MiG needs outriggers for its mains.
AIRFRAMES = (
    ("E", "Cessna172", "cessna", -.10, None),
    ("P", "PA18SuperCub", "cub", -.05, None),
    ("H", "MidwestHornet", "hornet", -.31, None),
    ("M", "MiG29", "mig", 0, None),
    ("U", "UH1BHuey", "huey", .08, "skid_rotors"),
    ("N", "MH92Nightfang", "nightfang", 1.5, "nightfang_rotors"),
    ("S", "AH1SuperCobra", "cobra", 1.35, "skid_rotors"),
)


def script_block(source, name):
    return re.search(r"(?m)^    model " + name + r"\s*\n    \{.*?^    \}", source, re.S)[0]


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") if abs(value) > .0000005 else "0"


def generate(highway):
    road = highway / "Contents/mods/AcesW900/42/media/scripts/AcesW900AircraftTrailer.txt"
    source = road.read_text(encoding="utf-8")
    hardware = runpy.run_path(str(highway / "tools/build_aircraft_tiedowns.py"))
    mesh_type = hardware["Mesh"]
    mesh_type.write.__globals__["MEDIA"] = MEDIA
    models, items = [], []
    attachments = {"AcesRailFlatcar": [], "AcesRailFlatcarAircraft": []}
    long_clearance = {"U": .75, "N": .60, "S": 1.85, "D": 1.25}

    def component(code, part, mesh, texture, scale, x, y, z, pitch):
        name = PREFIX + code + str(part)
        models.append(f"""    model {name}
    {{
        mesh = {mesh},
        texture = {texture},
        static = true,
        invertX = false,
        scale = {number(scale / RAIL_SCALE)},
        cullFace = NONE,
    }}""")
        items.append(f"""    item {name}
    {{
        ItemType = base:normal,
        DisplayCategory = Hidden,
        StaticModel = {name},
        Weight = 0,
    }}""")
        for direction, sign, yaw in (("Forward", -1, 180), ("Reverse", 1, 0)):
            for body, slots in attachments.items():
                if body == "AcesRailFlatcarAircraft" and code in ("M", "D"):
                    continue
                shift = long_clearance.get(code, 0) if body == "AcesRailFlatcar" else 0
                offset = (sign*x/RAIL_SCALE, DECK+(y-ROAD_DECK)/RAIL_SCALE, sign*z/RAIL_SCALE-shift)
                slots.append(f"""        attachment {name}{direction}
        {{
            offset = {" ".join(map(number, offset))},
            rotate = {number(sign*pitch)} {yaw} 0,
        }}""")

    for code, airframe, stem, centring, rotor_builder in AIRFRAMES:
        pattern = rf"model {stem}(\d+) \{{ file = (\w+), scale = ([\d.]+), offset = ([^,]+), rotate = ([^,]+),"
        seen = set()
        for index, alias, scale, offset, rotation in re.findall(pattern, source):
            if index in seen:
                continue  # The second deck overrides the Nightfang's lengthwise pose.
            seen.add(index)
            declaration = re.search(rf"model {alias} \{{ mesh = ([^,]+), texture = ([^,]+),", source)
            x, y, z = map(float, offset.split())
            pitch, yaw, roll = map(float, rotation.split())
            assert yaw == roll == 0
            component(code, index, *declaration.groups(), float(scale), x, y, z+centring, pitch)
        assert seen, airframe

        ties = mesh_type()
        ties.secured_airframe(hardware["ROUTES"][airframe], False)
        name = PREFIX + code + "Ties"
        ties.write(name)
        component(code, "Ties", name, "AcesRailCargoHardware", 1, 0, 0, centring, 0)
        if not rotor_builder and code != "M":
            continue
        rack = mesh_type()
        if rotor_builder == "skid_rotors":
            hardware[rotor_builder](rack, code == "U")
        elif rotor_builder == "nightfang_rotors":
            # The centred rail pose has room for the main blades under the tail.
            # Moving the stacks also keeps their cradles within the short deck.
            for side, count in ((-1, 3), (1, 2)):
                x, y, bottom, spacing = side*1.37, -3.25, .493, .114
                for layer in range(count):
                    rack.blade(x, y, bottom+layer*spacing, 6.2, .32, tip=True)
                for station in (y-2.17, y+2.18):
                    rack.box((x, station, (ROAD_DECK+bottom)/2), (.36, .23, bottom-ROAD_DECK), hardware["RUBBER"])
                    for layer in range(count-1):
                        rack.box((x, station, bottom+.052+(layer+.5)*spacing),
                                 (.33, .19, spacing-.052), hardware["RUBBER"])
                    rack.cross_tie(x, station, bottom+.066+spacing*(count-1), .33)
            x, y, bottom = -.55, 4, .52
            rack.tail_assembly(x, y, 3, 1.43, bottom, .19)
            for dx, dy in ((0, 0), (-.52, -.62), (1, -.47)):
                rack.box((x+dx, y+dy, (ROAD_DECK+bottom)/2), (.22, .23, bottom-ROAD_DECK), hardware["RUBBER"])
            rack.cross_tie(x, y-.08, bottom+.14, .24)
            rack.cross_tie(x, y+.18, bottom+.075, .21)
        else:
            # The tyre contact patch is centred around x=1.9 on the parked MiG.
            rack.box((0, -.65, ROAD_DECK-.10), (4.48, 4.6, .16), hardware["STEEL"])
            for side in (-1, 1):
                rack.box((side*1.87, -.65, ROAD_DECK-.01), (.65, 4.6, .02), hardware["STEEL"])
        name = PREFIX + code + "Rack"
        rack.write(name)
        rack_offset = 0 if code == "N" else centring
        component(code, "Rack", name, "AcesRailCargoHardware", 1, 0, 0, rack_offset, 0)

    for part, suffix in ((1, ""), ("Ties", "Ties")):
        component("D", part, PREFIX + "RafalePacked" + suffix, "Vehicles/AcesRailRafalePacked",
                  1, 0, 0, .20, 0)
    model_path = MEDIA / "scripts/AcesRailCargoModel.txt"
    original = model_path.read_text(encoding="utf-8")
    bodies = []
    for name, slots in attachments.items():
        model = script_block(original, name).split("\n        attachment ", 1)[0].rstrip(" \n}")
        bodies.append(model + "\n" + "\n".join(slots) + "\n    }")
    model_path.write_text("module Base\n{\n" + "\n\n".join(bodies + models + items) + "\n}\n", encoding="utf-8")
    palette = road.parents[1] / "textures/Vehicles/AcesW900AircraftDeck.png"
    shutil.copyfile(palette, MEDIA / "textures/AcesRailCargoHardware.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("highway", type=Path, help="Highway source checkout")
    generate(parser.parse_args().highway)
