package aces.railroaded;

import java.io.*;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.sql.*;
import java.util.*;
import me.zed_0xff.zombie_buddy.Exposer.LuaClass;
import se.krka.kahlua.integration.annotations.LuaMethod;
import se.krka.kahlua.vm.KahluaTable;
import zombie.ZomboidFileSystem;
import zombie.characters.IsoPlayer;
import zombie.core.physics.Transform;
import zombie.iso.*;
import zombie.network.*;
import zombie.scripting.ScriptManager;
import zombie.vehicles.*;

/** Server-owned, single-slot rail manifest. The world vehicle and its receipt
 * are reconciled against the stock vehicle database before handing off ownership. */
@LuaClass(name="AcesRailroaded.AircraftRailCargo")
public final class AircraftRailCargo {
    private static final String AIRCRAFT = "Base.VSCF16Block40";
    private static final String RAFALE = "Base.VSCRafaleB";
    private static final String CART = "Base.TrailerVSCAmmo";
    private static final String RECEIPT = "VSCRailCargoReceipt";
    private static final int LEGACY_MAGIC = 0x56524331;
    private static final int MAGIC = 0x56524332;
    // A tile level spans three native Bullet height increments.
    private static final float LEVEL_HEIGHT = 3f * BaseVehicle.PHYSICS_Z_SCALE;
    private static final float PARKED_HEIGHT = 1.78f;
    private static final int LIMIT = 16 * 1024 * 1024;
    private static long nextPoll;
    private static String lastError;
    private static final Map<Path, Transfer> transfers = new HashMap<>();
    private record Footprint(double halfLength, double halfWidth) {}
    private static final Footprint LIGHT = new Footprint(5, 6.4);
    private static final Footprint ROTORCRAFT = new Footprint(10, 8.5);
    private static final Footprint CART_FOOTPRINT = new Footprint(3.5, 1.5);
    private static final Map<String, Footprint> AIRCRAFT_FOOTPRINTS = Map.of(
        AIRCRAFT, new Footprint(9, 5.6),
        "Base.Cessna172", LIGHT,
        "Base.PA18SuperCub", LIGHT,
        "Base.MidwestHornet", LIGHT,
        "Base.MiG29", new Footprint(10.2, 7.4),
        "Base.UH1BHuey", ROTORCRAFT,
        "Base.MH92Nightfang", ROTORCRAFT,
        "Base.AH1SuperCobra", ROTORCRAFT,
        RAFALE, new Footprint(9, 6)
    );
    private static final String[] LEGACY_FLIGHT_STATES = {
        "C172FlightData", "PA18FlightData", "MWHFlightData", "JetFlightData"
    };

    private enum Phase { LOADING, LOADED, PLACING, SAVING, ROLLBACK }
    private record Cargo(String script, float height) {}
    private record Manifest(Phase phase, Cargo cargo, String token, int id, int version, byte[] payload,
                            float x, float y, int level) {
        Manifest as(Phase next, int newId) { return at(next, newId, x, y, level); }
        Manifest at(Phase next, int newId, float x, float y, int level) {
            return new Manifest(next, cargo, token, newId, version, payload, x, y, level);
        }
    }
    private record Transfer(BaseVehicle vehicle, IsoChunk chunk, float x, float y, int level, long started) {}

    private AircraftRailCargo() {}

    private static boolean authority() { return !GameClient.client && (GameServer.server || IsoWorld.instance.currentCell != null); }
    private static Path root() { return Path.of(ZomboidFileSystem.instance.getCurrentSaveDir()).toAbsolutePath(); }
    private static Path manifest(int car, int slot) {
        return root().resolve("AcesRailCargo").resolve(car + (slot == 0 ? "" : "-cart" + slot) + ".bin");
    }

    private static boolean validSlot(int slot) { return slot >= 0 && slot <= 2; }
    private static Footprint footprint(String script) {
        return script == null ? null : AIRCRAFT_FOOTPRINTS.get(script);
    }

    @LuaMethod(name="AcesRailroadedAircraftProfile", global=true)
    public static String aircraftProfile(String script) {
        var limits = footprint(script);
        if (limits == null) return "";
        String display = AIRCRAFT.equals(script) ? "F" : RAFALE.equals(script) ? "A" : "C";
        return display + ":" + limits.halfLength + ":" + limits.halfWidth;
    }

    private static Cargo readCargo(DataInputStream in, Path file) throws IOException {
        int magic = in.readInt();
        boolean cart = file.getFileName().toString().contains("-cart");
        if (magic == LEGACY_MAGIC)
            return cart ? new Cargo(CART, Float.NaN) : new Cargo(AIRCRAFT, PARKED_HEIGHT);
        if (magic != MAGIC) throw new IOException("rail cargo format");
        var cargo = new Cargo(in.readUTF(), in.readFloat());
        if (cart ? !CART.equals(cargo.script) || !Float.isNaN(cargo.height)
                 : footprint(cargo.script) == null || !validParkedHeight(cargo.height))
            throw new IOException("rail cargo aircraft or resting height");
        return cargo;
    }

    @LuaMethod(name="AcesRailroadedCargoAircraft", global=true)
    public static String cargoAircraft(int car) {
        if (!authority() || car <= 0) return "";
        Path path = manifest(car, 0);
        if (!Files.isRegularFile(path)) return "";
        try (var in = new DataInputStream(Files.newInputStream(path))) {
            return readCargo(in, path).script;
        } catch (IOException ex) {
            failure(ex);
            return "";
        }
    }

    private static Manifest read(Path file) throws IOException {
        if (!Files.exists(file)) return null;
        try (var in = new DataInputStream(Files.newInputStream(file))) {
            var cargo = readCargo(in, file);
            var phase = Phase.valueOf(in.readUTF());
            var token = in.readUTF();
            int id = in.readInt();
            int version = in.readInt();
            float x = in.readFloat(), y = in.readFloat();
            int level = in.readInt();
            int size = in.readInt();
            if (size <= 0 || size > LIMIT) throw new IOException("rail cargo size");
            byte[] bytes = in.readNBytes(size);
            if (bytes.length != size || in.read() != -1) throw new IOException("rail cargo length");
            return new Manifest(phase, cargo, token, id, version, bytes, x, y, level);
        }
    }

    private static void write(Path file, Manifest row) throws IOException {
        Files.createDirectories(file.getParent());
        Path temporary = Files.createTempFile(file.getParent(), "cargo-", ".tmp");
        try {
            try (var out = new DataOutputStream(Files.newOutputStream(temporary))) {
                out.writeInt(MAGIC);
                out.writeUTF(row.cargo.script);
                out.writeFloat(row.cargo.height);
                out.writeUTF(row.phase.name());
                out.writeUTF(row.token);
                out.writeInt(row.id);
                out.writeInt(row.version);
                out.writeFloat(row.x);
                out.writeFloat(row.y);
                out.writeInt(row.level);
                out.writeInt(row.payload.length);
                out.write(row.payload);
            }
            try (var channel = FileChannel.open(temporary, StandardOpenOption.WRITE)) { channel.force(true); }
            Files.move(temporary, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    private static boolean durable(int id, String receipt) throws SQLException, IOException {
        var db = root().resolve("vehicles.db");
        if (id < 1 || !Files.isRegularFile(db)) throw new IOException("world vehicle database unavailable");
        try (var conn = DriverManager.getConnection("jdbc:sqlite:" + db.toUri() + "?mode=ro");
             var query = conn.prepareStatement(receipt == null ? "SELECT 1 FROM vehicles WHERE id=?"
                 : "SELECT 1 FROM vehicles WHERE id=? AND instr(data, ?) > 0")) {
            query.setQueryTimeout(1);
            query.setInt(1, id);
            if (receipt != null) query.setBytes(2, receipt.getBytes(StandardCharsets.UTF_8));
            try (var result = query.executeQuery()) { return result.next(); }
        }
    }

    private static boolean present(BaseVehicle v, IsoChunk chunk) {
        return !v.isRemovedFromWorld() && chunk != null && chunk.vehicles.contains(v)
            && VehicleManager.instance.getVehicleByID(v.getId()) == v
            && VehiclesDB2.instance.isVehicleLoaded(v);
    }

    private static boolean gone(Transfer t) {
        BaseVehicle v = t.vehicle;
        return v.isRemovedFromWorld() && !t.chunk.vehicles.contains(v)
            && VehicleManager.instance.getVehicleByID(v.getId()) != v
            && !VehiclesDB2.instance.isVehicleLoaded(v);
    }

    private static IsoGridSquare square(int x, int y, int level) {
        return GameServer.server
            ? ServerMap.instance.getGridSquare(x, y, level)
            : IsoWorld.instance.currentCell.getGridSquare(x, y, level);
    }

    private static boolean near(IsoPlayer player, double x, double y, int level, double distance) {
        return player != null && !player.isDead() && player.getVehicle() == null
            && player.getCurrentSquare() != null && player.getCurrentSquare().getZ() == level
            && Math.hypot(player.getX() - x, player.getY() - y) <= distance;
    }

    private static boolean usable(IsoGridSquare s) {
        return s != null && s.getChunk() != null && s.TreatAsSolidFloor()
            && !s.isWaterSquare() && !s.isSolid() && !s.isSolidTrans() && s.isFree(false)
            && s.getMovingObjects().isEmpty();
    }

    private static boolean clearance(int x, int y, int level, double heading, Footprint footprint) {
        // Full parked wing and nose envelope, including neighboring chunk boundaries.
        double direction = Math.toRadians(heading);
        double sin = Math.sin(direction), cos = Math.cos(direction);
        double halfLength = footprint.halfLength;
        double halfWidth = footprint.halfWidth;
        int radius = (int)Math.ceil(Math.hypot(halfLength, halfWidth));
        for (int dy = -radius; dy <= radius; dy++) {
            for (int dx = -radius; dx <= radius; dx++) {
                if (Math.abs(dx * sin + dy * cos) > halfLength || Math.abs(dx * cos - dy * sin) > halfWidth) continue;
                IsoGridSquare s = square(x + dx, y + dy, level);
                if (!usable(s) || s.isVehicleIntersecting() || s.hasNonHoppableWall(true)
                    || s.hasNonHoppableWall(false)) return false;
            }
        }
        return true;
    }

    private static boolean validParkedHeight(float height) {
        return Float.isFinite(height) && height >= .05f && height < LEVEL_HEIGHT - .12f;
    }

    private static boolean parked(BaseVehicle vehicle) {
        var data = vehicle.getModData();
        if (data.rawget("AviationCoreAirbornePersistenceV1") instanceof KahluaTable state
            && Boolean.TRUE.equals(state.rawget("airborne"))) return false;
        for (String key : LEGACY_FLIGHT_STATES) {
            if (data.rawget(key) instanceof KahluaTable state && state.rawget("mode") instanceof String mode
                && !"GROUND".equals(mode)) return false;
        }
        return true;
    }

    private static boolean installed(Transfer t) {
        BaseVehicle v = t.vehicle;
        var position = v.getCurrentSquare();
        float aboveFloor = v.jniTransform.origin.y - t.level * LEVEL_HEIGHT;
        return present(v, t.chunk) && (GameServer.server || v.getController() != null) && position != null
            && position.getZ() == t.level && Math.floor(v.getZ()) == t.level
            && Math.hypot(v.getX() - t.x, v.getY() - t.y) < .6
            && position.TreatAsSolidFloor() && !position.isWaterSquare()
            && (CART.equals(v.getScriptName()) ? aboveFloor >= -.12f && aboveFloor < LEVEL_HEIGHT - .12f
                : validParkedHeight(aboveFloor));
    }

    private static void reportPlacement(Transfer t) {
        BaseVehicle vehicle = t.vehicle;
        IsoGridSquare sq = vehicle.getCurrentSquare();
        float height = vehicle.jniTransform.getOrigin().y;
        System.err.println(String.format(Locale.ROOT,
            "[Aces Rail Cargo] Rolling back placement: expected (%f, %f, %d), got (%f, %f, %f), grid %s, physics %f, registered %b",
            t.x, t.y, t.level, vehicle.getX(), vehicle.getY(), vehicle.getZ(),
            sq == null ? "unavailable" : Integer.toString(sq.getZ()), height, present(vehicle, t.chunk)));
    }

    private static Transfer recovered(Manifest row) {
        for (BaseVehicle vehicle : IsoWorld.instance.currentCell.getVehicles()) {
            if (vehicle.getSqlId() != row.id || !row.token.equals(vehicle.getModData().rawget(RECEIPT))) continue;
            IsoGridSquare square = vehicle.getCurrentSquare();
            if (square != null) return new Transfer(vehicle, vehicle.chunk, row.x, row.y, row.level, System.nanoTime());
        }
        return null;
    }

    private static Manifest refresh(Path path) throws Exception {
        Manifest row = read(path);
        if (row == null || row.phase == Phase.LOADED) return row;
        Transfer transfer = transfers.get(path);
        boolean exists = durable(row.id, row.phase == Phase.LOADING ? null : row.token);
        switch (row.phase) {
            case LOADING:
                // If interrupted before stock removal commits, preserve the backup and
                // keep the wagon locked until the source can be reconciled.
                if (!exists && (transfer == null || gone(transfer))) {
                    row = row.as(Phase.LOADED, -1);
                    write(path, row);
                    transfers.remove(path);
                }
                break;
            case PLACING:
                if (transfer == null) {
                    // A vehicle which made it to disk belongs to the world. Otherwise the
                    // original manifest remains available as the only copy.
                    if (exists) {
                        Transfer restored = recovered(row);
                        if (restored == null) return row;
                        if (installed(restored)) { Files.delete(path); return null; }
                        row = row.as(Phase.ROLLBACK, row.id);
                        write(path, row);
                        transfers.put(path, restored);
                        restored.vehicle.permanentlyRemove();
                    } else {
                        row = row.as(Phase.LOADED, -1);
                        write(path, row);
                    }
                } else if (System.nanoTime() - transfer.started >= 500_000_000L) {
                    if (installed(transfer)) {
                        row = row.as(Phase.SAVING, row.id);
                        write(path, row);
                        VehiclesDB2.instance.updateVehicle(transfer.vehicle);
                    } else {
                        row = row.as(Phase.ROLLBACK, row.id);
                        write(path, row);
                        reportPlacement(transfer);
                    transfer.vehicle.permanentlyRemove();
                    }
                }
                break;
            case SAVING:
                if (transfer != null && !installed(transfer)) {
                    row = row.as(Phase.ROLLBACK, row.id);
                    write(path, row);
                    reportPlacement(transfer);
                    transfer.vehicle.permanentlyRemove();
                } else if (exists) {
                    Files.delete(path);
                    transfers.remove(path);
                    return null;
                } else if (transfer == null) {
                    row = row.as(Phase.LOADED, -1);
                    write(path, row);
                }
                break;
            case ROLLBACK:
                if (exists && transfer == null) {
                    Transfer restored = recovered(row);
                    if (restored == null) return row;
                    transfers.put(path, restored);
                    restored.vehicle.permanentlyRemove();
                }
                if (!exists && (transfer == null || gone(transfer))) {
                    row = row.as(Phase.LOADED, -1);
                    write(path, row);
                    transfers.remove(path);
                }
                break;
            default: break;
        }
        return row;
    }

    @LuaMethod(name="AcesRailroadedCargoStatus", global=true)
    public static String status(int car) { return slotStatus(car, 0); }

    @LuaMethod(name="AcesRailroadedSlotStatus", global=true)
    public static String slotStatus(int car, int slot) {
        if (!authority() || car <= 0 || !validSlot(slot)) return "unavailable";
        try {
            var row = refresh(manifest(car, slot));
            if (row == null) return "empty";
            return row.phase == Phase.LOADED ? row.token : "busy";
        } catch (Exception ex) { return failure(ex); }
    }

    @LuaMethod(name="AcesRailroadedCargoLoad", global=true)
    public static String load(IsoPlayer player, int car, BaseVehicle v, int level) {
        return loadSlot(player, car, 0, v, level);
    }

    @LuaMethod(name="AcesRailroadedLoadSlot", global=true)
    public static String loadSlot(IsoPlayer player, int car, int slot, BaseVehicle v, int level) {
        if (!authority() || car <= 0 || !validSlot(slot) || v == null
            || (slot == 0 ? footprint(v.getScriptName()) == null : !CART.equals(v.getScriptName()))
            || !near(player, v.getX(), v.getY(), level, 12)
            || v.getCurrentSquare() == null || v.getCurrentSquare().getZ() != level
            || Math.floor(v.getZ()) != level || !v.isStopped() || v.isEngineRunning()
            || v.isEngineStarted() || v.getVehicleTowing() != null || v.getVehicleTowedBy() != null
            || !present(v, v.chunk)) return "unsafeAircraft";
        for (int seat = 0; seat < v.getMaxPassengers(); seat++)
            if (v.isSeatOccupied(seat)) return "unsafeAircraft";
        float restingHeight = v.jniTransform.origin.y - level * LEVEL_HEIGHT;
        if (slot == 0 && (!parked(v) || !validParkedHeight(restingHeight))) return "unsafeAircraft";
        var cargo = new Cargo(v.getScriptName(), slot != 0 ? Float.NaN
            : AIRCRAFT.equals(v.getScriptName()) ? PARKED_HEIGHT : restingHeight);
        Path path = manifest(car, slot);
        try {
            if (refresh(path) != null) return "busy";
            if (!durable(v.getSqlId(), null)) return "busy";
            var buf = ByteBuffer.allocate(LIMIT);
            v.save(buf, false);
            var row = new Manifest(Phase.LOADING, cargo, UUID.randomUUID().toString(),
                v.getSqlId(), IsoWorld.getWorldVersion(), Arrays.copyOf(buf.array(), buf.position()),
                v.getX(), v.getY(), level);
            write(path, row);
            transfers.put(path, new Transfer(v, v.chunk, v.getX(), v.getY(), level, System.nanoTime()));
            v.permanentlyRemove();
            return "busy";
        } catch (Exception ex) { return failure(ex); }
    }

    @LuaMethod(name="AcesRailroadedCargoUnload", global=true)
    public static String unload(IsoPlayer player, int car, String token, int x, int y, int level, double heading) {
        return unloadSlot(player, car, 0, token, x, y, level, heading);
    }

    @LuaMethod(name="AcesRailroadedUnloadSlot", global=true)
    public static String unloadSlot(IsoPlayer player, int car, int slot, String token, int x, int y, int level, double heading) {
        if (!authority() || car <= 0 || !validSlot(slot) || level < -32 || level >= 32 || !Double.isFinite(heading)
            || !near(player, x + .5, y + .5, level, slot == 0 ? 25 : 18)) return "unsafeGround";
        Path path = manifest(car, slot);
        try {
            var row = refresh(path);
            if (row == null) return "empty";
            if (row.phase != Phase.LOADED || !row.token.equals(token)) return "busy";
            if (ScriptManager.instance.getVehicle(row.cargo.script) == null) return "missingAircraftMod";
            var limits = slot == 0 ? footprint(row.cargo.script) : CART_FOOTPRINT;
            if (!clearance(x, y, level, heading, limits)) return "unsafeGround";
            IsoGridSquare s = square(x, y, level);
            var bytes = ByteBuffer.wrap(row.payload);
            var object = IsoObject.factoryFromFileInput(s.getCell(), bytes);
            if (!(object instanceof BaseVehicle)) return "error";
            BaseVehicle v = (BaseVehicle)object;
            v.load(bytes, row.version, false);
            if (bytes.hasRemaining() || !row.cargo.script.equals(v.getScriptName())) return "error";
            v.setScript(v.getScriptName());
            v.getModData().rawset(RECEIPT, token);
            v.getModData().rawset("VSCFlightState", null);
            v.setPreviouslyEntered(true);
            v.setX(x + .5f);
            v.setY(y + .5f);
            v.setZ(level);
            // NaN lets the stock trailer controller solve the wheel rest height.
            float parkedHeight = level * LEVEL_HEIGHT + row.cargo.height;
            v.savedPhysicsZ = parkedHeight;
            v.savedRot.rotationY((float)Math.toRadians(heading));
            v.jniTransform.setRotation(v.savedRot);
            v.chunk = s.getChunk();
            v.setCurrentSquare(s);
            // Allocate the stock persistent ID before the object is published to the world.
            VehiclesDB2.instance.setVehicleLoaded(v);
            VehiclesDB2.instance.setVehicleUnloaded(v);
            write(path, row.at(Phase.PLACING, v.getSqlId(), v.getX(), v.getY(), level));
            var job = new Transfer(v, v.chunk, v.getX(), v.getY(), level, System.nanoTime());
            transfers.put(path, job);
            try {
                v.chunk.vehicles.add(v);
                v.addToWorld();
                Transform parked = v.getWorldTransform(new Transform());
                if (Float.isFinite(parkedHeight)) parked.origin.y = parkedHeight;
                v.setWorldTransform(parked);
                v.setZ(level);
                v.setCurrentSquare(s);
                if (!installed(job)) throw new IOException("vehicle world registration failed");
                if (GameServer.server && slot == 0 && v.isKeysInIgnition()) v.transmitAlarmed();
            } catch (Exception ex) {
                write(path, row.at(Phase.ROLLBACK, v.getSqlId(), job.x, job.y, level));
                v.permanentlyRemove();
                return failure(ex);
            }
            return "busy";
        } catch (Exception ex) { return failure(ex); }
    }

    @LuaMethod(name="AcesRailroadedCargoTick", global=true)
    public static void tick() {
        if (!authority() || transfers.isEmpty() || System.nanoTime() < nextPoll) return;
        nextPoll = System.nanoTime() + 500_000_000L;
        Path directory = root().resolve("AcesRailCargo");
        for (Path path : new ArrayList<>(transfers.keySet())) {
            var transfer = transfers.get(path);
            if (!directory.equals(path.getParent())) { transfers.remove(path); continue; }
            if (System.nanoTime() - transfer.started < 500_000_000L) continue;
            try {
                if (refresh(path) == null) transfers.remove(path);
            } catch (Exception ex) {
                failure(ex);
            }
        }
    }

    private static String failure(Exception ex) {
        String detail = ex.toString();
        if (!detail.equals(lastError)) {
            lastError = detail;
            System.err.println("[Aces Rail Cargo] " + detail);
        }
        return "error";
    }
}
