local function cargoLink(value)
    return value ~= nil and value ~= false and value ~= ""
end

return function(vehicle, profile)
    local data = vehicle:getModData()
    if profile.ftz then
        local state = data.NyxAviationAirbornePersistenceV1
        if (state and state.airborne == true) or (tonumber(data.nyxRotorRPM) or 0) > 1
            or (tonumber(data.nyxTailRotorRPM) or 0) > 1 then
            return false
        end
        local persistence = NyxAviation and NyxAviation.AirbornePersistence
        if not persistence or not persistence.ClassifyFromWorld then return false end
        local ok, airborne, _, support = pcall(persistence.ClassifyFromWorld, vehicle)
        return ok and not airborne and support ~= nil
    end
    local family = profile.family
    if family then
        local flight = data[family .. "Flight"]
        local controls = data[family .. "Cockpit"]
        if (flight and (flight.armed or (tonumber(flight.rpm) or 0) > .035))
            or (controls and cargoLink(controls.cargoToken))
            or cargoLink(data[family .. "SlingParent"])
            or cargoLink(data[family .. "DeckLoad"])
            or cargoLink(data[family .. "DeckCargo"]) then
            return false
        end
        local aircraft = rawget(_G, family)
        if family == "Chinook" and aircraft and aircraft.Ramp then
            local hold = vehicle:getPartById("TruckBed")
            local items = hold and hold:getModData().ChinookFloorItems
            for _, record in pairs(items or {}) do
                if record.mode == "floor" then return false end
            end
            return aircraft.Ramp.grounded(vehicle) and not aircraft.Ramp.isOpen(vehicle)
                and not aircraft.Ramp.busy(vehicle) and not aircraft.Ramp.networkOccupied(vehicle)
                and not (aircraft.Cabin and aircraft.Cabin.occupied(vehicle))
        end
        if aircraft and aircraft.Landing and aircraft.Landing.inspect then
            return aircraft.Landing.inspect(vehicle)
        end
    elseif profile.wingsmith and data.WingsmithGear == "up" then
        return false
    end

    local square = vehicle:getCurrentSquare()
    if not square then return false end
    -- getZ() is the tile level. The world-position transform retains the
    -- fractional physics height on aircraft that pin their logical Z to 0.
    local position = vehicle:getWorldPos(0, 0, 0, Vector3f.new())
    local height = position:z() - square:getZ()
    return height >= -.18 and height <= profile.maxHeight
end
