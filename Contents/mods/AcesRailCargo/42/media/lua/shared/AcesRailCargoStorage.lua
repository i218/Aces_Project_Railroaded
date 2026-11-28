require "VSC/VehicleCargo"
local C = AcesRailCargo
local S = {}
C.storage = S

local cargo = VSC and VSC.VehicleCargo and VSC.VehicleCargo.new({
    records = "AcesRailCargoLuaV1",
    journal = "AcesRailCargoPlacements",
    marker = "AcesRailCargoTransportReceipt",
    log = "[Railroaded]",
    missingAircraft = "missingAircraftMod",
    isAircraft = function(slot) return slot == 0 end,
})

function S.legacy(car, slot)
    local suffix = slot ~= 0 and "-cart"..slot or ""
    return checkSaveFileExists and checkSaveFileExists("AcesRailCargo/"..car..suffix..".bin")
end

function S.status(car, slot)
    return cargo and cargo.status(car, slot) or "unavailable"
end

function S.script(car, slot)
    if cargo then return cargo.script(car, slot) end
end

function S.load(car, slot, vehicle, level, metadata)
    return cargo and cargo.load(car, slot, vehicle, level, metadata) or "unavailable"
end

function S.supportsMetadata()
    return cargo and cargo.metadata ~= nil
end

function S.metadata(car, slot, receipt, name)
    if S.supportsMetadata() then return cargo.metadata(car, slot, receipt, name) end
end

function S.unload(car, slot, receipt, x, y, level, heading, length, width)
    return cargo and cargo.unload(car, slot, receipt, x, y, level, heading, length, width) or "unavailable"
end

function S.tick(now)
    if cargo then cargo.tick(now) end
end

return S
